import pandas as pd

from indicadores.validacion import detectar_colinealidad


def test_detecta_par_perfectamente_correlacionado():
    df = pd.DataFrame({
        "a": [1, 2, 3, 4, 5],
        "b": [10, 20, 30, 40, 50],  # b = 10*a, correlacion perfecta
        "c": [5, 1, 9, 2, 7],       # sin relacion con a/b
    })
    resultado = detectar_colinealidad(df, ["a", "b", "c"], umbral=0.9)
    assert len(resultado) == 1
    assert set(resultado.iloc[0][["dimension_a", "dimension_b"]]) == {"a", "b"}
    assert resultado.iloc[0]["correlacion"] == 1.0


def test_no_detecta_nada_bajo_el_umbral():
    df = pd.DataFrame({
        "a": [1, 2, 3, 4, 5],
        "b": [5, 1, 9, 2, 7],
    })
    resultado = detectar_colinealidad(df, ["a", "b"], umbral=0.9)
    assert resultado.empty


def test_correlacion_negativa_perfecta_tambien_se_detecta():
    """La formula usa abs(r) >= umbral: una correlacion inversa (ej.
    score_apertura = 100 - pct_via_directa) es la MISMA colinealidad, solo
    con signo distinto, y no deberia pasar desapercibida."""
    df = pd.DataFrame({
        "a": [1, 2, 3, 4, 5],
        "b": [50, 40, 30, 20, 10],  # b = 60 - 10*a
    })
    resultado = detectar_colinealidad(df, ["a", "b"], umbral=0.9)
    assert len(resultado) == 1
    assert resultado.iloc[0]["correlacion"] == -1.0


def test_columnas_no_numericas_no_rompen_el_calculo():
    df = pd.DataFrame({
        "a": [1, 2, 3, 4, 5],
        "texto": ["x", "y", "z", "w", "v"],  # no convertible a numero -> NaN, se ignora
    })
    resultado = detectar_colinealidad(df, ["a", "texto"], umbral=0.9)
    assert resultado.empty
