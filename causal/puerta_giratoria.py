"""
causal/puerta_giratoria.py
¿Un paso entre el sector privado y un organismo favorece despues a ese sector?
Cruza los pasos declarados (decla., fuente MAPPAP de la Oficina Anticorrupcion)
con las adjudicaciones de COMPR.AR, por organismo x sector x semestre.
Hipotesis y regla de decision: docs/CAUSAL_DECLA_PREREGISTRO.md.

Solo lee de decla. organismo, sector, sentido y fecha: el analisis es del
patron, no de personas ni de empresas (mismo criterio que su red de pasos).
"""
import re

import numpy as np
import pandas as pd

from causal import dag
from causal.compras import _excluye_cero
from causal.estimacion import efecto_regresion
from fuentes.normalizar import _sin_acentos

URL_PASOS = "https://raw.githubusercontent.com/Viny2030/decla/main/data/processed/alertas_puertas_giratorias.csv"
COLUMNAS_PASOS = ["organismo", "sector_privado", "sentido", "fecha_cargo"]

DESDE_PANEL = 2017 * 2 + 1        # semestre = anio * 2 + (0 primero, 1 segundo)
DESDE_PASOS = 2019 * 2
VENTANA = 4                        # semestres a cada lado del paso
MINIMO_PROCESOS_ORGANISMO = 10
MINIMO_PROCESOS_PAR = 3
MINIMO_PARES = 20
P_MAXIMO = 0.05 / 4                # cuatro pruebas
HIPOTESIS = {"E": ("ENTRADA", "SIMULTANEO"), "S": ("SALIDA",)}
RESULTADOS = ("participacion", "no_abierto")
EFECTOS_FIJOS = ["par", "saf_semestre", "sector_semestre"]

# sector declarado en MAPPAP -> grupo
SECTOR_DECLARADO = {
    "Agropecuario, forestal y pesquero": "agro",
    "Alimentación, bebidas y cigarrillos": "alimentos",
    "Banco, finanzas y seguros": "finanzas",
    "Electrónico, informático y óptico": "informatica",
    "Farmacéutico y bioquímico": "salud",
    "Salud humana y animal": "salud",
    "Inmobiliario, construcción, agua potable y desagües": "construccion",
    "Minero, petrolero y energético": "energia",
    "Químico y petroquímico": "quimica",
    "Servicios profesionales, técnicos y de apoyo": "profesional",
    "Siderúrgico, automotriz, metalmecánico y electromecánico": "metal",
    "Telecomunicaciones, información y prensa": "medios",
    "Textil, calzado y marroquinería": "textil",
    "Transporte, almacenamiento, logística y correo": "transporte",
}
# grupo -> rubros de COMPR.AR
SECTORES = {
    "agro": ["AGRIC GANADERIA CAZA SILVICULT"],
    "alimentos": ["ALIMENTOS"],
    "finanzas": ["BANCOS Y SEGUROS"],
    "informatica": ["INFORMATICA"],
    "salud": ["PROD. MEDICO/FARMACEUTICOS/LAB", "PRODUCTOS VETERINARIOS"],
    "construccion": ["CONSTRUCCION", "MATERIALES DE CONSTRUCCION"],
    "energia": ["COMBUSTIBLES Y LUBRICANTES"],
    "quimica": ["QUIMICOS"],
    "profesional": ["SERV. PROFESIONAL Y COMERCIAL"],
    "metal": ["METALES", "METALURGIA", "HERRERIA"],
    "medios": ["SERVICIO DE NOTICIAS", "CINE/TELVIS./RADIO/FOTOGRAFIA", "IMPRENTA Y EDITORIALES"],
    "textil": ["INDUMENT TEXTIL Y CONFECCIONES"],
    "transporte": ["TRANSPORTE Y DEPOSITO"],
}

# organismos de MAPPAP que estan en COMPR.AR con otro nombre (clave_nombre ->
# nro_saf). Solo equivalencias evidentes; el resto queda sin vincular.
ALIAS_SAF = {
    "PRESIDENCIA DE LA NACION": "301",
    "SECRETARIA GENERAL": "301",
    "MINISTERIO DE EDUCACION": "330",
    "MINISTERIO DE JUSTICIA": "332",
    "MINISTERIO DE CIENCIA TECNOLOGIA E INNOVACION": "336",
    "MINISTERIO DE CULTURA": "337",
    "MINISTERIO DE TRABAJO EMPLEO Y SEGURIDAD SOCIAL": "350",
    "MINISTERIO DE CAPITAL HUMANO": "388",
    "CAJA DE RETIROS JUBILACIONES Y PENSIONES DE LA PFA": "250",
    "JUNTA DE SEGURIDAD DE TRANSPORTE": "671",
    "ADMINISTRACION NACIONAL DE LABORATORIOS E INSTITUTOS DE SALUD DR CARLOS G MALBRAN": "906",
    "COLONIA NACIONAL DR MANUEL A MONTES DE OCA": "909",
}

