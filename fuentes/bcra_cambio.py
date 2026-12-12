"""
fuentes/bcra_cambio.py
Tipo de cambio oficial del BCRA, API publica "Estadisticas Cambiarias v1.0"
(https://api.bcra.gob.ar/estadisticascambiarias/v1.0, sin autenticacion):
  GET /Cotizaciones/{codigo}?fechadesde=&fechahasta=&limit=&offset=
  -> results[] = {fecha, detalle[{codigoMoneda, tipoPase, tipoCotizacion}]}
tipoCotizacion = pesos por unidad de la moneda (USD 2024-01-02: 810.70, el
mayorista de la Com. A 3500 de ese dia). limit admite 10 a 1000, asi que la
serie se pide paginando con offset. Verificado en vivo 2026-12-09.

Se usa para pasar a pesos los montos de COMPR.AR adjudicados en otra moneda
(~4,5 % de las filas), al tipo de cambio de la FECHA DE ADJUDICACION. Si ese
dia no hubo cotizacion (fin de semana, feriado) se toma la ultima publicada
antes, con un tope de DIAS_MAXIMOS_SIN_COTIZACION: mas viejo que eso queda sin
convertir en vez de usar un tipo de cambio que no corresponde.

Cache: data/raw/bcra/{codigo}.csv (no versionado), se reusa BCRA_CACHE_DIAS.
"""
import os
import time

import pandas as pd
import requests

API_URL = "https://api.bcra.gob.ar/estadisticascambiarias/v1.0"
DIR_RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw", "bcra")
BCRA_CACHE_DIAS = int(os.getenv("BCRA_CACHE_DIAS", "7"))
DIAS_MAXIMOS_SIN_COTIZACION = 7
DESDE_DEFAULT = "2016-01-01"  # COMPR.AR arranca en 2016
_LIMITE_PAGINA = 1000
REINTENTO_DESCARGA_SEGUNDOS = 3600
_ultimo_fallo = {}

# Moneda tal como viene en Adjudicaciones.csv de la ONC -> codigo ISO del BCRA.
# Una moneda que no este aca queda sin convertir (no se adivina el codigo).
MONEDAS_ONC = {
    "Dolar Estadounidense": "USD",
    "Euro - European Monetary Union": "EUR",
    "Libra Esterlina": "GBP",
    "FRANCO SUIZO": "CHF",
}
MONEDA_PESOS = "Peso Argentino"


def descargar_cotizaciones(codigo: str, desde: str = DESDE_DEFAULT, hasta: str = None,
                           timeout: int = 60) -> pd.DataFrame:
    """Serie diaria completa de una moneda: columnas fecha (datetime), tipo_cambio."""
    hasta = hasta or pd.Timestamp.today().strftime("%Y-%m-%d")
    filas, offset = [], 0
    while True:
        resp = requests.get(f"{API_URL}/Cotizaciones/{codigo}",
                            params={"fechadesde": desde, "fechahasta": hasta,
                                    "limit": _LIMITE_PAGINA, "offset": offset}, timeout=timeout)
        resp.raise_for_status()
        datos = resp.json()
        resultados = datos.get("results", [])
        for r in resultados:
            for d in r.get("detalle", []):
                if d.get("codigoMoneda") == codigo and d.get("tipoCotizacion"):
                    filas.append({"fecha": r["fecha"], "tipo_cambio": float(d["tipoCotizacion"])})
        offset += len(resultados)
        total = datos.get("metadata", {}).get("resultset", {}).get("count", 0)
        if not resultados or offset >= total:
            break
    df = pd.DataFrame(filas, columns=["fecha", "tipo_cambio"])
    df["fecha"] = pd.to_datetime(df["fecha"])
    return df.drop_duplicates("fecha").sort_values("fecha").reset_index(drop=True)


def _ruta_cache(codigo: str) -> str:
    return os.path.join(DIR_RAW, f"{codigo}.csv")


