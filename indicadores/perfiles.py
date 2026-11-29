import pandas as pd
from fuentes.contratos_api import obtener_contratos
from fuentes.normalizar import mapear_organismos


def perfil_por_organismo(df: pd.DataFrame = None) -> pd.DataFrame:
    if df is None:
        df = obtener_contratos()
    df = mapear_organismos(df)
    r = (df.groupby("organismo_canonico")
           .agg(total_adjudicado=("monto_limpio", "sum"),
                cantidad_adjudicaciones=("monto_limpio", "size"),
                proveedores_distintos=("cuit_proveedor", "nunique"))
           .reset_index())
    r["monto_promedio"] = r["total_adjudicado"] / r["cantidad_adjudicaciones"]
    return r.sort_values("total_adjudicado", ascending=False)


def perfil_por_proveedor(df: pd.DataFrame = None) -> pd.DataFrame:
    if df is None:
        df = obtener_contratos()
    df = mapear_organismos(df)
    r = (df.groupby(["cuit_proveedor", "proveedor_adjudicado"])
           .agg(total_adjudicado=("monto_limpio", "sum"),
                cantidad_adjudicaciones=("monto_limpio", "size"),
                organismos_distintos=("organismo_canonico", "nunique"))
           .reset_index())
    return r.sort_values("total_adjudicado", ascending=False)