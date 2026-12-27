"""
almacen/onc.py
Resultado de indicadores/onc_integridad.py guardado en una base de datos,
para que el sitio no tenga que bajar los CSV de COMPR.AR (140 MB) ni calcular
todo en memoria (~20 s y varios GB) cada vez que arranca. La ONC actualiza
los datos cada seis meses: se calcula una vez (tareas/publicar_onc.py) y el
servidor solo lee.

Base: la de DATABASE_URL, la misma variable que usan los demas sitios del
ecosistema en Railway. Va por SQLAlchemy, asi el mismo codigo sirve para
PostgreSQL (produccion) y SQLite (tests, o uso local con
DATABASE_URL=sqlite:///data/procesado/integridad.db).

Tablas (todas con prefijo onc_, se reemplazan enteras en cada publicacion,
dentro de una sola transaccion: nunca queda una mezcla de dos calculos):
  onc_procesos     una fila por proceso (/api/onc/procesos)
  onc_organismos   resumen por SAF para cada ejercicio y para "todos"
  onc_proveedores  indicador 9 por proveedor
  onc_benford      indicador 7 por unidad compradora
  onc_red          aristas organismo (SAF) - proveedor (grafos del sitio)
  onc_documentos   clave -> JSON: metodologia, calidad, validacion, resumen,
                   red_ejemplos, publicacion
"""
import json
import math
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, inspect, text

TODOS = "todos"  # valor de filtro_ejercicio para el resumen sin filtrar
FORMATO_FECHA = "%Y-%m-%dT%H:%M"  # el mismo que main._registros
COLUMNAS_BOOLEANAS = {"onc_procesos": ["bajo_minimo_legal"]}


# --- conexion -----------------------------------------------------------------

def url_base() -> str:
    return os.getenv("DATABASE_URL", "").strip()


def motor(url: str = None):
    """Engine de SQLAlchemy, o None si no hay base configurada. Railway entrega
    postgres://..., que SQLAlchemy 2 ya no acepta: se reescribe."""
    url = url if url is not None else url_base()
    if not url:
        return None
    if url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]
    return create_engine(url, pool_pre_ping=True)


# --- escritura ----------------------------------------------------------------

