import numpy as np
import pandas as pd
import pytest

from indicadores import onc_integridad as oi
from indicadores import onc_validacion


@pytest.mark.parametrize("tipo, apartado, esperado", [
    ("Licitacion Pública", None, 100),
    ("Concurso Público", None, 100),
    ("Subasta", None, 100),
    ("Licitacion Privada", None, 50),
    ("Contratación Directa", "Apartado 1: Compulsa Abreviada Por Monto", 50),
    ("Contratación Directa", "Apartado f: Compulsa Abreviada por monto hasta M 150", 50),
    ("Contratación Directa", "Apartado 3: Adjudicación Simple por Exclusividad", 0),
    ("Contratación Directa", "Apartado 8: Adjudicación Simple Interadministrativa", 0),
    ("Contratación Directa", None, None),            # directa sin apartado: no se adivina
    ("Contratación Directa", "Apartado 99: Otro", None),
    (None, None, None),
])
def test_puntaje_tipo_procedimiento(tipo, apartado, esperado):
    assert oi.puntaje_tipo_procedimiento(tipo, apartado) == esperado


def test_dias_habiles_excluye_fines_de_semana_y_descarta_orden_invertido():
    desde = pd.Series(pd.to_datetime(["2026-12-04 10:00", "2026-12-07 00:00", None, "2026-12-10 00:00"]))  # vie, lun
    hasta = pd.Series(pd.to_datetime(["2026-12-07 09:00", "2026-12-14 00:00", "2026-12-14 00:00", "2026-12-01 00:00"]))
    r = oi.dias_habiles(desde, hasta, feriados=np.array([], dtype="datetime64[D]"))
    assert r.iloc[0] == 1     # viernes -> lunes: 1 dia habil
    assert r.iloc[1] == 5     # lunes -> lunes siguiente
    assert pd.isna(r.iloc[2]) and pd.isna(r.iloc[3])


def test_dias_habiles_resta_los_feriados_del_calendario():
    # 2026-12-07 (lun) puente turistico y 2026-12-08 (mar) Inmaculada Concepcion
    desde = pd.Series(pd.to_datetime(["2026-12-04", "2026-12-07"]))
    hasta = pd.Series(pd.to_datetime(["2026-12-07", "2026-12-14"]))
    r = oi.dias_habiles(desde, hasta)
    assert r.iloc[0] == 1     # vie 4 -> lun 7: solo el viernes
    assert r.iloc[1] == 3     # lun 7 -> lun 14: mie 9, jue 10, vie 11


def test_empates_no_inflan_la_bandera():
    # 50% de los valores empatados en el minimo: con <= todos serian "rojo".
    valores = pd.Series([4] * 50 + list(range(5, 55)), dtype=float)
    puntaje, umbrales = oi._puntaje_por_cuantiles(valores, pd.Series("g", index=valores.index), (0.10, 0.25), "inferior")
    assert (puntaje == 0).mean() <= 0.10
    # el bloque ocupa (0, 0.5]: 1/5 cae en el rojo y la mitad en leve o rojo -> 100 - 25 - 10 = 65
    assert (puntaje.iloc[:50] == 65).all() and (puntaje.iloc[50:] == 100).all()
    assert umbrales["g"]["puntaje_parcial"] == {4.0: 65.0}


def test_bloque_en_el_corte_recibe_la_parte_proporcional_y_la_masa_roja_es_exacta():
    # 5% en 1, 10% en 3 (tramo 0.05-0.15, el corte rojo 0.10 lo parte por la mitad), resto en 10
    valores = pd.Series([1.0] * 5 + [3.0] * 10 + [10.0] * 85)
    puntaje, _ = oi._puntaje_por_cuantiles(valores, pd.Series("g", index=valores.index), (0.10, 0.25), "inferior")
    assert puntaje.iloc[0] == 0
    assert puntaje.iloc[5] == 25.0          # mitad rojo (0) y mitad leve (50)
    # masa roja = 10% exacto: 5 procesos enteros + 10 procesos a medias
    rojo_equivalente = (puntaje == 0).sum() + 0.5 * (puntaje == 25).sum()
    assert rojo_equivalente == 10


