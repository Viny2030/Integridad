"""
tareas/prediccion_oferta_unica.py
Pruebas 4 a 8 de docs/PREDICCION_OFERTA_UNICA_PREREGISTRO.md: anticipar la oferta
unica con datos (M0), con el texto del objeto (M1) y con el de los requisitos (M2).
Necesita scikit-learn (requirements-causal.txt). No cambia el sitio ni el IRI.

  python -m tareas.prediccion_oferta_unica --onc DIR --cache DIR_DE_HTML
"""
import argparse
import gzip
import json
import os
import re
import sys

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from fuentes import comprar_ofertas as co, onc_comprar

MUESTRA = os.path.join("data", "referencia", "oferta_unica_organismos_100.csv")
SALIDA = os.path.join("data", "referencia", "prediccion_oferta_unica.json")
C = 0.5
SEMILLA = 20261221
CORTE_TEMPORAL = 0.70
MINIMO_RUBRO = 30
DIFERENCIA_MINIMA = 0.02
AUC_MINIMO = (0.60, 0.55)
BASE = ["saf", "tipo", "rubro", "trimestre"]


def armar_datos(onc: str, cache: str) -> pd.DataFrame:
    co.DIR_RAW = cache
    m = pd.read_csv(MUESTRA, dtype=str)
    m = m[m["ofertas_confirmadas"].astype(float) >= 1].copy()
    conv = onc_comprar.leer_convocatorias(os.path.join(onc, "convocatorias.csv"))
    adj = onc_comprar.leer_adjudicaciones(os.path.join(onc, "adjudicaciones.csv"))
    rubro = adj.dropna(subset=["rubros"]).drop_duplicates("numero_procedimiento")
    rubro = rubro.assign(rubro=rubro["rubros"].str.split(";").str[0].str.strip())[["numero_procedimiento", "rubro"]]
    d = (m.merge(conv[["numero_procedimiento", "tipo_procedimiento", "fecha_apertura", "objeto", "monto_estimado"]],
                 on="numero_procedimiento", how="left").merge(rubro, on="numero_procedimiento", how="left"))
    d = d.rename(columns={"tipo_procedimiento_y": "tipo"}) if "tipo_procedimiento_y" in d else d.rename(columns={"tipo_procedimiento": "tipo"})
    d["unica"] = (d["ofertas_confirmadas"].astype(float) == 1).astype(int)
    d["objeto"] = d["objeto"].fillna("")
    d["rubro"] = d["rubro"].fillna("sin rubro")
    d["log_monto"] = np.log1p(pd.to_numeric(d["monto_estimado"], errors="coerce").fillna(0))
    d["trimestre"] = d["fecha_apertura"].dt.to_period("Q").astype(str)
    d["requisitos"] = [_requisitos(co._ruta(n)) for n in d["numero_procedimiento"]]
    d["solo_pliego"] = d["requisitos"].eq("")
    return d.dropna(subset=["fecha_apertura"]).sort_values("fecha_apertura").reset_index(drop=True)


def _requisitos(ruta: str) -> str:
    """Texto de los requisitos; vacio si solo remiten al pliego."""
    if not os.path.exists(ruta):
        return ""
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        t = co.parsear(f.read())["requisitos"]
    sin_pliego = re.sub(r"seg[uú]n pliego\.?", "", t, flags=re.I)
    return t if len(re.sub(r"\W+", "", sin_pliego)) > 40 else ""


def modelo(con_objeto: bool, con_requisitos: bool):
    partes = [("cat", OneHotEncoder(handle_unknown="ignore"), BASE), ("monto", StandardScaler(), ["log_monto"])]
    if con_objeto:
        partes.append(("objeto", TfidfVectorizer(ngram_range=(1, 2), min_df=5, sublinear_tf=True), "objeto"))
    if con_requisitos:
        partes.append(("req", TfidfVectorizer(ngram_range=(1, 2), min_df=5, sublinear_tf=True), "requisitos"))
    return make_pipeline(ColumnTransformer(partes), LogisticRegression(C=C, max_iter=3000))


MODELOS = {"M0": (False, False), "M1": (True, False), "M2": (True, True)}


def auc_ic(y, p, repeticiones=1000):
    azar = np.random.default_rng(SEMILLA)
    a = []
    for _ in range(repeticiones):
        i = azar.integers(0, len(y), len(y))
        if 0 < y[i].sum() < len(i):
            a.append(roc_auc_score(y[i], p[i]))
    return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]