def _limpio(obj):
    """Tipos de numpy/pandas a Python y NaN/inf a None, para json.dumps."""
    if isinstance(obj, dict):
        return {str(k): _limpio(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_limpio(v) for v in obj]
    if isinstance(obj, np.generic):
        obj = obj.item()
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    if obj is pd.NaT:
        return None
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.strftime(FORMATO_FECHA)
    return obj


def _fechas_a_texto(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in df.select_dtypes(include="datetime").columns:
        df[c] = df[c].dt.strftime(FORMATO_FECHA)
    return df


def preparar(resultado: dict) -> tuple:
    """(tablas, documentos) a partir de onc_integridad.obtener_resultado()."""
    from indicadores import onc_integridad as oi

    procesos = resultado["procesos"]
    organismos = []
    for filtro, sub in [(TODOS, procesos)] + list(procesos.groupby("ejercicio")):
        r = oi.resumen_por_organismo(sub, minimo_procesos=1)
        if not r.empty:
            organismos.append(r.assign(filtro_ejercicio=str(filtro), orden=range(len(r))))
    tablas = {
        "onc_procesos": _fechas_a_texto(procesos),
        "onc_organismos": pd.concat(organismos, ignore_index=True) if organismos else pd.DataFrame(),
        "onc_proveedores": resultado["proveedores"].reset_index(drop=True),
        "onc_benford": resultado["benford_compradores"].reset_index(drop=True).assign(
            orden=lambda d: range(len(d))),
        "onc_red": oi.ordenar_red(resultado["red"]),
    }
    documentos = {
        "metodologia": oi.metodologia(resultado),
        "calidad": resultado["calidad_datos"],
        "validacion": resultado["validacion"],
        "resumen": oi.resumen_general(procesos),
        "red_ejemplos": oi.ejemplos_red(resultado["red"], procesos),
        "publicacion": {"publicado_en": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "procesos": int(len(procesos))},
    }
    return tablas, documentos


INDICES = [
    ("ix_onc_procesos_ejercicio", "onc_procesos", "ejercicio"),
    ("ix_onc_procesos_saf", "onc_procesos", "nro_saf"),
    ("ix_onc_procesos_indice", "onc_procesos", "indice_integridad"),
    ("ix_onc_organismos_filtro", "onc_organismos", "filtro_ejercicio"),
    ("ix_onc_red_saf", "onc_red", "nro_saf"),
    ("ix_onc_red_cuit", "onc_red", "cuit"),
]


def publicar(resultado: dict, engine) -> dict:
    """Reemplaza todas las tablas onc_ en una sola transaccion. Devuelve las
    filas escritas por tabla."""
    tablas, documentos = preparar(resultado)
    docs = pd.DataFrame({"clave": list(documentos),
                         "valor": [json.dumps(_limpio(v), ensure_ascii=False) for v in documentos.values()]})
    with engine.begin() as con:
        for nombre, df in {**tablas, "onc_documentos": docs}.items():
            # SQLite admite hasta 32.766 variables por sentencia: filas por tanda segun las columnas
            tanda = max(1, 30000 // max(1, len(df.columns)))
            df.to_sql(nombre, con, if_exists="replace", index=False, chunksize=tanda, method="multi")
        for indice, tabla, columna in INDICES:
            if columna in tablas.get(tabla, pd.DataFrame()).columns:
                con.execute(text(f'CREATE INDEX IF NOT EXISTS {indice} ON {tabla} ("{columna}")'))
    return {nombre: int(len(df)) for nombre, df in {**tablas, "onc_documentos": docs}.items()}


# --- lectura ------------------------------------------------------------------

def ultima_publicacion_de_procesos(engine):
    """Fecha del proceso publicado mas reciente (texto ISO), o None."""
    if not publicado(engine):
        return None
    with engine.connect() as con:
        return con.execute(text("SELECT MAX(fecha_publicacion) FROM onc_procesos")).scalar()


def publicado(engine) -> bool:
    return inspect(engine).has_table("onc_documentos")


def leer_documento(engine, clave: str):
    if not publicado(engine):
        return None
    with engine.connect() as con:
        fila = con.execute(text("SELECT valor FROM onc_documentos WHERE clave = :c"), {"c": clave}).first()
    return json.loads(fila[0]) if fila else None


def _orden_texto(engine, columna: str) -> str:
    """Columna de texto para ORDER BY con orden binario, el mismo de pandas y
    SQLite. PostgreSQL ordena segun la collation de la base (en_US.utf8 en la
    imagen oficial), que ignora la puntuacion: "160-0001-CDI24" quedaba antes
    que "16-0007-CDI24" y, con empates de indice, /api/onc/procesos?limit=
    devolvia otros procesos que el calculo en memoria (medido 2026-12-12)."""
    return f'{columna} COLLATE "C"' if engine.dialect.name == "postgresql" else columna


def _leer(engine, tabla: str, sql: str, params: dict) -> pd.DataFrame:
    if not inspect(engine).has_table(tabla):
        return pd.DataFrame()
    with engine.connect() as con:
        df = pd.read_sql(text(sql), con, params=params)
    for c in COLUMNAS_BOOLEANAS.get(tabla, []):
        if c in df.columns:  # SQLite guarda los booleanos como 0/1
            df[c] = df[c].map(lambda v: None if v is None or (isinstance(v, float) and math.isnan(v)) else bool(v))
    return df


def leer_procesos(engine, ejercicio: str = None, saf: str = None, minimo_indicadores: int = 3,
                  limite: int = 200) -> pd.DataFrame:
    """Mismo orden que el calculo en memoria: indice ascendente, sin indice al
    final, empates por numero de proceso. "x IS NULL" primero porque SQLite y
    PostgreSQL ubican los NULL en lados opuestos."""
    filtros, params = ["indicadores_disponibles >= :minimo"], {"minimo": minimo_indicadores, "limite": limite}
    if ejercicio:
        filtros.append("ejercicio = :ejercicio")
        params["ejercicio"] = ejercicio
    if saf:
        filtros.append("nro_saf = :saf")
        params["saf"] = saf
    sql = (f"SELECT * FROM onc_procesos WHERE {' AND '.join(filtros)} "
           f"ORDER BY indice_integridad IS NULL, indice_integridad, {_orden_texto(engine, 'numero_procedimiento')} "
           "LIMIT :limite")
    return _leer(engine, "onc_procesos", sql, params)


def leer_organismos(engine, ejercicio: str = None, minimo_procesos: int = 30) -> pd.DataFrame:
    sql = ("SELECT * FROM onc_organismos WHERE filtro_ejercicio = :filtro AND procesos >= :minimo "
           "ORDER BY orden")
    df = _leer(engine, "onc_organismos", sql, {"filtro": ejercicio or TODOS, "minimo": minimo_procesos})
    return df.drop(columns=["filtro_ejercicio", "orden"], errors="ignore")


def leer_proveedores(engine, limite: int = 100) -> pd.DataFrame:
    sql = ("SELECT * FROM onc_proveedores ORDER BY ind_mercados_distintos IS NULL, ind_mercados_distintos, "
           f"rubros_por_proceso DESC, {_orden_texto(engine, 'cuit')} LIMIT :limite")
    return _leer(engine, "onc_proveedores", sql, {"limite": limite})


def leer_benford(engine) -> pd.DataFrame:
    df = _leer(engine, "onc_benford", "SELECT * FROM onc_benford ORDER BY orden", {})
    return df.drop(columns=["orden"], errors="ignore")


def leer_red(engine, saf: str = None, cuit: str = None, limite: int = 20) -> pd.DataFrame:
    """Mismo orden y recorte que indicadores.onc_integridad.aristas_red."""
    from indicadores.onc_integridad import COLUMNAS_RED, LIMITE_RED
    filtros, params = [], {"limite": max(0, min(limite, LIMITE_RED))}
    if saf:
        filtros.append("nro_saf = :saf")
        params["saf"] = str(saf)
    if cuit:
        filtros.append("cuit = :cuit")
        params["cuit"] = str(cuit)
    donde = f"WHERE {' AND '.join(filtros)} " if filtros else ""
    sql = (f"SELECT * FROM onc_red {donde}"
           f"ORDER BY monto_ars IS NULL, monto_ars DESC, {_orden_texto(engine, 'nro_saf')}, {_orden_texto(engine, 'cuit')} "
           "LIMIT :limite")
    df = _leer(engine, "onc_red", sql, params)
    return df.reindex(columns=COLUMNAS_RED) if not df.empty else pd.DataFrame(columns=COLUMNAS_RED)
