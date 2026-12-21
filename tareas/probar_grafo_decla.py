"""
tareas/probar_grafo_decla.py
Prueba contra los datos las independencias que predice el grafo de la puerta
giratoria. Reglas: docs/CAUSAL_DECLA_GRAFO_PREREGISTRO.md. No cambia ningun veredicto.

  python -m tareas.probar_grafo_decla --onc ../Integridad/data/raw/onc
"""
import argparse
import json
import os
import sys
from itertools import combinations

import numpy as np

from causal import compras, dag, puerta_giratoria as pg
from causal.ampliacion import P_MAXIMO, R2_MINIMO, SEMILLA, r2_parcial
from causal.estimacion import _codigos
from fuentes import onc_comprar

SALIDA = os.path.join("data", "causal", "puerta_giratoria_grafo.json")
COLUMNA = {"organismo": "nro_saf", "periodo": "semestre", "sector": "sector"}
OBSERVADAS = [n for n, (o, _) in pg.NODOS.items() if o]


def predicciones() -> list:
    a = list(pg.ARISTAS)
    return [(x, y, z) for x, y in combinations(OBSERVADAS, 2)
            for k in range(len(OBSERVADAS) - 1) for z in combinations([c for c in OBSERVADAS if c not in (x, y)], k)
            if dag.d_separados(a, x, y, list(z))]


def probar(d, x: str, repeticiones: int = 1000) -> dict:
    """via (no_abierto) contra X, dado paso: permuta X dentro de cada nivel de paso."""
    d = d.dropna(subset=["no_abierto", COLUMNA[x]])
    e = _codigos(d["paso"].astype(str))
    orden = np.argsort(e, kind="stable")
    e, y = e[orden], d["no_abierto"].to_numpy(float)[orden][:, None]
    cat = _codigos(d[COLUMNA[x]].astype(str))[orden]
    unos = np.eye(cat.max() + 1)
    obs = r2_parcial(y, unos[cat], e)
    azar = np.random.default_rng(SEMILLA)
    nulos = [r2_parcial(y, unos[cat[np.lexsort((azar.random(len(e)), e))]], e) for _ in range(repeticiones)]
    p = float((1 + (np.array(nulos) >= obs).sum()) / (1 + repeticiones))
    return {"variables": ["via", x], "dado": ["paso"], "n": len(d), "niveles": int(cat.max() + 1), "r2": obs, "p": p,
            "contradicho": bool(p < P_MAXIMO and obs >= R2_MINIMO)}


def main(onc: str = None, pasos: str = None, salida: str = SALIDA) -> int:
    if onc:
        conv = onc_comprar.leer_convocatorias(os.path.join(onc, "convocatorias.csv"))
        adj = onc_comprar.leer_adjudicaciones(os.path.join(onc, "adjudicaciones.csv"))
    else:
        conv, adj = onc_comprar.obtener_convocatorias(), onc_comprar.obtener_adjudicaciones()
    procesos, _ = compras.armar_base(conv, adj)
    prep, _ = pg.preparar_pasos(pg.leer_pasos(pasos or pg.URL_PASOS), conv)
    panel = pg.armar_panel(procesos, adj)
    primero = prep.groupby(prep["nro_saf"] + "|" + prep["sector"])["semestre"].min()
    panel["paso"] = (panel["semestre"] >= panel["par"].map(primero)).astype(int)

    todas = predicciones()
    de_diseno = [p for p in todas if "via" not in p[:2]]
    con_via = [p for p in todas if "via" in p[:2]]
    a, latentes = list(pg.ARISTAS), [n for n, (o, _) in pg.NODOS.items() if not o]
    antes = dag.confusores_abiertos(a, "paso", "favor", pg.AJUSTE, latentes)
    pruebas = []
    for x in COLUMNA:
        r = probar(panel, x)
        if r["contradicho"]:
            opciones = [f for f in (("via", x), (x, "via")) if dag.es_aciclico(a + [f])]
            r["cambia_los_confusores_abiertos"] = any(
                dag.confusores_abiertos(a + [f], "paso", "favor", pg.AJUSTE, latentes) != antes for f in opciones)
        pruebas.append(r)
    r = {"predicciones": len(todas), "no_probables_por_diseno": len(de_diseno), "con_via": len(con_via),
         "pruebas": pruebas, "contradichas": sum(p["contradicho"] for p in pruebas)}
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1, default=float)
    print(json.dumps(r, ensure_ascii=False, indent=1, default=float))
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--onc")
    p.add_argument("--pasos")
    a = p.parse_args()
    sys.exit(main(a.onc, a.pasos))
