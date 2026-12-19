"""
tareas/estimar_causal_decla.py
Corre causal/puerta_giratoria.py y guarda data/causal/puerta_giratoria.json.
No lo usa el sitio ni el indice, y no escribe nada en decla.

  python -m tareas.estimar_causal_decla
  python -m tareas.estimar_causal_decla --onc DIR --pasos ARCHIVO.csv
"""
import argparse
import json
import os
import sys

from causal import compras, puerta_giratoria
from fuentes import onc_comprar
from tareas.estimar_causal import SALIDA as SALIDA_COMPRAS, _redondear

SALIDA = os.path.join(os.path.dirname(SALIDA_COMPRAS), "puerta_giratoria.json")


def main(onc: str = None, pasos: str = None, salida: str = SALIDA) -> int:
    if onc:
        conv = onc_comprar.leer_convocatorias(os.path.join(onc, "convocatorias.csv"))
        adj = onc_comprar.leer_adjudicaciones(os.path.join(onc, "adjudicaciones.csv"))
    else:
        conv, adj = onc_comprar.obtener_convocatorias(), onc_comprar.obtener_adjudicaciones()
    procesos, _ = compras.armar_base(conv, adj)
    r = puerta_giratoria.analizar(puerta_giratoria.leer_pasos(pasos or puerta_giratoria.URL_PASOS), conv, procesos, adj)
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(_redondear(r), f, ensure_ascii=False, indent=1)
    print("pasos:", r["pasos"], "| panel:", r["panel"])
    for h in puerta_giratoria.HIPOTESIS:
        for y in puerta_giratoria.RESULTADOS:
            print(f"{h}_{y}", _redondear({k: v for k, v in r[f'{h}_{y}'].items() if k != "cumple"}))
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--onc")
    p.add_argument("--pasos")
    a = p.parse_args()
    sys.exit(main(a.onc, a.pasos))
