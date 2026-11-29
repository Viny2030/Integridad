import pandas as pd
from fuentes.contratos_api import obtener_contratos

NIVEL_A_SCORE = {"Bajo": 90, "Medio": 50, "Alto": 10}

def _clasificar_tipo(texto: str) -> str:
    if not isinstance(texto, str):
        return "sin_clasificar"
    t = texto.lower()
    if "directa" in t:
        return "directa"
    if "licitacion publica" in t or "licitación pública" in t:
        return "abierta"
    if "licitacion privada" in t or "licitación privada" in t:
        return "privada"
    if "subasta" in t:
        return "subasta"
    return "sin_clasificar"

def _score_integridad(nivel, indicadores) -> float:
    """Adapta el 'Average Integrity Indicator Score' de iMonitor (0-100, 100=mas integro),
    a partir de senales YA calculadas por contratos. (nivel_riesgo_licit, indicadores_riesgo).
    No recalcula nada de monitor_contratos; solo lo normaliza y expone con otro nombre."""
    base = NIVEL_A_SCORE.get(nivel, 50)
    if isinstance(indicadores, str):
        n_flags = indicadores.count("⚠️") + indicadores.count("🚫")
        base -= n_flags * 10
    return max(0, min(100, base))

def tabla_red_flags(df: pd.DataFrame = None) -> pd.DataFrame:
    if df is None:
        df = obtener_contratos()
    df = df.copy()
    df["via"] = df["tipo_proceso_bora"].apply(_clasificar_tipo)
    df["score_integridad"] = [
        _score_integridad(n, i)
        for n, i in zip(df.get("nivel_riesgo_licit"), df.get("indicadores_riesgo"))
    ]
    return df

def resumen_por_organismo(df: pd.DataFrame = None) -> pd.DataFrame:
    df = tabla_red_flags(df)
    total = df.groupby("organismo_contratante").size()
    directas = df[df["via"] == "directa"].groupby("organismo_contratante").size()
    resumen = pd.DataFrame({"procesos": total, "via_directa": directas}).fillna(0)
    resumen["pct_via_directa"] = (resumen["via_directa"] / resumen["procesos"] * 100).round(1)
    resumen["score_integridad_promedio"] = (
        df.groupby("organismo_contratante")["score_integridad"].mean().round(1)
    )
    return resumen.reset_index().sort_values("pct_via_directa", ascending=False)