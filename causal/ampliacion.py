"""
causal/ampliacion.py
Tres controles sobre el analisis de causal/compras.py: si los datos contradicen
el grafo, si el efecto cambia segun el grupo y si un modelo flexible da lo mismo.
Reglas: docs/CAUSAL_AMPLIACION_PREREGISTRO.md. No cambia ningun veredicto.
"""
from itertools import product

import numpy as np
import pandas as pd

from causal import dag
from causal.compras import _clave
from causal.estimacion import _centrar, _codigos, _mco, efecto_estratos

R2_MINIMO = 0.01
P_MAXIMO = 0.01
P_GRUPO = 0.05
MINIMO_GRUPO = 300
SOPORTE = (0.05, 0.95)
SEMILLA = 42

# (clave, variable que se mide, variable que no deberia importar, dado)
PREDICCIONES = [
    ("T1", "monto", "modalidad", ("organismo", "rubro")),
    ("T2", "historial", "modalidad", ("organismo", "rubro")),
    ("T3", "rubro", "periodo", ()),
    ("T4", "modalidad", "periodo", ()),
    ("T5", "historial", "periodo", ()),
]
COLUMNA = {"monto": "percentil_monto", "modalidad": "modalidad", "historial": "historial", "rubro": "rubro",
           "periodo": "anio", "organismo": "comprador"}
GRUPOS = ("rubro", "nro_saf", "tercio_monto", "anios", "modalidad")


def preparar(m: pd.DataFrame) -> pd.DataFrame:
    m = m.copy()
    trimestre = m["fecha_publicacion"].dt.to_period("Q").astype(str)
    m["percentil_monto"] = m.groupby(trimestre)["monto_estimado"].rank(pct=True, method="average")
    m["tercio_monto"] = np.ceil(m["percentil_monto"] * 3).astype(int)
    m["anios"] = pd.cut(m["anio"], [2018, 2021, 2023, 2026], labels=["2019-2021", "2022-2023", "2024-2026"]).astype(str)
    m["trimestre"] = m["fecha_publicacion"].dt.quarter
    return m


# ── A. Grafo contra datos ───────────────────────────────────────────────────
def r2_parcial(y: np.ndarray, x: np.ndarray, e: np.ndarray) -> float:
    """Porcion de la variacion de y dentro de e que explica x. y y x: columnas
    (una variable en categorias entra como una columna 0/1 por categoria)."""
    yc = np.column_stack([_centrar(c, e) for c in y.T])
    xc = np.column_stack([_centrar(c, e) for c in x.T])
    total = (yc ** 2).sum()
    q, s, _ = np.linalg.svd(xc, full_matrices=False)
    q = q[:, s > 1e-8 * max(s.max(), 1e-12)]
    return float(((q.T @ yc) ** 2).sum() / total) if total else 0.0


def _columnas(s: pd.Series) -> np.ndarray:
    if pd.api.types.is_float_dtype(s):
        return s.to_numpy(float)[:, None]
    return np.eye(s.nunique())[_codigos(s)]


def probar_prediccion(m: pd.DataFrame, y: str, x: str, dado=(), repeticiones: int = 1000) -> dict:
    cy, cx, cz = COLUMNA[y], COLUMNA[x], [COLUMNA[c] for c in dado]
    d = m.dropna(subset=[cy, cx, *cz])
    e = _codigos(_clave(d, cz)) if cz else np.zeros(len(d), dtype=int)
    orden = np.argsort(e, kind="stable")
    e, ym, categorias = e[orden], _columnas(d[cy])[orden], _codigos(d[cx])[orden]
    unos = np.eye(categorias.max() + 1)
    observado = r2_parcial(ym, unos[categorias], e)
    azar = np.random.default_rng(SEMILLA)
    nulos = [r2_parcial(ym, unos[categorias[np.lexsort((azar.random(len(e)), e))]], e) for _ in range(repeticiones)]
    p = float((1 + (np.array(nulos) >= observado).sum()) / (1 + repeticiones))
    return {"variables": [y, x], "dado": list(dado), "n": len(d), "r2": observado, "p": p,
            "contradicho": bool(p < P_MAXIMO and observado >= R2_MINIMO)}


