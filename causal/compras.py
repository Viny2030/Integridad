"""
causal/compras.py
Especificacion del analisis causal sobre COMPR.AR: compulsa abreviada por monto
(1) contra licitacion privada (0). Hipotesis y regla de decision:
docs/CAUSAL_COMPRAS_PREREGISTRO.md. Supuestos: causal/dag.py.

Solo lectura y aparte del indice: no cambia ningun indicador de
indicadores/onc_integridad.py.
"""
import numpy as np
import pandas as pd

from causal import dag
from causal.estimacion import (efecto_estratos, efecto_regresion, estratos_informativos, limites_lee, permutacion,
                               sacar_de_a_uno)
from indicadores.onc_integridad import (_comprador_de_la_convocatoria, _preparar_adjudicaciones, _texto,
                                        puntaje_tipo_procedimiento)
from indicadores.onc_validacion import fecha_imposible

DESDE = pd.Timestamp("2019-01-01")
DIAS_MADURACION = 180   # los procesos mas nuevos todavia pueden no estar adjudicados
VENTANA_DIAS = 730
MINIMO_HISTORIAL = 5
MINIMO_PROCESOS_HHI = 20
UMBRAL_BALANCE = 0.1
P_MAXIMO = 0.01
# D2.2 5.2.3: hasta 10% de faltantes es aceptable (idem onc_validacion)
MAXIMO_FALTANTES_PCT = 10

ESTRATO = ["comprador", "anio", "rubro", "quintil_monto", "modalidad"]
EFECTOS_FIJOS = ["comprador_anio", "rubro", "decil_monto", "modalidad"]


def tratamiento(tipo, apartado):
    """1 compulsa abreviada por monto, 0 licitacion privada, NaN el resto."""
    tipo, apartado = _texto(tipo), _texto(apartado)
    if tipo == "licitacion privada":
        return 0.0
    if tipo == "contratacion directa" and "compulsa abreviada por monto" in apartado:
        return 1.0
    return np.nan


def _premios(adj: pd.DataFrame) -> pd.DataFrame:
    """Una fila por (proceso, proveedor) ganador. Original y SPR: la orden de
    compra abierta solo genera filas SPR. Ampliaciones y prorrogas no son
    premios nuevos."""
    a = adj[adj["tipo_documento"].isin(["Original", "SPR"])].dropna(subset=["cuit_clave", "fecha_adjudicacion"])
    return a.groupby(["numero_procedimiento", "comprador", "cuit_clave"], as_index=False).agg(
        fecha=("fecha_adjudicacion", "min"), monto=("monto_ars", "sum"))


def _principal(premios: pd.DataFrame) -> pd.DataFrame:
    """Proveedor que se llevo mas monto en cada proceso (empate: menor CUIT)."""
    orden = premios.sort_values(["numero_procedimiento", "monto", "cuit_clave"], ascending=[True, False, True])
    g = orden.groupby("numero_procedimiento")
    return pd.DataFrame({"cuit_principal": g["cuit_clave"].first(), "fecha_adjudicacion": g["fecha"].min(),
                         "adjudicatarios": g["cuit_clave"].nunique()})


def _ya_le_vendia(procesos: pd.DataFrame, premios: pd.DataFrame) -> pd.Series:
    """1 si el principal gano otro proceso del mismo comprador en los
    VENTANA_DIAS anteriores a la PUBLICACION de este (no a la adjudicacion: lo
    posterior a publicar ya puede depender del procedimiento)."""
    fechas = {k: np.sort(g.to_numpy()) for k, g in premios.groupby(["comprador", "cuit_clave"])["fecha"]}
    salida = np.full(len(procesos), np.nan)
    ventana = np.timedelta64(VENTANA_DIAS, "D")
    for i, (comprador, cuit, pub, propia) in enumerate(zip(
            procesos["comprador"], procesos["cuit_principal"], procesos["fecha_publicacion"].to_numpy(),
            procesos["fecha_adjudicacion"].to_numpy())):
        if not isinstance(cuit, str) or np.isnat(pub):
            continue
        if propia < pub:  # fechas inconsistentes: el propio premio contaria como previo
            continue
        f = fechas.get((comprador, cuit), np.array([], dtype="datetime64[ns]"))
        salida[i] = float(np.searchsorted(f, pub, "left") > np.searchsorted(f, pub - ventana, "left"))
    return pd.Series(salida, index=procesos.index)


