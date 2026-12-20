"""
tareas/muestra_ofertas.py
Lee las ofertas de una muestra de procesos de COMPR.AR y mide si las alertas
actuales coinciden con los que recibieron una sola. Diseno escrito antes de ver
resultados: docs/OFERTA_UNICA_PREREGISTRO.md

    python -m tareas.muestra_ofertas            # sortea (si falta), lee y analiza
    python -m tareas.muestra_ofertas --analizar # solo analiza lo ya leido

Deja data/referencia/ofertas_muestra.csv (un proceso por fila) y
data/referencia/ofertas_muestra.json (resultados).
"""
import argparse
import json
import math
import os

import pandas as pd

from causal import compras
from fuentes import comprar_ofertas, onc_comprar

SEMILLA = 20261220
DESDE, HASTA = "2024-09-01", "2026-06-30"
MODULO = 40_000  # Dec. 666/2024
TOPES = {"compulsa": 1_000 * MODULO, "privada": 5_000 * MODULO}
COMPULSA_POR_MONTO = "Apartado 1: Compulsa Abreviada Por Monto"
BASE_POR_TIPO, BAJO_TOPE_POR_TIPO = 50, 25
_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "referencia")
RUTA_CSV = os.path.join(_DIR, "ofertas_muestra.csv")
RUTA_JSON = os.path.join(_DIR, "ofertas_muestra.json")
Z = 1.959964


def marco(conv: pd.DataFrame) -> pd.DataFrame:
    """Procesos elegibles, con su procedimiento y si estan justo bajo el tope."""
    d = conv[(conv["tipo_operacion"] == "Proceso de Compra")
             & (conv["fecha_apertura"] >= DESDE) & (conv["fecha_apertura"] < pd.Timestamp(HASTA) + pd.Timedelta(days=1))]
    d = d.drop_duplicates("numero_procedimiento").copy()
    d["procedimiento"] = d["tipo_procedimiento"].map({"Licitacion Privada": "privada", "Licitacion Pública": "publica"})
    d.loc[d["apartado_directa"].fillna("").str.strip() == COMPULSA_POR_MONTO, "procedimiento"] = "compulsa"
    d = d[d["procedimiento"].notna()]
    parte = d["monto_estimado"] / d["procedimiento"].map(TOPES)
    d["bajo_tope"] = parte.between(0.9, 1.0)
    return d


def sortear(d: pd.DataFrame, excluir=()) -> pd.DataFrame:
    d = d[~d["numero_procedimiento"].isin(set(excluir))].sort_values("numero_procedimiento")
    base = pd.concat([d[d["procedimiento"] == p].sample(BASE_POR_TIPO, random_state=SEMILLA)
                      for p in ("compulsa", "privada", "publica")]).assign(grupo="base")
    resto = d[d["bajo_tope"] & ~d["numero_procedimiento"].isin(base["numero_procedimiento"])]
    extra = pd.concat([resto[resto["procedimiento"] == p].sample(BAJO_TOPE_POR_TIPO, random_state=SEMILLA)
                       for p in TOPES]).assign(grupo="bajo_tope")
    return pd.concat([base, extra], ignore_index=True)


# ── Estadistica ──────────────────────────────────────────────────────────────
def wilson(k: int, n: int) -> tuple:
    if not n:
        return (None, None)
    p, z2 = k / n, Z * Z
    centro = (p + z2 / (2 * n)) / (1 + z2 / n)
    medio = Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return (max(0.0, centro - medio), min(1.0, centro + medio))


def fisher(a: int, b: int, c: int, d: int) -> float:
    """p bilateral de la tabla [[a, b], [c, d]]."""
    n, f1, c1 = a + b + c + d, a + b, a + c
    def prob(x):
        return math.comb(f1, x) * math.comb(n - f1, c1 - x) / math.comb(n, c1)
    p0 = prob(a)
    return min(1.0, sum(p for x in range(max(0, c1 - (n - f1)), min(f1, c1) + 1)
                        if (p := prob(x)) <= p0 * (1 + 1e-9)))


def proporcion(serie: pd.Series) -> dict:
    k, n = int(serie.sum()), int(len(serie))
    li, ls = wilson(k, n)
    return {"una_sola": k, "procesos": n, "parte": k / n if n else None, "ic95": [li, ls]}