def test_puntaje_varia_poco_si_los_datos_cambian_poco():
    """Lo que motivo el cambio: mover un 1% de los procesos de 4 a 3 dias no
    puede cambiar el rojo en miles de procesos."""
    # Con el corte estricto anterior (v < percentil 10): en "base" el percentil
    # cae en el bloque de 3 y los 5 procesos de 2 dias son rojos (0); en
    # "movido" el percentil cae en 2 y esos mismos procesos pasan a 50.
    base = pd.Series([2.0] * 5 + [3.0] * 20 + [9.0] * 75)
    movido = pd.Series([2.0] * 11 + [3.0] * 14 + [9.0] * 75)
    grupos = pd.Series("g", index=range(100))
    a, _ = oi._puntaje_por_cuantiles(base, grupos, (0.10, 0.25), "inferior")
    b, _ = oi._puntaje_por_cuantiles(movido, grupos, (0.10, 0.25), "inferior")
    assert a[base == 2].iloc[0] == 0
    assert b[movido == 2].iloc[0] < 5          # sigue siendo practicamente rojo
    # la masa de cada cola es fija: el promedio del grupo es 100 - 50*0.25 - 50*0.10 siempre
    assert a.mean() == pytest.approx(82.5, abs=0.05) and b.mean() == pytest.approx(82.5, abs=0.05)


def test_cuantiles_cola_superior_y_ambas():
    valores = pd.Series(range(100), dtype=float)
    grupos = pd.Series("g", index=valores.index)
    sup, _ = oi._puntaje_por_cuantiles(valores, grupos, (0.05, 0.10), "superior")
    assert sup.iloc[0] == 100 and sup.iloc[99] == 0 and sup.iloc[92] == 50
    ambas, _ = oi._puntaje_por_cuantiles(valores, grupos, (0.05, 0.10), "ambas")
    assert ambas.iloc[0] == 0 and ambas.iloc[99] == 0 and ambas.iloc[50] == 100


def test_grupo_sin_tipo_no_recibe_puntaje():
    valores = pd.Series([1.0, 2.0, 3.0])
    puntaje, umbrales = oi._puntaje_por_cuantiles(valores, pd.Series(["", "", ""]), (0.1, 0.25), "inferior")
    assert puntaje.isna().all() and umbrales == {}


def _conv(num, tipo="Licitacion Pública", apartado=None, pub="2026-03-02", ape="2026-03-16", saf="1", uoc="1"):
    return {"numero_procedimiento": num, "nro_saf": saf, "saf": f"{saf} - Org", "nro_uoc": uoc, "uoc": "U",
            "tipo_procedimiento": tipo, "modalidad": "Sin Modalidad", "apartado_directa": apartado,
            "ejercicio": "2026", "fecha_publicacion": pd.Timestamp(pub), "fecha_apertura": pd.Timestamp(ape),
            "objeto": "x", "monto_estimado": 1.0, "tipo_operacion": "Proceso de Compra"}


def _adj(num, cuit, monto, rubros="FERRETERIA;", fecha="2026-04-01", tipo="Original", moneda="Peso Argentino", saf="1", uoc="1"):
    return {"numero_procedimiento": num, "nro_saf": saf, "saf": f"{saf} - Org", "nro_uoc": uoc, "ejercicio": "2026",
            "fecha_adjudicacion": pd.Timestamp(fecha), "rubros": rubros, "cuit": cuit, "proveedor": "P",
            "tipo_documento": tipo, "monto": monto, "moneda": moneda, "tipo_operacion": "Proceso de Compra"}