def _historial(procesos: pd.DataFrame) -> pd.Series:
    """Recurrencia media de los procesos del mismo comprador y rubro
    adjudicados en los VENTANA_DIAS previos a la publicacion. Anterior al
    tratamiento: sirve para ver si los dos tipos parten de lo mismo."""
    salida = pd.Series(np.nan, index=procesos.index)
    ventana = np.timedelta64(VENTANA_DIAS, "D")
    for _, g in procesos.dropna(subset=["rubro", "fecha_publicacion"]).groupby(["comprador", "rubro"]):
        h = g.dropna(subset=["recurrente_24m", "fecha_adjudicacion"]).sort_values("fecha_adjudicacion")
        f = h["fecha_adjudicacion"].to_numpy()
        acumulado = np.concatenate([[0], h["recurrente_24m"].cumsum().to_numpy()])
        pub = g["fecha_publicacion"].to_numpy()
        desde, hasta = np.searchsorted(f, pub - ventana, "left"), np.searchsorted(f, pub, "left")
        n = hasta - desde
        with np.errstate(invalid="ignore", divide="ignore"):
            salida.loc[g.index] = np.where(n >= MINIMO_HISTORIAL, (acumulado[hasta] - acumulado[desde]) / n, np.nan)
    return salida


def armar_base(conv: pd.DataFrame, adj: pd.DataFrame) -> tuple:
    """(procesos, premios): un proceso por fila con tratamiento, controles y
    resultados. adj puede traer monto_ars (convertir_a_pesos) o no."""
    conv = conv[conv["tipo_operacion"] == "Proceso de Compra"].drop_duplicates("numero_procedimiento").copy()
    adj = adj[adj["tipo_operacion"] == "Proceso de Compra"].copy()
    for tabla, columna in ((conv, "fecha_publicacion"), (adj, "fecha_adjudicacion")):
        tabla[columna] = tabla[columna].mask(fecha_imposible(tabla[columna]))
    conv["comprador"] = conv["nro_saf"].astype(str) + "|" + conv["nro_uoc"].astype(str)
    adj = _preparar_adjudicaciones(_comprador_de_la_convocatoria(adj, conv))
    premios = _premios(adj)

    p = conv.merge(_principal(premios), how="left", left_on="numero_procedimiento", right_index=True)
    p["adjudicado"] = p["cuit_principal"].notna().astype(float)
    rubros = adj.dropna(subset=["rubros"]).groupby("numero_procedimiento")["rubros"].first()
    lista = p["numero_procedimiento"].map(rubros).str.split(";").map(
        lambda r: [x.strip() for x in r if x.strip()] if isinstance(r, list) else [])
    p["rubro"] = lista.map(lambda r: r[0] if r else np.nan)
    p["cantidad_rubros"] = lista.map(len)

    p["compulsa"] = [tratamiento(t, a) for t, a in zip(p["tipo_procedimiento"], p["apartado_directa"])]
    p["no_abierto"] = [np.nan if (v := puntaje_tipo_procedimiento(t, a)) is None else float(
        v == 0 or _texto(t) == "contratacion directa") for t, a in zip(p["tipo_procedimiento"], p["apartado_directa"])]
    p["recurrente_24m"] = _ya_le_vendia(p, premios)
    p["historial"] = _historial(p)
    p["anio"] = p["fecha_publicacion"].dt.year
    return p, premios