def diferencia_ic(y, p, base, repeticiones=1000):
    azar = np.random.default_rng(SEMILLA)
    dif = []
    for _ in range(repeticiones):
        i = azar.integers(0, len(y), len(y))
        if 0 < y[i].sum() < len(i):
            dif.append(roc_auc_score(y[i], p[i]) - roc_auc_score(y[i], base[i]))
    return [float(np.percentile(dif, 2.5)), float(np.percentile(dif, 97.5))]


def validacion_cruzada(d: pd.DataFrame) -> dict:
    y = d["unica"].to_numpy()
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=SEMILLA)
    salida = {}
    for nombre, (o, r) in MODELOS.items():
        suma, veces = np.zeros(len(d)), np.zeros(len(d))
        for tr, te in cv.split(d, y):
            m = modelo(o, r).fit(d.iloc[tr], y[tr])
            suma[te] += m.predict_proba(d.iloc[te])[:, 1]
            veces[te] += 1
        salida[nombre] = suma / veces
    return salida


def dentro_de_rubro(d: pd.DataFrame, p: np.ndarray) -> dict:
    """AUC por rubro (con MINIMO_RUBRO procesos y las dos clases), ponderado."""
    aucs, pesos = [], []
    for _, g in d.assign(p=p).groupby("rubro"):
        if len(g) >= MINIMO_RUBRO and 0 < g["unica"].sum() < len(g):
            aucs.append(roc_auc_score(g["unica"], g["p"]))
            pesos.append(len(g))
    return {"rubros": len(aucs), "procesos": int(sum(pesos)), "auc": float(np.average(aucs, weights=pesos)) if aucs else None}


def prueba_temporal(d: pd.DataFrame) -> dict:
    corte = int(len(d) * CORTE_TEMPORAL)
    tr, te = d.iloc[:corte], d.iloc[corte:]
    y = te["unica"].to_numpy()
    p = {n: modelo(o, r).fit(tr, tr["unica"]).predict_proba(te)[:, 1] for n, (o, r) in MODELOS.items()}
    sal = {"entrenamiento": len(tr), "prueba": len(te), "hasta": str(tr["fecha_apertura"].iloc[-1].date()),
           "prueba_desde": str(te["fecha_apertura"].iloc[0].date()), "unica_en_prueba": float(y.mean())}
    for n in MODELOS:
        sal[n] = {"auc": float(roc_auc_score(y, p[n])), "ic95": auc_ic(y, p[n])}
        if n != "M0":
            sal[n]["diferencia_con_M0"] = float(sal[n]["auc"] - sal["M0"]["auc"])
            sal[n]["diferencia_ic95"] = diferencia_ic(y, p[n], p["M0"])
    # M2 solo donde hay texto de requisitos
    con_texto = (~te["solo_pliego"]).to_numpy()
    if 0 < y[con_texto].sum() < con_texto.sum():
        sal["solo_con_requisitos"] = {"n": int(con_texto.sum()),
                                      **{n: float(roc_auc_score(y[con_texto], p[n][con_texto])) for n in MODELOS}}
    return sal


def veredictos(t: dict) -> dict:
    m0 = t["M0"]
    r = {"se_anticipa_con_datos": bool(m0["auc"] >= AUC_MINIMO[0] and m0["ic95"][0] > AUC_MINIMO[1])}
    for n in ("M1", "M2"):
        r[f"{n}_mejora"] = bool(t[n]["diferencia_con_M0"] >= DIFERENCIA_MINIMA and t[n]["diferencia_ic95"][0] > 0)
    return r


def main(onc: str, cache: str, salida: str = SALIDA) -> int:
    d = armar_datos(onc, cache)
    r = {"procesos": len(d), "unica": float(d["unica"].mean()), "sin_requisitos_propios": float(d["solo_pliego"].mean()),
         "rubros": int(d["rubro"].nunique())}
    oof = validacion_cruzada(d)
    y = d["unica"].to_numpy()
    r["validacion_cruzada"] = {n: {"auc": float(roc_auc_score(y, p)), "ic95": auc_ic(y, p),
                                   "dentro_de_rubro": dentro_de_rubro(d, p)} for n, p in oof.items()}
    r["temporal"] = prueba_temporal(d)
    r["veredictos"] = veredictos(r["temporal"])
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--onc", required=True)
    ap.add_argument("--cache", required=True)
    a = ap.parse_args()
    sys.exit(main(a.onc, a.cache))
