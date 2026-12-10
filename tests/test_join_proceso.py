import pandas as pd

from cruces.join_proceso import cruzar_llamado_adjudicacion


def test_llamado_encontrado_antes_de_la_adjudicacion():
    licitaciones = pd.DataFrame([
        {"organismo": "ARMADA ARGENTINA", "tipo_proceso": "Licitación Pública 11/26",
         "fecha_publicacion": "2026-11-20"},
    ])
    adjudicaciones = pd.DataFrame([
        {"organismo_contratante": "ARMADA ARGENTINA", "tipo_proceso": "Licitación Pública 11/26",
         "fecha_publicacion": "2026-12-04"},
    ])
    resultado = cruzar_llamado_adjudicacion(licitaciones, adjudicaciones)
    assert resultado.loc[0, "llamado_publicado"] == True
    assert resultado.loc[0, "dias_entre_llamado_y_adjudicacion"] == 14


def test_sin_llamado_en_la_ventana_consultada():
    licitaciones = pd.DataFrame(columns=["organismo", "tipo_proceso", "fecha_publicacion"])
    adjudicaciones = pd.DataFrame([
        {"organismo_contratante": "ARMADA ARGENTINA", "tipo_proceso": "Licitación Pública 11/26",
         "fecha_publicacion": "2026-12-04"},
    ])
    resultado = cruzar_llamado_adjudicacion(licitaciones, adjudicaciones)
    assert resultado.loc[0, "llamado_publicado"] == False
    assert pd.isna(resultado.loc[0, "dias_entre_llamado_y_adjudicacion"])


def test_match_espurio_con_llamado_posterior_se_descarta():
    """Si el 'llamado' encontrado por la clave aparece DESPUES de la
    adjudicacion, no es el mismo proceso -- otro con igual numero de
    proceso y organismo en una fecha distinta -- y no debe contarse como
    llamado publicado real."""
    licitaciones = pd.DataFrame([
        {"organismo": "ARMADA ARGENTINA", "tipo_proceso": "Licitación Pública 11/26",
         "fecha_publicacion": "2026-12-10"},
    ])
    adjudicaciones = pd.DataFrame([
        {"organismo_contratante": "ARMADA ARGENTINA", "tipo_proceso": "Licitación Pública 11/26",
         "fecha_publicacion": "2026-12-04"},
    ])
    resultado = cruzar_llamado_adjudicacion(licitaciones, adjudicaciones)
    assert resultado.loc[0, "llamado_publicado"] == False


def test_republicacion_usa_la_fecha_mas_temprana():
    """Si el llamado aparece dos veces (republicado), la fecha que importa
    es la del llamado ORIGINAL, no la de la republicacion."""
    licitaciones = pd.DataFrame([
        {"organismo": "ARMADA ARGENTINA", "tipo_proceso": "Licitación Pública 11/26",
         "fecha_publicacion": "2026-11-28"},
        {"organismo": "ARMADA ARGENTINA", "tipo_proceso": "Licitación Pública 11/26",
         "fecha_publicacion": "2026-11-20"},
    ])
    adjudicaciones = pd.DataFrame([
        {"organismo_contratante": "ARMADA ARGENTINA", "tipo_proceso": "Licitación Pública 11/26",
         "fecha_publicacion": "2026-12-04"},
    ])
    resultado = cruzar_llamado_adjudicacion(licitaciones, adjudicaciones)
    assert resultado.loc[0, "fecha_publicacion_llamado"] == "2026-11-20"


def test_adjudicaciones_vacio_no_rompe():
    licitaciones = pd.DataFrame(columns=["organismo", "tipo_proceso", "fecha_publicacion"])
    adjudicaciones = pd.DataFrame(columns=["organismo_contratante", "tipo_proceso", "fecha_publicacion"])
    resultado = cruzar_llamado_adjudicacion(licitaciones, adjudicaciones)
    assert resultado.empty


def test_mismo_organismo_con_grafia_distinta_en_cada_fuente_cruza_igual():
    # el nombre canonico se elige por frecuencia DENTRO de cada DataFrame: aca
    # gana "MINISTERIO DE SALUD" en licitaciones y "Ministerio de Salud" en
    # adjudicaciones. El cruce tiene que ir por la clave normalizada, no por
    # el canonico, o el par se pierde.
    licitaciones = pd.DataFrame([
        {"organismo": "Ministerio de Salud", "tipo_proceso": "LP 1/26", "fecha_publicacion": "2026-11-01"},
        {"organismo": "MINISTERIO DE SALUD", "tipo_proceso": "LP 2/26", "fecha_publicacion": "2026-11-02"},
        {"organismo": "MINISTERIO DE SALUD", "tipo_proceso": "LP 3/26", "fecha_publicacion": "2026-11-03"},
    ])
    adjudicaciones = pd.DataFrame([
        {"organismo_contratante": "Ministerio de Salud", "tipo_proceso": "LP 1/26",
         "fecha_publicacion": "2026-12-01"},
    ])
    resultado = cruzar_llamado_adjudicacion(licitaciones, adjudicaciones)
    assert resultado.loc[0, "llamado_publicado"] == True
    assert resultado.loc[0, "dias_entre_llamado_y_adjudicacion"] == 30


def test_republicacion_toma_la_fecha_mas_temprana_como_fecha_y_no_como_texto():
    # "2026-9-30" < "2026-10-01" en fecha, pero no como texto
    licitaciones = pd.DataFrame([
        {"organismo": "ARMADA ARGENTINA", "tipo_proceso": "LP 5/26", "fecha_publicacion": "2026-10-01"},
        {"organismo": "ARMADA ARGENTINA", "tipo_proceso": "LP 5/26", "fecha_publicacion": "2026-9-30"},
    ])
    adjudicaciones = pd.DataFrame([
        {"organismo_contratante": "ARMADA ARGENTINA", "tipo_proceso": "LP 5/26",
         "fecha_publicacion": "2026-10-10"},
    ])
    resultado = cruzar_llamado_adjudicacion(licitaciones, adjudicaciones)
    assert resultado.loc[0, "dias_entre_llamado_y_adjudicacion"] == 10