def test_calcular_end_to_end():
    conv = pd.DataFrame([_conv(f"P{i}") for i in range(6)]
                        + [_conv("D1", "Contratación Directa", "Apartado 3: Adjudicación Simple por Exclusividad")]
                        + [{**_conv("V1"), "tipo_operacion": "Genera Recursos"}])
    adj = pd.DataFrame([_adj(f"P{i}", "30-71443898-7", 100.0) for i in range(5)]
                       + [_adj("P5", "30-71215475-2", 500.0),
                          _adj("D1", "30-71215475-2", 50.0, tipo="Original"),
                          _adj("D1", "30-71215475-2", 10.0, tipo="Ampliación", fecha="2026-06-01"),
                          _adj("P0", "30-71443898-7", 1.0, moneda="Dolar Estadounidense")])
    r = oi.calcular(conv, adj)
    p = r["procesos"].set_index("numero_procedimiento")
    assert "V1" not in p.index                             # ventas del Estado excluidas
    assert p.loc["D1", "ind_tipo_procedimiento"] == 0
    assert p.loc["P0", "ind_tipo_procedimiento"] == 100
    assert p.loc["D1", "ampliaciones"] == 1
    assert p.loc["P0", "monto_adjudicado_ars"] == 100.0  # el monto en dolares no se suma a pesos
    # participacion: comprador 1|1 gasto 1060 en pesos (500 + 500 + 50 + 10 de la ampliacion);
    # 30714438987 = 500, 30712154752 = 560
    assert p.loc["P0", "ind_participacion_proveedor"] == round(100 * (1 - 500 / 1060), 1)
    assert p.loc["P5", "ind_participacion_proveedor"] == round(100 * (1 - 560 / 1060), 1)
    # plazo de decision: apertura 2026-03-16 (lun) -> 2026-04-01 (mie) = 12 dias de lunes a
    # viernes, menos el puente del 23/3 y el feriado del 24/3 = 10 dias habiles
    assert p.loc["P0", "dias_habiles_decision"] == 10
    # el indice es el promedio de los indicadores disponibles
    fila = p.loc["P0"]
    disponibles = fila[oi.INDICADORES].dropna()
    assert fila["indicadores_disponibles"] == len(disponibles)
    assert fila["indice_integridad"] == round(disponibles.mean(), 1)


def test_calcular_suma_otras_monedas_convertidas_a_pesos():
    from fuentes.bcra_cambio import convertir_a_pesos
    conv = pd.DataFrame([_conv("P0"), _conv("P1")])
    adj = pd.DataFrame([_adj("P0", "30-71443898-7", 100.0)]
                       + [_adj("P0", "30-71443898-7", 2.0, moneda="Dolar Estadounidense")]
                       + [_adj("P1", "30-71215475-2", 100.0) for _ in range(4)])
    cot = pd.DataFrame({"codigo": ["USD"], "fecha": [pd.Timestamp("2026-03-31")], "tipo_cambio": [1000.0]})
    r = oi.calcular(conv, convertir_a_pesos(adj, cot))
    p = r["procesos"].set_index("numero_procedimiento")
    assert p.loc["P0", "monto_adjudicado_ars"] == 2100.0   # 100 + 2 USD * 1000
    # gasto del comprador: 2100 + 400 = 2500; el proveedor de P0 se lleva 2100
    assert p.loc["P0", "ind_participacion_proveedor"] == round(100 * (1 - 2100 / 2500), 1)
    assert r["conversion_moneda"]["Dolar Estadounidense"] == {"filas": 1, "convertidas_a_pesos": 1}


def test_benford_usa_la_cifra_en_su_moneda_original():
    """30 montos en dolares que empiezan todos con 9 (USD 9.000-9.870): Benford
    mira la cifra escrita, no monto_ars, asi que entran aunque no se hayan
    podido convertir (monto_ars NaN) y dan bandera roja."""
    adj = oi._preparar_adjudicaciones(pd.DataFrame(
        [_adj(f"P{i}", "30-71443898-7", 9000.0 + 30 * i, moneda="Dolar Estadounidense") for i in range(30)]))
    assert adj["monto_ars"].isna().all()
    b = oi._benford_compradores(adj)
    assert b.loc[0, "montos_analizados"] == 30 and b.loc[0, "ind_benford"] == 0


