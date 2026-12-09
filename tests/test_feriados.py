import numpy as np
import pandas as pd
import pytest

from fuentes import feriados as fer
from tareas import actualizar_feriados as act


def test_calendario_versionado_cubre_todo_compr_ar_sin_fechas_repetidas():
    f = fer.cargar_feriados()
    assert list(f.columns) == fer.COLUMNAS
    assert f["fecha"].is_unique
    assert pd.to_datetime(f["fecha"], format="%Y-%m-%d").notna().all()
    anios = f["fecha"].str[:4].astype(int)
    assert set(range(2016, 2027)) <= set(anios)   # COMPR.AR arranca en 2016
    assert anios.value_counts().min() >= 15       # ningun anio cargado a medias
    assert set(f["tipo"]) <= {"inamovible", "trasladable", "puente"}


@pytest.mark.parametrize("fecha", [
    "2016-07-08",   # puente (Decreto 1768/2013)
    "2018-04-30",   # puente que faltaba en nolaborables (Decreto 923/2017)
    "2018-03-30",   # Viernes Santo coincidente con Pascuas judias
    "2020-03-31",   # Malvinas trasladado por el Decreto 297/2020
    "2022-09-02",   # feriado por DNU 573/2022
    "2022-12-20",   # feriado por DNU
    "2026-11-09",   # visita papal
])
def test_feriados_puntuales_presentes(fecha):
    assert np.datetime64(fecha) in fer.fechas_feriado()


def test_jueves_santo_no_cuenta_como_feriado():
    assert np.datetime64("2018-03-29") not in fer.fechas_feriado()
    assert np.datetime64("2026-04-02") in fer.fechas_feriado()   # Malvinas, que ese anio cae jueves santo


def test_sin_archivo_el_calendario_queda_vacio(tmp_path):
    ruta = str(tmp_path / "no_existe.csv")
    assert len(fer.fechas_feriado(ruta)) == 0
    assert fer.cobertura(ruta) == {"desde": None, "hasta": None, "feriados": 0}


def test_actualizar_reemplaza_anios_de_la_api_y_conserva_los_anteriores(tmp_path, monkeypatch):
    ruta = str(tmp_path / "feriados.csv")
    pd.DataFrame([["2018-04-30", "puente", "Puente", "Decreto 923/2017"],
                  ["2021-01-01", "inamovible", "viejo", "x"],
                  ["2022-05-18", "inamovible", "Censo", "x"]], columns=fer.COLUMNAS).to_csv(ruta, index=False)
    api = {2021: [["2021-01-01", "inamovible", "Año nuevo", act.FUENTE], ["2021-05-24", "puente", "P", act.FUENTE]],
           2022: []}  # 2022 sin datos en la API: se conserva

    monkeypatch.setattr(act, "descargar_anio", lambda anio: api.get(anio, []))
    act.actualizar(ruta, hasta=2022)

    f = fer.cargar_feriados(ruta).set_index("fecha")
    assert list(f.index) == ["2018-04-30", "2021-01-01", "2021-05-24", "2022-05-18"]
    assert f.loc["2021-01-01", "nombre"] == "Año nuevo"
    assert f.loc["2022-05-18", "nombre"] == "Censo"
