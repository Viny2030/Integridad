import pandas as pd
from fuentes.contratos_api import obtener_contratos
from fuentes.normalizar import mapear_organismos

CAMPOS_CLAVE = ["organismo_contratante", "monto_limpio", "proveedor_adjudicado", "cuit_proveedor", "fecha", "link_bora"]

def auditar_calidad(df: pd.DataFrame = None) -> pd.DataFrame:
    if df is None:
        df = obtener_contratos()
    df = mapear_organismos(df)
    filas = []
    for organismo, grupo in df.groupby("organismo_canonico"):
        completitud = {
            campo: round(1 - grupo[campo].isna().mean(), 3) if campo in grupo.columns else 0.0
            for campo in CAMPOS_CLAVE
        }
        filas.append({
            "organismo": organismo,
            "procesos": len(grupo),
            **{f"completitud_{c}": v for c, v in completitud.items()},
            "indice_completitud": round(sum(completitud.values()) / len(completitud), 3),
        })
    if not filas:  # sin filas, sort_values tiraria KeyError por columna inexistente
        return pd.DataFrame(columns=["organismo", "procesos",
                                     *[f"completitud_{c}" for c in CAMPOS_CLAVE],
                                     "indice_completitud"])
    return pd.DataFrame(filas).sort_values("indice_completitud")