"""
indicadores/concentracion.py
Concentracion del gasto de un comprador en pocos proveedores (HHI, indice
Herfindahl-Hirschman, sobre montos adjudicados de contratos.).

NO es el indicador 8 de D2.2 (iMonitor 2.0): ese indicador es la
participacion de CADA proveedor en el gasto anual de su comprador, con
puntaje continuo 100*(1 - participacion) por proceso, y se calcula sobre
COMPR.AR en indicadores/onc_integridad.py (ind_participacion_proveedor). El
HHI resume la misma idea a nivel del comprador (es la suma de los cuadrados
de esas participaciones), con el umbral antitrust de 2500; queda como
indicador complementario de la plataforma contratos., fuera del indice
compuesto de iMonitor.

Problema de datos (medido en vivo 2026-12-07): 52% de las filas de
contratos.csv no trae CUIT, y esas filas suman 55% del monto. No hay forma
honesta de saber si esas adjudicaciones fueron al mismo proveedor o a
proveedores distintos, asi que el indicador publica un RANGO en vez de un
numero unico:

  hhi_max -- todas las adjudicaciones sin CUIT de un organismo tratadas como
             UN solo proveedor (peor caso; era el unico valor que se
             publicaba antes y daba HHI 10000 a organismos enteros solo por
             falta de CUIT).
  hhi_min -- cada adjudicacion sin CUIT tratada como un proveedor DISTINTO
             (mejor caso).

alerta_concentracion se dispara solo con hhi_min > 2500: el organismo esta
concentrado incluso bajo el supuesto mas favorable -- mismo criterio de no
afirmar mas de lo que los datos sostienen que llamado_publicado.py y
ejecucion.py. dato_insuficiente marca organismos con mas de la mitad del
monto sin CUIT, donde el rango es tan ancho que conviene mirarlo a mano.

Antes de calcular, los CUIT faltantes se completan con los recuperados del
aviso de BORA cuando la recuperacion fue inequivoca (fuentes/cuits_bora.py).
"""
import pandas as pd

from fuentes.contratos_api import obtener_contratos
from fuentes.cuits_bora import agregar_cuits_recuperados
from fuentes.normalizar import mapear_organismos
from indicadores.verificacion_fuente import _norm_cuit

UMBRAL_HHI = 2500  # mercado altamente concentrado (criterio estandar antitrust DOJ/FTC)
UMBRAL_DATO_INSUFICIENTE = 50  # % del monto sin CUIT


def _hhi(montos_por_proveedor: pd.Series, total: float) -> float:
    return round(((montos_por_proveedor / total) ** 2).sum() * 10000, 0)


def concentracion_por_organismo(df: pd.DataFrame = None, minimo_procesos: int = 5,
                                usar_cuits_recuperados: bool = True) -> pd.DataFrame:
    """Se excluyen organismos con menos de `minimo_procesos` adjudicaciones:
    con pocos procesos totales, un HHI alto es trivial, no una señal de
    integridad."""
    if df is None:
        df = obtener_contratos()
    if usar_cuits_recuperados:
        df = agregar_cuits_recuperados(df)
    df = mapear_organismos(df)
    df = df.copy()

    cuit = df["cuit_proveedor"]
    df["recuperado"] = False
    if "cuit_recuperado_bora" in df.columns:
        df["recuperado"] = cuit.isna() & df["cuit_recuperado_bora"].notna()
        cuit = cuit.fillna(df["cuit_recuperado_bora"])
    # solo digitos: contratos. escribe 30-71443898-7 y la recuperacion 30714438987
    df["cuit_clave"] = cuit.map(lambda c: _norm_cuit(c) if isinstance(c, str) and c.strip() else None)

    filas = []
    for organismo, grupo in df.groupby("organismo_canonico"):
        n = len(grupo)
        if n < minimo_procesos:
            continue
        total = grupo["monto_limpio"].sum()
        if not total or total <= 0:
            continue

        conocidos = grupo[grupo["cuit_clave"].notna()]
        sin_cuit = grupo[grupo["cuit_clave"].isna() & grupo["monto_limpio"].notna()]
        # min_count=1: un proveedor con TODOS sus montos no parseables queda
        # NaN (dato desconocido), no 0 -- que inflaria a los demas.
        por_proveedor = (conocidos.groupby("cuit_clave")["monto_limpio"]
                                  .sum(min_count=1).dropna().sort_values(ascending=False))
        monto_sin_cuit = sin_cuit["monto_limpio"].sum()

        peor_caso = pd.concat([por_proveedor, pd.Series({"SIN_CUIT": monto_sin_cuit})]) if monto_sin_cuit else por_proveedor
        mejor_caso = pd.concat([por_proveedor, sin_cuit["monto_limpio"]]).reset_index(drop=True)
        pct_sin_cuit = round(monto_sin_cuit / total * 100, 1)

        filas.append({
            "organismo_canonico": organismo,
            "procesos_analizados": n,
            "total_adjudicado": total,
            "proveedores_distintos": int(conocidos["cuit_clave"].nunique()),
            "proveedores_con_monto_valido": int(por_proveedor.shape[0]),
            "cuit_proveedor_principal": por_proveedor.index[0] if not por_proveedor.empty else None,
            "pct_proveedor_principal": round(por_proveedor.iloc[0] / total * 100, 1) if not por_proveedor.empty else None,
            "procesos_sin_cuit": int(grupo["cuit_clave"].isna().sum()),
            "cuits_recuperados_bora": int(grupo["recuperado"].sum()),
            "pct_monto_sin_cuit": pct_sin_cuit,
            "hhi_min": _hhi(mejor_caso, total),
            "hhi_max": _hhi(peor_caso, total),
        })

    resultado = pd.DataFrame(filas)
    if resultado.empty:
        return resultado
    resultado["alerta_concentracion"] = resultado["hhi_min"] > UMBRAL_HHI
    resultado["dato_insuficiente"] = resultado["pct_monto_sin_cuit"] > UMBRAL_DATO_INSUFICIENTE
    return resultado.sort_values(["hhi_min", "hhi_max"], ascending=False)