NODOS = {
    "organismo": (True, "Mision y tamanio del organismo"),
    "periodo": (True, "Cambios de gestion, inflacion, pandemia"),
    "sector": (True, "Sector privado del que viene o al que va"),
    "agenda": (False, "Prioridades nuevas del organismo en ese sector"),
    "red_previa": (False, "Vinculos anteriores entre el organismo y empresas del sector"),
    "paso": (True, "Paso publico-privado declarado (tratamiento)"),
    "influencia": (False, "Acceso a informacion o a quien decide"),
    "via": (True, "Tipo de procedimiento que se usa con ese sector"),
    "favor": (True, "Adjudicaciones al sector (resultado)"),
}
ARISTAS = {
    ("organismo", "paso"): "Cada organismo recluta en sus sectores afines",
    ("organismo", "favor"): "Cada organismo compra lo que su mision pide",
    ("organismo", "agenda"): "Idem",
    ("organismo", "red_previa"): "Idem",
    ("periodo", "paso"): "Los cambios de gobierno concentran entradas y salidas",
    ("periodo", "favor"): "El presupuesto cambia con la gestion",
    ("periodo", "agenda"): "Idem",
    ("sector", "paso"): "Hay sectores con mas pasos",
    ("sector", "favor"): "Hay sectores que venden mas al Estado",
    ("sector", "red_previa"): "Idem",
    ("agenda", "paso"): "Se nombra a un especialista porque se va a comprar en ese rubro",
    ("agenda", "favor"): "La prioridad nueva aumenta esas compras, con o sin el paso",
    ("red_previa", "paso"): "El vinculo facilita el nombramiento o el empleo",
    ("red_previa", "favor"): "El vinculo facilita la adjudicacion, con o sin el paso",
    ("paso", "influencia"): "Quien paso conoce a los dos lados",
    ("influencia", "via"): "Se elige una via menos abierta",
    ("influencia", "favor"): "Se favorece al sector por otros medios",
    ("via", "favor"): "Menos competencia favorece al conocido",
}
AJUSTE = ("organismo", "periodo", "sector")


def exportar_dag() -> dict:
    latentes = [n for n, (obs, _) in NODOS.items() if not obs]
    return {
        "tratamiento": "paso", "resultado": "favor", "ajuste": list(AJUSTE),
        "nodos": [{"id": n, "observado": obs, "descripcion": d} for n, (obs, d) in NODOS.items()],
        "aristas": [{"origen": a, "destino": b, "motivo": m} for (a, b), m in ARISTAS.items()],
        "ajuste_suficiente": dag.ajuste_valido(list(ARISTAS), "paso", "favor", AJUSTE),
        "confusores_no_observados_abiertos": dag.confusores_abiertos(list(ARISTAS), "paso", "favor", AJUSTE, latentes),
        "no_controlar": sorted(dag.descendientes(list(ARISTAS), "paso")),
    }


def clave_nombre(nombre) -> str:
    """'357- Ministerio de Economía' y 'Ministerio de Economía (MECON)' -> misma clave."""
    if not isinstance(nombre, str):
        return ""
    s = _sin_acentos(nombre.replace("\xa0", " ")).upper()
    s = re.sub(r"^\s*\d+\s*-\s*", "", s)
    s = re.sub(r"\(.*?\)|\s-\s[A-Z]+\s*$", " ", s)
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", s).split())


def leer_pasos(origen=URL_PASOS) -> pd.DataFrame:
    """Solo las columnas agregables; el resto del archivo no se carga."""
    return pd.read_csv(origen, usecols=COLUMNAS_PASOS, dtype=str)