def test_minimo_legal_si_esta_cargado_fuerza_cero(monkeypatch):
    monkeypatch.setitem(oi.PLAZOS_MINIMOS_LEGALES, "licitacion publica", 20)
    conv = pd.DataFrame([_conv("P1", pub="2026-03-02", ape="2026-03-16")])  # 10 dias habiles < 20
    r = oi.calcular(conv, pd.DataFrame([_adj("P1", "30-71443898-7", 1.0)]))
    fila = r["procesos"].iloc[0]
    assert fila["bajo_minimo_legal"] == True and fila["ind_plazo_publicacion"] == 0


def test_resumen_por_organismo_excluye_muestras_chicas():
    procesos = pd.DataFrame({"nro_saf": ["1"] * 30 + ["2"] * 3, "saf": ["A"] * 30 + ["B"] * 3,
                             **{c: [100.0] * 33 for c in oi.INDICADORES}, "indice_integridad": [100.0] * 33})
    r = oi.resumen_por_organismo(procesos, minimo_procesos=30)
    assert r["nro_saf"].tolist() == ["1"]


def test_bandera_roja_por_debajo_de_25_en_indicadores_por_cuantiles_y_continuos():
    base = {c: 100.0 for c in oi.INDICADORES}
    procesos = pd.DataFrame([
        {**base, "ind_plazo_publicacion": 0.9},            # bloque de empates casi todo en el rojo
        {**base, "ind_plazo_publicacion": 36.1},           # bloque mayormente fuera del rojo
        {**base, "ind_participacion_proveedor": 10.0},     # continuo: proveedor con el 90% del gasto
        {**base, "ind_participacion_proveedor": 30.0},     # 70% del gasto: no llega al rojo
        {**base, "ind_tipo_procedimiento": 0.0},
        {**base, "ind_tipo_procedimiento": 50.0},          # escala 0/50/100: solo el 0
    ])
    assert oi.bandera_roja(procesos).any(axis=1).tolist() == [True, False, True, False, True, False]


def test_cuit_de_spr_con_digito_verificador_repetido_es_el_mismo_proveedor():
    # Las filas SPR (solicitudes de provision) escriben el CUIT con el digito
    # verificador duplicado: 30-714438987-7 es 30-71443898-7. Sin corregirlo
    # el mismo proveedor quedaba con dos claves en los indicadores 8 y 9.
    adj = oi._preparar_adjudicaciones(pd.DataFrame([
        _adj("P0", "30-71443898-7", 100.0),
        _adj("P1", "30-714438987-7", 100.0, tipo="SPR"),
        _adj("P2", "30-714438981-7", 100.0, tipo="SPR"),   # penultimo != ultimo: no se toca
        _adj("P3", "DE811140297", 100.0),                  # proveedor del exterior: tal cual
    ]))
    assert adj["cuit_clave"].tolist() == ["30714438987", "30714438987", "30-714438981-7", "DE811140297"]


def test_resumen_general_cuenta_por_ejercicio_tramos_y_banderas():
    base = {c: 100.0 for c in oi.INDICADORES}
    procesos = pd.DataFrame([
        {**base, "ejercicio": "2025", "indice_integridad": 100.0},
        {**base, "ejercicio": "2025", "indice_integridad": 50.0, "ind_tipo_procedimiento": 0.0},
        {**base, "ejercicio": "2026", "indice_integridad": 5.0},
    ])
    r = oi.resumen_general(procesos)
    assert r["procesos"] == 3 and r["indice_promedio"] == 51.7
    assert r["pct_con_bandera_roja"] == 33.3
    assert r["por_ejercicio"][0] == {"ejercicio": "2025", "procesos": 2, "indice_promedio": 75.0,
                                     "pct_con_bandera_roja": 50.0}
    tramos = {(t["desde"], t["hasta"]): t["procesos"] for t in r["distribucion_indice"]}
    assert len(tramos) == 10 and sum(tramos.values()) == 3
    assert tramos[(90, 100)] == 1 and tramos[(50, 60)] == 1 and tramos[(0, 10)] == 1
    assert r["banderas_rojas_por_indicador"]["ind_tipo_procedimiento"] == 1


