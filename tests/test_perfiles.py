import pandas as pd

from indicadores.perfiles import perfil_por_organismo, perfil_por_proveedor


def _fila(organismo, cuit, proveedor, monto):
    return {
        "organismo_contratante": organismo,
        "cuit_proveedor": cuit,
        "proveedor_adjudicado": proveedor,
        "monto_limpio": monto,
    }


def test_perfil_por_organismo_agrega_totales_y_promedio():
    df = pd.DataFrame([
        _fila("A", "1", "Prov1", 100),
        _fila("A", "2", "Prov2", 300),
    ])
    resultado = perfil_por_organismo(df)
    fila = resultado.iloc[0]
    assert fila["total_adjudicado"] == 400
    assert fila["cantidad_adjudicaciones"] == 2
    assert fila["proveedores_distintos"] == 2
    assert fila["monto_promedio"] == 200


def test_perfil_por_organismo_ordena_de_mayor_a_menor_gasto():
    df = pd.DataFrame([
        _fila("CHICO", "1", "Prov1", 10),
        _fila("GRANDE", "2", "Prov2", 1000),
    ])
    resultado = perfil_por_organismo(df)
    assert resultado.iloc[0]["organismo_canonico"] == "GRANDE"
    assert resultado.iloc[-1]["organismo_canonico"] == "CHICO"


def test_perfil_por_proveedor_distingue_mismo_cuit_distinto_organismo():
    df = pd.DataFrame([
        _fila("A", "1", "Prov1", 100),
        _fila("B", "1", "Prov1", 100),
    ])
    resultado = perfil_por_proveedor(df)
    fila = resultado.iloc[0]
    assert fila["total_adjudicado"] == 200
    assert fila["organismos_distintos"] == 2


def test_perfil_por_proveedor_sin_filas_da_dataframe_vacio():
    df = pd.DataFrame(columns=["organismo_contratante", "cuit_proveedor", "proveedor_adjudicado", "monto_limpio"])
    resultado = perfil_por_proveedor(df)
    assert resultado.empty


def test_monto_promedio_ignora_montos_faltantes():
    # sum() ignora el NaN; el promedio tiene que dividir solo por los montos conocidos.
    df = pd.DataFrame([
        _fila("A", "1", "Prov1", 100),
        _fila("A", "2", "Prov2", None),
    ])
    fila = perfil_por_organismo(df).iloc[0]
    assert fila["cantidad_adjudicaciones"] == 2
    assert fila["adjudicaciones_con_monto"] == 1
    assert fila["monto_promedio"] == 100
