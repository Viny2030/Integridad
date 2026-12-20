"""
indicadores/onc_integridad.py
Indicadores de integridad de iMonitor 2.0 / opentender (D2.2 "Corruption Risk
Indicators in Public Procurement: An updated opentender.eu framework", GTI,
29/12/2025, tabla 2) calculados sobre COMPR.AR (fuentes/onc_comprar.py).

Escala de iMonitor: cada indicador vale 100 (sin señal), 50 (señal leve) o 0
(señal de riesgo); el indice compuesto ("Average Integrity Indicator Score")
es el promedio simple de los indicadores disponibles, 0-100, 100 = mayor
integridad. Igual que en el resto del repo: un 0 es una bandera para mirar a
mano, no una prueba de corrupcion.

Calculados (numeracion de la tabla 2):
  3 tipo de procedimiento   -- tipo + apartado de contratacion directa
  4 plazo de publicacion    -- dias habiles publicacion -> apertura
  5 plazo de decision       -- dias habiles apertura -> primera adjudicacion
  7 Ley de Benford          -- por unidad compradora (UOC)
  8 participacion del proveedor en el gasto del comprador (UOC, por ejercicio)
  9 mercados distintos      -- rubros distintos por proveedor / procesos
No calculables con COMPR.AR (ver NO_DISPONIBLES).

Dias habiles: el Reglamento del Decreto 1030/2016 computa los plazos en dias
habiles administrativos (art. 3). Aca se cuentan lunes a viernes que no sean
feriado nacional (calendario en data/referencia/feriados_nacionales.csv, ver
fuentes/feriados.py). No se restan los dias no laborables optativos (Jueves
Santo) ni los asuetos administrativos puntuales.
"""
import threading

import numpy as np
import pandas as pd

from fuentes.feriados import fechas_feriado, cobertura as cobertura_feriados
from fuentes.normalizar import _sin_acentos
from indicadores.benford import (_DISTRIBUCION_BENFORD, _chi_cuadrado, _mad, _primer_digito,
                                 conformidad_nigrini, puntaje_benford, CHI2_CRITICO, MAD_NIGRINI)
from fuentes.cuits_bora import cuit_valido
from indicadores import onc_validacion
from indicadores.verificacion_fuente import _norm_cuit

# --- parametros -------------------------------------------------------------

# Minimos legales de antelacion por tipo de procedimiento, en dias habiles.
# TODO: completar SOLO con el texto integro verificado de los arts. 46/47 del
# Reglamento (Dec. 1030/2016 y modificatorios vigentes). No se cargan numeros
# de memoria: mientras sea None, el indicador 4 usa solo el criterio
# estadistico. Con un valor, publicar por debajo del minimo legal es 0.
PLAZOS_MINIMOS_LEGALES = {
    "licitacion publica": None,
    "concurso publico": None,
    "licitacion privada": None,
    "concurso privado": None,
    "subasta": None,
    "contratacion directa": None,
}

# Criterio estadistico por tipo de procedimiento (umbrales de cada pais
# derivados de los datos, como en opentender): (cuantil rojo, cuantil leve).
CUANTILES_PLAZO_PUBLICACION = (0.10, 0.25)   # cola corta: plazo demasiado breve
CUANTILES_PLAZO_DECISION = (0.05, 0.10)      # ambas colas: demasiado rapido o demasiado lento
CUANTILES_MERCADOS_DISTINTOS = (0.05, 0.10)  # cola alta: demasiados rubros por proceso

SIN_DATO = "sin dato"  # clave para SAF/UOC faltantes (groupby descarta los NaN)

MINIMO_ADJUDICACIONES_COMPRADOR = 5  # ind. 8: con menos, la participacion es trivialmente alta
MINIMO_PROCESOS_PROVEEDOR = 5         # ind. 9
MINIMO_MONTOS_BENFORD = 30            # ind. 7 (mismo criterio que indicadores/benford.py)

INDICADORES = ["ind_tipo_procedimiento", "ind_plazo_publicacion", "ind_plazo_decision",
               "ind_benford", "ind_participacion_proveedor", "ind_mercados_distintos"]
INDICADORES_POR_CUANTILES = ["ind_plazo_publicacion", "ind_plazo_decision", "ind_mercados_distintos"]
UMBRAL_ROJA_CUANTILES = 25  # mas de la mitad del bloque de empates dentro del corte rojo
# Indicadores con puntaje continuo 0-100 (tabla 2 de D2.2): el 0 exacto no
# ocurre nunca (participacion del 100%), asi que la bandera roja usa el mismo
# umbral que los de cuantiles, < 25: proveedor con mas del 75% del gasto anual.
INDICADORES_CONTINUOS = ["ind_participacion_proveedor"]

# Por que algunos indicadores marcan riesgo en muy pocos procesos: se
# muestra junto a la alerta de /api/onc/validacion, para que no se lea como
# una falla del calculo (medido 2026-12-10).
NOTAS_DISCRIMINACION = {
    "ind_participacion_proveedor": (
        "Estructural, no un error: D2.2 lo define sobre el gasto TOTAL anual del comprador, y las UOC de "
        "COMPR.AR son compradores grandes (mediana de 55 adjudicaciones por anio). Un proveedor supera el 10% "
        "del gasto en ~4% de los procesos y el 75% en menos del 0,1%. Calcularlo por rubro discriminaria mas, "
        "pero dejaria de ser el indicador de D2.2; sacarlo del promedio romperia la comparabilidad con "
        "opentender. Se mantiene."
    ),
    "ind_benford": (
        "Por diseño: alerta solo si el desvio es significativo (chi-cuadrado) Y relevante (MAD de Nigrini), "
        "para que con datos conformes los falsos rojos queden por debajo de 1,5%. D2.2 lo presenta como "
        "indicador de corroboracion; un comprador sin señal no queda perjudicado en el promedio. Se mantiene."
    ),
}

NO_DISPONIBLES = {
    "1 single bidding (un solo oferente)": "El CSV abierto no trae la cantidad de ofertas. La pagina de cada proceso si: "
                                           "por ahora se leyo una muestra (docs/OFERTA_UNICA.md).",
    "2 call for tenders publicado": "Todo proceso de COMPR.AR tiene convocatoria publicada por diseño: "
                                    "el indicador seria 100 siempre. El cruce BORA esta en /api/red_flags/llamado_publicado.",
    "6 proveedor en guarida fiscal": "Adjudicaciones no trae pais/domicilio del proveedor (pendiente revisar SIPRO).",
    "10 requisitos a medida (NLP)": "El modelo de GTI se entrena para predecir single bidding, que por ahora "
                                  "solo se leyo en una muestra (docs/OFERTA_UNICA.md).",
    "11 exclusion de todas las ofertas menos una": "Requiere ofertas recibidas y validas por proceso.",
}

