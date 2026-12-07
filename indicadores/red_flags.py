import pandas as pd
from fuentes.contratos_api import obtener_contratos
from fuentes.normalizar import mapear_organismos, _sin_acentos


def _clasificar_tipo(texto: str) -> str:
    if not isinstance(texto, str):
        return "sin_clasificar"
    # sin acentos: la fuente mezcla variantes ("Licitacion Pública"), que con
    # la comparacion literal caian en sin_clasificar.
    t = _sin_acentos(texto).lower()
    if "directa" in t:
        return "directa"
    if "licitacion publica" in t:
        return "abierta"
    if "licitacion privada" in t:
        return "privada"
    if "subasta" in t:
        return "subasta"
    return "sin_clasificar"


def _flags_independientes(indicadores) -> list:
    """Flags de indicadores_riesgo, EXCLUYENDO 'Contratacion directa':
    esa senial ya la mide pct_via_directa de forma separada, y nivel_riesgo_licit
    tambien la incluye en su propio calculo — contarla de nuevo aca duplicaria
    la misma senial bajo un tercer nombre."""
    if not isinstance(indicadores, str):
        return []
    partes = [p.strip() for p in indicadores.split("|")]
    # "⚠" sin el selector de variante U+FE0F: matchea tanto "⚠️" como "⚠" a secas.
    return [p for p in partes if (p.startswith("⚠") or p.startswith("🚫")) and "directa" not in p.lower()]


def tabla_red_flags(df: pd.DataFrame = None) -> pd.DataFrame:
    if df is None:
        df = obtener_contratos()
    df = df.copy()
    df["via"] = df["tipo_proceso_bora"].apply(_clasificar_tipo)
    df["es_directa"] = (df["via"] == "directa").astype(int)
    df["n_otras_alertas"] = df["indicadores_riesgo"].apply(lambda x: len(_flags_independientes(x)))
    df["score_otras_alertas"] = (100 - df["n_otras_alertas"] * 20).clip(lower=0)
    return df


def resumen_por_organismo(df: pd.DataFrame = None) -> pd.DataFrame:
    df = tabla_red_flags(df)
    df = mapear_organismos(df)
    g = df.groupby("organismo_canonico")
    resumen = pd.DataFrame({
        "procesos": g.size(),
        "via_directa": g["es_directa"].sum(),
    })
    resumen["pct_via_directa"] = (resumen["via_directa"] / resumen["procesos"] * 100).round(1)
    resumen["score_apertura"] = (100 - resumen["pct_via_directa"]).round(1)
    resumen["score_otras_alertas"] = g["score_otras_alertas"].mean().round(1)
    resumen["score_integridad_compuesto"] = (
        (resumen["score_apertura"] + resumen["score_otras_alertas"]) / 2
    ).round(1)
    return resumen.reset_index().sort_values("score_integridad_compuesto")