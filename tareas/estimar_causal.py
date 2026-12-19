"""
tareas/estimar_causal.py
Corre el analisis causal de causal/compras.py y guarda el resultado en
data/causal/compras.json. No lo usa el sitio ni el indice.

  python -m tareas.estimar_causal
  python -m tareas.estimar_causal --onc DIR     # CSV de la ONC ya descargados
  python -m tareas.estimar_causal --sin-contratos
"""
import argparse
import json
import os
import sys
import time

from causal import compras
from fuentes import bcra_cambio, onc_comprar
from fuentes.contratos_api import obtener_contratos

SALIDA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "causal", "compras.json")


def _redondear(o):
    if isinstance(o, dict):
        return {k: _redondear(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_redondear(v) for v in o]
    if isinstance(o, float):
        return float(f"{o:.4g}")
    return o


def main(onc: str = None, con_contratos: bool = True, salida: str = SALIDA) -> int:
    if onc:
        conv = onc_comprar.leer_convocatorias(os.path.join(onc, "convocatorias.csv"))
        adj = onc_comprar.leer_adjudicaciones(os.path.join(onc, "adjudicaciones.csv"))
    else:
        conv, adj = onc_comprar.obtener_convocatorias(), onc_comprar.obtener_adjudicaciones()
    adj = bcra_cambio.convertir_a_pesos(adj, bcra_cambio.obtener_cotizaciones())
    inicio = time.time()
    resultado = {"dato_hasta": str(adj["fecha_adjudicacion"].max().date()), **compras.analizar(conv, adj)}
    if con_contratos:
        resultado["contratos"] = compras.estimable(obtener_contratos())
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(_redondear(resultado), f, ensure_ascii=False, indent=1)
    print(f"{time.time() - inicio:.0f} s -> {salida}")
    for h in ("H1_recurrente_24m", "H2_adjudicatarios"):
        r = resultado[h]
        print(h, "|", r["veredicto"], "| fallan:", r["fallan"], "|", _redondear(r["principal"]))
    print("H3_hhi |", _redondear(resultado["H3_hhi"]["por_punto_porcentual"]))
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--onc")
    p.add_argument("--sin-contratos", action="store_true")
    a = p.parse_args()
    sys.exit(main(a.onc, not a.sin_contratos))
