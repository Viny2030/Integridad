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


from indicadores.benford import _mad, conformidad_nigrini, puntaje_benford


def test_mad_cero_con_distribucion_exacta_y_umbrales_de_nigrini():
    n = 100000
    exacto = {d: _DISTRIBUCION_BENFORD[d] * n for d in range(1, 10)}
    assert _mad(exacto, n) == 0
    assert conformidad_nigrini(0.005) == "cercana"
    assert conformidad_nigrini(0.010) == "aceptable"
    assert conformidad_nigrini(0.013) == "marginal"
    assert conformidad_nigrini(0.020) == "no conforme"


def test_puntaje_exige_significativo_y_relevante():
    assert puntaje_benford(chi2=25.0, mad=0.020) == 0      # ambos rojos
    assert puntaje_benford(chi2=25.0, mad=0.013) == 50     # significativo, desvio marginal
    assert puntaje_benford(chi2=18.0, mad=0.020) == 50     # p<0.05 pero no p<0.01
    assert puntaje_benford(chi2=18.0, mad=0.0018) == 100   # significativo pero irrelevante
    assert puntaje_benford(chi2=10.0, mad=0.050) == 100    # muestra chica: desvio grande pero no significativo


def test_muestra_grande_casi_conforme_no_es_alerta():
    """Caso real de COMPR.AR: 45 mil montos con MAD 0.0018 daban chi2 > 15.5
    y quedaban en alerta con el criterio de solo chi-cuadrado."""
    n = 45000
    conteos = {d: round(_DISTRIBUCION_BENFORD[d] * n) for d in range(1, 10)}
    conteos[1] += 200
    conteos[9] -= 200  # desvio chico pero significativo con n tan grande
    chi2, mad = _chi_cuadrado(conteos, _DISTRIBUCION_BENFORD, n), _mad(conteos, n)
    assert chi2 > 15.51 and mad < 0.006
    assert puntaje_benford(chi2, mad) == 100


def test_analizar_benford_expone_mad_y_conformidad():
    df = pd.DataFrame([{"organismo_contratante": "A", "monto_limpio": 900 + i} for i in range(40)])
    fila = analizar_benford(df, minimo_procesos=30).iloc[0]
    assert fila["conformidad_nigrini"] == "no conforme"
    assert fila["puntaje_benford"] == 0
