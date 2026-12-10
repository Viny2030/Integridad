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


def _proveedores(df):
    # sin cache de BORA: los tests no dependen del archivo del repo
    return perfil_por_proveedor(df, usar_cuits_recuperados=False)


def test_filas_sin_cuit_no_desaparecen_se_agrupan_por_nombre():
    df = pd.DataFrame([
        _fila("A", "30-71443898-7", "ACME SA", 100),
        _fila("A", None, "Limpieza Sur S.A.", 50),
        _fila("B", None, "LIMPIEZA SUR SA", 70),
        _fila("B", None, None, 30),
    ])
    assert _proveedores(df)["total_adjudicado"].sum() == 250  # ninguna fila se pierde
    por_nombre = _proveedores(df).query("identificado_por == 'nombre'").iloc[0]
    assert por_nombre["total_adjudicado"] == 120
    assert por_nombre["cantidad_adjudicaciones"] == 2
    assert por_nombre["organismos_distintos"] == 2
    assert pd.isna(por_nombre["cuit_proveedor"])
    sin_dato = _proveedores(df).query("identificado_por == 'ninguno'").iloc[0]
    assert sin_dato["total_adjudicado"] == 30


def test_mismo_cuit_con_formato_o_nombre_distinto_es_un_solo_proveedor():
    df = pd.DataFrame([
        _fila("A", "30-71443898-7", "ACME SA", 100),
        _fila("B", "30714438987", "ACME S.A.", 100),
        _fila("B", "30714438987", "ACME S.A.", 100),
    ])
    r = _proveedores(df)
    assert len(r) == 1
    fila = r.iloc[0]
    assert fila["cuit_proveedor"] == "30714438987"
    assert fila["proveedor_adjudicado"] == "ACME S.A."  # el nombre mas frecuente
    assert fila["nombres_distintos"] == 2
    assert fila["total_adjudicado"] == 300
    assert fila["identificado_por"] == "cuit"


def test_usa_el_cuit_recuperado_de_bora_cuando_falta():
    df = pd.DataFrame([
        {**_fila("A", None, "ACME SA", 100), "link_bora": "L1"},
        {**_fila("B", "30-71443898-7", "ACME SA", 50), "link_bora": "L2"},
    ])
    cache = pd.DataFrame([{"link_bora": "L1", "estado": "unico", "cuit": "30714438987",
                           "cuits_en_aviso": "30714438987", "consultado": "2026-12-10"}])
    r = perfil_por_proveedor(df, cache_cuits=cache)
    assert len(r) == 1
    assert r.iloc[0]["total_adjudicado"] == 150
    assert r.iloc[0]["adjudicaciones_con_cuit_recuperado"] == 1
