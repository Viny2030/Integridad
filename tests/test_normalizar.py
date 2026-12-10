import pandas as pd

from fuentes.normalizar import mapear_organismos


def test_fila_sin_organismo_no_tumba_la_normalizacion():
    df = pd.DataFrame({"organismo_contratante": ["Ministerio X", None]})
    resultado = mapear_organismos(df)
    assert resultado["organismo_canonico"].tolist() == ["Ministerio X", "SIN_ORGANISMO"]


def test_dataframe_vacio():
    resultado = mapear_organismos(pd.DataFrame(columns=["organismo_contratante"]))
    assert resultado.empty
    assert "organismo_canonico" in resultado.columns


def test_reporte_fusiones_sin_ninguna_fusion_devuelve_tabla_vacia():
    from fuentes.normalizar import reporte_fusiones
    resultado = reporte_fusiones(pd.DataFrame({"organismo_contratante": ["A", "B"]}))
    assert resultado.empty
    assert list(resultado.columns) == ["organismo_canonico", "variantes_fusionadas", "nombres_originales"]
