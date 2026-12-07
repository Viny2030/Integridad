import pandas as pd

from indicadores.ejecucion import tabla_ejecucion, resumen_ejecucion_por_organismo, _ETAPA_CON_PAGO

_ETAPA_SIN_PAGO = "ADJUDICADO"


def _fila(organismo, etapa, monto_tgn="999.999,00"):
    return {
        "fecha": "2026-12-01",
        "organismo_contratante": organismo,
        "tipo_proceso_bora": "Licitacion Publica 1/26",
        "proveedor_adjudicado": "PROV SA",
        "cuit_proveedor": "30-11111111-1",
        "etapa": etapa,
        "monto_cobrado_tgn": monto_tgn,
    }


def test_tabla_vacia_devuelve_columna_pago_tgn_detectado():
    resultado = tabla_ejecucion(df=pd.DataFrame())
    assert resultado.empty
    assert "pago_tgn_detectado" in resultado.columns


def test_pago_tgn_detectado_solo_para_la_etapa_con_pago():
    df = pd.DataFrame([_fila("A", _ETAPA_CON_PAGO), _fila("A", _ETAPA_SIN_PAGO)])
    resultado = tabla_ejecucion(df=df)
    assert resultado["pago_tgn_detectado"].tolist() == [True, False]


def test_tabla_no_expone_montos_tgn():
    # monto_cobrado_tgn esta contaminado entre organismos en origen: no debe salir.
    df = pd.DataFrame([_fila("A", _ETAPA_CON_PAGO)])
    resultado = tabla_ejecucion(df=df)
    assert "monto_cobrado_tgn" not in resultado.columns


def test_tabla_no_modifica_el_dataframe_de_entrada():
    df = pd.DataFrame([_fila("A", _ETAPA_CON_PAGO)])
    tabla_ejecucion(df=df)
    assert "pago_tgn_detectado" not in df.columns


def test_tabla_vacia_no_modifica_el_dataframe_de_entrada():
    df = pd.DataFrame()
    tabla_ejecucion(df=df)
    assert "pago_tgn_detectado" not in df.columns


def test_pago_se_lee_de_organismo_con_pagos_aunque_etapa_diga_sin_cuit():
    # Caso real (2026-12-07): en origen etapa prioriza "SIN CUIT EXTRAIDO"
    # sobre el pago, pero el organismo SI tiene pagos TGN.
    df = pd.DataFrame([
        {**_fila("A", "⚠️ SIN CUIT EXTRAÍDO"), "organismo_con_pagos_tgn": "✅ SÍ"},
        {**_fila("A", "✅ ADJUDICADO (sin pago aún)"), "organismo_con_pagos_tgn": "❌ NO"},
        {**_fila("A", _ETAPA_CON_PAGO), "organismo_con_pagos_tgn": "✅ SÍ"},
    ])
    resultado = tabla_ejecucion(df=df)
    assert resultado["pago_tgn_detectado"].tolist() == [True, False, True]


def test_organismo_con_pagos_tolera_variantes_sin_emoji_ni_acento():
    df = pd.DataFrame([
        {**_fila("A", _ETAPA_SIN_PAGO), "organismo_con_pagos_tgn": "SI"},
        {**_fila("A", _ETAPA_SIN_PAGO), "organismo_con_pagos_tgn": "sí"},
        {**_fila("A", _ETAPA_SIN_PAGO), "organismo_con_pagos_tgn": None},
    ])
    resultado = tabla_ejecucion(df=df)
    assert resultado["pago_tgn_detectado"].tolist() == [True, True, False]


def test_resumen_excluye_organismos_bajo_el_minimo_de_procesos():
    df = pd.DataFrame([_fila("A", _ETAPA_CON_PAGO)])  # 1 < minimo 2
    resultado = resumen_ejecucion_por_organismo(df=df, minimo_procesos=2)
    assert resultado.empty


def test_resumen_calcula_porcentaje_sin_pago():
    df = pd.DataFrame([
        _fila("A", _ETAPA_CON_PAGO),
        _fila("A", _ETAPA_SIN_PAGO),
        _fila("A", _ETAPA_SIN_PAGO),
        _fila("A", _ETAPA_SIN_PAGO),
    ])
    fila = resumen_ejecucion_por_organismo(df=df, minimo_procesos=2).iloc[0]
    assert fila["procesos_evaluados"] == 4
    assert fila["con_pago_tgn_detectado"] == 1
    assert fila["sin_pago_tgn_detectado"] == 3
    assert fila["pct_sin_pago_tgn_detectado"] == 75.0
    assert fila["revisar_manualmente"] == False


def test_revisar_manualmente_cuando_ningun_proceso_tiene_pago():
    df = pd.DataFrame([_fila("A", _ETAPA_SIN_PAGO), _fila("A", _ETAPA_SIN_PAGO)])
    fila = resumen_ejecucion_por_organismo(df=df, minimo_procesos=2).iloc[0]
    assert fila["pct_sin_pago_tgn_detectado"] == 100.0
    assert fila["revisar_manualmente"] == True


def test_resumen_fusiona_variantes_del_mismo_organismo_y_ordena_desc():
    df = pd.DataFrame([
        _fila("Ministerio de Salud", _ETAPA_CON_PAGO),
        _fila("MINISTERIO DE SALUD", _ETAPA_CON_PAGO),
        _fila("Organismo B", _ETAPA_SIN_PAGO),
        _fila("Organismo B", _ETAPA_SIN_PAGO),
    ])
    resultado = resumen_ejecucion_por_organismo(df=df, minimo_procesos=2)
    assert len(resultado) == 2  # las dos variantes de Salud cuentan como un organismo
    assert resultado["pct_sin_pago_tgn_detectado"].tolist() == [100.0, 0.0]
