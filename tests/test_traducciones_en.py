"""Toda explicacion que la pagina muestra en ingles tiene que tener traduccion."""
import pytest

import main
from indicadores.accesibilidad import ficha_accesibilidad
from indicadores.onc_validacion import variables_minimas
from indicadores.traducciones_en import TEXTOS, traducir

PROSA = {"criterio", "justificacion", "formato", "tratamiento", "fechas_imposibles_tratamiento", "nota", "variable", "grupo"}


def _prosa(dato, clave=""):
    if isinstance(dato, dict):
        for k, v in dato.items():
            yield from _prosa(v, k)
    elif isinstance(dato, list):
        for v in dato:
            yield from _prosa(v, clave)
    elif isinstance(dato, str) and dato and clave in PROSA:
        yield dato


@pytest.mark.parametrize("dato", [ficha_accesibilidad(), variables_minimas()], ids=["fuentes", "variables"])
def test_no_queda_prosa_sin_traducir(dato):
    assert [t for t in _prosa(dato) if t not in TEXTOS] == []


def test_traducir_cambia_textos_y_nombres_de_fuente_pero_no_claves():
    en = traducir(ficha_accesibilidad())
    assert "ArgentinaDatos (holidays)" in en["fichas"]
    assert en["criterio"].startswith("D2.2 section 5.2.4")
    assert set(en) == set(ficha_accesibilidad())


def test_la_api_responde_en_ingles_solo_si_se_pide():
    cliente = main.app.test_client()
    assert cliente.get("/api/accesibilidad").get_json()["criterio"].startswith("D2.2 sección")
    assert cliente.get("/api/accesibilidad?lang=en").get_json()["criterio"].startswith("D2.2 section")
