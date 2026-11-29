import pandas as pd
from fuentes.contratos_api import obtener_contratos

def perfil_por_organismo(df: pd.DataFrame = None) -> pd.DataFrame:
    if df is None:
        df = obtener_contratos()
    r = (df.groupby("organismo_contratante")
           .agg(total_adjudicado=("monto_limpio", "sum"),
                cantidad_adjudicaciones=("monto_limpio", "size"),
                proveedores_distintos=("cuit_proveedor", "nunique"))
           .reset_index())
    r["monto_promedio"] = r["total_adjudicado"] / r["cantidad_adjudicaciones"]
    return r.sort_values("total_adjudicado", ascending=False)

def perfil_por_proveedor(df: pd.DataFrame = None) -> pd.DataFrame:
    if df is None:
        df = obtener_contratos()
    r = (df.groupby(["cuit_proveedor", "proveedor_adjudicado"])
           .agg(total_adjudicado=("monto_limpio", "sum"),
                cantidad_adjudicaciones=("monto_limpio", "size"),
                organismos_distintos=("organismo_contratante", "nunique"))
           .reset_index())
    return r.sort_values("total_adjudicado", ascending=False)