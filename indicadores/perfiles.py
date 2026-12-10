import numpy as np
import pandas as pd
from fuentes.contratos_api import obtener_contratos
from fuentes.cuits_bora import agregar_cuits_recuperados
from fuentes.normalizar import mapear_organismos
from indicadores.verificacion_fuente import _norm_cuit, _normalizar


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


def _nombre_mas_frecuente(serie: pd.Series):
    conteos = serie.dropna().value_counts()
    return conteos.index[0] if not conteos.empty else None


def perfil_por_proveedor(df: pd.DataFrame = None, usar_cuits_recuperados: bool = True,
                         cache_cuits: pd.DataFrame = None) -> pd.DataFrame:
    """Una fila por proveedor. Antes se agrupaba por (cuit_proveedor,
    proveedor_adjudicado) y groupby descartaba las filas sin CUIT: el 52% de
    contratos.csv desaparecia sin aviso, y un mismo CUIT escrito con guiones o
    con otro nombre salia como proveedores distintos.

    Clave del proveedor (identificado_por):
      cuit     -- CUIT en solo-digitos (cuit_proveedor, o el recuperado del
                  aviso de BORA cuando la recuperacion fue inequivoca, ver
                  fuentes/cuits_bora.py, mismo criterio que concentracion.py)
      nombre   -- sin CUIT: nombre normalizado (sin acentos, puntos ni comas).
                  Es una aproximacion; dos empresas homonimas se suman.
      ninguno  -- sin CUIT ni nombre: una sola fila con el resto, para que
                  la suma de total_adjudicado cuadre con la fuente."""
    if df is None:
        df = obtener_contratos()
    if usar_cuits_recuperados:
        df = agregar_cuits_recuperados(df, cache_cuits)
    df = mapear_organismos(df)

    cuit = df["cuit_proveedor"]
    recuperado = pd.Series(False, index=df.index)
    if "cuit_recuperado_bora" in df.columns:
        recuperado = cuit.isna() & df["cuit_recuperado_bora"].notna()
        cuit = cuit.fillna(df["cuit_recuperado_bora"])
    cuit_norm = cuit.map(lambda c: _norm_cuit(c) if isinstance(c, str) else "")
    nombre_norm = df["proveedor_adjudicado"].map(lambda n: _normalizar(n) if isinstance(n, str) else "")

    df = df.assign(
        _recuperado=recuperado,
        identificado_por=np.select([cuit_norm != "", nombre_norm != ""], ["cuit", "nombre"], "ninguno"),
        cuit_proveedor=cuit_norm.where(cuit_norm != ""),
        _clave=np.where(cuit_norm != "", "C:" + cuit_norm, "N:" + nombre_norm),
    )
    columnas = ["cuit_proveedor", "proveedor_adjudicado", "identificado_por", "nombres_distintos",
                "total_adjudicado", "cantidad_adjudicaciones", "adjudicaciones_con_cuit_recuperado",
                "organismos_distintos"]
    if df.empty:
        return pd.DataFrame(columns=columnas)
    r = (df.groupby("_clave")
           .agg(cuit_proveedor=("cuit_proveedor", "first"),
                proveedor_adjudicado=("proveedor_adjudicado", _nombre_mas_frecuente),
                identificado_por=("identificado_por", "first"),
                nombres_distintos=("proveedor_adjudicado", "nunique"),
                total_adjudicado=("monto_limpio", "sum"),
                cantidad_adjudicaciones=("monto_limpio", "size"),
                adjudicaciones_con_cuit_recuperado=("_recuperado", "sum"),
                organismos_distintos=("organismo_canonico", "nunique")))
    return r[columnas].reset_index(drop=True).sort_values("total_adjudicado", ascending=False)