# Apartados de contratacion directa tal como aparecen en el CSV real
# (19 valores, 2026-12): todos se encuadran como "Compulsa Abreviada" o
# "Adjudicacion Simple". Se clasifica por esa expresion; un apartado que no
# contenga ninguna de las dos queda sin puntaje (None), no se adivina.
_PUNTAJE_TIPO = {
    "licitacion publica": 100, "concurso publico": 100, "subasta": 100,
    "licitacion privada": 50, "concurso privado": 50,
}
_PUNTAJE_DIRECTA = {"compulsa abreviada": 50, "adjudicacion simple": 0}


def _texto(valor) -> str:
    return _sin_acentos(valor).lower().strip() if isinstance(valor, str) else ""


def puntaje_tipo_procedimiento(tipo, apartado):
    """Ind. 3: 100 abierto, 50 restringido (privada o compulsa abreviada entre
    invitados), 0 adjudicacion simple (sin competencia). None si no se puede
    encuadrar con los valores conocidos."""
    t = _texto(tipo)
    if t in _PUNTAJE_TIPO:
        return _PUNTAJE_TIPO[t]
    if t == "contratacion directa":
        a = _texto(apartado)
        for clave, puntaje in _PUNTAJE_DIRECTA.items():
            if clave in a:
                return puntaje
    return None


def dias_habiles(desde: pd.Series, hasta: pd.Series, feriados=None) -> pd.Series:
    """Dias habiles entre dos fechas: lunes a viernes que no sean feriado
    nacional, contando desde (inclusive) hasta (exclusive). NaN si falta alguna
    fecha o si el orden es inconsistente (hasta < desde). feriados: fechas
    datetime64[D]; por defecto, el calendario de fuentes/feriados.py."""
    if feriados is None:
        feriados = fechas_feriado()
    ok = desde.notna() & hasta.notna()
    resultado = pd.Series(np.nan, index=desde.index)
    if ok.any():
        d = desde[ok].dt.normalize().values.astype("datetime64[D]")
        h = hasta[ok].dt.normalize().values.astype("datetime64[D]")
        resultado[ok] = np.busday_count(d, h, holidays=feriados)
    return resultado.where(resultado >= 0)


def _puntaje_cola(antes: pd.Series, hasta: pd.Series, rojo: float, leve: float) -> pd.Series:
    """Puntaje de una cola con reparto proporcional de empates.

    antes/hasta: proporcion del grupo estrictamente mas extrema que el valor, y
    esa proporcion mas la de los empatados con el. El bloque de empatados ocupa
    el tramo (antes, hasta] de la distribucion; la fraccion de ese tramo que cae
    dentro del corte rojo (o leve) es la parte de la bandera que le corresponde:
    puntaje = 100 - 50*f_leve - 50*f_rojo. Un bloque entero dentro del corte da
    0 (o 50) como antes; el bloque partido por el corte recibe un valor
    intermedio."""
    ancho = hasta - antes
    f_rojo = ((rojo - antes) / ancho).clip(0, 1)
    f_leve = ((leve - antes) / ancho).clip(0, 1)
    return 100 - 50 * f_leve - 50 * f_rojo


def _puntaje_por_cuantiles(valores: pd.Series, grupos: pd.Series, cuantiles: tuple, cola: str) -> tuple:
    """Puntua 0-100 segun la posicion del valor dentro de su grupo (cuantiles
    = (proporcion roja, proporcion leve o roja) de cada cola).
    cola: "inferior", "superior" o "ambas". Devuelve (puntajes, umbrales por grupo).

    Empates: los plazos son dias habiles enteros, con bloques de miles de
    procesos en un mismo valor. Cualquier corte duro (v < percentil, v <=
    percentil o rango medio) mete o saca el bloque entero, y un cambio minimo
    en los datos (sumar el calendario de feriados) movia el rojo de
    contratacion directa de 9,2% a 5,0% de los procesos. Por eso el bloque que
    queda partido por el corte recibe la parte proporcional de la bandera
    (_puntaje_cola): la masa roja es exactamente la proporcion pedida y el
    puntaje varia de forma continua con los datos. Solo el bloque del corte
    tiene puntaje intermedio; los demas siguen en 0, 50 o 100."""
    rojo, leve = cuantiles
    puntaje = pd.Series(np.nan, index=valores.index)
    umbrales = {}
    for grupo, idx in valores.groupby(grupos).groups.items():
        v = valores.loc[idx].dropna()
        if v.empty or grupo == "":  # sin tipo de procedimiento: no hay grupo contra el cual comparar
            continue
        n = len(v)
        conteo = v.value_counts().sort_index()
        hasta_inclusive = conteo.cumsum() / n        # P(X <= v)
        hasta_exclusive = hasta_inclusive - conteo / n  # P(X < v)
        p_inf = _puntaje_cola(v.map(hasta_exclusive), v.map(hasta_inclusive), rojo, leve)
        p_sup = _puntaje_cola(1 - v.map(hasta_inclusive), 1 - v.map(hasta_exclusive), rojo, leve)
        p = {"inferior": p_inf, "superior": p_sup, "ambas": np.minimum(p_inf, p_sup)}[cola]
        puntaje.loc[v.index] = p.round(1)

        umbrales[grupo] = {"n": int(n)}
        q = v.quantile([rojo, leve, 1 - leve, 1 - rojo]).tolist()
        if cola in ("inferior", "ambas"):
            umbrales[grupo].update({"percentil_rojo": q[0], "percentil_leve": q[1]})
        if cola in ("superior", "ambas"):
            umbrales[grupo].update({"percentil_leve_superior": q[2], "percentil_rojo_superior": q[3]})
        # valores con puntaje intermedio (bloques partidos por un corte)
        por_valor = p.groupby(v).first()
        parciales = por_valor[(por_valor % 50 != 0)]
        umbrales[grupo]["puntaje_parcial"] = {float(k): round(float(s), 1) for k, s in parciales.items()}
    return puntaje, umbrales