def muestra(procesos: pd.DataFrame, premios: pd.DataFrame) -> pd.DataFrame:
    """Procesos comparables (compulsa o privada) del periodo, con sus estratos."""
    hasta = premios["fecha"].max() - pd.Timedelta(days=DIAS_MADURACION)
    m = procesos[procesos["compulsa"].notna() & (procesos["monto_estimado"] > 0)
                 & procesos["fecha_publicacion"].between(DESDE, hasta)].copy()
    m["modalidad"] = m["modalidad"].fillna("sin dato")
    m["log_monto"] = np.log(m["monto_estimado"])
    # dentro del trimestre: compara poder de compra parecido pese a la inflacion
    trimestre = m["fecha_publicacion"].dt.to_period("Q").astype(str)
    rango = m.groupby(trimestre)["monto_estimado"].rank(pct=True, method="average")
    m["quintil_monto"] = np.ceil(rango * 5).astype(int)
    m["decil_monto"] = trimestre + "-" + np.ceil(rango * 10).astype(int).astype(str)
    m["comprador_anio"] = m["comprador"] + "-" + m["anio"].astype(int).astype(str)
    m["estrato"] = _clave(m, ESTRATO)
    m["estrato_sin_rubro"] = _clave(m, [c for c in ESTRATO if c != "rubro"])
    return m


def _clave(df: pd.DataFrame, columnas: list) -> pd.Series:
    """Numero de estrato; NaN si falta alguna de las columnas."""
    return df.groupby(columnas).ngroup().where(df[columnas].notna().all(axis=1))


def balance(m: pd.DataFrame, columna: str) -> dict:
    """Diferencia entre tipos, en desvios estandar, sin ajustar y dentro de estratos."""
    d = m.dropna(subset=[columna, "estrato"])
    desvio = d[columna].std()
    crudo = d[d["compulsa"] == 1][columna].mean() - d[d["compulsa"] == 0][columna].mean()
    ajustado = efecto_estratos(d, columna, "compulsa", "estrato", "comprador")
    if ajustado["efecto"] is None or not desvio:
        return {"n": ajustado["n"], "sin_ajustar": None, "dentro_de_estratos": None}
    return {"n": ajustado["n"], "sin_ajustar": crudo / desvio, "dentro_de_estratos": ajustado["efecto"] / desvio}


def analizar_resultado(m: pd.DataFrame, y: str, signo: int, repeticiones: int = 1000) -> dict:
    """Estimacion, contraste, pruebas y veredicto de una hipotesis (H1 o H2)."""
    args = (y, "compulsa", "estrato", "comprador")
    principal = efecto_estratos(m, *args)
    if principal["efecto"] is None:
        return {"principal": principal, "veredicto": "sin datos comparables", "fallan": []}
    d = m.dropna(subset=[y, "estrato"])
    informativos = estratos_informativos(d, "compulsa", "estrato")
    regresion = efecto_regresion(m, y, "compulsa", EFECTOS_FIJOS, "comprador")
    permutado = permutacion(m, y, "compulsa", "estrato", repeticiones)
    sin_uno = sacar_de_a_uno(informativos, *args, "nro_saf")
    equilibrio = balance(d, "log_monto")
    r = {
        "sin_ajustar": float(d[d["compulsa"] == 1][y].mean() - d[d["compulsa"] == 0][y].mean()),
        "principal": principal, "regresion": regresion, "permutacion": permutado, "sin_un_saf": sin_uno,
        "balance_log_monto": equilibrio,
        "con_historial": efecto_regresion(m, y, "compulsa", EFECTOS_FIJOS, "comprador", ["historial"]),
        "un_solo_rubro": efecto_estratos(m[m["cantidad_rubros"] == 1], *args),
    }
    cumple = {
        "ic_principal": _excluye_cero(principal["ic95"], signo),
        "regresion": _excluye_cero(regresion["ic95"], signo),
        "permutacion": permutado["p"] < P_MAXIMO,
        "sin_un_saf": _excluye_cero([sin_uno["minimo"], sin_uno["maximo"]], signo),
        "balance": bool(abs(equilibrio["dentro_de_estratos"]) < UMBRAL_BALANCE),
    }
    if set(d[y].unique()) <= {0.0, 1.0}:
        seleccion = efecto_estratos(m, "adjudicado", "compulsa", "estrato_sin_rubro", "comprador")
        r["seleccion"] = seleccion
        r["limites_lee"] = limites_lee(principal["efecto"], principal["media_tratados"],
                                       seleccion["media_control"] + seleccion["efecto"], seleccion["media_control"])
        cumple["limites_lee"] = _excluye_cero(r["limites_lee"], signo)
    r["cumple"] = cumple
    r["fallan"] = [k for k, ok in cumple.items() if not ok]
    r["veredicto"] = "no concluyente" if r["fallan"] else "compatible con un efecto causal"
    return r


