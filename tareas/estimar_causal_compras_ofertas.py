"""
tareas/estimar_causal_compras_ofertas.py
Corre causal/compras_ofertas.py y guarda data/causal/compras_ofertas.json.

  python -m tareas.estimar_causal_compras_ofertas --onc DIR
"""
import argparse
import json
import os
import sys

import pandas as pd

from causal import compras, compras_ofertas
from fuentes import onc_comprar
from tareas.estimar_causal import _redondear

MUESTRA = os.path.join("data", "referencia", "oferta_unica_organismos_100.csv")
SALIDA = os.path.join("data", "causal", "compras_ofertas.json")


def main(onc: str, salida: str = SALIDA) -> int:
    conv = onc_comprar.leer_convocatorias(os.path.join(onc, "convocatorias.csv"))
    adj = onc_comprar.leer_adjudicaciones(os.path.join(onc, "adjudicaciones.csv"))
    procesos, premios = compras.armar_base(conv, adj)
    ofertas = pd.read_csv(MUESTRA, dtype=str)
    r = _redondear(compras_ofertas.analizar(procesos, premios, ofertas))
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--onc", required=True)
    sys.exit(main(ap.parse_args().onc))
