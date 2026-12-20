"""
fuentes/onc_comprar.py
Datos abiertos de COMPR.AR publicados por la Oficina Nacional de Contrataciones
(JGM) en datos.gob.ar, dataset "Sistema de Contrataciones Electronicas"
(CC BY 4.0): https://datos.gob.ar/dataset/sistema-de-contrataciones-electronicas

Es el equivalente argentino del "portal nacional de compras" del que parte la
metodologia iMonitor/opentender (D2.2, GTI 2025). Medido 2026-12-07:
  Convocatorias.csv   ~54 MB, 132.658 procesos 2016-2026
  Adjudicaciones.csv  ~87 MB, 211.514 filas (95.426 procesos), CUIT y rubros
                      en el 100% de las filas, union por Número Procedimiento
Cubre bienes y servicios de la APN (la obra publica esta en CONTRAT.AR, otro
dataset). No trae cantidad de ofertas: se lee de la pagina de
cada proceso (fuentes/comprar_ofertas.py).

Los CSV se descargan a data/raw/onc/ (ignorado por git) y se reusan
ONC_CACHE_DIAS dias; la ONC declara actualizacion semestral.
"""
import os
import threading
import time

import pandas as pd
import requests

_BASE = "https://infra.datos.gob.ar/catalog/jgm/dataset/4/distribution"
URLS = {
    "convocatorias": f"{_BASE}/4.21/download/Convocatorias.csv",
    "adjudicaciones": f"{_BASE}/4.22/download/Adjudicaciones.csv",
}
DIR_RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw", "onc")
ONC_CACHE_DIAS = int(os.getenv("ONC_CACHE_DIAS", "7"))
REINTENTO_DESCARGA_SEGUNDOS = 3600  # tras un fallo, no reintentar en cada request
_ultimo_fallo = {}
_lock_descarga = threading.Lock()
_HEADERS = {"User-Agent": "Mozilla/5.0 integridad.ecosistematransparencia.com.ar"}

COLUMNAS_CONVOCATORIAS = {
    "Número Procedimiento": "numero_procedimiento",
    "Nro SAF": "nro_saf",
    "Descripcion SAF": "saf",
    "Nro UOC": "nro_uoc",
    "Descripcion UOC": "uoc",
    "Tipo de Procedimiento": "tipo_procedimiento",
    "Modalidad": "modalidad",
    "Apartado Directa": "apartado_directa",
    "Ejercicio": "ejercicio",
    "Fecha de Publicación": "fecha_publicacion",
    "Fecha de Apertura": "fecha_apertura",
    "Alcance": "alcance",
    "Objeto del Procedimiento": "objeto",
    "Monto Estimado": "monto_estimado",
    "Tipo de Operación": "tipo_operacion",
}
COLUMNAS_ADJUDICACIONES = {
    "Número Procedimiento": "numero_procedimiento",
    "Nro SAF": "nro_saf",
    "Descripcion SAF": "saf",
    "Nro UOC": "nro_uoc",
    "Ejercicio": "ejercicio",
    "Fecha de Adjudicación": "fecha_adjudicacion",
    "Rubros": "rubros",
    "CUIT": "cuit",
    "Descripción Proveedor": "proveedor",
    "Tipo": "tipo_documento",  # Original / SPR / Ampliación / Prórroga / Siguiente Orden de Mérito
    "Monto": "monto",
    "Moneda": "moneda",
    "Tipo de Operación": "tipo_operacion",
}
_FORMATO_FECHA = "%d/%m/%Y %H:%M"

_cache = {}


def _fecha(serie: pd.Series) -> pd.Series:
    """El dataset usa 1/1/1900 como relleno de fecha desconocida (9 filas en
    2026-12): se trata como faltante, no como fecha real."""
    f = pd.to_datetime(serie, format=_FORMATO_FECHA, errors="coerce")
    return f.where(f.dt.year > 1900)


def _numero(serie: pd.Series) -> pd.Series:
    # punto decimal, sin separador de miles (ej. "2772000.00")
    return pd.to_numeric(serie, errors="coerce")


class EsquemaCambiado(ValueError):
    """El CSV de la ONC ya no trae alguna de las columnas que usa el calculo."""


def columnas_faltantes(encabezado, columnas: dict) -> list:
    return [c for c in columnas if c not in set(encabezado)]


