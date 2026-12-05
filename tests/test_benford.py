import pandas as pd

from indicadores.benford import analizar_benford, _primer_digito, _chi_cuadrado, _DISTRIBUCION_BENFORD


def test_primer_digito_casos_basicos():
    assert _primer_digito(123.45) == 1
    assert _primer_digito(987) == 9
    assert _primer_digito(0.0456) == 4  # ignora ceros y el punto decimal


def test_primer_digito_casos_invalidos():
    assert _primer_digito(None) is None
    assert _primer_digito(float("nan")) is None
    assert _primer_digito(0) is None
    assert _primer_digito(-50) is None  # montos negativos no tienen sentido aca


def test_chi_cuadrado_es_cero_cuando_la_distribucion_es_exactamente_la_esperada():
    n = 10000
    esperado_conteos = {d: round(_DISTRIBUCION_BENFORD[d] * n) for d in range(1, 10)}
    chi2 = _chi_cuadrado(esperado_conteos, _DISTRIBUCION_BENFORD, n)
    assert chi2 < 1.0  # no es exactamente 0 por el redondeo de los conteos


def test_analizar_benford_excluye_organismos_bajo_el_minimo():
    df = pd.DataFrame([
        {"organismo_contratante": "A", "monto_limpio": 100 + i} for i in range(10)
    ])  # 10 < minimo_procesos default de 30
    resultado = analizar_benford(df)
    assert resultado.empty


def test_analizar_benford_detecta_distribucion_artificial_como_alerta():
    """Si TODOS los montos empiezan con el mismo digito (ej. fraccionamiento
    para quedar bajo un umbral de monto), el chi-cuadrado tiene que dispararse
    bien por encima del umbral de alerta."""
    df = pd.DataFrame([
        {"organismo_contratante": "A", "monto_limpio": 900 + i} for i in range(40)
    ])  # 40 montos, todos empiezan con 9
    resultado = analizar_benford(df, minimo_procesos=30)
    assert len(resultado) == 1
    fila = resultado.iloc[0]
    assert fila["pct_digito_9"] == 100.0
    assert fila["alerta_benford"] == True
