"""Lector auxiliar: llena la caché de páginas de COMPR.AR de la muestra por
organismo, en paralelo al lector principal (que saltea lo que ya está guardado).

    python lector_auxiliar.py fin    # recorre la muestra desde el final
    python lector_auxiliar.py mitad  # desde la mitad hacia adelante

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

modo = sys.argv[1]
por_organismo = int(sys.argv[2]) if len(sys.argv) > 2 else t.POR_ORGANISMO
adj = pd.read_csv(t.RUTA_ADJ, sep=";", encoding="utf-8-sig", dtype=str)
numeros = t.sortear(t.elegibles(t.procesos_iri(adj)), por_organismo)["Número Procedimiento"].tolist()
orden = numeros[::-1] if modo == "fin" else numeros[len(numeros) // 2:]

sesion = vs = None
hechos = 0
for numero in orden:
    if os.path.exists(co._ruta(numero)):
        continue
    try:
        if sesion is None:
            sesion, vs = co.nueva_sesion()
        html = co.bajar_html(sesion, vs, numero)
    except Exception as e:  # el principal lo reintenta si falta
        print(f"{numero}: {type(e).__name__}", flush=True)
        html = None
    if html and not os.path.exists(co._ruta(numero)):
        temporal = co._ruta(numero) + f".{modo}.tmp"
        with gzip.open(temporal, "wt", encoding="utf-8") as f:
            f.write(html)
        os.replace(temporal, co._ruta(numero))
        hechos += 1
        if hechos % 25 == 0:
            print(f"[{modo}] {hechos} guardados", flush=True)
    time.sleep(co.PAUSA_SEGUNDOS)
print(f"[{modo}] terminado: {hechos} guardados", flush=True)