def preparar_pasos(pasos: pd.DataFrame, conv: pd.DataFrame) -> tuple:
    """(pasos con nro_saf, sector y semestre; cuantos se pierden y por que)."""
    nombres = conv[["nro_saf", "saf"]].drop_duplicates()
    nombres = nombres.assign(clave=nombres["saf"].map(clave_nombre)).groupby("clave")["nro_saf"].unique()
    unicos = {k: v[0] for k, v in nombres.items() if len(v) == 1 and k}
    d = pasos.copy()
    existentes = set(conv["nro_saf"])
    unicos = {**{k: v for k, v in ALIAS_SAF.items() if v in existentes}, **unicos}
    d["nro_saf"] = d["organismo"].map(clave_nombre).map(unicos)
    d["sector"] = d["sector_privado"].str.strip().map(SECTOR_DECLARADO)
    fecha = pd.to_datetime(d["fecha_cargo"], errors="coerce")
    d["semestre"] = fecha.dt.year * 2 + (fecha.dt.month > 6)
    completos = d.dropna(subset=["nro_saf", "sector", "semestre"])
    perdidas = {"pasos": len(d), "organismo_sin_saf": int(d["nro_saf"].isna().sum()),
                "sector_sin_rubro": int(d["sector"].isna().sum()), "utilizables": len(completos)}
    return completos[["nro_saf", "sector", "sentido", "semestre"]], perdidas


def armar_panel(procesos: pd.DataFrame, adj: pd.DataFrame) -> pd.DataFrame:
    """Organismo x sector x semestre con los dos resultados, en porcentaje.
    procesos: salida de causal.compras.armar_base."""
    p = procesos[procesos["adjudicado"] == 1][["numero_procedimiento", "nro_saf", "fecha_adjudicacion", "no_abierto"]].copy()
    p["semestre"] = p["fecha_adjudicacion"].dt.year * 2 + (p["fecha_adjudicacion"].dt.month > 6)
    # el ultimo semestre esta incompleto
    p = p[(p["semestre"] >= DESDE_PANEL) & (p["semestre"] < p["semestre"].max())]
    total = p.groupby(["nro_saf", "semestre"]).size().rename("total")
    total = total[total >= MINIMO_PROCESOS_ORGANISMO]

    rubros = adj.dropna(subset=["rubros"]).drop_duplicates(["numero_procedimiento", "rubros"])
    r = rubros.assign(rubro=rubros["rubros"].str.split(";")).explode("rubro")
    grupo = {rubro: s for s, lista in SECTORES.items() for rubro in lista}
    r["sector"] = r["rubro"].str.strip().map(grupo)
    r = r.dropna(subset=["sector"])[["numero_procedimiento", "sector"]].drop_duplicates()

    celdas = r.merge(p, on="numero_procedimiento").groupby(["nro_saf", "semestre", "sector"]).agg(
        procesos=("numero_procedimiento", "size"), no_abierto=("no_abierto", "mean"))
    # una celda sin compras de ese sector es 0% de participacion, no un faltante
    panel = total.reset_index().merge(pd.DataFrame({"sector": list(SECTORES)}), how="cross")
    panel = panel.merge(celdas.reset_index(), on=["nro_saf", "semestre", "sector"], how="left")
    panel["procesos"] = panel["procesos"].fillna(0)
    panel["participacion"] = 100 * panel["procesos"] / panel["total"]
    panel["no_abierto"] = 100 * panel["no_abierto"].where(panel["procesos"] >= MINIMO_PROCESOS_PAR)
    panel["par"] = panel["nro_saf"] + "|" + panel["sector"]
    panel["saf_semestre"] = panel["nro_saf"] + "|" + panel["semestre"].astype(str)
    panel["sector_semestre"] = panel["sector"] + "|" + panel["semestre"].astype(str)
    return panel


def primeros_pasos(pasos: pd.DataFrame, sentidos: tuple) -> pd.Series:
    """Semestre del primer paso de cada par 'saf|sector' (cualquier fecha)."""
    d = pasos[pasos["sentido"].isin(sentidos)]
    return d.groupby(d["nro_saf"] + "|" + d["sector"])["semestre"].min()


def marcar(panel: pd.DataFrame, primeros: pd.Series) -> pd.DataFrame:
    """Agrega distancia al paso y tratamiento. Los pares con paso quedan solo en
    la ventana, sin el semestre del paso; los que lo tuvieron antes de
    DESDE_PASOS se excluyen (no hay antes observado ni sirven de control)."""
    d = panel.assign(distancia=panel["semestre"] - panel["par"].map(primeros))
    previo = d["par"].map(primeros) < DESDE_PASOS
    en_ventana = d["distancia"].isna() | (d["distancia"].abs().between(1, VENTANA))
    d = d[en_ventana & ~previo].copy()
    d["despues"] = (d["distancia"] > 0).astype(float)
    return d


