import math
import pandas as pd
from fuentes.contratos_api import obtener_contratos
from fuentes.normalizar import mapear_organismos

_DISTRIBUCION_BENFORD = {d: math.log10(1 + 1 / d) for d in range(1, 10)}


def _primer_digito(monto):
    if monto is None or pd.isna(monto) or monto <= 0:
        return None
    s = str(monto).lstrip("0").lstrip(".")
    for ch in s:
        if ch.isdigit() and ch != "0":
            return int(ch)
    return None


def _chi_cuadrado(observado: dict, esperado: dict, n: int) -> float:
    """Estadistico chi-cuadrado entre la distribucion observada de primer digito
    y la esperada por la Ley de Benford. Cuanto mas alto, mas se aleja la
    distribucion real de lo esperado (señal de posible manipulacion o
    fraccionamiento de montos, nunca una prueba concluyente por si sola)."""
    chi2 = 0.0
    for d in range(1, 10):
        esperado_n = esperado[d] * n
        if esperado_n == 0:
            continue
        obs_n = observado.get(d, 0)
        chi2 += (obs_n - esperado_n) ** 2 / esperado_n
    return round(chi2, 2)


def analizar_benford(df: pd.DataFrame = None, minimo_procesos: int = 30) -> pd.DataFrame:
    """Indicador 7 iMonitor: Ley de Benford sobre monto_limpio, agrupado por
    organismo_canonico. Se excluyen organismos con menos de `minimo_procesos`
    adjudicaciones: con pocas muestras el test no es confiable y solo
    generaria falsos positivos."""
    if df is None:
        df = obtener_contratos()
    df = mapear_organismos(df)
    df = df.copy()
    df["primer_digito"] = df["monto_limpio"].apply(_primer_digito)
    df = df.dropna(subset=["primer_digito"])

    filas = []
    for organismo, grupo in df.groupby("organismo_canonico"):
        n = len(grupo)
        if n < minimo_procesos:
            continue
        conteos = grupo["primer_digito"].value_counts().to_dict()
        fila = {"organismo_canonico": organismo, "procesos_analizados": n}
        for d in range(1, 10):
            fila[f"pct_digito_{d}"] = round(conteos.get(d, 0) / n * 100, 1)
            fila[f"pct_esperado_{d}"] = round(_DISTRIBUCION_BENFORD[d] * 100, 1)
        fila["chi_cuadrado"] = _chi_cuadrado(conteos, _DISTRIBUCION_BENFORD, n)
        filas.append(fila)

    resultado = pd.DataFrame(filas)
    if resultado.empty:
        return resultado
    # con 8 grados de libertad, chi2 > 15.5 ya es inusual (p<0.05)
    resultado["alerta_benford"] = resultado["chi_cuadrado"] > 15.5
    return resultado.sort_values("chi_cuadrado", ascending=False)