def _benford_compradores(adj: pd.DataFrame) -> pd.DataFrame:
    """Ind. 7 por UOC (clave nro_saf|nro_uoc). Regla compartida con
    indicadores/benford.py: alerta solo si el desvio es significativo
    (chi-cuadrado) Y relevante (MAD de Nigrini).

    Usa el monto en su MONEDA ORIGINAL, no el convertido a pesos: Benford mira
    la cifra que se escribio (un precio fijado justo debajo de USD 10.000
    empieza con 9; multiplicado por el tipo de cambio del dia ese patron se
    pierde). Mezclar monedas no sesga la prueba porque la ley de Benford es
    invariante a cambios de escala."""
    montos = adj[adj["monto"].notna()]
    digitos = montos.assign(d=montos["monto"].map(_primer_digito)).dropna(subset=["d"])
    filas = []
    for comprador, g in digitos.groupby("comprador"):
        n = len(g)
        if n < MINIMO_MONTOS_BENFORD:
            continue
        conteos = g["d"].value_counts().to_dict()
        chi2, mad = _chi_cuadrado(conteos, _DISTRIBUCION_BENFORD, n), _mad(conteos, n)
        filas.append({"comprador": comprador, "nro_saf": g["nro_saf"].iloc[0], "saf": g["saf"].iloc[0],
                      "nro_uoc": g["nro_uoc"].iloc[0], "montos_analizados": n, "chi_cuadrado": chi2,
                      "mad": mad, "conformidad_nigrini": conformidad_nigrini(mad),
                      "ind_benford": puntaje_benford(chi2, mad)})
    cols = ["comprador", "nro_saf", "saf", "nro_uoc", "montos_analizados", "chi_cuadrado", "mad",
            "conformidad_nigrini", "ind_benford"]
    return pd.DataFrame(filas, columns=cols)


def _participacion_proveedor(adj: pd.DataFrame) -> pd.DataFrame:
    """Ind. 8: participacion de cada proveedor en el gasto anual de cada UOC.
    Puntaje continuo 100*(1 - participacion), como en la tabla 2. Sobre
    monto_ars (otras monedas convertidas al tipo de cambio BCRA de la fecha de
    adjudicacion; las que no se pudieron convertir quedan fuera) y solo
    compradores con al menos MINIMO_ADJUDICACIONES_COMPRADOR filas de
    Adjudicaciones.csv con monto en pesos y CUIT en el ejercicio (filas, no
    procesos: cuentan tambien SPR, ampliaciones y prorrogas)."""
    ars = adj[adj["monto_ars"].notna() & adj["cuit_clave"].notna()]
    claves = ["comprador", "ejercicio"]
    por_prov = ars.groupby(claves + ["cuit_clave"])["monto_ars"].sum().rename("monto_proveedor").reset_index()
    totales = ars.groupby(claves).agg(total_comprador=("monto_ars", "sum"),
                                      adjudicaciones=("monto_ars", "size")).reset_index()
    out = por_prov.merge(totales, on=claves)
    out = out[(out["adjudicaciones"] >= MINIMO_ADJUDICACIONES_COMPRADOR) & (out["total_comprador"] > 0)].copy()
    out["participacion"] = out["monto_proveedor"] / out["total_comprador"]
    out["ind_participacion_proveedor"] = (100 * (1 - out["participacion"])).round(1)
    return out


def _mercados_distintos(adj: pd.DataFrame) -> tuple:
    """Ind. 9: rubros distintos / procesos distintos por proveedor. Los rubros
    del CSV son los del PROCESO (lista separada por ';'), asi que es una
    aproximacion. Solo proveedores con >= MINIMO_PROCESOS_PROVEEDOR procesos."""
    base = adj.dropna(subset=["cuit_clave"])
    rubros = base.assign(rubro=base["rubros"].fillna("").str.split(";")).explode("rubro")
    rubros["rubro"] = rubros["rubro"].str.strip()
    rubros = rubros[rubros["rubro"] != ""]
    prov = pd.DataFrame({
        "rubros_distintos": rubros.groupby("cuit_clave")["rubro"].nunique(),
        "procesos": base.groupby("cuit_clave")["numero_procedimiento"].nunique(),
    }).dropna()
    prov = prov[prov["procesos"] >= MINIMO_PROCESOS_PROVEEDOR].copy()
    # nombre mas frecuente bajo cada CUIT (el mismo CUIT aparece con variantes)
    prov.insert(0, "proveedor", base.groupby("cuit_clave")["proveedor"].agg(
        lambda s: s.value_counts().index[0] if s.notna().any() else None).reindex(prov.index))
    prov["rubros_por_proceso"] = (prov["rubros_distintos"] / prov["procesos"]).round(3)
    puntaje, umbrales = _puntaje_por_cuantiles(prov["rubros_por_proceso"], pd.Series("todos", index=prov.index),
                                               CUANTILES_MERCADOS_DISTINTOS, "superior")
    prov["ind_mercados_distintos"] = puntaje
    return prov, umbrales.get("todos", {})


def _nombre_mas_frecuente(serie: pd.Series):
    """Nombre mas frecuente; empates por orden alfabetico (resultado estable
    entre corridas). None si no hay ninguno."""
    conteo = serie.dropna().value_counts()
    if conteo.empty:
        return None
    return min(conteo.index[conteo == conteo.max()])


def _comprador_de_la_convocatoria(adj: pd.DataFrame, conv: pd.DataFrame) -> pd.DataFrame:
    """SAF y UOC de cada adjudicacion tomados de la convocatoria de su proceso.
    En COMPR.AR 6.604 filas de 37 procesos traen en Adjudicaciones.csv otro
    SAF|UOC que el de su convocatoria (medido 2026-12-12): el ind. 7 se
    calculaba con uno y se asignaba al proceso con el otro, y el ind. 8 sumaba
    el gasto en un comprador distinto del que muestra el sitio. El comprador
    es quien llevo adelante el procedimiento: el de la convocatoria. Las
    adjudicaciones sin convocatoria conservan el suyo."""
    cols = [c for c in ("nro_saf", "saf", "nro_uoc") if c in adj.columns and c in conv.columns]
    por_proceso = conv.drop_duplicates("numero_procedimiento").set_index("numero_procedimiento")
    adj = adj.copy()
    for c in cols:
        adj[c] = adj["numero_procedimiento"].map(por_proceso[c]).fillna(adj[c])
    return adj