def probar_grafo(m: pd.DataFrame, repeticiones: int = 1000) -> dict:
    aristas = list(dag.ORIGINALES)     # se prueba el grafo original, no el ya corregido
    latentes = [n for n, (obs, _) in dag.NODOS.items() if not obs]
    antes = dag.confusores_abiertos(aristas, dag.TRATAMIENTO, dag.RESULTADO, dag.AJUSTE, latentes)
    pruebas = []
    for clave, y, x, dado in PREDICCIONES:
        if not dag.d_separados(aristas, y, x, dado):
            raise ValueError(f"{clave}: el grafo ya no predice esa independencia")
        r = {"id": clave, **probar_prediccion(m, y, x, dado, repeticiones)}
        if r["contradicho"]:
            opciones = [a for a in ((x, y), (y, x)) if dag.es_aciclico(aristas + [a])]
            r["cambia_los_confusores_abiertos"] = any(
                dag.confusores_abiertos(aristas + [a], dag.TRATAMIENTO, dag.RESULTADO, dag.AJUSTE, latentes) != antes
                for a in opciones)
        pruebas.append(r)
    return {"pruebas": pruebas, "contradichas": sum(r["contradicho"] for r in pruebas), "confusores_abiertos": antes,
            "corregido": corregir([r["variables"] for r in pruebas if r["contradicho"]], antes, latentes)}


def corregir(pares: list, antes: list, latentes: list) -> dict:
    """Agrega TODAS las flechas que faltan, en cada combinacion de sentidos sin
    ciclos, y mira si el conjunto de ajuste deja los mismos confusores abiertos."""
    base, versiones = list(dag.ORIGINALES), []
    for sentidos in product(*[((a, b), (b, a)) for a, b in pares]):
        if dag.es_aciclico(base + list(sentidos)):
            versiones.append(dag.confusores_abiertos(base + list(sentidos), dag.TRATAMIENTO, dag.RESULTADO, dag.AJUSTE,
                                                     latentes))
    return {"flechas_agregadas": len(pares), "versiones_sin_ciclos": len(versiones),
            "mismos_confusores_abiertos": all(v == antes for v in versiones)}


# ── B. Efecto por grupo ─────────────────────────────────────────────────────
def holm(p: np.ndarray) -> np.ndarray:
    orden = np.argsort(p)
    ajustada = np.maximum.accumulate(p[orden] * (len(p) - np.arange(len(p))))
    salida = np.empty(len(p))
    salida[orden] = np.minimum(ajustada, 1.0)
    return salida


def efectos_por_grupo(m: pd.DataFrame, y: str, grupo: str, repeticiones: int = 2000) -> dict:
    d = m.dropna(subset=[y, "compulsa", "estrato", grupo]).copy()
    d["_e"] = _clave(d, ["estrato", grupo])
    d = d[d.groupby("_e")["compulsa"].transform("nunique") > 1]
    d = d[d.groupby(grupo)[y].transform("size") >= MINIMO_GRUPO]
    if d[grupo].nunique() < 2:
        return {"grupos": []}
    e = _codigos(d["_e"])
    orden = np.argsort(e, kind="stable")
    d, e = d.iloc[orden], e[orden]
    g = _codigos(d[grupo])
    yv, t = _centrar(d[y].to_numpy(float), e), d["compulsa"].to_numpy(float)
    tc = _centrar(t, e)
    sxx = np.bincount(g, weights=tc * tc)
    efecto = lambda v, x: np.bincount(g, weights=v * x) / sxx  # noqa: E731
    dispersion = lambda b: (sxx * (b - (sxx @ b) / sxx.sum()) ** 2).sum()  # noqa: E731
    b = efecto(yv, tc)
    comun = (sxx @ b) / sxx.sum()
    constante = yv - comun * tc          # lo que queda si el efecto fuera igual para todos
    azar = np.random.default_rng(SEMILLA)
    nulos, q = np.empty((repeticiones, len(b))), np.empty(repeticiones)
    for i in range(repeticiones):
        x = t[np.lexsort((azar.random(len(e)), e))]
        nulos[i] = efecto(yv, x)
        q[i] = dispersion(efecto(constante, x))
    p = (1 + (np.abs(nulos) >= np.abs(b)).sum(axis=0)) / (1 + repeticiones)
    nombres = d[grupo].astype(str).groupby(g).first()
    filas = []
    for k in range(len(b)):
        est = efecto_estratos(d[g == k], y, "compulsa", "_e", "comprador")
        filas.append({"grupo": nombres[k], "n": est["n"], "compradores": est["grupos"], "efecto": float(b[k]),
                      # con un solo comprador no hay error agrupado que calcular
                      "ic95": est["ic95"] if est["grupos"] > 1 else None, "p": float(p[k])})
    return {"p_homogeneidad": float((1 + (q >= dispersion(b)).sum()) / (1 + repeticiones)), "grupos": filas}


