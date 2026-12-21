"""
causal/compras_ofertas.py
Prueba 9: la pregunta de causal/compras.py (compulsa abreviada contra licitacion
privada) con la cantidad de ofertas realmente presentadas como resultado.
Reglas: docs/CAUSAL_COMPRAS_OFERTAS_PREREGISTRO.md. No cambia ningun veredicto.
"""
import numpy as np
import pandas as pd

from causal import compras as c
from causal.compras import _excluye_cero
from causal.estimacion import (efecto_estratos, efecto_regresion, estratos_informativos, permutacion,
                               sacar_de_a_uno, valor_robustez)

RESULTADOS = {"O1_oferta_unica": ("oferta_unica", +1), "O2_cantidad_de_ofertas": ("ofertas", -1)}


def preparar(procesos: pd.DataFrame, premios: pd.DataFrame, ofertas: pd.DataFrame) -> pd.DataFrame:
    """Procesos comparables con ofertas leidas (al menos una). ofertas: numero_procedimiento, ofertas_confirmadas."""
    o = ofertas.assign(ofertas=pd.to_numeric(ofertas["ofertas_confirmadas"], errors="coerce"))
    o = o[o["ofertas"] >= 1][["numero_procedimiento", "ofertas"]]
    m = c.muestra(procesos, premios).merge(o, on="numero_procedimiento")
    m["oferta_unica"] = (m["ofertas"] == 1).astype(float)
    m["estrato_original"] = m["estrato"]
    m["estrato"] = m["estrato_sin_rubro"]       # se afloja el estrato: sin rubro (ver preregistro)
    return m


def analizar_resultado(m: pd.DataFrame, y: str, signo: int, repeticiones: int = 1000) -> dict:
    args = (y, "compulsa", "estrato", "comprador")
    principal = efecto_estratos(m, *args)
    original = efecto_estratos(m.assign(estrato=m["estrato_original"]), *args)
    if principal["efecto"] is None:
        return {"principal": principal, "estrato_original": original, "veredicto": "sin datos comparables", "fallan": []}
    d = m.dropna(subset=[y, "estrato"])
    inf = estratos_informativos(d, "compulsa", "estrato")
    regresion = efecto_regresion(m, y, "compulsa", c.EFECTOS_FIJOS, "comprador")
    permutado = permutacion(m, y, "compulsa", "estrato", repeticiones)
    sin_uno = sacar_de_a_uno(inf, *args, "nro_saf")
    equilibrio = c.balance(d, "log_monto")
    r = {"sin_ajustar": float(d[d["compulsa"] == 1][y].mean() - d[d["compulsa"] == 0][y].mean()),
         "principal": principal, "estrato_original": original, "regresion": regresion, "permutacion": permutado,
         "sin_un_saf": sin_uno, "balance_log_monto": equilibrio}
    cumple = {"ic_principal": _excluye_cero(principal["ic95"], signo), "regresion": _excluye_cero(regresion["ic95"], signo),
              "permutacion": permutado["p"] < c.P_MAXIMO,
              "sin_un_saf": _excluye_cero([sin_uno["minimo"], sin_uno["maximo"]], signo),
              "balance": bool(abs(equilibrio["dentro_de_estratos"]) < c.UMBRAL_BALANCE)}
    r["cumple"] = {k: bool(v) for k, v in cumple.items()}
    r["fallan"] = [k for k, ok in cumple.items() if not ok]
    r["veredicto"] = "no concluyente" if r["fallan"] else "compatible con un efecto causal"
    return r


def analizar(procesos: pd.DataFrame, premios: pd.DataFrame, ofertas: pd.DataFrame, repeticiones: int = 1000) -> dict:
    m = preparar(procesos, premios, ofertas)
    inf = estratos_informativos(m.dropna(subset=["estrato"]), "compulsa", "estrato")
    r = {"procesos": len(m), "compulsa": int(m["compulsa"].sum()), "privada": int((m["compulsa"] == 0).sum()),
         "procesos_en_estratos": int(len(inf)), "oferta_unica": float(m["oferta_unica"].mean())}
    for nombre, (y, signo) in RESULTADOS.items():
        r[nombre] = analizar_resultado(m, y, signo, repeticiones)
    r["estratos_informativos"] = r["O1_oferta_unica"]["principal"]["estratos"]
    return r
