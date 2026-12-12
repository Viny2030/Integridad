from datetime import date

import pytest

from tareas import registrar_esquemas as re_


def test_firma_no_depende_del_orden_de_las_claves():
    assert re_.firma({"a": 1, "b": [1, 2]}) == re_.firma({"b": [1, 2], "a": 1})
    assert re_.firma({"a": 1}) != re_.firma({"a": 2})
    assert len(re_.firma({})) == 16


def test_leer_registro_inexistente_devuelve_lista_vacia(tmp_path):
    assert re_.leer_registro(str(tmp_path / "no_existe.jsonl")) == []


def test_main_registra_ok_y_fallas_sin_frenar_las_demas(tmp_path, monkeypatch):
    def caida():
        raise RuntimeError("HTTP 503")
    monkeypatch.setattr(re_, "FUENTES", {"buena": lambda: {"columnas": ["x"]}, "caida": caida})
    ruta = str(tmp_path / "sub" / "registro.jsonl")

    re_.main(ruta)

    filas = {r["fuente"]: r for r in re_.leer_registro(ruta)}
    hoy = date.today().isoformat()
    assert filas["buena"]["ok"] is True and filas["buena"]["fecha"] == hoy
    assert filas["buena"]["firma"] == re_.firma({"columnas": ["x"]})
    assert filas["caida"]["ok"] is False and filas["caida"]["firma"] is None
    assert "503" in filas["caida"]["detalle"]


def test_main_no_repite_fuentes_ya_registradas_ok_hoy_pero_reintenta_las_fallidas(tmp_path, monkeypatch):
    llamadas = []
    estado = {"caida_ok": False}

    def buena():
        llamadas.append("buena")
        return {"v": 1}

    def a_veces():
        llamadas.append("a_veces")
        if not estado["caida_ok"]:
            raise RuntimeError("timeout")
        return {"v": 2}

    monkeypatch.setattr(re_, "FUENTES", {"buena": buena, "a_veces": a_veces})
    ruta = str(tmp_path / "registro.jsonl")

    re_.main(ruta)
    estado["caida_ok"] = True
    re_.main(ruta)

    assert llamadas == ["buena", "a_veces", "a_veces"]
    registros = re_.leer_registro(ruta)
    assert [(r["fuente"], r["ok"]) for r in registros] == [("buena", True), ("a_veces", False), ("a_veces", True)]


def test_esquema_comprar_salta_los_dias_vacios(monkeypatch):
    dias = {"2026-12-05": {"fecha": "2026-12-05", "comprar": [{"a": 1, "b": 2}], "tgn": []},
            "2026-12-06": {"fecha": "2026-12-06", "comprar": [], "tgn": []}}  # sabado: snapshot vacio
    monkeypatch.setattr(re_.comprar, "obtener_dias_disponibles", lambda: list(dias))
    monkeypatch.setattr(re_.comprar, "obtener_datos_dia", lambda f: dias[f])

    r = re_.esquema_comprar()

    assert r["dia_observado"] == "2026-12-05"
    assert r["claves"] == ["comprar", "fecha", "tgn"]
    assert r["columnas"] == {"comprar": ["a", "b"]}  # una lista vacia no aporta columnas


def test_esquema_comprar_sin_filas_falla(monkeypatch):
    monkeypatch.setattr(re_.comprar, "obtener_dias_disponibles", lambda: ["2026-12-06"])
    monkeypatch.setattr(re_.comprar, "obtener_datos_dia", lambda f: {"comprar": []})
    with pytest.raises(RuntimeError):
        re_.esquema_comprar()


def test_cada_ficha_de_accesibilidad_con_estabilidad_pendiente_tiene_registro_diario():
    # si una ficha dice "completar" y su nombre no esta en FUENTES, queda
    # "observando (0 de 7 dias)" para siempre
    from indicadores.accesibilidad import FICHA_ACCESIBILIDAD
    pendientes = {f for f, c in FICHA_ACCESIBILIDAD.items() if c["estable_entre_requests"] == "completar"}
    assert pendientes <= set(re_.FUENTES)


def test_esquema_onc_lee_solo_el_encabezado(monkeypatch):
    class Resp:
        def __init__(self, url):
            self.url = url
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def raise_for_status(self):
            pass
        def iter_content(self, chunk_size):
            yield "﻿Número Procedimiento;Nro SAF\n1;2\n".encode("utf-8")
            raise AssertionError("no deberia seguir leyendo")

    monkeypatch.setattr(re_.requests, "get", lambda url, **kw: Resp(url))
    # la validacion de columnas de esquema_onc se prueba aparte (abajo)
    assert re_._primera_linea("https://x/Convocatorias.csv") == "Número Procedimiento;Nro SAF"


def test_main_sale_con_1_si_fallan_todas_las_fuentes(tmp_path, monkeypatch):
    def caida():
        raise RuntimeError("HTTP 503")
    monkeypatch.setattr(re_, "FUENTES", {"a": caida, "b": caida})
    assert re_.main(str(tmp_path / "r.jsonl")) == 1
    monkeypatch.setattr(re_, "FUENTES", {"a": caida, "b": lambda: {"v": 1}})
    assert re_.main(str(tmp_path / "r2.jsonl")) == 0


def test_esquema_onc_falla_si_falta_una_columna_que_usa_el_calculo(monkeypatch):
    from fuentes import onc_comprar
    cabeceras = {"convocatorias": list(onc_comprar.COLUMNAS_CONVOCATORIAS),
                 "adjudicaciones": [c for c in onc_comprar.COLUMNAS_ADJUDICACIONES if c != "CUIT"]}
    por_url = {onc_comprar.URLS[n]: ";".join(c) for n, c in cabeceras.items()}
    monkeypatch.setattr(re_, "_primera_linea", lambda url: por_url[url])
    with pytest.raises(onc_comprar.EsquemaCambiado, match="CUIT"):
        re_.esquema_onc()
    cabeceras["adjudicaciones"].append("CUIT")
    por_url = {onc_comprar.URLS[n]: ";".join(c) for n, c in cabeceras.items()}
    assert set(re_.esquema_onc()) == {"convocatorias", "adjudicaciones"}