def _excluye_cero(intervalo, signo: int) -> bool:
    return bool(min(signo * intervalo[0], signo * intervalo[1]) > 0)


def panel_hhi(procesos: pd.DataFrame, premios: pd.DataFrame) -> pd.DataFrame:
    """Comprador x anio: HHI del gasto (0-10000) y % de procesos no abiertos."""
    info = procesos.set_index("numero_procedimiento")[["anio", "no_abierto"]]
    d = premios[premios["monto"] > 0].join(info, on="numero_procedimiento").dropna(subset=["anio"])
    claves = ["comprador", "anio"]
    por_proveedor = d.groupby(claves + ["cuit_clave"])["monto"].sum()
    total = por_proveedor.groupby(level=claves).sum()
    panel = pd.DataFrame({
        "hhi": ((por_proveedor / total) ** 2).groupby(level=claves).sum() * 10000,
        "log_gasto": np.log(total),
        "procesos": d.groupby(claves)["numero_procedimiento"].nunique(),
        "pct_no_abierto": 100 * d.drop_duplicates("numero_procedimiento").groupby(claves)["no_abierto"].mean(),
    }).reset_index()
    panel = panel[panel["procesos"] >= MINIMO_PROCESOS_HHI].copy()
    panel["log_procesos"] = np.log(panel["procesos"])
    siguiente = panel[claves + ["pct_no_abierto"]].assign(anio=lambda x: x["anio"] - 1)
    return panel.merge(siguiente.rename(columns={"pct_no_abierto": "pct_no_abierto_siguiente"}), on=claves, how="left")


def analizar_hhi(panel: pd.DataFrame) -> dict:
    """H3. Asociacion dentro de cada comprador, descontando el anio. El control
    falso usa el % del anio SIGUIENTE: no puede causar el HHI de este, asi que
    si da distinto de cero hay tendencias propias del comprador sin controlar."""
    fijos, controles = ["comprador", "anio"], ["log_gasto", "log_procesos"]
    return {
        "sin_ajustar": float(panel["hhi"].corr(panel["pct_no_abierto"])),
        "por_punto_porcentual": efecto_regresion(panel, "hhi", "pct_no_abierto", fijos, "comprador", controles),
        "control_falso_anio_siguiente": efecto_regresion(panel, "hhi", "pct_no_abierto_siguiente", fijos, "comprador",
                                                         controles + ["pct_no_abierto"]),
        "veredicto": "asociacion, no efecto causal",
    }


def estimable(df: pd.DataFrame, columnas=("cuit_proveedor", "monto_limpio")) -> dict:
    """Si una fuente alcanza para estimar: los faltantes de CUIT o monto no son
    al azar (dependen de como redacta el aviso cada organismo), asi que por
    encima del maximo no se estima en vez de estimar con lo que hay."""
    faltantes = {c: round(float(100 * df[c].isna().mean()), 1) if c in df else 100.0 for c in columnas}
    return {"filas": len(df), "faltantes_pct": faltantes, "maximo_pct": MAXIMO_FALTANTES_PCT,
            "estimable": bool(len(df) and max(faltantes.values()) <= MAXIMO_FALTANTES_PCT)}


def analizar(conv: pd.DataFrame, adj: pd.DataFrame, repeticiones: int = 1000) -> dict:
    procesos, premios = armar_base(conv, adj)
    m = muestra(procesos, premios)
    return {
        "dag": dag.exportar(),
        "muestra": {"procesos": len(m), "compulsa": int(m["compulsa"].sum()), "adjudicados": int(m["adjudicado"].sum()),
                    "desde": str(m["fecha_publicacion"].min().date()), "hasta": str(m["fecha_publicacion"].max().date()),
                    "compradores": int(m["comprador"].nunique())},
        "balance_historial": balance(m, "historial"),
        "H1_recurrente_24m": analizar_resultado(m, "recurrente_24m", +1, repeticiones),
        "H2_adjudicatarios": analizar_resultado(m, "adjudicatarios", -1, repeticiones),
        "H3_hhi": analizar_hhi(panel_hhi(procesos, premios)),
    }
