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
                adjudicaciones_con_monto=("monto_limpio", "count"),
                proveedores_distintos=("cuit_proveedor", "nunique"))
           .reset_index())
    # El promedio se calcula solo sobre los montos conocidos: sum() ignora los
    # NaN, asi que dividir por el total de filas (size) lo subestimaba en
    # proporcion a los montos no parseables. Sin ningun monto conocido -> NaN.
    r["monto_promedio"] = r["total_adjudicado"] / r["adjudicaciones_con_monto"].where(r["adjudicaciones_con_monto"] > 0)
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