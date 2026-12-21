"""
tareas/lista_corta_interna.py
Prueba 10, solo agregada e interna: reglas en docs/LISTA_CORTA_INTERNA.md.
Cuenta, por organismo, procesos sin adjudicacion con alta probabilidad de oferta unica.
No lista procesos ni empresas, y escribe FUERA del repositorio.

  python -m tareas.lista_corta_interna --onc DIR --cache DIR --salida CARPETA_FUERA_DEL_REPO
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from fuentes import onc_comprar
from tareas import prediccion_oferta_unica as pr

BASE = ["saf", "tipo", "trimestre"]
AUC_MINIMO, PRECISION_MINIMA = 0.65, 0.30
DESDE = pd.Timestamp("2026-07-01")
HASTA = pd.Timestamp("2026-12-31")      # hay fechas imposibles (anio 3015) en los datos
MINIMO_PROCESOS = 20


def modelo():
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), BASE), ("monto", StandardScaler(), ["log_monto"]),
                             ("objeto", TfidfVectorizer(ngram_range=(1, 2), min_df=5, sublinear_tf=True), "objeto")])
    return make_pipeline(pre, LogisticRegression(C=pr.C, max_iter=3000))


def condicion(d: pd.DataFrame) -> dict:
    """AUC, corte (percentil 90) y precision del 10% de mayor puntaje, con la particion temporal."""
    corte = int(len(d) * pr.CORTE_TEMPORAL)
    tr, te = d.iloc[:corte], d.iloc[corte:]
    p = modelo().fit(tr, tr["unica"]).predict_proba(te)[:, 1]
    umbral = float(np.percentile(p, 90))
    alto = p >= umbral
    r = {"auc": float(roc_auc_score(te["unica"], p)), "umbral": umbral, "precision_top10": float(te["unica"].to_numpy()[alto].mean()),
         "tasa_base": float(te["unica"].mean())}
    r["cumple"] = bool(r["auc"] >= AUC_MINIMO and r["precision_top10"] >= PRECISION_MINIMA)
    return r


def abiertos(onc: str) -> pd.DataFrame:
    conv = onc_comprar.leer_convocatorias(os.path.join(onc, "convocatorias.csv"))
    adj = onc_comprar.leer_adjudicaciones(os.path.join(onc, "adjudicaciones.csv"))
    c = conv[conv["tipo_operacion"] == "Proceso de Compra"].drop_duplicates("numero_procedimiento").copy()
    simple = c["apartado_directa"].fillna("").str.contains("Adjudicaci[oó]n Simple", case=False, regex=True)
    c = c[~simple & ~c["numero_procedimiento"].isin(adj["numero_procedimiento"])
          & c["fecha_publicacion"].between(DESDE, HASTA) & c["fecha_apertura"].notna()]
    c = c.rename(columns={"tipo_procedimiento": "tipo"})
    c["organismo"] = c["saf"]
    c["saf"] = c["nro_saf"].astype(str)
    c["objeto"] = c["objeto"].fillna("")
    c["log_monto"] = np.log1p(pd.to_numeric(c["monto_estimado"], errors="coerce").fillna(0))
    c["trimestre"] = c["fecha_apertura"].dt.to_period("Q").astype(str)
    return c


def agregar(c: pd.DataFrame, entrenados: set) -> pd.DataFrame:
    """Por organismo: procesos puntuados, con puntaje alto y su parte. Sin ningun proceso individual."""
    g = c[c["saf"].isin(entrenados)].groupby("organismo").agg(
        procesos=("alto", "size"), con_puntaje_alto=("alto", "sum"), probabilidad_media=("p", "mean"))
    g = g[g["procesos"] >= MINIMO_PROCESOS].copy()
    g["parte_alta"] = g["con_puntaje_alto"] / g["procesos"]
    return g.sort_values("con_puntaje_alto", ascending=False).round(3)


def main(onc: str, cache: str, salida: str) -> int:
    raiz = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
    if os.path.abspath(salida).startswith(raiz):
        sys.exit("La salida es interna: tiene que quedar fuera del repositorio.")
    d = pr.armar_datos(onc, cache)
    cond = condicion(d)
    print("condicion:", cond)
    if not cond["cumple"]:
        print("No se cumple la condicion del documento: no se genera la lista.")
        return 1
    m = modelo().fit(d, d["unica"])
    c = abiertos(onc)
    c["p"] = m.predict_proba(c)[:, 1]
    c["alto"] = c["p"] >= cond["umbral"]
    res = agregar(c, set(d["saf"]))
    os.makedirs(salida, exist_ok=True)
    res.to_csv(os.path.join(salida, "lista_corta_agregada.csv"), encoding="utf-8-sig")
    print(f"procesos puntuados: {len(c)}; con puntaje alto: {int(c['alto'].sum())}; organismos en el cuadro: {len(res)}")
    print(res.head(15).to_string())
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--onc", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    sys.exit(main(a.onc, a.cache, a.salida))
