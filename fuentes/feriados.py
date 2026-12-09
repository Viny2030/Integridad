"""
fuentes/feriados.py
Calendario de feriados nacionales de Argentina, versionado en
data/referencia/feriados_nacionales.csv (fecha, tipo, nombre, fuente), para
contar dias habiles administrativos (lunes a viernes que no sean feriado).

Se cuentan como inhabiles los feriados inamovibles, trasladables (en la fecha
a la que se trasladaron), los puente con fines turisticos y los especiales
declarados por decreto (censos, 2/9/2022, 20/12/2022, visita papal 2026).
Desde 2025 los puentes se declaran "dias no laborables con fines turisticos"
(optativos para el sector privado); se cuentan igual como inhabiles porque la
Administracion Publica Nacional no atiende esos dias. NO se cuentan los demas
dias no laborables (Jueves Santo, fechas religiosas): son optativos y
ninguna de las dos fuentes los trae.

Fuentes (ver tareas/actualizar_feriados.py):
  2016-2020  nolaborables (github.com/pjnovas/nolaborables, BSD-2), corregido
             con el puente del 30/4/2018 (Decreto 923/2017) que le faltaba.
             Puentes contrastados con los decretos 1768/2013, 923/2017 y 717/2019.
  2021-      ArgentinaDatos (api.argentinadatos.com/v1/feriados/{anio}).
"""
import os

import numpy as np
import pandas as pd

RUTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "data", "referencia", "feriados_nacionales.csv")
COLUMNAS = ["fecha", "tipo", "nombre", "fuente"]

_cache = {}


def cargar_feriados(ruta: str = RUTA) -> pd.DataFrame:
    if not os.path.exists(ruta):
        return pd.DataFrame(columns=COLUMNAS)
    return pd.read_csv(ruta, dtype=str, encoding="utf-8")


def fechas_feriado(ruta: str = RUTA) -> np.ndarray:
    """Fechas como datetime64[D], listas para np.busday_count(holidays=...).
    Cacheado por mtime del CSV."""
    mtime = os.path.getmtime(ruta) if os.path.exists(ruta) else None
    if _cache.get("clave") != (ruta, mtime):
        f = cargar_feriados(ruta)["fecha"]
        _cache.update(clave=(ruta, mtime), fechas=np.array(sorted(set(f)), dtype="datetime64[D]"))
    return _cache["fechas"]


def cobertura(ruta: str = RUTA) -> dict:
    """Primer y ultimo anio cargados: fuera de ese rango no se restan feriados."""
    f = cargar_feriados(ruta)["fecha"]
    if f.empty:
        return {"desde": None, "hasta": None, "feriados": 0}
    anios = f.str[:4].astype(int)
    return {"desde": int(anios.min()), "hasta": int(anios.max()), "feriados": int(len(f))}
