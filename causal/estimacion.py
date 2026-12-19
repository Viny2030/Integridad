"""
causal/estimacion.py
Estimadores y pruebas de robustez. Solo numpy y pandas: no suma dependencias.
No saben nada de compras; la especificacion esta en causal/compras.py.
"""
import numpy as np
import pandas as pd

Z95 = 1.96


def _centrar(v: np.ndarray, grupos: np.ndarray) -> np.ndarray:
    """Resta la media del grupo. grupos: codigos enteros 0..k-1."""
    n = np.bincount(grupos)
    return v - (np.bincount(grupos, weights=v) / n)[grupos]


def _codigos(serie) -> np.ndarray:
    return pd.factorize(pd.Series(serie).reset_index(drop=True))[0]


def valor_robustez(y: np.ndarray, t: np.ndarray) -> float:
    """Cinelli y Hazlett (2020), RV para q = 1, sobre residuos. Proporcion de la
    variacion residual del tratamiento Y del resultado que tendria que explicar
    un confusor no observado para llevar el efecto a cero."""
    if not (y @ y) or not (t @ t):
        return 0.0
    r2 = (y @ t) ** 2 / ((y @ y) * (t @ t))
    if r2 >= 1:
        return 1.0
    f2 = r2 / (1 - r2)
    return float((np.sqrt(f2 ** 2 + 4 * f2) - f2) / 2)


def _mco(y: np.ndarray, t: np.ndarray, cluster: np.ndarray) -> dict:
    """Pendiente de y en t (residuos ya centrados), con errores agrupados."""
    stt = t @ t
    b = (t @ y) / stt
    puntajes = np.bincount(cluster, weights=t * (y - b * t))
    g = len(np.unique(cluster))
    ee = np.sqrt((puntajes ** 2).sum() * g / (g - 1)) / stt if g > 1 else np.nan
    return {"efecto": float(b), "error_estandar": float(ee), "ic95": [float(b - Z95 * ee), float(b + Z95 * ee)],
            "grupos": int(g), "valor_robustez": valor_robustez(y, t)}


def estratos_informativos(df: pd.DataFrame, t: str, estrato: str) -> pd.DataFrame:
    """Filas de estratos con tratados y no tratados; el resto no aporta nada."""
    return df[df.groupby(estrato)[t].transform("nunique") > 1]


def efecto_estratos(df: pd.DataFrame, y: str, t: str, estrato: str, cluster: str) -> dict:
    """Diferencia de medias dentro de estratos exactos, ponderada por cuanta
    comparacion hay en cada uno (regresion con un efecto fijo por estrato)."""
    d = estratos_informativos(df.dropna(subset=[y, t, estrato, cluster]), t, estrato)
    if d.empty:
        return {"n": 0, "efecto": None}
    e = _codigos(d[estrato])
    yv, tv = d[y].to_numpy(float), d[t].to_numpy(float)
    return {"n": len(d), "n_tratados": int(tv.sum()), "estratos": int(e.max() + 1),
            "media_tratados": float(yv[tv == 1].mean()), "media_control": float(yv[tv == 0].mean()),
            **_mco(_centrar(yv, e), _centrar(tv, e), _codigos(d[cluster]))}


def efecto_regresion(df: pd.DataFrame, y: str, t: str, efectos_fijos: list, cluster: str, controles=()) -> dict:
    """Regresion con varios efectos fijos separados (proyecciones alternadas) y
    controles lineales (Frisch-Waugh-Lovell)."""
    d = df.dropna(subset=[y, t, cluster, *efectos_fijos, *controles])
    grupos = [_codigos(d[f]) for f in efectos_fijos]
    m = d[[y, t, *controles]].to_numpy(float).copy()
    for j in range(m.shape[1]):
        v = m[:, j]
        for _ in range(500):
            previo = v
            for g in grupos:
                v = _centrar(v, g)
            if np.abs(v - previo).max() < 1e-9 * (np.abs(m[:, j]).max() + 1):
                break
        m[:, j] = v
    yv, tv, x = m[:, 0], m[:, 1], m[:, 2:]
    if x.shape[1]:
        yv = yv - x @ np.linalg.lstsq(x, yv, rcond=None)[0]
        tv = tv - x @ np.linalg.lstsq(x, tv, rcond=None)[0]
    return {"n": len(d), **_mco(yv, tv, _codigos(d[cluster]))}


def permutacion(df: pd.DataFrame, y: str, t: str, estrato: str, repeticiones: int = 1000, semilla: int = 42) -> dict:
    """Reparte el tratamiento al azar dentro de cada estrato: que tan seguido
    sale, sin ningun efecto, una diferencia tan grande como la observada."""
    d = estratos_informativos(df.dropna(subset=[y, t, estrato]), t, estrato)
    e = _codigos(d[estrato])
    orden = np.argsort(e, kind="stable")
    e, yv, tv = e[orden], _centrar(d[y].to_numpy(float), _codigos(d[estrato]))[orden], d[t].to_numpy(float)[orden]
    stt = _centrar(tv, e) @ _centrar(tv, e)
    observado = yv @ tv / stt
    azar = np.random.default_rng(semilla)
    nulos = np.array([yv @ tv[np.lexsort((azar.random(len(e)), e))] / stt for _ in range(repeticiones)])
    return {"repeticiones": repeticiones, "semilla": semilla, "media_nula": float(nulos.mean()),
            "p": float((1 + (np.abs(nulos) >= abs(observado)).sum()) / (1 + repeticiones))}


def sacar_de_a_uno(df: pd.DataFrame, y: str, t: str, estrato: str, cluster: str, grupo: str) -> dict:
    """Rango del efecto al excluir cada valor de `grupo`."""
    efectos = {g: efecto_estratos(df[df[grupo] != g], y, t, estrato, cluster)["efecto"] for g in df[grupo].unique()}
    efectos = {g: e for g, e in efectos.items() if e is not None}
    return {"minimo": min(efectos.values()), "maximo": max(efectos.values()),
            "sin_quien_da_minimo": str(min(efectos, key=efectos.get)),
            "sin_quien_da_maximo": str(max(efectos, key=efectos.get))}


def limites_lee(efecto: float, media_tratados: float, seleccion_tratados: float, seleccion_control: float) -> list:
    """Limites de Lee (2009) para un resultado binario que solo se ve en los
    procesos adjudicados. Si un grupo llega mas seguido a adjudicacion, se
    recorta esa diferencia suponiendo que los que sobran son todos 1 o todos 0.
    Se aplica como corrimiento del efecto ajustado."""
    if seleccion_tratados >= seleccion_control:
        media, q, signo = media_tratados, 1 - seleccion_control / seleccion_tratados, 1
    else:
        # se recorta el control; su media ajustada es la de tratados menos el efecto
        media, q, signo = media_tratados - efecto, 1 - seleccion_tratados / seleccion_control, -1
    bajo, alto = max(0.0, (media - q) / (1 - q)), min(1.0, media / (1 - q))
    return sorted([efecto + signo * (bajo - media), efecto + signo * (alto - media)])
