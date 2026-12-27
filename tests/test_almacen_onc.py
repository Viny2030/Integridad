import json
import os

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
         "/api/onc/organismos?minimo_procesos=1&ejercicio=2025", "/api/onc/organismos?minimo_procesos=5",
         "/api/onc/red", "/api/onc/red?limit=1", "/api/onc/red?saf=2", "/api/onc/red?cuit=30714438987",
         "/api/onc/red/ejemplos"]


def _json(cliente, ruta):
    resp = cliente.get(ruta)
    assert resp.status_code == 200, (ruta, resp.status_code)
    return json.loads(resp.get_data(as_text=True))


# PostgreSQL (produccion) ordena los NULL al reves que SQLite y guarda los
# booleanos con su tipo: la paridad se prueba contra los dos. Para correrlo:
#   TEST_POSTGRES_URL=postgresql://usuario:clave@localhost:5432/base_de_prueba
# La base tiene que ser descartable: publicar() reemplaza las tablas onc_.
BASES = ["sqlite", pytest.param("postgres", marks=pytest.mark.skipif(
    not os.getenv("TEST_POSTGRES_URL"), reason="sin TEST_POSTGRES_URL (base PostgreSQL descartable)"))]


@pytest.mark.parametrize("base", BASES)
def test_la_base_devuelve_lo_mismo_que_el_calculo_en_memoria(resultado, tmp_path, monkeypatch, base):
    cliente = main.app.test_client()
    monkeypatch.setattr(oi, "obtener_resultado", lambda: resultado)

    monkeypatch.delenv("DATABASE_URL", raising=False)
    en_memoria = {r: _json(cliente, r) for r in RUTAS}

    url = os.environ["TEST_POSTGRES_URL"] if base == "postgres" else f"sqlite:///{tmp_path / 'integridad.db'}"
    filas = almacen.publicar(resultado, almacen.motor(url))
    assert filas["onc_procesos"] == len(resultado["procesos"])
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setattr(oi, "obtener_resultado", lambda: pytest.fail("con base no se calcula nada"))
    desde_base = {r: _json(cliente, r) for r in RUTAS}

    for ruta in RUTAS:
        assert desde_base[ruta] == en_memoria[ruta], ruta
    assert en_memoria["/api/onc/procesos?ejercicio=2025"]          # los filtros devuelven algo
    assert en_memoria["/api/onc/red?saf=2"]["aristas"]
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


def test_red_une_cada_saf_con_sus_proveedores(resultado):
    red = resultado["red"]
    # SAF 1: P0..P5 (30-71443898-7) y D1 (30-71215475-2); SAF 2: Q0..Q3 con el CUIT
    # SPR de digito repetido, que es el mismo proveedor
    assert set(zip(red["nro_saf"], red["cuit"])) == {("1", "30714438987"), ("1", "30712154752"),
                                                      ("2", "30714438987")}
    fila = red[(red["nro_saf"] == "1") & (red["cuit"] == "30714438987")].iloc[0]
    assert fila["procesos"] == 6 and fila["monto_ars"] == sum(100.0 + i for i in range(6))
    assert fila["pct_gasto_saf"] == round(100 * 615 / 665, 2)
    grafo = oi.grafo_red(oi.aristas_red(red))
    assert {n["id"] for n in grafo["nodos"]} == {"s:1", "s:2", "p:30714438987", "p:30712154752"}
    prov = next(n for n in grafo["nodos"] if n["id"] == "p:30714438987")
    assert prov["grado"] == 2 and prov["procesos"] == 10
    assert oi.aristas_red(red, saf="2")["cuit"].tolist() == ["30714438987"]


@pytest.mark.parametrize("base", BASES)
def test_empates_se_ordenan_igual_que_en_memoria_aunque_la_base_ignore_la_puntuacion(tmp_path, monkeypatch, base):
    # mismo indice: decide numero_procedimiento. Con collation en_US.utf8
    # PostgreSQL ponia "160-0001-CDI24" antes que "16-0007-CDI24"
    numeros = ["16-0010-CDI24", "160-0001-CDI24", "16-0007-CDI24", "1-0002-CDI24"]
    res = oi.calcular(pd.DataFrame([_conv(n) for n in numeros]),
                      pd.DataFrame([_adj(n, "30-71443898-7", 10.0) for n in numeros]))
    cliente = main.app.test_client()
    monkeypatch.setattr(oi, "obtener_resultado", lambda: res)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    ruta = "/api/onc/procesos?minimo_indicadores=0"
    en_memoria = [f["numero_procedimiento"] for f in _json(cliente, ruta)]
    url = os.environ["TEST_POSTGRES_URL"] if base == "postgres" else f"sqlite:///{tmp_path / 'i.db'}"
    almacen.publicar(res, almacen.motor(url))
    monkeypatch.setenv("DATABASE_URL", url)
    assert [f["numero_procedimiento"] for f in _json(cliente, ruta)] == en_memoria == sorted(numeros)


def test_ficha_de_frescura(resultado, tmp_path, monkeypatch):
    cliente = main.app.test_client()
    monkeypatch.delenv("DATABASE_URL", raising=False)
    sin_base = _json(cliente, "/api/frescura")
    assert sin_base["datos"][0]["estado"] == "atrasado_tecnico"

    url = f"sqlite:///{tmp_path / 'integridad.db'}"
    almacen.publicar(resultado, almacen.motor(url))
    monkeypatch.setenv("DATABASE_URL", url)
    ficha = _json(cliente, "/api/frescura")
    fila = ficha["datos"][0]
    assert ficha["formato"] == "frescura/1" and ficha["sitio"] == "integridad"
    assert fila["dias_desde_carga"] == 0
    assert fila["periodo_fin"] == resultado["procesos"]["fecha_publicacion"].max().date().isoformat()