def comparar(con: pd.Series, sin: pd.Series) -> dict:
    """Diferencia con - sin, IC de Newcombe (hibrido de Wilson)."""
    a, b = proporcion(con), proporcion(sin)
    if not a["procesos"] or not b["procesos"]:
        return {"con_alerta": a, "sin_alerta": b, "diferencia": None, "ic95": None, "p_fisher": None, "coincide": None}
    dif = a["parte"] - b["parte"]
    li = dif - math.hypot(a["parte"] - a["ic95"][0], b["ic95"][1] - b["parte"])
    ls = dif + math.hypot(a["ic95"][1] - a["parte"], b["parte"] - b["ic95"][0])
    return {"con_alerta": a, "sin_alerta": b, "diferencia": dif, "ic95": [li, ls],
            "p_fisher": fisher(a["una_sola"], a["procesos"] - a["una_sola"],
                               b["una_sola"], b["procesos"] - b["una_sola"]),
            "coincide": li > 0}


def analizar(m: pd.DataFrame, poblacion: dict) -> dict:
    leidos = m[m["ofertas_confirmadas"].notna()]
    c = leidos[leidos["ofertas_confirmadas"] >= 1].copy()
    c["una"] = c["ofertas_confirmadas"] == 1
    base, total = c[c["grupo"] == "base"], sum(poblacion.values())
    por_tipo = {p: proporcion(base.loc[base["procedimiento"] == p, "una"]) for p in poblacion}
    lb = leidos[leidos["grupo"] == "base"]
    # peso de cada procedimiento: cuantos procesos suyos reciben al menos una oferta
    pesos = {p: n * float((lb.loc[lb["procedimiento"] == p, "ofertas_confirmadas"] >= 1).mean())
             for p, n in poblacion.items()}
    rep = c[c["grupo"].eq("base") & c["recurrente_24m"].notna()]
    r = rep["recurrente_24m"].astype(bool)
    return {
        "lectura": {"pedidos": len(m), "con_dato": len(leidos), "estados": m["estado"].value_counts().to_dict()},
        "poblacion": poblacion,
        "sin_ofertas": {p: {"procesos": int((lb["procedimiento"] == p).sum()),
                            "sin_ofertas": int(((lb["procedimiento"] == p) & (lb["ofertas_confirmadas"] == 0)).sum())}
                        for p in poblacion},
        "mediana_ofertas": base.groupby("procedimiento")["ofertas_confirmadas"].median().to_dict(),
        "oferta_unica": por_tipo,
        "oferta_unica_ponderada": sum(pesos[p] * por_tipo[p]["parte"] for p in poblacion) / sum(pesos.values()),
        "parte_del_marco_por_procedimiento": {p: n / total for p, n in poblacion.items()},
        "alertas": {
            "contratacion_directa": comparar(base.loc[base["procedimiento"] == "compulsa", "una"],
                                             base.loc[base["procedimiento"] != "compulsa", "una"]),
            "proveedor_repetido": comparar(rep.loc[r, "una"], rep.loc[~r, "una"]),
            **{f"bajo_el_tope_{p}": comparar(c.loc[(c["procedimiento"] == p) & c["bajo_tope"], "una"],
                                             c.loc[(c["procedimiento"] == p) & ~c["bajo_tope"], "una"])
               for p in TOPES},
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--analizar", action="store_true", help="no consulta COMPR.AR")
    ap.add_argument("--excluir", nargs="*", default=[], help="procesos del piloto")
    args = ap.parse_args(argv)
    conv, adj = onc_comprar.obtener_convocatorias(), onc_comprar.obtener_adjudicaciones()
    d = marco(conv)
    if not args.analizar:
        m = sortear(d, args.excluir)
        leido = pd.DataFrame(comprar_ofertas.leer_ofertas(m["numero_procedimiento"].tolist()))
        procesos, _ = compras.armar_base(conv, adj)
        m = m.merge(leido, on="numero_procedimiento").merge(
            procesos[["numero_procedimiento", "recurrente_24m"]], on="numero_procedimiento", how="left")
        m[["numero_procedimiento", "grupo", "procedimiento", "saf", "fecha_apertura", "monto_estimado", "bajo_tope",
           "recurrente_24m", "estado", "participantes", "ofertas_confirmadas"]].to_csv(RUTA_CSV, index=False)
    m = pd.read_csv(RUTA_CSV)
    res = {"periodo": [DESDE, HASTA], "semilla": SEMILLA, "modulo": MODULO,
           **analizar(m, d["procedimiento"].value_counts().to_dict())}
    with open(RUTA_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=lambda o: o.item())
    print(json.dumps(res, ensure_ascii=False, indent=1, default=lambda o: o.item()))


if __name__ == "__main__":
    main()