def test_resumen_general_vacio():
    assert oi.resumen_general(pd.DataFrame(columns=["ejercicio", "indice_integridad", *oi.INDICADORES]))["procesos"] == 0


def test_resumen_por_organismo_no_parte_un_saf_que_cambio_de_nombre():
    # mismo nro_saf con dos nombres (cambio entre ejercicios): una sola fila,
    # con el nombre mas frecuente y el total de procesos
    procesos = pd.DataFrame({"nro_saf": ["311"] * 40, "saf": ["Nombre viejo"] * 15 + ["Nombre nuevo"] * 25,
                             **{c: [100.0] * 40 for c in oi.INDICADORES}, "indice_integridad": [100.0] * 40})
    procesos.loc[:9, "ind_tipo_procedimiento"] = 0.0
    r = oi.resumen_por_organismo(procesos, minimo_procesos=30)
    assert r[["nro_saf", "saf", "procesos"]].values.tolist() == [["311", "Nombre nuevo", 40]]
    assert r["pct_procesos_con_alguna_bandera_roja"].iloc[0] == 25.0


def test_nombre_mas_frecuente_desempata_alfabeticamente():
    assert oi._nombre_mas_frecuente(pd.Series(["B", "A", "B", "A", None])) == "A"
    assert oi._nombre_mas_frecuente(pd.Series([None, None])) is None


def test_adjudicacion_con_otro_saf_uoc_se_atribuye_al_comprador_de_la_convocatoria():
    # la convocatoria es del SAF 1 / UOC 1; Adjudicaciones.csv trae SAF 9 / UOC 9
    # 30 montos: suficientes para Benford (ind. 7). Antes se calculaba para el
    # comprador 9|9 y se buscaba para el proceso con 1|1: quedaba sin valor.
    conv = pd.DataFrame([_conv(f"P{i}") for i in range(30)])
    adj = pd.DataFrame([_adj(f"P{i}", "30-71443898-7", float(100 + i), saf="9", uoc="9") for i in range(30)])
    r = oi.calcular(conv, adj)
    assert r["benford_compradores"]["comprador"].tolist() == ["1|1"]
    assert r["procesos"]["ind_benford"].notna().all()
    assert set(r["red"]["nro_saf"]) == {"1"}


def test_adjudicacion_sin_convocatoria_conserva_su_comprador():
    conv = pd.DataFrame([_conv("P1")])
    adj = pd.DataFrame([_adj("P1", "30-71443898-7", 1.0, saf="9"), _adj("X", "30-71443898-7", 1.0, saf="7")])
    out = oi._comprador_de_la_convocatoria(adj, conv)
    assert out["nro_saf"].tolist() == ["1", "7"]


def test_monto_negativo_no_lleva_la_participacion_por_encima_del_100():
    conv = pd.DataFrame([_conv(f"P{i}") for i in range(6)])
    adj = pd.DataFrame([_adj(f"P{i}", "30-71443898-7", 100.0) for i in range(5)]
                       + [_adj("P5", "30-71215475-2", -450.0)])
    r = oi.calcular(conv, adj)
    assert (r["procesos"]["ind_participacion_proveedor"].dropna() >= 0).all()
    assert (r["red"]["pct_gasto_saf"].dropna() <= 100).all()


def test_numero_de_proceso_repetido_no_tumba_el_calculo():
    conv = pd.DataFrame([_conv("P1"), _conv("P1"), _conv("P2")])
    r = oi.calcular(conv, pd.DataFrame([_adj("P1", "30-71443898-7", 10.0), _adj("P2", "30-71443898-7", 5.0)]))
    assert len(r["procesos"]) == 3 and set(r["red"]["nro_saf"]) == {"1"}