def _clave_cuit(cuit: pd.Series) -> pd.Series:
    """CUIT en solo-digitos como clave de proveedor. Formatos raros (ej. 9
    caracteres, proveedores del exterior) se dejan tal cual.

    Las filas SPR (solicitudes de provision, ~26% de Adjudicaciones.csv)
    escriben el CUIT con el digito verificador duplicado: "30-714347159-9"
    es 30-71434715-9 (medido 2026-12-10: 99,9% de los CUIT de 12 digitos
    tienen penultimo == ultimo y, sin el repetido, el 99,9% es un CUIT
    valido). Sin corregirlo, el mismo proveedor tenia dos claves y se
    partian su participacion (ind. 8) y sus procesos (ind. 9)."""
    norm = cuit.map(lambda c: _norm_cuit(c) if isinstance(c, str) else None)
    sin_repetido = norm.str[:10] + norm.str[11:]
    repetido = (norm.str.len() == 12) & (norm.str[10] == norm.str[11]) & sin_repetido.map(
        lambda c: isinstance(c, str) and cuit_valido(c))
    norm = norm.where(~repetido, sin_repetido)
    return norm.where(norm.str.len() == 11, cuit)


def _preparar_adjudicaciones(adj: pd.DataFrame) -> pd.DataFrame:
    adj = adj.copy()
    if "monto_ars" not in adj:  # sin cotizaciones (convertir_a_pesos no corrio): solo pesos
        adj["monto_ars"] = adj["monto"].where(adj["moneda"] == "Peso Argentino")
    # un monto negativo bajaba el gasto total del comprador: la participacion
    # de otro proveedor podia superar el 100% (ind. 8 < 0) y pct_gasto_saf de
    # la red pasar de 100. Se trata como monto desconocido (hoy no hay: 0 filas)
    adj["monto_ars"] = adj["monto_ars"].where(adj["monto_ars"] >= 0)
    for c in ("nro_saf", "saf", "nro_uoc"):
        if c in adj.columns:
            adj[c] = adj[c].fillna(SIN_DATO)
    adj["comprador"] = adj["nro_saf"].astype(str) + "|" + adj["nro_uoc"].astype(str)
    adj["cuit_clave"] = _clave_cuit(adj["cuit"])
    return adj


def calcular(conv: pd.DataFrame, adj: pd.DataFrame) -> dict:
    """Calcula todo de una vez. Devuelve {"procesos", "proveedores", "umbrales"}."""
    conv_original = conv
    conv = conv[conv["tipo_operacion"] == "Proceso de Compra"].copy()  # "Genera Recursos" = ventas del Estado
    # groupby descarta las claves NaN: un proceso sin SAF desaparecia del
    # resumen por organismo y de la red sin aviso (hoy hay 0; la calidad se
    # mide abajo sobre los datos crudos, asi que el faltante sigue informado)
    for c in ("nro_saf", "saf", "nro_uoc", "uoc"):
        if c in conv.columns:
            conv[c] = conv[c].fillna(SIN_DATO)
    conv["comprador"] = conv["nro_saf"].astype(str) + "|" + conv["nro_uoc"].astype(str)
    conv["tipo_norm"] = conv["tipo_procedimiento"].map(_texto)
    # Calidad sobre los datos tal como vienen, antes de filtrar y depurar
    # (D2.2 5.2.3 / Apendice 2, ver indicadores/onc_validacion.py).
    calidad = onc_validacion.calidad_datos(conv_original, adj)
    # despues de medir la calidad (que las cuenta): fechas imposibles = faltantes.
    # copia: no modificar el DataFrame de quien llama
    adj = adj.copy()
    conv["fecha_apertura"] = conv["fecha_apertura"].mask(onc_validacion.apertura_imposible(conv))
    conv["fecha_publicacion"] = conv["fecha_publicacion"].mask(onc_validacion.fecha_imposible(conv["fecha_publicacion"]))
    adj["fecha_adjudicacion"] = adj["fecha_adjudicacion"].mask(onc_validacion.fecha_imposible(adj["fecha_adjudicacion"]))
    # Ventas del Estado fuera tambien de adjudicaciones: su "proveedor" es quien
    # le compra al Estado y contaminaba Benford, participacion y mercados.
    if "tipo_operacion" in adj.columns:
        adj = adj[adj["tipo_operacion"] == "Proceso de Compra"]
    adj = _preparar_adjudicaciones(_comprador_de_la_convocatoria(adj, conv))

    # 3 tipo de procedimiento
    conv["ind_tipo_procedimiento"] = [puntaje_tipo_procedimiento(t, a)
                                      for t, a in zip(conv["tipo_procedimiento"], conv["apartado_directa"])]

    # 4 plazo de publicacion
    conv["dias_habiles_publicacion"] = dias_habiles(conv["fecha_publicacion"], conv["fecha_apertura"])
    conv["ind_plazo_publicacion"], umbral_pub = _puntaje_por_cuantiles(
        conv["dias_habiles_publicacion"], conv["tipo_norm"], CUANTILES_PLAZO_PUBLICACION, "inferior")
    # to_numeric: con todos los minimos en None la columna quedaria object y "<" fallaria
    minimo = pd.to_numeric(conv["tipo_norm"].map(PLAZOS_MINIMOS_LEGALES), errors="coerce")
    bajo_minimo = minimo.notna() & (conv["dias_habiles_publicacion"] < minimo)
    conv.loc[bajo_minimo, "ind_plazo_publicacion"] = 0
    conv["bajo_minimo_legal"] = bajo_minimo

    # 5 plazo de decision (primera adjudicacion del proceso)
    primera = adj.groupby("numero_procedimiento")["fecha_adjudicacion"].min()
    conv["fecha_primera_adjudicacion"] = conv["numero_procedimiento"].map(primera)
    conv["dias_habiles_decision"] = dias_habiles(conv["fecha_apertura"], conv["fecha_primera_adjudicacion"])
    conv["ind_plazo_decision"], umbral_dec = _puntaje_por_cuantiles(
        conv["dias_habiles_decision"], conv["tipo_norm"], CUANTILES_PLAZO_DECISION, "ambas")

    # 7 Benford por comprador
    benford = _benford_compradores(adj)
    conv["ind_benford"] = conv["comprador"].map(benford.set_index("comprador")["ind_benford"])

    # 8 participacion: el peor (minimo) entre los adjudicatarios del proceso
    part = _participacion_proveedor(adj)
    clave = adj[["numero_procedimiento", "comprador", "ejercicio", "cuit_clave"]].drop_duplicates()
    peor_part = (clave.merge(part, on=["comprador", "ejercicio", "cuit_clave"], how="inner")
                      .groupby("numero_procedimiento")["ind_participacion_proveedor"].min())
    conv["ind_participacion_proveedor"] = conv["numero_procedimiento"].map(peor_part)

    # 9 mercados distintos: el peor entre los adjudicatarios del proceso
    prov, umbral_merc = _mercados_distintos(adj)
    peor_merc = (clave.merge(prov[["ind_mercados_distintos"]], left_on="cuit_clave", right_index=True, how="inner")
                      .groupby("numero_procedimiento")["ind_mercados_distintos"].min())
    conv["ind_mercados_distintos"] = conv["numero_procedimiento"].map(peor_merc)

    # informativo (fase de ejecucion, no puntua): modificaciones contractuales
    mods = adj[adj["tipo_documento"].isin(["Ampliación", "Prórroga"])].groupby(
        ["numero_procedimiento", "tipo_documento"]).size().unstack(fill_value=0)
    conv["ampliaciones"] = conv["numero_procedimiento"].map(mods.get("Ampliación", pd.Series(dtype=int))).fillna(0).astype(int)
    conv["prorrogas"] = conv["numero_procedimiento"].map(mods.get("Prórroga", pd.Series(dtype=int))).fillna(0).astype(int)
    monto_ars = adj.groupby("numero_procedimiento")["monto_ars"].sum(min_count=1)
    conv["monto_adjudicado_ars"] = conv["numero_procedimiento"].map(monto_ars)

    # indice compuesto
    conv["indicadores_disponibles"] = conv[INDICADORES].notna().sum(axis=1)
    conv["indice_integridad"] = conv[INDICADORES].mean(axis=1, skipna=True).round(1)

    red = red_organismo_proveedor(conv, adj, prov)

    columnas = ["numero_procedimiento", "ejercicio", "nro_saf", "saf", "nro_uoc", "uoc",
                "tipo_procedimiento", "apartado_directa", "modalidad", "objeto", "monto_estimado",
                "monto_adjudicado_ars", "fecha_publicacion", "fecha_apertura", "fecha_primera_adjudicacion",
                "dias_habiles_publicacion", "dias_habiles_decision", "bajo_minimo_legal",
                *INDICADORES, "indicadores_disponibles", "indice_integridad", "ampliaciones", "prorrogas"]
    return {
        "procesos": conv[columnas].reset_index(drop=True),
        "proveedores": prov.reset_index().rename(columns={"cuit_clave": "cuit"}),
        "benford_compradores": benford.sort_values(["ind_benford", "mad"], ascending=[True, False]),
        "umbrales": {"plazo_publicacion_dias_habiles": umbral_pub, "plazo_decision_dias_habiles": umbral_dec,
                     "mercados_distintos_rubros_por_proceso": umbral_merc},
        "red": red,
        "conversion_moneda": _resumen_conversion(adj),
        "calidad_datos": calidad,
        "validacion": onc_validacion.validar_indicadores(conv[columnas], INDICADORES, bandera_roja(conv),
                                                         notas=NOTAS_DISCRIMINACION),
    }


