import pandas as pd

from indicadores.concentracion import concentracion_por_organismo


def _fila(organismo, cuit, monto):
    return {"organismo_contratante": organismo, "cuit_proveedor": cuit, "monto_limpio": monto}


def test_excluye_organismos_con_menos_del_minimo_de_procesos():
    df = pd.DataFrame([_fila("A", "1", 100) for _ in range(4)])  # 4 < minimo 5
    resultado = concentracion_por_organismo(df, minimo_procesos=5)
    assert resultado.empty


def test_hhi_maximo_cuando_un_solo_proveedor_se_lleva_todo():
    df = pd.DataFrame([_fila("A", "1", 100) for _ in range(5)])
    resultado = concentracion_por_organismo(df, minimo_procesos=5)
    fila = resultado.iloc[0]
    assert fila["hhi"] == 10000  # un unico proveedor con 100% de participacion
    assert fila["alerta_concentracion"] == True
    assert fila["cuit_proveedor_principal"] == "1"


def test_hhi_bajo_cuando_el_gasto_esta_repartido_parejo():
    # 5 proveedores distintos, cada uno con el mismo monto -> HHI = 10000/5 = 2000
    df = pd.DataFrame([_fila("A", str(i), 100) for i in range(5)])
    resultado = concentracion_por_organismo(df, minimo_procesos=5)
    fila = resultado.iloc[0]
    assert fila["hhi"] == 2000
    assert fila["alerta_concentracion"] == False  # 2000 < 2500


def test_montos_no_parseables_no_se_cuentan_como_cero():
    """min_count=1 en el sum(): si TODOS los montos de un proveedor son NaN,
    su suma debe quedar fuera del calculo, no aparecer como participacion 0
    que infla artificialmente a los demas proveedores."""
    df = pd.DataFrame([
        _fila("A", "1", 100), _fila("A", "1", 100), _fila("A", "1", 100),
        _fila("A", "2", 100), _fila("A", "2", 100),
        _fila("A", "3", None), _fila("A", "3", None),  # proveedor sin monto valido
    ])
    resultado = concentracion_por_organismo(df, minimo_procesos=5)
    fila = resultado.iloc[0]
    assert fila["proveedores_distintos"] == 3  # cuit_proveedor nunique total
    assert fila["proveedores_con_monto_valido"] == 2  # "3" queda afuera
    assert fila["total_adjudicado"] == 500  # no se diluye por el proveedor sin monto


def test_cuit_faltante_se_agrupa_como_sin_cuit():
    df = pd.DataFrame([
        {"organismo_contratante": "A", "cuit_proveedor": None, "monto_limpio": 100},
        {"organismo_contratante": "A", "cuit_proveedor": None, "monto_limpio": 100},
        {"organismo_contratante": "A", "cuit_proveedor": "9", "monto_limpio": 100},
        {"organismo_contratante": "A", "cuit_proveedor": "9", "monto_limpio": 100},
        {"organismo_contratante": "A", "cuit_proveedor": "9", "monto_limpio": 100},
    ])
    resultado = concentracion_por_organismo(df, minimo_procesos=5)
    assert resultado.iloc[0]["cuit_proveedor_principal"] in ("SIN_CUIT", "9")
    assert resultado.iloc[0]["proveedores_distintos"] == 2