def test_proceso_sin_saf_no_desaparece_del_resumen():
    conv = pd.DataFrame([_conv(f"P{i}") for i in range(3)] + [{**_conv("X"), "nro_saf": None, "saf": None}])
    r = oi.calcular(conv, pd.DataFrame([_adj("X", "30-71443898-7", 10.0)]))
    org = oi.resumen_por_organismo(r["procesos"], minimo_procesos=1)
    assert org["procesos"].sum() == 4 and oi.SIN_DATO in org["nro_saf"].tolist()
    assert r["calidad_datos"]["faltantes"]["convocatorias"]["nro_saf"]["pct_faltante"] == 25.0


def test_procesos_fuera_del_calendario_de_feriados_se_informan():
    p = pd.DataFrame({"fecha_publicacion": pd.to_datetime(["2015-12-01", "2020-01-02", None]),
                      "fecha_apertura": pd.to_datetime(["2016-01-05", "2020-01-10", "2031-03-01"])})
    assert oi.procesos_fuera_de_cobertura(p, {"desde": 2016, "hasta": 2027}) == {"procesos": 2, "anios": [2015, 2031]}


def test_calidad_informa_peso_de_duplicadas_y_siguiente_orden_de_merito():
    conv = pd.DataFrame([_conv("P1")])
    adj = pd.DataFrame([_adj("P1", "30-71443898-7", 10.0), _adj("P1", "30-71443898-7", 10.0),
                        _adj("P1", "30-71215475-2", 80.0, tipo="Siguiente Orden de Mérito")])
    c = oi.calcular(conv, adj)["calidad_datos"]
    assert c["duplicacion"]["adjudicaciones_filas_identicas_pct_monto_pesos"] == 10.0
    assert c["siguiente_orden_de_merito"] == {**c["siguiente_orden_de_merito"], "filas": 1, "pct_monto_pesos": 80.0}


def test_fecha_de_apertura_imposible_es_faltante_y_se_cuenta_en_calidad():
    conv = pd.DataFrame([_conv("P1"), _conv("P2", ape="2099-12-31")])
    adj = pd.DataFrame([_adj("P1", "30-71443898-7", 10.0)])
    r = oi.calcular(conv, adj)
    p = r["procesos"].set_index("numero_procedimiento")
    assert pd.isna(p.loc["P2", "fecha_apertura"]) and pd.isna(p.loc["P2", "ind_plazo_publicacion"])
    assert p.loc["P1", "dias_habiles_publicacion"] == 10
    assert r["calidad_datos"]["atipicos"]["fechas_imposibles"]["fecha_apertura"] == 1
    assert conv.loc[1, "fecha_apertura"] == pd.Timestamp("2099-12-31")  # no toca el DataFrame de entrada


def test_fecha_imposible_tolera_hasta_un_anio_adelante():
    hoy = pd.Timestamp("2026-12-12")
    s = pd.Series(pd.to_datetime(["2027-06-01", "2027-12-13", None]))
    assert onc_validacion.fecha_imposible(s, hoy).tolist() == [False, True, False]


def test_apertura_mas_de_un_anio_despues_de_la_publicacion_es_faltante():
    # error de año tipico: publicado 2025-03-02, apertura 2026-03-16 (un año de mas)
    conv = pd.DataFrame([_conv("P1", pub="2025-03-02", ape="2026-03-16"), _conv("P2", pub="2025-03-02", ape="2025-12-20")])
    assert onc_validacion.apertura_imposible(conv).tolist() == [True, False]
    p = oi.calcular(conv, pd.DataFrame([_adj("P2", "30-71443898-7", 1.0, fecha="2026-01-10")]))["procesos"]
    assert p["fecha_apertura"].isna().tolist() == [True, False]