# --- red organismo - proveedor (grafos del sitio) -----------------------------
# Una arista por par (SAF, proveedor) con lo que ese proveedor gano en ese SAF.
# Sirve para ver de un vistazo concentracion (pocas aristas gruesas en un SAF,
# lo que mide el ind. 8) y proveedores en muchos organismos (lo que aproxima
# el ind. 9). Es descriptivo: no agrega un indicador ni cambia el indice.

COLUMNAS_RED = ["nro_saf", "saf", "cuit", "proveedor", "procesos", "monto_ars", "pct_gasto_saf",
                "procesos_bandera_roja", "pct_bandera_roja", "indice_promedio", "ind_mercados_distintos"]


def red_organismo_proveedor(conv: pd.DataFrame, adj: pd.DataFrame, prov: pd.DataFrame) -> pd.DataFrame:
    """Aristas SAF - proveedor sobre los procesos de compra evaluados.
    pct_gasto_saf: parte del gasto en pesos del SAF (todos los ejercicios) que
    se lleva ese proveedor. pct_bandera_roja / indice_promedio: sobre los
    procesos de la arista."""
    procesos = conv[["numero_procedimiento", "nro_saf", "saf", "indice_integridad"]].copy()
    procesos["roja"] = bandera_roja(conv).any(axis=1).values
    procesos["nro_saf"] = procesos["nro_saf"].astype(str)
    a = adj.dropna(subset=["cuit_clave"])
    a = a[a["numero_procedimiento"].isin(procesos["numero_procedimiento"])]
    if a.empty:
        return pd.DataFrame(columns=COLUMNAS_RED)
    # el SAF del proceso (convocatoria), no el de la fila de adjudicacion
    pares = a[["numero_procedimiento", "cuit_clave"]].drop_duplicates().merge(
        procesos, on="numero_procedimiento")
    g = pares.groupby(["nro_saf", "cuit_clave"])
    red = pd.DataFrame({
        "procesos": g["numero_procedimiento"].nunique(),
        "procesos_bandera_roja": g["roja"].sum().astype(int),
        "indice_promedio": g["indice_integridad"].mean().round(1),
    })
    # drop_duplicates: con un numero de proceso repetido en Convocatorias.csv,
    # map sobre un indice no unico tiraba InvalidIndexError y se caia todo el
    # calculo (hoy hay 0 repetidos; la calidad los cuenta)
    a = a.assign(nro_saf_proceso=a["numero_procedimiento"].map(
        procesos.drop_duplicates("numero_procedimiento").set_index("numero_procedimiento")["nro_saf"]))
    monto = a.groupby(["nro_saf_proceso", "cuit_clave"])["monto_ars"].sum(min_count=1)
    monto.index.names = ["nro_saf", "cuit_clave"]
    red["monto_ars"] = monto.reindex(red.index)
    total_saf = red.groupby(level="nro_saf")["monto_ars"].transform("sum")
    red["pct_gasto_saf"] = (100 * red["monto_ars"] / total_saf.where(total_saf > 0)).round(2)
    red["pct_bandera_roja"] = (100 * red["procesos_bandera_roja"] / red["procesos"]).round(1)
    red = red.reset_index().rename(columns={"cuit_clave": "cuit"})
    red["saf"] = red["nro_saf"].map(procesos.groupby("nro_saf")["saf"].agg(_nombre_mas_frecuente))
    nombre_prov = a.groupby("cuit_clave")["proveedor"].agg(_nombre_mas_frecuente)
    red["proveedor"] = red["cuit"].map(nombre_prov)
    red["ind_mercados_distintos"] = red["cuit"].map(prov["ind_mercados_distintos"]) if len(prov) else None
    return ordenar_red(red[COLUMNAS_RED])


