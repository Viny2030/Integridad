"""
tareas/actualizar_feriados.py
Actualiza data/referencia/feriados_nacionales.csv con los feriados de
ArgentinaDatos (https://api.argentinadatos.com/v1/feriados/{anio}) desde
2021 hasta el anio siguiente al actual. Correrlo cuando se publiquen los
puentes del anio que viene (por ley, al menos 50 dias antes de que termine
el anio) o ante un feriado nuevo por decreto.

Las filas anteriores a 2021 no se tocan: ArgentinaDatos no tiene esos anios
(404) y vienen de otra fuente (ver fuentes/feriados.py). Un anio que la API no
devuelve se conserva como estaba.

    python -m tareas.actualizar_feriados
"""
from datetime import date

import pandas as pd
import requests

from fuentes.feriados import RUTA, COLUMNAS, cargar_feriados

API_URL = "https://api.argentinadatos.com/v1/feriados"
PRIMER_ANIO_API = 2021
FUENTE = "ArgentinaDatos (api.argentinadatos.com)"


def descargar_anio(anio: int, timeout: int = 30) -> list:
    """Filas [fecha, tipo, nombre, fuente]; [] si la API no tiene ese anio."""
    resp = requests.get(f"{API_URL}/{anio}", timeout=timeout)
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    return [[f["fecha"], f["tipo"], f["nombre"], FUENTE] for f in resp.json()]


def actualizar(ruta: str = RUTA, hasta: int = None) -> pd.DataFrame:
    hasta = hasta or date.today().year + 1
    actual = cargar_feriados(ruta)
    partes = [actual]
    for anio in range(PRIMER_ANIO_API, hasta + 1):
        filas = descargar_anio(anio)
        if not filas:
            print(f"{anio}: sin datos en la API, se conserva lo que habia")
            continue
        partes[0] = partes[0][~partes[0]["fecha"].str.startswith(str(anio))]
        partes.append(pd.DataFrame(filas, columns=COLUMNAS))
        print(f"{anio}: {len(filas)} feriados")
    out = pd.concat(partes, ignore_index=True).drop_duplicates("fecha").sort_values("fecha")
    out[COLUMNAS].to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    return out


if __name__ == "__main__":
    actualizar()
