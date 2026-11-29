import pandas as pd
from fuentes.contratos_api import obtener_contratos
from fuentes.normalizar import mapear_organismos


def concentracion_por_organismo(df: pd.DataFrame = None, minimo_procesos: int = 5) -> pd.DataFrame:
    """Indicador 8 iMonitor: concentracion de gasto de un comprador en pocos
    proveedores. Calcula el % que representa el proveedor principal sobre el
    total adjudicado de cada organismo, y un HHI (indice Herfindahl-Hirschman)
    sobre la distribucion de montos entre sus proveedores con monto conocido.

    Se excluyen organismos con menos de `minimo_procesos` adjudicaciones: con
    pocos procesos totales, un HHI alto es trivial, no una señal de integridad."""
    if df is None:
        df = obtener_contratos()
    df = mapear_organismos(df)
    df = df.copy()
    df["cuit_proveedor"] = df["cuit_proveedor"].fillna("SIN_CUIT")

    filas = []
    for organismo, grupo in df.groupby("organismo_canonico"):
        n = len(grupo)
        if n < minimo_procesos:
            continue
        total = grupo["monto_limpio"].sum()
        if not total or total <= 0:
            continue
        proveedores_distintos_total = grupo["cuit_proveedor"].nunique()
        # min_count=1: si TODOS los montos de un proveedor son no parseables,
        # su suma debe quedar NaN (dato desconocido), no 0 -- que es lo que
        # pandas devuelve por defecto para un grupo sin valores validos y que
        # infla artificialmente la participacion de los demas proveedores.
        por_proveedor = (grupo.groupby("cuit_proveedor")["monto_limpio"]
                               .sum(min_count=1)
                               .dropna()
                               .sort_values(ascending=False))
        if por_proveedor.empty:
            continue
        participaciones = por_proveedor / total
        hhi = round((participaciones ** 2).sum() * 10000, 0)
        filas.append({
            "organismo_canonico": organismo,
            "procesos_analizados": n,
            "total_adjudicado": total,
            "proveedores_distintos": proveedores_distintos_total,
            "proveedores_con_monto_valido": por_proveedor.shape[0],
            "cuit_proveedor_principal": por_proveedor.index[0],
            "pct_proveedor_principal": round(participaciones.iloc[0] * 100, 1),
            "hhi": hhi,
        })

    resultado = pd.DataFrame(filas)
    if resultado.empty:
        return resultado
    # HHI > 2500 = mercado altamente concentrado (criterio estandar antitrust DOJ/FTC)
    resultado["alerta_concentracion"] = resultado["hhi"] > 2500
    return resultado.sort_values("hhi", ascending=False)