def pares_con_antes_y_despues(d: pd.DataFrame, y: str) -> list:
    t = d[d["distancia"].notna() & d[y].notna()]
    return sorted(t.groupby("par")["despues"].nunique().loc[lambda n: n == 2].index)


def _diferencias(d: pd.DataFrame, y: str, pares: list) -> dict:
    """Pares sin paso (control) mas los tratados con antes y despues."""
    d = d[d["distancia"].isna() | d["par"].isin(pares)]
    return efecto_regresion(d, y, "despues", EFECTOS_FIJOS, "nro_saf")


def _sortear(primeros: pd.Series, azar) -> pd.Series:
    """Mismos organismos y fechas, con otros sectores elegidos al azar."""
    nuevos = {}
    partes = primeros.index.str.split("|").str[0]
    for saf in partes.unique():
        fechas = primeros[partes == saf].to_numpy()
        for sector, fecha in zip(azar.choice(list(SECTORES), len(fechas), replace=False), fechas):
            nuevos[f"{saf}|{sector}"] = fecha
    return pd.Series(nuevos)


def analizar_resultado(panel: pd.DataFrame, primeros: pd.Series, y: str, repeticiones: int = 500,
                       semilla: int = 42) -> dict:
    d = marcar(panel, primeros)
    pares = pares_con_antes_y_despues(d, y)
    if len(pares) < MINIMO_PARES:
        return {"pares_tratados": len(pares), "veredicto": "no se estima", "fallan": ["pares_minimos"]}
    tratados = d[d["par"].isin(pares)]
    r = {"pares_tratados": len(pares), "organismos_tratados": int(tratados["nro_saf"].nunique()),
         "media_antes": float(tratados.loc[tratados["despues"] == 0, y].mean()),
         "media_despues": float(tratados.loc[tratados["despues"] == 1, y].mean()),
         "efecto": _diferencias(d, y, pares)}

    azar = np.random.default_rng(semilla)
    nulos = []
    for _ in range(repeticiones):
        s = marcar(panel, _sortear(primeros, azar))
        p = pares_con_antes_y_despues(s, y)
        if p:
            nulos.append(_diferencias(s, y, p)["efecto"])
    nulos = np.array(nulos)
    r["sorteo"] = {"repeticiones": len(nulos), "semilla": semilla, "media_nula": float(nulos.mean()),
                   "desvio_nulo": float(nulos.std()),
                   "p": float((1 + (np.abs(nulos) >= abs(r["efecto"]["efecto"])).sum()) / (1 + len(nulos)))}

    antes = d[d["distancia"].isna() | (d["distancia"] < 0)].copy()
    antes["despues"] = (antes["distancia"] >= -VENTANA // 2).astype(float)
    r["tendencia_previa"] = _diferencias(antes, y, pares_con_antes_y_despues(antes, y))

    sin_uno = {}
    for saf in tratados["nro_saf"].unique():
        resto = d[d["nro_saf"] != saf]
        sin_uno[saf] = _diferencias(resto, y, pares)["efecto"]
    r["sin_un_saf"] = {"minimo": min(sin_uno.values()), "maximo": max(sin_uno.values())}

    previa = r["tendencia_previa"]["ic95"]
    cumple = {"ic_principal": _excluye_cero(r["efecto"]["ic95"], +1), "sorteo": r["sorteo"]["p"] < P_MAXIMO,
              "sin_tendencia_previa": previa[0] <= 0 <= previa[1],
              "sin_un_saf": r["sin_un_saf"]["minimo"] > 0}
    r["cumple"] = cumple
    r["fallan"] = [k for k, ok in cumple.items() if not ok]
    r["veredicto"] = "no concluyente" if r["fallan"] else "compatible con un efecto causal"
    return r


def analizar(pasos: pd.DataFrame, conv: pd.DataFrame, procesos: pd.DataFrame, adj: pd.DataFrame,
             repeticiones: int = 500) -> dict:
    preparados, perdidas = preparar_pasos(pasos, conv)
    panel = armar_panel(procesos, adj)
    salida = {"dag": exportar_dag(), "pasos": perdidas,
              "panel": {"organismos": int(panel["nro_saf"].nunique()), "celdas": len(panel),
                        "semestres": int(panel["semestre"].nunique())}}
    for h, sentidos in HIPOTESIS.items():
        primeros = primeros_pasos(preparados, sentidos)
        for y in RESULTADOS:
            salida[f"{h}_{y}"] = analizar_resultado(panel, primeros, y, repeticiones)
    return salida