def ordenar_red(red: pd.DataFrame) -> pd.DataFrame:
    """Mayor monto primero, sin monto al final, empates por SAF y CUIT (el
    mismo orden que almacen.leer_red)."""
    return red.sort_values(["monto_ars", "nro_saf", "cuit"], ascending=[False, True, True],
                           na_position="last", kind="stable").reset_index(drop=True)


LIMITE_RED = 300


def aristas_red(red: pd.DataFrame, saf: str = None, cuit: str = None, limite: int = 20) -> pd.DataFrame:
    """Subconjunto de la red: de un SAF, de un proveedor, o (sin filtro) las de
    mayor monto. `red` ya viene ordenada (ordenar_red)."""
    if saf:
        red = red[red["nro_saf"] == str(saf)]
    if cuit:
        red = red[red["cuit"] == str(cuit)]
    return red.head(max(0, min(limite, LIMITE_RED)))


def grafo_red(aristas: pd.DataFrame) -> dict:
    """{nodos, aristas} listos para dibujar. Id de nodo: "s:<nro_saf>" o
    "p:<cuit>", asi un SAF y un proveedor nunca chocan."""
    nodos = {}
    for f in aristas.itertuples(index=False):
        s, p = f"s:{f.nro_saf}", f"p:{f.cuit}"
        for nid, tipo, nombre, clave in ((s, "organismo", f.saf, f.nro_saf), (p, "proveedor", f.proveedor, f.cuit)):
            n = nodos.setdefault(nid, {"id": nid, "tipo": tipo, "clave": clave, "nombre": nombre,
                                       "procesos": 0, "monto_ars": 0.0, "grado": 0})
            n["procesos"] += int(f.procesos)
            n["monto_ars"] += 0.0 if pd.isna(f.monto_ars) else float(f.monto_ars)
            n["grado"] += 1
        nodos[p]["ind_mercados_distintos"] = None if pd.isna(f.ind_mercados_distintos) else float(f.ind_mercados_distintos)
    lista = [{"origen": f"s:{f.nro_saf}", "destino": f"p:{f.cuit}",
              **{c: getattr(f, c) for c in ("procesos", "monto_ars", "pct_gasto_saf", "procesos_bandera_roja",
                                           "pct_bandera_roja", "indice_promedio")}}
             for f in aristas.itertuples(index=False)]
    return {"nodos": list(nodos.values()), "aristas": lista}


def _pct(x) -> str:
    return f"{x:.1f}".replace(".", ",")


def ejemplos_red(red: pd.DataFrame, procesos: pd.DataFrame, minimo_procesos: int = 100) -> list:
    """Grafos de ejemplo elegidos de los datos, para la portada de la seccion."""
    ejemplos = [{"titulo": "Las 20 relaciones de mayor monto",
                 "descripcion": "Los pares organismo - proveedor por los que pasó más dinero en todo COMPR.AR.",
                 "parametros": {"limit": 20}}]
    if red.empty:
        return ejemplos
    org = resumen_por_organismo(procesos, minimo_procesos=minimo_procesos)
    if not org.empty:
        peor = org.sort_values(["pct_procesos_con_alguna_bandera_roja", "nro_saf"], ascending=[False, True]).iloc[0]
        ejemplos.append({"titulo": f"Organismo con más procesos en rojo: {peor['saf']}",
                         "descripcion": f"{_pct(peor['pct_procesos_con_alguna_bandera_roja'])}% de sus "
                                        f"{int(peor['procesos'])} procesos tiene al menos una bandera roja "
                                        f"(organismos con {minimo_procesos} procesos o más).",
                         "parametros": {"saf": str(peor["nro_saf"]), "limit": 40}})
    conc = red[red["procesos"] >= 5].dropna(subset=["pct_gasto_saf"])
    saf_grandes = org["nro_saf"].astype(str) if not org.empty else pd.Series(dtype=str)
    conc = conc[conc["nro_saf"].isin(saf_grandes)]
    if not conc.empty:
        c = conc.sort_values(["pct_gasto_saf", "nro_saf", "cuit"], ascending=[False, True, True]).iloc[0]
        ejemplos.append({"titulo": f"Mayor concentración del gasto: {c['saf']}",
                         "descripcion": f"{c['proveedor']} se lleva el {_pct(c['pct_gasto_saf'])}% de todo lo que "
                                        f"adjudicó ese organismo ({int(c['procesos'])} procesos).",
                         "parametros": {"saf": str(c["nro_saf"]), "limit": 40}})
    grado = red.groupby("cuit").agg(organismos=("nro_saf", "nunique"), procesos=("procesos", "sum"))
    top = grado.sort_values(["organismos", "procesos"], ascending=False, kind="stable").index[0]
    nombre = red.loc[red["cuit"] == top, "proveedor"].iloc[0]
    ejemplos.append({"titulo": f"Proveedor en más organismos: {nombre}",
                     "descripcion": f"Ganó procesos en {int(grado.loc[top, 'organismos'])} organismos distintos "
                                    f"({int(grado.loc[top, 'procesos'])} procesos).",
                     "parametros": {"cuit": str(top), "limit": LIMITE_RED}})
    merc = red.dropna(subset=["ind_mercados_distintos"])
    merc = merc[merc["ind_mercados_distintos"] < UMBRAL_ROJA_CUANTILES]
    if not merc.empty:
        g = merc.groupby("cuit")["procesos"].sum().sort_values(ascending=False, kind="stable")
        cuit = g.index[0]
        ejemplos.append({"titulo": f"Bandera roja en mercados distintos (9): "
                                   f"{merc.loc[merc['cuit'] == cuit, 'proveedor'].iloc[0]}",
                         "descripcion": "El proveedor con más procesos entre los que ganan en demasiados rubros "
                                        "para su volumen (indicador 9 en rojo).",
                         "parametros": {"cuit": str(cuit), "limit": LIMITE_RED}})
    return ejemplos


