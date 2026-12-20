"""
tareas/estimar_causal_ampliacion.py
Corre causal/ampliacion.py y guarda data/causal/compras_ampliacion.json.

  pip install -r requirements-causal.txt
  python -m tareas.estimar_causal_ampliacion --onc DIR     # CSV de la ONC ya descargados
"""
import argparse
import json
import os
import sys
import time

from causal import ampliacion, compras
from causal.estimacion import efecto_estratos
from fuentes import onc_comprar
from tareas.estimar_causal import _redondear

SALIDA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "causal",
                      "compras_ampliacion.json")
RESULTADOS = {"H1_recurrente_24m": "recurrente_24m", "H2_adjudicatarios": "adjudicatarios"}


def main(onc: str, salida: str = SALIDA) -> int:
    from fuentes import bcra_cambio
    conv = onc_comprar.leer_convocatorias(os.path.join(onc, "convocatorias.csv"))
    adj = onc_comprar.leer_adjudicaciones(os.path.join(onc, "adjudicaciones.csv"))
    adj = bcra_cambio.convertir_a_pesos(adj, bcra_cambio.obtener_cotizaciones())
    m = ampliacion.preparar(compras.muestra(*compras.armar_base(conv, adj)))
    inicio = time.time()
    r = {"dato_hasta": str(adj["fecha_adjudicacion"].max().date()), "grafo": ampliacion.probar_grafo(m)}
    print("grafo", f"{time.time() - inicio:.0f} s", flush=True)
    for h, y in RESULTADOS.items():
        principal = efecto_estratos(m, y, "compulsa", "estrato", "comprador")
        r[h] = {"principal": principal, "por_grupo": ampliacion.analizar_grupos(m, y), "dml": ampliacion.dml(m, y)}
        r[h]["dml"]["coincide"] = ampliacion.coincide(principal["ic95"], r[h]["dml"]["ic95"])
        print(h, f"{time.time() - inicio:.0f} s", flush=True)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(_redondear(r), f, ensure_ascii=False, indent=1)
    print("->", salida)
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--onc", required=True)
    sys.exit(main(p.parse_args().onc))
