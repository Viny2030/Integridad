import pandas as pd

from indicadores.concentracion import concentracion_por_organismo


def _fila(organismo, cuit, monto, link=None):
    return {"organismo_contratante": organismo, "cuit_proveedor": cuit, "monto_limpio": monto, "link_bora": link}


def _calcular(df, **kw):
    # sin cache de BORA: los tests no dependen del archivo del repo
    return concentracion_por_organismo(df, usar_cuits_recuperados=False, **kw)


def test_excluye_organismos_con_menos_del_minimo_de_procesos():
    df = pd.DataFrame([_fila("A", "1", 100) for _ in range(4)])  # 4 < minimo 5
    assert _calcular(df, minimo_procesos=5).empty


def test_hhi_maximo_cuando_un_solo_proveedor_se_lleva_todo():
    df = pd.DataFrame([_fila("A", "1", 100) for _ in range(5)])
    fila = _calcular(df, minimo_procesos=5).iloc[0]
    assert fila["hhi_min"] == fila["hhi_max"] == 10000  # sin faltantes, el rango colapsa
    assert fila["alerta_concentracion"] == True
    assert fila["cuit_proveedor_principal"] == "1"


def test_hhi_bajo_cuando_el_gasto_esta_repartido_parejo():
    # 5 proveedores distintos, cada uno con el mismo monto -> HHI = 10000/5 = 2000
    df = pd.DataFrame([_fila("A", str(i), 100) for i in range(5)])
    fila = _calcular(df, minimo_procesos=5).iloc[0]
    assert fila["hhi_min"] == 2000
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
    fila = _calcular(df, minimo_procesos=5).iloc[0]
    assert fila["proveedores_distintos"] == 3
    assert fila["proveedores_con_monto_valido"] == 2  # "3" queda afuera
    assert fila["total_adjudicado"] == 500


def test_sin_cuit_da_un_rango_y_la_alerta_usa_el_minimo():
    # 2 adjudicaciones sin CUIT de 400 c/u + 2 proveedores conocidos de 100 c/u
    df = pd.DataFrame([
        _fila("A", None, 400), _fila("A", None, 400),
        _fila("A", "1", 100), _fila("A", "2", 100), _fila("A", None, None),
    ])
    fila = _calcular(df, minimo_procesos=5).iloc[0]
    # peor caso: SIN_CUIT=800/1000 -> 6400 + 100 + 100 = 6600
    assert fila["hhi_max"] == 6600
    # mejor caso: 400,400,100,100 sobre 1000 -> 1600+1600+100+100 = 3400
    assert fila["hhi_min"] == 3400
    assert fila["pct_monto_sin_cuit"] == 80.0
    assert fila["dato_insuficiente"] == True
    assert fila["alerta_concentracion"] == True  # 3400 > 2500 aun en el mejor caso
    assert fila["procesos_sin_cuit"] == 3
    assert fila["proveedores_distintos"] == 2  # SIN_CUIT ya no cuenta como proveedor


def test_alerta_no_se_dispara_si_solo_el_peor_caso_supera_el_umbral():
    # 5 adjudicaciones sin CUIT de 100 c/u: peor caso 10000, mejor caso 2000
    df = pd.DataFrame([_fila("A", None, 100) for _ in range(5)])
    fila = _calcular(df, minimo_procesos=5).iloc[0]
    assert fila["hhi_max"] == 10000
    assert fila["hhi_min"] == 2000
    assert fila["alerta_concentracion"] == False
    assert fila["cuit_proveedor_principal"] is None


def test_usa_cuits_recuperados_de_bora_y_unifica_formato(monkeypatch):
    import indicadores.concentracion as conc
    cache = pd.DataFrame([{"link_bora": "L1", "estado": "unico", "cuit": "30714438987",
                           "cuits_en_aviso": "30714438987", "consultado": "2026-12-07"}])
    monkeypatch.setattr(conc, "agregar_cuits_recuperados",
                        lambda d: __import__("fuentes.cuits_bora", fromlist=["x"]).agregar_cuits_recuperados(d, cache))
    df = pd.DataFrame([
        _fila("A", "30-71443898-7", 100), _fila("A", "30-71443898-7", 100),
        _fila("A", None, 100, link="L1"),  # recuperado: es el mismo proveedor
        _fila("A", "20-11111111-2", 100), _fila("A", "20-11111111-2", 100),
    ])
    fila = conc.concentracion_por_organismo(df, minimo_procesos=5).iloc[0]
    assert fila["cuits_recuperados_bora"] == 1
    assert fila["procesos_sin_cuit"] == 0
    assert fila["proveedores_distintos"] == 2
    assert fila["hhi_min"] == fila["hhi_max"] == 5200  # 60%^2 + 40%^2