def obtener_cotizaciones(codigos=None, forzar_descarga: bool = False) -> pd.DataFrame:
    """Cotizaciones de todas las monedas pedidas: columnas codigo, fecha, tipo_cambio.
    Cada moneda se cachea en su CSV y se vuelve a bajar pasados BCRA_CACHE_DIAS."""
    codigos = codigos or sorted(set(MONEDAS_ONC.values()))
    partes = []
    for codigo in codigos:
        ruta = _ruta_cache(codigo)
        existe = os.path.exists(ruta)
        vigente = existe and (time.time() - os.path.getmtime(ruta)) < BCRA_CACHE_DIAS * 86400
        # tras un fallo con cache vencido no se reintenta hasta pasado
        # REINTENTO_DESCARGA_SEGUNDOS: antes cada request volvia a pedir las 4
        # monedas (timeout de 60 s cada pagina) y quedaba colgado minutos
        en_espera = time.time() - _ultimo_fallo.get(codigo, 0) < REINTENTO_DESCARGA_SEGUNDOS
        if forzar_descarga or not (vigente or (existe and en_espera)):
            try:
                df = descargar_cotizaciones(codigo)
            except Exception:
                # BCRA caido con un cache vencido a mano: mejor cotizaciones de
                # hace unos dias (las fechas historicas no cambian) que perder la
                # conversion de todas las monedas.
                if not existe:
                    raise
                _ultimo_fallo[codigo] = time.time()
            else:
                _ultimo_fallo.pop(codigo, None)
                os.makedirs(DIR_RAW, exist_ok=True)
                df.to_csv(ruta + ".tmp", index=False)
                os.replace(ruta + ".tmp", ruta)
        df = pd.read_csv(ruta, parse_dates=["fecha"])
        partes.append(df.assign(codigo=codigo))
    if not partes:
        return pd.DataFrame(columns=["codigo", "fecha", "tipo_cambio"])
    return pd.concat(partes, ignore_index=True)[["codigo", "fecha", "tipo_cambio"]]


def mtime_cache() -> tuple:
    """Para invalidar caches de calculos que dependen de las cotizaciones."""
    return tuple(os.path.getmtime(_ruta_cache(c)) if os.path.exists(_ruta_cache(c)) else None
                 for c in sorted(set(MONEDAS_ONC.values())))


def convertir_a_pesos(adj: pd.DataFrame, cotizaciones: pd.DataFrame,
                      columna_fecha: str = "fecha_adjudicacion") -> pd.DataFrame:
    """Agrega monto_ars, tipo_cambio y fecha_tipo_cambio a adjudicaciones con
    columnas monto, moneda y la fecha indicada. Pesos: tipo_cambio 1. Otra
    moneda: ultima cotizacion del BCRA del dia de adjudicacion o anterior, de
    no mas de DIAS_MAXIMOS_SIN_COTIZACION dias. Sin fecha, sin cotizacion o
    con moneda desconocida: monto_ars NaN (queda fuera de las sumas)."""
    out = adj.copy()
    out["tipo_cambio"] = float("nan")
    out["fecha_tipo_cambio"] = pd.NaT
    es_pesos = out["moneda"] == MONEDA_PESOS
    out.loc[es_pesos, "tipo_cambio"] = 1.0

    codigo = out["moneda"].map(MONEDAS_ONC)
    a_convertir = codigo.notna() & out[columna_fecha].notna()
    if a_convertir.any() and not cotizaciones.empty:
        izq = pd.DataFrame({"_idx": out.index[a_convertir], "codigo": codigo[a_convertir].values,
                            "fecha": out.loc[a_convertir, columna_fecha].dt.normalize().values})
        der = cotizaciones.rename(columns={"tipo_cambio": "_tc"}).assign(_fecha_tc=lambda d: d["fecha"])
        unido = pd.merge_asof(izq.sort_values("fecha"), der.sort_values("fecha"), on="fecha", by="codigo",
                              direction="backward",
                              tolerance=pd.Timedelta(days=DIAS_MAXIMOS_SIN_COTIZACION))
        unido = unido.set_index("_idx")
        out.loc[unido.index, "tipo_cambio"] = unido["_tc"]
        out.loc[unido.index, "fecha_tipo_cambio"] = unido["_fecha_tc"]

    out["monto_ars"] = out["monto"] * out["tipo_cambio"]
    return out
