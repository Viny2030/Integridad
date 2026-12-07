import pandas as pd

from indicadores.calidad_datos import auditar_calidad, CAMPOS_CLAVE


def test_completitud_perfecta_da_indice_1():
    df = pd.DataFrame([{
        "organismo_contratante": "A",
        "monto_limpio": 100,
        "proveedor_adjudicado": "Proveedor SA",
        "cuit_proveedor": "20-12345678-9",
        "fecha": "2026-01-01",
        "link_bora": "https://boletinoficial.gob.ar/x",
    } for _ in range(3)])
    resultado = auditar_calidad(df)
    assert resultado.iloc[0]["indice_completitud"] == 1.0


def test_campo_faltante_baja_el_indice_proporcionalmente():
    df = pd.DataFrame([{
        "organismo_contratante": "A",
        "monto_limpio": None,  # 1 de 6 campos clave vacio
        "proveedor_adjudicado": "Proveedor SA",
        "cuit_proveedor": "20-12345678-9",
        "fecha": "2026-01-01",
        "link_bora": "https://boletinoficial.gob.ar/x",
    }])
    resultado = auditar_calidad(df)
    assert resultado.iloc[0]["indice_completitud"] == round(5 / 6, 3)


def test_columna_clave_ausente_del_todo_cuenta_como_0_de_completitud():
    """Si al dataset le falta una columna entera de CAMPOS_CLAVE (no solo
    algunos valores), no deberia explotar -- tiene que tratarse como
    completitud 0 para esa columna, no romper el calculo del indice."""
    df = pd.DataFrame([{
        "organismo_contratante": "A",
        "monto_limpio": 100,
        # falta proveedor_adjudicado, cuit_proveedor, fecha, link_bora por completo
    }])
    resultado = auditar_calidad(df)
    fila = resultado.iloc[0]
    assert fila["completitud_proveedor_adjudicado"] == 0.0
    assert fila["completitud_monto_limpio"] == 1.0
    assert fila["indice_completitud"] == round(2 / len(CAMPOS_CLAVE), 3)


def test_ordena_de_peor_a_mejor_completitud():
    df = pd.DataFrame([
        {"organismo_contratante": "PEOR", "monto_limpio": None, "proveedor_adjudicado": None,
         "cuit_proveedor": None, "fecha": None, "link_bora": None},
        {"organismo_contratante": "MEJOR", "monto_limpio": 1, "proveedor_adjudicado": "x",
         "cuit_proveedor": "x", "fecha": "x", "link_bora": "x"},
    ])
    resultado = auditar_calidad(df)
    assert resultado.iloc[0]["organismo"] == "PEOR"
    assert resultado.iloc[-1]["organismo"] == "MEJOR"


def test_dataframe_vacio_no_explota():
    resultado = auditar_calidad(pd.DataFrame(columns=["organismo_contratante"] + CAMPOS_CLAVE))
    assert resultado.empty
    assert "indice_completitud" in resultado.columns
