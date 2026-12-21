import gzip
import os

import pytest

from fuentes import comprar_ofertas as co
from tareas import lector_auxiliar as la

NUMS = ["1-0001-LPR25", "1-0002-LPR25", "1-0003-LPR25", "1-0004-LPR25"]


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "DIR_RAW", str(tmp_path))
    return tmp_path


def _leer_pagina(numero):
    with gzip.open(co._ruta(numero), "rt", encoding="utf-8") as f:
        return f.read()


def test_orden_fin_va_de_atras_para_adelante():
    assert la.orden_de_lectura(NUMS, "fin") == NUMS[::-1]


def test_orden_mitad_parte_de_la_mitad():
    assert la.orden_de_lectura(NUMS, "mitad") == NUMS[2:]
    assert la.orden_de_lectura(NUMS[:3], "mitad") == NUMS[1:3]


def test_guardar_escribe_y_no_deja_temporales(cache):
    assert la.guardar_pagina("<html>ñ</html>", co._ruta(NUMS[0]), "fin")
    assert _leer_pagina(NUMS[0]) == "<html>ñ</html>"
    assert not [f for f in os.listdir(cache) if f.endswith(".tmp")]


def test_guardar_no_pisa_la_pagina_de_otro_lector(cache):
    la.guardar_pagina("primera", co._ruta(NUMS[0]), "fin")
    assert not la.guardar_pagina("segunda", co._ruta(NUMS[0]), "mitad")
    assert _leer_pagina(NUMS[0]) == "primera"


def test_leer_saltea_lo_guardado_y_cuenta_lo_nuevo(cache, monkeypatch):
    la.guardar_pagina("vieja", co._ruta(NUMS[3]), "fin")
    pedidos = []
    monkeypatch.setattr(co, "nueva_sesion", lambda: ("sesion", {}))
    monkeypatch.setattr(co, "bajar_html", lambda s, vs, n: pedidos.append(n) or f"<p>{n}</p>")
    assert la.leer(NUMS, "fin", pausa=0) == 3
    assert pedidos == [NUMS[2], NUMS[1], NUMS[0]]
    assert _leer_pagina(NUMS[3]) == "vieja"


def test_leer_sigue_si_una_pagina_falla(cache, monkeypatch, capsys):
    monkeypatch.setattr(co, "nueva_sesion", lambda: ("sesion", {}))

    def bajar(s, vs, n):
        if n == NUMS[2]:
            raise TimeoutError
        return "<p>ok</p>"

    monkeypatch.setattr(co, "bajar_html", bajar)
    assert la.leer(NUMS, "mitad", pausa=0) == 1
    assert "TimeoutError" in capsys.readouterr().out
    assert not os.path.exists(co._ruta(NUMS[2]))


def test_leer_no_guarda_paginas_vacias(cache, monkeypatch):
    monkeypatch.setattr(co, "nueva_sesion", lambda: ("sesion", {}))
    monkeypatch.setattr(co, "bajar_html", lambda s, vs, n: None)
    assert la.leer(NUMS, "fin", pausa=0) == 0
    assert os.listdir(cache) == []


def test_leer_abre_la_sesion_una_sola_vez(cache, monkeypatch):
    sesiones = []
    monkeypatch.setattr(co, "nueva_sesion", lambda: sesiones.append(1) or ("sesion", {}))
    monkeypatch.setattr(co, "bajar_html", lambda s, vs, n: "<p>x</p>")
    la.leer(NUMS, "fin", pausa=0)
    assert len(sesiones) == 1
