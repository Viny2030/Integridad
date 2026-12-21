"""
tareas/prediccion_embeddings.py
Reglas de docs/PREDICCION_EMBEDDINGS_PREREGISTRO.md: ¿los embeddings de texto anticipan la
oferta única mejor que TF-IDF? Mismos datos y misma partición que prediccion_oferta_unica.
Necesita scikit-learn y sentence-transformers. No cambia el sitio ni el IRI.

  python -m tareas.prediccion_embeddings --onc DIR --cache DIR_DE_HTML
"""
import argparse
import json
import os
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

from tareas import prediccion_oferta_unica as pu

SALIDA = os.path.join("data", "referencia", "prediccion_embeddings.json")
MODELO_EMB = "paraphrase-multilingual-MiniLM-L12-v2"
MAX_TOKENS_REQUISITOS = 256
C = pu.C
C_SENSIBILIDAD = (0.05, 5.0)
DIFERENCIA_MINIMA = pu.DIFERENCIA_MINIMA

# nombre: (tfidf_objeto, tfidf_requisitos, emb_objeto, emb_requisitos)
MODELOS = {"M0": (0, 0, 0, 0), "M1": (1, 0, 0, 0), "M2": (1, 1, 0, 0),
           "E1": (0, 0, 1, 0), "E2": (0, 0, 1, 1), "E3": (1, 0, 1, 0)}


def embeber(textos, max_tokens: int) -> np.ndarray:
    """Embeddings normalizados a norma 1; los textos vacíos reciben el vector cero."""
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(MODELO_EMB)
    m.max_seq_length = max_tokens
    textos = [t if isinstance(t, str) else "" for t in textos]
    llenos = [i for i, t in enumerate(textos) if t.strip()]
    v = np.zeros((len(textos), m.get_embedding_dimension()), dtype=np.float32)
    if llenos:
        v[llenos] = m.encode([textos[i] for i in llenos], batch_size=64, normalize_embeddings=True,
                             show_progress_bar=False)
    return v


def agregar_embeddings(d: pd.DataFrame) -> tuple:
    eo, er = embeber(d["objeto"], 128), embeber(d["requisitos"], MAX_TOKENS_REQUISITOS)
    cols_o = [f"eo{i}" for i in range(eo.shape[1])]
    cols_r = [f"er{i}" for i in range(er.shape[1])]
    d = pd.concat([d, pd.DataFrame(eo, columns=cols_o, index=d.index), pd.DataFrame(er, columns=cols_r, index=d.index)], axis=1)
    return d, cols_o, cols_r


def modelo(spec, cols_o, cols_r, c=C):
    to, tr, eo, er = spec
    partes = [("cat", OneHotEncoder(handle_unknown="ignore"), pu.BASE), ("monto", StandardScaler(), ["log_monto"])]
    if to:
        partes.append(("objeto", TfidfVectorizer(ngram_range=(1, 2), min_df=5, sublinear_tf=True), "objeto"))
    if tr:
        partes.append(("req", TfidfVectorizer(ngram_range=(1, 2), min_df=5, sublinear_tf=True), "requisitos"))
    if eo:
        partes.append(("emb_objeto", "passthrough", cols_o))
    if er:
        partes.append(("emb_req", "passthrough", cols_r))
    return make_pipeline(ColumnTransformer(partes), LogisticRegression(C=c, max_iter=3000))


def validacion_cruzada(d, cols_o, cols_r):
    y = d["unica"].to_numpy()
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=pu.SEMILLA)
    salida = {}
    for nombre, spec in MODELOS.items():
        suma, veces = np.zeros(len(d)), np.zeros(len(d))
        for tr, te in cv.split(d, y):
            m = modelo(spec, cols_o, cols_r).fit(d.iloc[tr], y[tr])
            suma[te] += m.predict_proba(d.iloc[te])[:, 1]
            veces[te] += 1
        salida[nombre] = suma / veces
    return salida


def prueba_temporal(d, cols_o, cols_r) -> dict:
    corte = int(len(d) * pu.CORTE_TEMPORAL)
    tr, te = d.iloc[:corte], d.iloc[corte:]
    y = te["unica"].to_numpy()
    p = {n: modelo(s, cols_o, cols_r).fit(tr, tr["unica"]).predict_proba(te)[:, 1] for n, s in MODELOS.items()}
    sens = {f"E1_C{c}": modelo(MODELOS["E1"], cols_o, cols_r, c).fit(tr, tr["unica"]).predict_proba(te)[:, 1]
            for c in C_SENSIBILIDAD}
    sal = {"entrenamiento": len(tr), "prueba": len(te), "unica_en_prueba": float(y.mean())}
    for n, q in {**p, **sens}.items():
        sal[n] = {"auc": float(roc_auc_score(y, q)), "ic95": pu.auc_ic(y, q)}
    for n, base in (("E1", "M1"), ("E2", "E1"), ("E3", "M1"), ("E1", "M0"), ("M1", "M0")):
        sal[f"{n}_menos_{base}"] = {"diferencia": float(sal[n]["auc"] - sal[base]["auc"]),
                                    "ic95": pu.diferencia_ic(y, p[n], p[base])}
    for n in sens:
        sal[f"{n}_menos_M1"] = {"diferencia": float(sal[n]["auc"] - sal["M1"]["auc"]),
                                "ic95": pu.diferencia_ic(y, sens[n], p["M1"])}
    return sal


def veredictos(t: dict) -> dict:
    def mejora(k):
        return bool(t[k]["diferencia"] >= DIFERENCIA_MINIMA and t[k]["ic95"][0] > 0)

    e1 = t["E1_menos_M1"]
    return {"embeddings_mejoran_al_tfidf": mejora("E1_menos_M1"),
            "embeddings_empeoran": bool(e1["diferencia"] <= -DIFERENCIA_MINIMA and e1["ic95"][1] < 0),
            "requisitos_suman_con_embeddings": mejora("E2_menos_E1")}


def main(onc: str, cache: str, salida: str = SALIDA) -> int:
    d = pu.armar_datos(onc, cache)
    d, cols_o, cols_r = agregar_embeddings(d)
    r = {"modelo_embeddings": MODELO_EMB, "procesos": len(d), "unica": float(d["unica"].mean())}
    oof = validacion_cruzada(d, cols_o, cols_r)
    y = d["unica"].to_numpy()
    r["validacion_cruzada"] = {n: {"auc": float(roc_auc_score(y, p)), "ic95": pu.auc_ic(y, p),
                                   "dentro_de_rubro": pu.dentro_de_rubro(d, p)} for n, p in oof.items()}
    r["temporal"] = prueba_temporal(d, cols_o, cols_r)
    r["veredictos"] = veredictos(r["temporal"])
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    print(json.dumps(r["temporal"], ensure_ascii=False, indent=1))
    print(json.dumps(r["veredictos"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--onc", required=True)
    ap.add_argument("--cache", required=True)
    a = ap.parse_args()
    sys.exit(main(a.onc, a.cache))