def _leer_csv(ruta: str, columnas: dict) -> pd.DataFrame:
    """read_csv con usecols tiraba un ValueError de pandas poco claro si la ONC
    renombraba una columna; aca se dice cual falta y que columnas hay."""
    encabezado = pd.read_csv(ruta, sep=";", encoding="utf-8-sig", nrows=0).columns
    faltan = columnas_faltantes(encabezado, columnas)
    if faltan:
        raise EsquemaCambiado(f"{os.path.basename(ruta)}: la ONC cambio el formato, faltan las columnas {faltan}. "
                              f"Columnas presentes: {list(encabezado)}")
    return pd.read_csv(ruta, sep=";", encoding="utf-8-sig", dtype=str,
                       usecols=list(columnas)).rename(columns=columnas)


def leer_convocatorias(ruta: str) -> pd.DataFrame:
    df = _leer_csv(ruta, COLUMNAS_CONVOCATORIAS)
    df["fecha_publicacion"] = _fecha(df["fecha_publicacion"])
    df["fecha_apertura"] = _fecha(df["fecha_apertura"])
    # viene en centavos, sin separador ("59348740" = $593.487,40); el de
    # Adjudicaciones trae punto decimal. Verificado 2026-12-20 contra la pagina
    # de detalle y contra los topes: las compulsas cortan en 1.000 modulos.
    df["monto_estimado"] = _numero(df["monto_estimado"]) / 100
    return df


def leer_adjudicaciones(ruta: str) -> pd.DataFrame:
    df = _leer_csv(ruta, COLUMNAS_ADJUDICACIONES)
    df["fecha_adjudicacion"] = _fecha(df["fecha_adjudicacion"])
    df["monto"] = _numero(df["monto"])
    df["cuit"] = df["cuit"].str.strip()
    return df


def _descargar(nombre: str, ruta: str) -> None:
    os.makedirs(DIR_RAW, exist_ok=True)
    temporal = ruta + ".descargando"
    try:
        with requests.get(URLS[nombre], headers=_HEADERS, timeout=120, stream=True) as resp:
            resp.raise_for_status()
            with open(temporal, "wb") as f:
                for bloque in resp.iter_content(chunk_size=1 << 20):
                    f.write(bloque)
        os.replace(temporal, ruta)  # un corte a mitad no deja un CSV truncado como valido
    finally:
        if os.path.exists(temporal):
            os.remove(temporal)


def _ruta_local(nombre: str, forzar_descarga: bool = False) -> str:
    """CSV local de la ONC, descargado de nuevo si tiene mas de ONC_CACHE_DIAS.

    Si la descarga falla y hay un CSV local, se sigue con ese (la ONC
    actualiza cada seis meses: unos dias de atraso no cambian el calculo) y no
    se reintenta hasta pasados REINTENTO_DESCARGA_SEGUNDOS; antes cada request
    del sitio volvia a intentar bajar 140 MB y, si datos.gob.ar no respondia,
    devolvia 500 aunque el CSV estuviera. Con forzar_descarga (tareas/
    publicar_onc.py --forzar-descarga) un fallo si corta: se pidio un dato nuevo."""
    ruta = os.path.join(DIR_RAW, f"{nombre}.csv")
    with _lock_descarga:  # dos requests a la vez escribian el mismo .descargando
        existe = os.path.exists(ruta)
        vigente = existe and (time.time() - os.path.getmtime(ruta)) < ONC_CACHE_DIAS * 86400
        en_espera = time.time() - _ultimo_fallo.get(nombre, 0) < REINTENTO_DESCARGA_SEGUNDOS
        if forzar_descarga or not (vigente or (existe and en_espera)):
            try:
                _descargar(nombre, ruta)
                _ultimo_fallo.pop(nombre, None)
            except requests.RequestException as e:
                if forzar_descarga or not existe:
                    raise
                _ultimo_fallo[nombre] = time.time()
                print(f"AVISO: no se pudo actualizar {nombre}.csv de la ONC ({type(e).__name__}); "
                      f"se usa el CSV local del {time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(ruta)))}")
    return ruta


def _cargar(nombre: str, lector, forzar_descarga: bool) -> pd.DataFrame:
    """Cache en memoria del proceso, invalidado si el CSV local cambia. Devuelve
    copia (mismo criterio que contratos_api.obtener_contratos)."""
    ruta = _ruta_local(nombre, forzar_descarga)
    mtime = os.path.getmtime(ruta)
    if nombre not in _cache or _cache[nombre][0] != mtime:
        _cache[nombre] = (mtime, lector(ruta))
    return _cache[nombre][1].copy()


def obtener_convocatorias(forzar_descarga: bool = False) -> pd.DataFrame:
    return _cargar("convocatorias", leer_convocatorias, forzar_descarga)


def obtener_adjudicaciones(forzar_descarga: bool = False) -> pd.DataFrame:
    return _cargar("adjudicaciones", leer_adjudicaciones, forzar_descarga)