def _resumen_conversion(adj: pd.DataFrame) -> dict:
    """Por moneda: filas con monto y cuantas quedaron con monto_ars."""
    con_monto = adj[adj["monto"].notna()]
    g = con_monto.groupby("moneda")
    return {moneda: {"filas": int(n), "convertidas_a_pesos": int(c)}
            for moneda, n, c in zip(g.size().index, g.size().values, g["monto_ars"].count().values)}


def bandera_roja(procesos: pd.DataFrame) -> pd.DataFrame:
    """True donde el indicador marca riesgo. En los indicadores por cuantiles un
    bloque de empates partido por el corte recibe puntaje intermedio
    (_puntaje_por_cuantiles): cuenta como bandera roja si mas de la mitad del
    bloque cae en el rojo (puntaje < 25). En los continuos (participacion del
    proveedor) tambien puntaje < 25: mas del 75% del gasto anual del comprador;
    antes se exigia el 0 exacto (100% del gasto), que no pasa nunca. En los de
    escala 0/50/100, solo el 0."""
    roja = procesos[INDICADORES] == 0
    for c in INDICADORES_POR_CUANTILES + INDICADORES_CONTINUOS:
        roja[c] = procesos[c] < UMBRAL_ROJA_CUANTILES
    return roja


def resumen_general(procesos: pd.DataFrame) -> dict:
    """Cifras de portada del sitio: totales, evolucion por ejercicio,
    distribucion del indice y banderas rojas por indicador."""
    if procesos.empty:
        return {"procesos": 0, "indice_promedio": None, "pct_con_bandera_roja": None,
                "por_ejercicio": [], "distribucion_indice": [], "banderas_rojas_por_indicador": {}}
    roja = bandera_roja(procesos)
    alguna = roja.any(axis=1)
    por_ejercicio = (procesos.assign(_roja=alguna).groupby("ejercicio")
                     .agg(procesos=("indice_integridad", "size"), indice_promedio=("indice_integridad", "mean"),
                          pct_con_bandera_roja=("_roja", "mean")))
    # tramos de 10 puntos; el ultimo incluye el 100
    conteo = pd.cut(procesos["indice_integridad"], bins=[0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100.01],
                    right=False).value_counts(sort=False)
    return {
        "procesos": int(len(procesos)),
        "indice_promedio": round(float(procesos["indice_integridad"].mean()), 1),
        "pct_con_bandera_roja": round(float(alguna.mean() * 100), 1),
        "por_ejercicio": [{"ejercicio": str(e), "procesos": int(f.procesos),
                           "indice_promedio": round(float(f.indice_promedio), 1),
                           "pct_con_bandera_roja": round(float(f.pct_con_bandera_roja * 100), 1)}
                          for e, f in por_ejercicio.iterrows()],
        "distribucion_indice": [{"desde": int(i.left), "hasta": min(int(round(i.right)), 100), "procesos": int(n)}
                                for i, n in conteo.items()],
        "banderas_rojas_por_indicador": {c: int(roja[c].sum()) for c in INDICADORES},
    }


def resumen_por_organismo(procesos: pd.DataFrame, minimo_procesos: int = 30) -> pd.DataFrame:
    """Promedio por SAF del indice y de cada indicador. Excluye organismos con
    menos de `minimo_procesos`: con pocos procesos un promedio bajo es ruido y
    encabezaria el ranking (mismo criterio que concentracion/llamado_publicado)."""
    if procesos.empty:
        return pd.DataFrame()
    # Solo por nro_saf: 24 de 125 SAF de COMPR.AR cambian de nombre entre
    # ejercicios (medido 2026-12-12) y agrupar tambien por "saf" partia el
    # mismo organismo en varias filas del ranking. Nombre: el mas frecuente.
    g = procesos.groupby("nro_saf")
    r = g[INDICADORES + ["indice_integridad"]].mean().round(1)
    r.insert(0, "procesos", g.size())
    r.insert(0, "saf", g["saf"].agg(_nombre_mas_frecuente))
    r["pct_procesos_con_alguna_bandera_roja"] = (
        bandera_roja(procesos).any(axis=1).groupby(procesos["nro_saf"]).mean() * 100
    ).round(1)
    r = r[r["procesos"] >= minimo_procesos]
    # stable: los empates quedan por SAF, asi filtrar antes o despues de ordenar
    # (calculo en memoria vs. base, almacen/onc.py) da el mismo orden
    return r.reset_index().sort_values("indice_integridad", kind="stable")


_cache_calculo = {}
# Flask atiende en hilos y el sitio pide varios /api/onc/* a la vez: sin el
# lock, cada request concurrente recalculaba todo (~12 s y varios GB) en
# paralelo. Con el resultado en cache, tomar el lock cuesta milisegundos.
_lock_calculo = threading.Lock()


def obtener_resultado(forzar: bool = False) -> dict:
    """calcular() tarda ~12 s sobre todo COMPR.AR: se cachea en memoria y se
    recalcula solo si cambian los CSV locales de la ONC o del BCRA (o con
    forzar=True). Si el BCRA no responde y no hay cotizaciones en cache, se
    calcula igual solo con pesos y metodologia() lo informa."""
    with _lock_calculo:
        return _obtener_resultado(forzar)


def _obtener_resultado(forzar: bool) -> dict:
    import os
    from fuentes import onc_comprar, bcra_cambio
    rutas = [onc_comprar._ruta_local(n) for n in ("convocatorias", "adjudicaciones")]
    try:
        cotizaciones, error_bcra = bcra_cambio.obtener_cotizaciones(), None
    except Exception as e:  # requests, JSON o CSV de cache roto: degradar, no tirar la ruta
        cotizaciones, error_bcra = None, f"{type(e).__name__}: {e}"[:200]
    clave = tuple(os.path.getmtime(r) for r in rutas) + bcra_cambio.mtime_cache() + (error_bcra is None,)
    if forzar or _cache_calculo.get("clave") != clave:
        adj = onc_comprar.obtener_adjudicaciones()
        if cotizaciones is not None:
            adj = bcra_cambio.convertir_a_pesos(adj, cotizaciones)
        resultado = calcular(onc_comprar.obtener_convocatorias(), adj)
        resultado["error_tipo_cambio"] = error_bcra
        _cache_calculo.update(clave=clave, resultado=resultado)
    return _cache_calculo["resultado"]