def analizar_grupos(m: pd.DataFrame, y: str, repeticiones: int = 2000) -> dict:
    r = {g: efectos_por_grupo(m, y, g, repeticiones) for g in GRUPOS}
    filas = [f for g in GRUPOS for f in r[g]["grupos"]]
    for f, p in zip(filas, holm(np.array([f["p"] for f in filas]))):
        f["p_corregida"] = float(p)
    for g in GRUPOS:
        if r[g]["grupos"]:
            r[g]["cambia"] = bool(r[g]["p_homogeneidad"] < P_MAXIMO
                                  and min(f["p_corregida"] for f in r[g]["grupos"]) < P_GRUPO)
    # los organismos se cuentan, no se nombran
    saf = r["nro_saf"]
    if saf["grupos"]:
        efectos = [f["efecto"] for f in saf["grupos"]]
        r["nro_saf"] = {"p_homogeneidad": saf["p_homogeneidad"], "cambia": saf["cambia"], "organismos": len(efectos),
                        "con_p_corregida_menor_a_0,05": sum(f["p_corregida"] < P_GRUPO for f in saf["grupos"]),
                        "minimo": min(efectos), "maximo": max(efectos),
                        "destacados": [{k: f[k] for k in ("n", "compradores", "efecto", "ic95", "p_corregida")}
                                       for f in saf["grupos"] if f["p_corregida"] < P_GRUPO]}
    return r


# ── D. Aprendizaje automatico ───────────────────────────────────────────────
def dml(m: pd.DataFrame, y: str, semillas: int = 5, partes: int = 5) -> dict:
    """Double machine learning, parcialmente lineal. Necesita scikit-learn
    (requirements-causal.txt); el resto del repo no."""
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    from sklearn.model_selection import StratifiedKFold

    categoricas = ["comprador", "rubro", "modalidad"]
    d = m.dropna(subset=[y, "compulsa", *categoricas, "log_monto"])
    x = np.column_stack([*(_codigos(d[c]) for c in categoricas), d["anio"], d["trimestre"], d["log_monto"],
                         d["percentil_monto"]]).astype(float)
    # la libreria admite hasta 255 categorias: las menos frecuentes van juntas
    for j in range(len(categoricas)):
        n = np.bincount(x[:, j].astype(int))
        lugar = np.empty(len(n))
        lugar[np.argsort(-n, kind="stable")] = np.arange(len(n))
        x[:, j] = np.minimum(lugar[x[:, j].astype(int)], 250)
    yv, t, c = d[y].to_numpy(float), d["compulsa"].to_numpy(int), _codigos(d["comprador"])
    fijos = dict(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, early_stopping=False,
                 categorical_features=list(range(len(categoricas))))
    corridas = []
    for s in range(semillas):
        ey, et = np.empty(len(d)), np.empty(len(d))
        for a, b in StratifiedKFold(partes, shuffle=True, random_state=SEMILLA + s).split(x, t):
            ey[b] = HistGradientBoostingRegressor(random_state=s, **fijos).fit(x[a], yv[a]).predict(x[b])
            et[b] = HistGradientBoostingClassifier(random_state=s, **fijos).fit(x[a], t[a]).predict_proba(x[b])[:, 1]
        dentro = (et >= SOPORTE[0]) & (et <= SOPORTE[1])
        r = _mco((yv - ey)[dentro], (t - et)[dentro], c[dentro])
        corridas.append({"n": int(dentro.sum()), "efecto": r["efecto"], "error_estandar": r["error_estandar"],
                         "r2_resultado": float(1 - ((yv - ey) ** 2).sum() / ((yv - yv.mean()) ** 2).sum()),
                         "r2_tratamiento": float(1 - ((t - et) ** 2).sum() / ((t - t.mean()) ** 2).sum())})
    med = pd.DataFrame(corridas).median()
    # el error suma cuanto cambia la estimacion entre semillas (Chernozhukov y otros 2018)
    ee = float(np.sqrt(np.median([r["error_estandar"] ** 2 + (r["efecto"] - med["efecto"]) ** 2 for r in corridas])))
    return {"n_total": len(d), "n": int(med["n"]), "fuera_de_soporte": int(len(d) - med["n"]),
            "efecto": float(med["efecto"]), "error_estandar": ee,
            "ic95": [float(med["efecto"] - 1.96 * ee), float(med["efecto"] + 1.96 * ee)],
            "r2_resultado": float(med["r2_resultado"]), "r2_tratamiento": float(med["r2_tratamiento"]),
            "entre_semillas": [min(r["efecto"] for r in corridas), max(r["efecto"] for r in corridas)]}


def coincide(a: list, b: list) -> bool:
    """Los intervalos se superponen y los dos incluyen, o los dos excluyen, el cero."""
    incluye = lambda i: i[0] <= 0 <= i[1]  # noqa: E731
    return bool(a[0] <= b[1] and b[0] <= a[1] and incluye(a) == incluye(b))
