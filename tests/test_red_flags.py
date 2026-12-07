import pandas as pd

from indicadores.red_flags import tabla_red_flags, resumen_por_organismo, _clasificar_tipo, _flags_independientes


def test_clasificar_tipo_reconoce_las_4_vias():
    assert _clasificar_tipo("Contratación Directa 18/2026") == "directa"
    assert _clasificar_tipo("Licitación Pública 11/26") == "abierta"
    assert _clasificar_tipo("Licitación Privada 5/2026") == "privada"
    assert _clasificar_tipo("Subasta Pública 1/2026") == "subasta"
    assert _clasificar_tipo("Contratación LISTADO DE OC MENSUAL") == "sin_clasificar"
    assert _clasificar_tipo(None) == "sin_clasificar"


def test_flags_independientes_excluye_la_senial_de_via_directa():
    """La via directa ya se mide por separado (pct_via_directa); contarla de
    nuevo aca duplicaria la misma senial bajo otro nombre."""
    indicadores = "⚠️ Contratacion directa | 🚫 Proveedor unico | texto sin marcar"
    resultado = _flags_independientes(indicadores)
    assert resultado == ["🚫 Proveedor unico"]


def test_flags_independientes_tolera_no_string():
    assert _flags_independientes(None) == []
    assert _flags_independientes(float("nan")) == []


def _fila(organismo, tipo, indicadores=""):
    return {"organismo_contratante": organismo, "tipo_proceso_bora": tipo, "indicadores_riesgo": indicadores}


def test_pct_via_directa_100_cuando_todo_es_directa():
    df = pd.DataFrame([_fila("A", "Contratación Directa 1/2026") for _ in range(3)])
    resumen = resumen_por_organismo(df)
    fila = resumen.iloc[0]
    assert fila["pct_via_directa"] == 100.0
    assert fila["score_apertura"] == 0.0


def test_pct_via_directa_0_cuando_todo_es_licitacion_publica():
    df = pd.DataFrame([_fila("A", "Licitación Pública 1/2026") for _ in range(3)])
    resumen = resumen_por_organismo(df)
    fila = resumen.iloc[0]
    assert fila["pct_via_directa"] == 0.0
    assert fila["score_apertura"] == 100.0


def test_score_compuesto_promedia_apertura_y_otras_alertas():
    df = pd.DataFrame([
        _fila("A", "Licitación Pública 1/2026", "⚠️ Proveedor unico"),
        _fila("A", "Licitación Pública 2/2026", ""),
    ])
    resumen = resumen_por_organismo(df)
    fila = resumen.iloc[0]
    # score_apertura = 100 (0% via directa); score_otras_alertas promedio de
    # [100-20, 100] = 90; compuesto = (100+90)/2 = 95
    assert fila["score_apertura"] == 100.0
    assert fila["score_otras_alertas"] == 90.0
    assert fila["score_integridad_compuesto"] == 95.0


def test_tabla_red_flags_no_rompe_con_organismo_vacio():
    df = pd.DataFrame(columns=["organismo_contratante", "tipo_proceso_bora", "indicadores_riesgo"])
    resultado = tabla_red_flags(df)
    assert resultado.empty


def test_clasificar_tipo_tolera_acentos_mezclados():
    assert _clasificar_tipo("Licitacion Pública 3/26") == "abierta"
    assert _clasificar_tipo("Licitación Publica 3/26") == "abierta"
    assert _clasificar_tipo("LICITACIÓN PRIVADA 1/26") == "privada"


def test_flags_independientes_reconoce_advertencia_sin_selector_de_variante():
    assert _flags_independientes("⚠ Precio alto | ⚠️ Otro") == ["⚠ Precio alto", "⚠️ Otro"]
