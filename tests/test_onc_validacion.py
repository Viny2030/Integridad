import numpy as np
import pandas as pd

from indicadores import onc_integridad as oi
from indicadores import onc_validacion as ov
from tests.test_onc_integridad import _adj, _conv


def test_calidad_cuenta_cada_tipo_de_error_del_apendice_2():
    conv = pd.DataFrame([
        _conv("P0"),
        _conv("P1", pub="2026-03-20", ape="2026-03-16"),                       # apertura antes de publicar
        _conv("D1", "Contratación Directa", None),                             # directa sin apartado
        {**_conv("V1"), "tipo_operacion": "Genera Recursos"},
    ])
    adj = pd.DataFrame([
        _adj("P0", "30-71443898-7", 100.0),
        _adj("P0", "30-71443898-7", 100.0),                                    # fila identica
        _adj("P1", "30-714438987-7", -5.0, tipo="SPR", fecha="2026-03-01"),    # DV repetido, monto <= 0
        _adj("D1", "DE811140297", 10.0),                                       # exterior
        _adj("X9", "30-71443898-7", 10.0),                                     # sin convocatoria
        {**_adj("V1", "30-71443898-7", 10.0), "tipo_operacion": "Genera Recursos"},
    ])
    c = ov.calidad_datos(conv, adj)
    assert c["filas"] == {"convocatorias_compra": 3, "adjudicaciones_compra": 5}
    assert c["duplicacion"]["adjudicaciones_filas_identicas"] == 1
    assert c["contradiccion"]["apertura_antes_de_publicacion"] == 1
    assert c["contradiccion"]["adjudicacion_antes_de_apertura"] == 1             # P1: 1/3 < apertura 16/3
    assert c["formato"] == {**c["formato"], "cuit_11_digitos": 3, "cuit_dv_repetido_corregido": 1,
                            "cuit_otro_formato": 1}
    assert c["atipicos"]["adjudicaciones_monto_no_positivo"] == 1
    assert c["integridad_referencial"] == {"adjudicaciones_sin_convocatoria": 1,
                                           "adjudicaciones_de_ventas_del_estado_excluidas": 1}
    # el apartado se mide solo sobre directas: 1 de 1 falta
    assert c["faltantes"]["convocatorias_directas_apartado"]["apartado_directa"] == {
        "pct_faltante": 100.0, "aceptable": False}
    assert c["faltantes"]["convocatorias"]["fecha_publicacion"]["aceptable"] is True


def test_validacion_marca_colineales_negativos_y_poco_discriminantes():
    rng = np.random.default_rng(0)
    a = rng.choice([0, 50, 100], size=200).astype(float)
    procesos = pd.DataFrame({"a": a, "b": a, "c": 100 - a, "d": np.full(200, 100.0)})
    procesos.loc[0, "d"] = 0.0
    roja = procesos == 0
    v = ov.validar_indicadores(procesos, ["a", "b", "c", "d"], roja)
    alertas = {(p["indicador_a"], p["indicador_b"]): p["alerta"] for p in v["pares_con_alerta"]}
    assert alertas[("a", "b")].startswith("colineal")
    assert alertas[("a", "c")].startswith("colineal")                            # |r| = 1
    assert v["indicadores_con_alerta"] == ["d"]                                  # roja en 0,5% < 1%
    assert v["por_indicador"]["d"]["pct_bandera_roja"] == 0.5


def test_ventas_del_estado_no_entran_en_los_indicadores_de_adjudicacion():
    conv = pd.DataFrame([_conv(f"P{i}") for i in range(5)])
    compras = [_adj(f"P{i}", "30-71443898-7", 100.0) for i in range(5)]
    venta = {**_adj("P0", "30-71215475-2", 100000.0), "tipo_operacion": "Genera Recursos"}
    r = oi.calcular(conv, pd.DataFrame(compras + [venta]))
    p = r["procesos"].set_index("numero_procedimiento")
    assert p.loc["P0", "ind_participacion_proveedor"] == 0.0                     # unico proveedor: 100%
    assert p.loc["P0", "monto_adjudicado_ars"] == 100.0
    assert "calidad_datos" in r and "validacion" in r