def procesos_fuera_de_cobertura(procesos: pd.DataFrame, cobertura: dict) -> dict:
    """Procesos con alguna fecha de plazo fuera de los anios del calendario de
    feriados: ahi dias_habiles no resta feriados y los plazos (ind. 4 y 5)
    salen inflados. Antes no se avisaba: un ejercicio nuevo sin correr
    tareas/actualizar_feriados.py pasaba sin que nadie lo notara."""
    columnas = [c for c in ("fecha_publicacion", "fecha_apertura", "fecha_primera_adjudicacion")
                if c in procesos.columns]
    if not columnas or not cobertura.get("desde"):
        return {"procesos": int(len(procesos)) if columnas else 0, "anios": []}
    anios = pd.concat([pd.to_datetime(procesos[c], errors="coerce").dt.year for c in columnas], axis=1)
    fuera = anios.lt(cobertura["desde"]) | anios.gt(cobertura["hasta"])
    return {"procesos": int(fuera.any(axis=1).sum()),
            "anios": sorted({int(a) for a in anios[fuera].stack().dropna()})}


def metodologia(resultado: dict) -> dict:
    p = resultado["procesos"]
    return {
        "fuente": "COMPR.AR - Oficina Nacional de Contrataciones (datos.gob.ar, CC BY 4.0): "
                  "https://datos.gob.ar/dataset/sistema-de-contrataciones-electronicas",
        "marco": "iMonitor 2.0 / opentender, D2.2 (GTI, 29/12/2025), tabla 2",
        "escala": "100 sin señal, 50 señal leve, 0 señal de riesgo; indice_integridad = promedio simple "
                  "de los indicadores disponibles (0-100, 100 = mayor integridad). Un 0 es una bandera "
                  "para revisar, no una prueba.",
        "dias_habiles": {
            "criterio": "lunes a viernes que no sean feriado nacional (inamovibles, trasladables en su "
                        "fecha efectiva, puentes turisticos y feriados especiales por decreto); no se restan "
                        "los dias no laborables optativos (Jueves Santo)",
            "calendario": "data/referencia/feriados_nacionales.csv (2016-2020: nolaborables + Decreto "
                          "923/2017; 2021 en adelante: ArgentinaDatos)",
            "cobertura": cobertura_feriados(),
            "procesos_fuera_de_cobertura": procesos_fuera_de_cobertura(p, cobertura_feriados()),
        },
        "monedas": {
            "criterio": "montos en otra moneda pasados a pesos con el tipo de cambio del BCRA "
                        "(API Estadisticas Cambiarias, tipoCotizacion) de la fecha de adjudicacion, o la "
                        "ultima cotizacion anterior de hasta 7 dias. Participacion del proveedor y "
                        "monto_adjudicado_ars usan el monto en pesos; Benford usa la cifra en su moneda "
                        "original (invariante a la escala).",
            "filas_por_moneda": resultado.get("conversion_moneda", {}),
            "error_tipo_cambio": resultado.get("error_tipo_cambio"),
        },
        "procesos_evaluados": int(len(p)),
        "alcance": onc_validacion.alcance(p),
        "variables_minimas": onc_validacion.variables_minimas(),
        "disponibilidad_por_indicador_pct": {c: round(float(p[c].notna().mean() * 100), 1) for c in INDICADORES},
        "umbrales_calculados": resultado["umbrales"],
        "parametros": {
            "plazos_minimos_legales_dias_habiles": PLAZOS_MINIMOS_LEGALES,
            "cuantiles_plazo_publicacion": CUANTILES_PLAZO_PUBLICACION,
            "cuantiles_plazo_decision": CUANTILES_PLAZO_DECISION,
            "cuantiles_mercados_distintos": CUANTILES_MERCADOS_DISTINTOS,
            "empates_en_el_corte": "el bloque de valores empatados que queda partido por un corte recibe la "
                                   "parte proporcional de la bandera (puntaje intermedio); la masa roja de cada "
                                   "cola es exactamente el cuantil pedido. Bandera roja en estos indicadores: "
                                   f"puntaje < {UMBRAL_ROJA_CUANTILES}",
            "bandera_roja_continuos": f"participacion del proveedor: puntaje < {UMBRAL_ROJA_CUANTILES} (mas del "
                                      f"{100 - UMBRAL_ROJA_CUANTILES}% del gasto anual del comprador)",
            "minimo_adjudicaciones_comprador": MINIMO_ADJUDICACIONES_COMPRADOR,
            "minimo_procesos_proveedor": MINIMO_PROCESOS_PROVEEDOR,
            "minimo_montos_benford": MINIMO_MONTOS_BENFORD,
            "benford_chi2_critico_leve_rojo": CHI2_CRITICO,
            "benford_mad_nigrini_leve_rojo": MAD_NIGRINI,
            "benford_regla": "alerta solo si el desvio es significativo (chi-cuadrado) Y relevante (MAD)",
        },
        "no_disponibles": NO_DISPONIBLES,
        "calidad_datos": _resumen_calidad(resultado.get("calidad_datos")),
        "validacion": _resumen_validacion(resultado.get("validacion")),
    }


def _resumen_calidad(calidad):
    """Lo esencial para /api/onc/metodologia; el detalle esta en /api/onc/calidad."""
    if not calidad:
        return None
    fuera = [f"{tabla}.{v}" for tabla, variables in calidad["faltantes"].items()
             for v, info in variables.items() if not info["aceptable"]]
    return {
        "variables_con_faltantes_sobre_umbral": fuera,
        "adjudicaciones_duplicadas": calidad["duplicacion"]["adjudicaciones_filas_identicas"],
        "contradicciones_de_fechas": calidad["contradiccion"]["apertura_antes_de_publicacion"]
                                     + calidad["contradiccion"]["adjudicacion_antes_de_apertura"],
        "cuit_corregidos": calidad["formato"]["cuit_dv_repetido_corregido"],
        "detalle": "/api/onc/calidad",
    }


def _resumen_validacion(validacion):
    if not validacion:
        return None
    return {
        "pares_con_alerta": validacion["pares_con_alerta"],
        "indicadores_con_alerta": validacion["indicadores_con_alerta"],
        "detalle": "/api/onc/validacion",
    }
