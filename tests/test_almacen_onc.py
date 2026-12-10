import json

import pandas as pd
import pytest

import main
from almacen import onc as almacen
from indicadores import onc_integridad as oi
from tests.test_onc_integridad import _adj, _conv


@pytest.fixture
def resultado():
    conv = pd.DataFrame([_conv(f"P{i}") for i in range(6)]
                        + [{**_conv(f"Q{i}", saf="2"), "ejercicio": "2025"} for i in range(4)]
                        + [_conv("D1", "Contratación Directa", "Apartado 3: Adjudicación Simple por Exclusividad")])
    adj = pd.DataFrame([_adj(f"P{i}", "30-71443898-7", 100.0 + i) for i in range(6)]
                       + [{**_adj(f"Q{i}", "30-714438987-7", 50.0, tipo="SPR", saf="2"), "ejercicio": "2025"}
                          for i in range(4)]
                       + [_adj("D1", "30-71215475-2", 50.0)])
    return oi.calcular(conv, adj)


RUTAS = ["/api/onc/metodologia", "/api/onc/resumen", "/api/onc/calidad", "/api/onc/validacion",
         "/api/onc/benford", "/api/onc/proveedores", "/api/onc/proveedores?limit=1",
         "/api/onc/procesos", "/api/onc/procesos?minimo_indicadores=1", "/api/onc/procesos?ejercicio=2025",
         "/api/onc/procesos?saf=1&limit=2", "/api/onc/organismos?minimo_procesos=1",
         "/api/onc/organismos?minimo_procesos=1&ejercicio=2025", "/api/onc/organismos?minimo_procesos=5"]


def _json(cliente, ruta):
    resp = cliente.get(ruta)
    assert resp.status_code == 200, (ruta, resp.status_code)
    return json.loads(resp.get_data(as_text=True))


def test_la_base_devuelve_lo_mismo_que_el_calculo_en_memoria(resultado, tmp_path, monkeypatch):
    cliente = main.app.test_client()
    monkeypatch.setattr(oi, "obtener_resultado", lambda: resultado)

    monkeypatch.delenv("DATABASE_URL", raising=False)
    en_memoria = {r: _json(cliente, r) for r in RUTAS}

    url = f"sqlite:///{tmp_path / 'integridad.db'}"
    filas = almacen.publicar(resultado, almacen.motor(url))
    assert filas["onc_procesos"] == len(resultado["procesos"])
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setattr(oi, "obtener_resultado", lambda: pytest.fail("con base no se calcula nada"))
    desde_base = {r: _json(cliente, r) for r in RUTAS}

    for ruta in RUTAS:
        assert desde_base[ruta] == en_memoria[ruta], ruta
    assert en_memoria["/api/onc/procesos?ejercicio=2025"]          # los filtros devuelven algo
    assert _json(cliente, "/api/onc/publicacion")["procesos"] == len(resultado["procesos"])


def test_base_configurada_sin_publicar_responde_503(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'vacia.db'}")
    cliente = main.app.test_client()
    for ruta in ("/api/onc/procesos", "/api/onc/metodologia", "/api/onc/organismos"):
        resp = cliente.get(ruta)
        assert resp.status_code == 503 and "publicar_onc" in resp.get_json()["error"]


def test_publicar_de_nuevo_reemplaza_todo(resultado, tmp_path):
    engine = almacen.motor(f"sqlite:///{tmp_path / 'integridad.db'}")
    almacen.publicar(resultado, engine)
    menos = {**resultado, "procesos": resultado["procesos"].head(2)}
    filas = almacen.publicar(menos, engine)
    assert filas["onc_procesos"] == 2
    assert len(almacen.leer_procesos(engine, minimo_indicadores=0, limite=100)) == 2


def test_url_de_railway_se_adapta_a_sqlalchemy():
    assert str(almacen.motor("postgres://u:p@h:5432/db").url).startswith("postgresql+psycopg2://")
    assert almacen.motor("") is None
