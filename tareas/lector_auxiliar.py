"""Lector auxiliar: llena la caché de páginas de COMPR.AR de la muestra por
organismo, en paralelo al lector principal (que saltea lo que ya está guardado).

    python -m tareas.lector_auxiliar fin    # recorre la muestra desde el final
    python -m tareas.lector_auxiliar mitad  # desde la mitad hacia adelante

Escribe cada página en un temporal y la renombra, así ningún otro lector ve un
archivo a medio escribir.
"""
import gzip
import os
import sys
import time

import pandas as pd

from fuentes import comprar_ofertas as co
from tareas import oferta_unica_organismos as t


def orden_de_lectura(numeros: list, modo: str) -> list:
    """'fin': de atrás para adelante; cualquier otro modo ('mitad'): de la mitad en adelante."""
    return numeros[::-1] if modo == "fin" else numeros[len(numeros) // 2:]


def guardar_pagina(html: str, ruta: str, modo: str) -> bool:
    """Escribe en un temporal y lo renombra. No pisa una página que otro lector guardó antes."""
    if os.path.exists(ruta):
        return False
    temporal = ruta + f".{modo}.tmp"
    with gzip.open(temporal, "wt", encoding="utf-8") as f:
        f.write(html)
    os.replace(temporal, ruta)
    return True


def leer(numeros: list, modo: str, pausa: float = None) -> int:
    """Baja y guarda las páginas que faltan; devuelve cuántas guardó."""
    pausa = co.PAUSA_SEGUNDOS if pausa is None else pausa
    sesion = vs = None
    hechos = 0
    for numero in orden_de_lectura(numeros, modo):
        if os.path.exists(co._ruta(numero)):
            continue
        try:
            if sesion is None:
                sesion, vs = co.nueva_sesion()
            html = co.bajar_html(sesion, vs, numero)
        except Exception as e:  # el principal lo reintenta si falta
            print(f"{numero}: {type(e).__name__}", flush=True)
            html = None
        if html and guardar_pagina(html, co._ruta(numero), modo):
            hechos += 1
            if hechos % 25 == 0:
                print(f"[{modo}] {hechos} guardados", flush=True)
        time.sleep(pausa)
    print(f"[{modo}] terminado: {hechos} guardados", flush=True)
    return hechos


def main(argv: list) -> int:
    modo = argv[0]
    por_organismo = int(argv[1]) if len(argv) > 1 else t.POR_ORGANISMO
    adj = pd.read_csv(t.RUTA_ADJ, sep=";", encoding="utf-8-sig", dtype=str)
    numeros = t.sortear(t.elegibles(t.procesos_iri(adj)), por_organismo)["Número Procedimiento"].tolist()
    leer(numeros, modo)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
