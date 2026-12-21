"""
tareas/oferta_unica_organismos.py
Oferta única por organismo (SAF) y su relación con el componente de compras del
IRI (R_C, % de directas). Diseño: docs/OFERTA_UNICA_ORGANISMOS_PREREGISTRO.md

    python -m tareas.oferta_unica_organismos            # sortea, lee y analiza
    python -m tareas.oferta_unica_organismos --analizar # solo analiza lo leído

Deja data/referencia/oferta_unica_organismos.csv (un proceso por fila) y
data/referencia/oferta_unica_organismos.json (resultados por organismo).
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

from fuentes import comprar_ofertas
from tareas.muestra_ofertas import wilson

SEMILLA = 20261221
POR_ORGANISMO = 30
MINIMO_IRI = 20          # COMPRAR_MIN_PROC de monitor/connector.py
EJERCICIOS = 2           # COMPRAR_EJERCICIOS
FRANJAS = (30, 60)
_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_ADJ = os.path.join(_RAIZ, "data", "raw", "onc", "adjudicaciones.csv")
_DIR = os.path.join(_RAIZ, "data", "referencia")
RUTA_CSV = os.path.join(_DIR, "oferta_unica_organismos.csv")
RUTA_JSON = os.path.join(_DIR, "oferta_unica_organismos.json")


def rutas(por_organismo: int) -> tuple:
    """Salidas de una corrida: las de 30 conservan su nombre original."""
    if por_organismo == 30:
        return RUTA_CSV, RUTA_JSON
    base = os.path.join(_DIR, f"oferta_unica_organismos_{por_organismo}")
    return base + ".csv", base + ".json"


def procesos_iri(adj: pd.DataFrame) -> pd.DataFrame:
    """Un proceso por fila, con el SAF y la directa, igual que connector.py."""
    d = adj.copy()
    d["Ejercicio"] = pd.to_numeric(d["Ejercicio"], errors="coerce")
    ejercicios = sorted(d["Ejercicio"].dropna().unique())[-EJERCICIOS:]
    d = d[d["Ejercicio"].isin(ejercicios)]
    org = d["Descripcion SAF"].astype(str).str.strip()
    d = d.assign(saf=org.str.extract(r"^(\d+)\s*-", expand=False).fillna(org), organismo=org)
    p = d.drop_duplicates("Número Procedimiento").copy()
    p["directa"] = p["Tipo de Procedimiento"].astype(str).str.upper().str.contains("DIRECT")
    tamanio = p.groupby("saf")["Número Procedimiento"].transform("size")
    return p[tamanio >= MINIMO_IRI]


def r_c(p: pd.DataFrame) -> pd.Series:
    return (p.groupby("saf")["directa"].mean() * 100).round(1)


def elegibles(p: pd.DataFrame) -> pd.DataFrame:
    simple = p["Apartado Directa"].fillna("").str.contains("Adjudicaci[oó]n Simple", case=False, regex=True)
    return p[~simple & (p["Tipo de Operación"] == "Proceso de Compra")]


def sortear(e: pd.DataFrame, por_organismo: int = POR_ORGANISMO) -> pd.DataFrame:
    """Hasta por_organismo por SAF: orden al azar y los primeros de cada uno.
    Con el mismo orden, la muestra de 100 contiene a la de 30."""
    mezcla = e.sort_values("Número Procedimiento").sample(frac=1, random_state=SEMILLA)
    return mezcla.groupby("saf").head(por_organismo).reset_index(drop=True)


def ajustar(k: np.ndarray, n: np.ndarray) -> tuple:
    """Beta-binomial por método de momentos: (alfa, beta) del prior comun."""
    p = k / n
    media = k.sum() / n.sum()
    var = np.average((p - media) ** 2, weights=n)
    var_binomial = media * (1 - media) * np.mean(1 / n)
    var_entre = max(var - var_binomial, 1e-6)
    fuerza = max(media * (1 - media) / var_entre - 1, 1.0)
    return media * fuerza, (1 - media) * fuerza


def franja(v: float) -> str:
    return "baja" if v < FRANJAS[0] else ("media" if v < FRANJAS[1] else "alta")


def spearman_ic(x, y, repeticiones=2000, semilla=SEMILLA):
    x, y = np.asarray(x), np.asarray(y)
    rho = pd.Series(x).rank().corr(pd.Series(y).rank())
    azar, vals = np.random.default_rng(semilla), []
    for _ in range(repeticiones):
        i = azar.integers(0, len(x), len(x))
        vals.append(pd.Series(x[i]).rank().corr(pd.Series(y[i]).rank()))
    return float(rho), [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


def analizar(m: pd.DataFrame, rc: pd.Series, nombres: pd.Series) -> dict:
    c = m[m["ofertas_confirmadas"] >= 1]
    g = c.groupby("saf").agg(procesos=("ofertas_confirmadas", "size"),
                             una_sola=("ofertas_confirmadas", lambda s: int((s == 1).sum())))
    alfa, beta = ajustar(g["una_sola"].to_numpy(float), g["procesos"].to_numpy(float))
    g["parte"] = g["una_sola"] / g["procesos"]
    g["ajustada"] = (g["una_sola"] + alfa) / (g["procesos"] + alfa + beta)
    g["r_c"] = rc.reindex(g.index)
    g["organismo"] = nombres.reindex(g.index)
    pocos = g[g["procesos"] < 15]
    s = g[g["procesos"] >= 15].copy()
    rho, ic = spearman_ic(s["ajustada"], s["r_c"])
    s["franja_rc"] = s["r_c"].map(franja)
    s["franja_ou"] = (100 * s["ajustada"]).map(franja)
    top_ou = set(s.nlargest(10, "ajustada").index)
    top_rc = set(s.nlargest(10, "r_c").index)
    filas = []
    for saf, r in g.sort_values("ajustada", ascending=False).iterrows():
        li, ls = wilson(int(r["una_sola"]), int(r["procesos"]))
        filas.append({"saf": saf, "organismo": r["organismo"], "procesos_con_ofertas": int(r["procesos"]),
                      "una_sola": int(r["una_sola"]), "parte": round(float(r["parte"]), 3),
                      "ic95": [round(li, 3), round(ls, 3)], "ajustada": round(float(r["ajustada"]), 3),
                      "r_c": None if pd.isna(r["r_c"]) else float(r["r_c"]),
                      "pocos_procesos": bool(r["procesos"] < 15)})
    leidos = m[m["ofertas_confirmadas"].notna()]
    return {
        "lectura": {"pedidos": len(m), "con_dato": len(leidos), "estados": m["estado"].value_counts().to_dict()},
        "organismos": len(g), "organismos_comparados": len(s), "organismos_pocos_procesos": len(pocos),
        "oferta_unica_total": round(float(c["ofertas_confirmadas"].eq(1).mean()), 3),
        "prior": {"alfa": round(alfa, 2), "beta": round(beta, 2)},
        "spearman": {"rho": round(rho, 3), "ic95": [round(x, 3) for x in ic]},
        "cambian_de_franja": int((s["franja_rc"] != s["franja_ou"]).sum()),
        "franjas": {"r_c": s["franja_rc"].value_counts().to_dict(), "oferta_unica": s["franja_ou"].value_counts().to_dict()},
        "top10_en_comun": len(top_ou & top_rc),
        "por_organismo": filas,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--analizar", action="store_true", help="no consulta COMPR.AR")
    ap.add_argument("--por-organismo", type=int, default=POR_ORGANISMO)
    args = ap.parse_args(argv)
    ruta_csv, ruta_json = rutas(args.por_organismo)
    adj = pd.read_csv(RUTA_ADJ, sep=";", encoding="utf-8-sig", dtype=str)
    p = procesos_iri(adj)
    nombres = p.groupby("saf")["organismo"].agg(lambda x: x.value_counts().index[0])
    if not args.analizar:
        mu = sortear(elegibles(p), args.por_organismo)
        leido = pd.DataFrame(comprar_ofertas.leer_ofertas(mu["Número Procedimiento"].tolist()))
        mu = mu.rename(columns={"Número Procedimiento": "numero_procedimiento",
                                "Tipo de Procedimiento": "tipo_procedimiento"})
        mu = mu.merge(leido, on="numero_procedimiento")
        mu[["numero_procedimiento", "saf", "tipo_procedimiento", "estado", "participantes",
            "ofertas_confirmadas"]].to_csv(ruta_csv, index=False)
    m = pd.read_csv(ruta_csv, dtype={"saf": str})
    res = {"semilla": SEMILLA, "por_organismo_max": args.por_organismo, **analizar(m, r_c(p), nombres)}
    with open(ruta_json, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=lambda o: o.item())
    resumen = {k: v for k, v in res.items() if k != "por_organismo"}
    print(json.dumps(resumen, ensure_ascii=False, indent=1, default=lambda o: o.item()))


if __name__ == "__main__":
    main()
