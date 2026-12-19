import pandas as pd

from indicadores import confiabilidad as conf


def _resumen(pct_directa, otras):
    df = pd.DataFrame({"organismo_canonico": [f"O{i}" for i in range(len(otras))],
                       "pct_via_directa": pct_directa, "score_otras_alertas": otras})
    df["score_apertura"] = 100 - df["pct_via_directa"]
    df["score_integridad_compuesto"] = (df["score_apertura"] + df["score_otras_alertas"]) / 2
    return df


def test_colinealidad_propia_detecta_componente_casi_constante(monkeypatch):
    """score_otras_alertas casi no varia: el compuesto se mueve solo por la
    apertura y eso tiene que salir como hallazgo, con la nota que lo explica."""
    monkeypatch.setattr(conf, "resumen_por_organismo",
                        lambda df: _resumen([0, 20, 50, 80, 100], [100, 100, 100, 100, 95]))
    r = conf._resumen_colinealidad_propia(None)
    assert r["ok"] is False
    assert {(p["dimension_a"], p["dimension_b"]) for p in r["pares_inesperados"]} >= {
        ("score_apertura", "score_integridad_compuesto")}
    assert [v["componente"] for v in r["componentes_con_varianza_baja"]] == ["score_otras_alertas"]
    assert "score_otras_alertas" in r["nota"]


def test_colinealidad_propia_el_par_esperado_no_es_hallazgo(monkeypatch):
    """pct_via_directa y score_apertura son la misma escala invertida a
    proposito; con un componente 'otras' que varia por su cuenta, no hay alerta."""
    monkeypatch.setattr(conf, "resumen_por_organismo",
                        lambda df: _resumen([0, 25, 50, 75, 100, 0, 25, 50, 75, 100],
                                            [0, 100, 0, 100, 0, 100, 0, 100, 0, 100]))
    r = conf._resumen_colinealidad_propia(None)
    assert [(p["dimension_a"], p["dimension_b"]) for p in r["pares_correlacionados"]] == [
        ("pct_via_directa", "score_apertura")]
    assert r["pares_inesperados"] == []
    assert r["ok"] is True and r["nota"] is None


def test_resumen_benford_lista_solo_los_organismos_con_alerta(monkeypatch):
    r_benford = pd.DataFrame({
        "organismo_canonico": ["A", "B"], "procesos_analizados": [500, 400],
        "chi_cuadrado": [30.0, 5.0], "mad": [0.02, 0.004],
        "conformidad_nigrini": ["no conforme", "cercana"], "alerta_benford": [True, False]})
    monkeypatch.setattr(conf, "analizar_benford", lambda df: r_benford)
    r = conf._resumen_benford(None)
    assert r["organismos_evaluados"] == 2 and r["organismos_con_alerta"] == 1
    assert [d["organismo_canonico"] for d in r["detalle"]] == ["A"]
    assert "MAD" in r["criterio"]


def test_resumenes_vacios_no_fallan(monkeypatch):
    vacio = lambda df: pd.DataFrame()
    monkeypatch.setattr(conf, "analizar_benford", vacio)
    monkeypatch.setattr(conf, "concentracion_por_organismo", vacio)
    monkeypatch.setattr(conf, "auditar_calidad", vacio)
    assert conf._resumen_benford(None)["organismos_evaluados"] == 0
    assert conf._resumen_concentracion(None)["organismos_con_alerta"] == 0
    assert conf._resumen_calidad(None)["indice_completitud_promedio"] is None


def test_ficha_descarga_contratos_una_sola_vez_y_la_comparte(monkeypatch):
    descargas = []
    df = object()

    def obtener():
        descargas.append(1)
        return df

    recibidos = []
    monkeypatch.setattr(conf, "obtener_contratos", obtener)
    for nombre in ["_resumen_benford", "_resumen_concentracion", "_resumen_calidad",
                   "_resumen_colinealidad_propia", "_resumen_cruce_funcionario_proveedor"]:
        monkeypatch.setattr(conf, nombre, lambda d, n=nombre: recibidos.append(d) or {"fn": n})

    ficha = conf.ficha_confiabilidad()

    assert len(descargas) == 1
    assert len(recibidos) == 5 and all(d is df for d in recibidos)
    assert set(ficha["metricas_recalculadas_en_vivo"]) == {
        "benford", "concentracion_gasto", "calidad_datos", "colinealidad_score_propio",
        "cruce_funcionario_proveedor"}
    assert ficha["hallazgos_de_investigacion_puntual"]["meta_auditoria_monitor"]["fecha"] == "2026-11"
