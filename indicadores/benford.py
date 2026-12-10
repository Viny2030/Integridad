import math
import pandas as pd
from fuentes.contratos_api import obtener_contratos
from fuentes.normalizar import mapear_organismos

_DISTRIBUCION_BENFORD = {d: math.log10(1 + 1 / d) for d in range(1, 10)}

# Regla de alerta: el desvio tiene que ser SIGNIFICATIVO (chi-cuadrado, 8 g.l.)
# Y RELEVANTE en magnitud (MAD, umbrales de conformidad de Nigrini para el
# primer digito: <0.006 cercana, <0.012 aceptable, <0.015 marginal, >0.015 no
# conforme). Ninguno alcanza solo (medido en COMPR.AR 2026-12-07):
#   - chi-cuadrado solo: con miles de montos rechaza desvios irrelevantes; un
#     comprador con 45 mil montos y MAD 0.0018 (conformidad cercana) quedaba
#     en alerta y arrastraba al 15% de todos los procesos.
#   - MAD solo: con muestras chicas es puro ruido; simulando datos que SI
#     siguen Benford, marca "no conforme" al 92% con n=100 y al 33% con n=300.
# Combinados, con datos que siguen Benford los falsos rojos quedan <= 1.5%
# para cualquier n.
CHI2_CRITICO = (15.51, 20.09)   # p < 0.05 (leve), p < 0.01 (rojo)
MAD_NIGRINI = (0.012, 0.015)    # marginal (leve), no conforme (rojo)


def _mad(conteos: dict, n: int) -> float:
    """Desvio absoluto medio entre proporciones observadas y esperadas."""
    return round(sum(abs(conteos.get(d, 0) / n - _DISTRIBUCION_BENFORD[d]) for d in range(1, 10)) / 9, 4)


def conformidad_nigrini(mad: float) -> str:
    if mad < 0.006:
        return "cercana"
    if mad < 0.012:
        return "aceptable"
    if mad < 0.015:
        return "marginal"
    return "no conforme"


def puntaje_benford(chi2: float, mad: float) -> int:
    """0 / 50 / 100 en la escala de iMonitor (100 = sin señal)."""
    if chi2 > CHI2_CRITICO[1] and mad > MAD_NIGRINI[1]:
        return 0
    if chi2 > CHI2_CRITICO[0] and mad > MAD_NIGRINI[0]:
        return 50
    return 100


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
    """Indicador 7 de D2.2 (Ley de Benford, por comprador) sobre monto_limpio
    de contratos., agrupado por organismo_canonico. Misma regla que la version
    sobre COMPR.AR (indicadores/onc_integridad.py). Se excluyen organismos con menos de `minimo_procesos`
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
        fila["mad"] = _mad(conteos, n)
        fila["conformidad_nigrini"] = conformidad_nigrini(fila["mad"])
        fila["puntaje_benford"] = puntaje_benford(fila["chi_cuadrado"], fila["mad"])
        filas.append(fila)

    resultado = pd.DataFrame(filas)
    if resultado.empty:
        return resultado
    # alerta = significativo Y relevante (ver CHI2_CRITICO / MAD_NIGRINI arriba)
    resultado["alerta_benford"] = resultado["puntaje_benford"] < 100
    return resultado.sort_values(["puntaje_benford", "mad"], ascending=[True, False])