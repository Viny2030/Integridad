import json

import numpy as np
import pandas as pd

import main


def _json_estricto(texto):
    def _rechazar(c):
        raise ValueError(f"constante no JSON: {c}")
    return json.loads(texto, parse_constant=_rechazar)


def test_jsonify_convierte_nan_inf_y_nat_en_null():
    with main.app.app_context():
        datos = {"filas": [{"a": 1.0, "b": np.nan, "c": float("inf"), "d": pd.NaT, "e": np.float64("nan")}]}
        cuerpo = main.jsonify(datos).get_data(as_text=True)
    assert _json_estricto(cuerpo) == {"filas": [{"a": 1.0, "b": None, "c": None, "d": None, "e": None}]}


def test_endpoint_con_nan_devuelve_json_valido(monkeypatch):
    df = pd.DataFrame({"organismo_canonico": ["A"], "pct": [np.nan]})
    monkeypatch.setattr(main, "concentracion_por_organismo", lambda: df)
    resp = main.app.test_client().get("/api/red_flags/concentracion")
    assert resp.status_code == 200
    assert _json_estricto(resp.get_data(as_text=True)) == [{"organismo_canonico": "A", "pct": None}]


def test_limit_negativo_no_devuelve_casi_todos_los_procesos(monkeypatch):
    # head(-n) devuelve todas las filas MENOS las ultimas n: con limit=-1 el
    # endpoint "paginado" devolvia los 130k procesos.
    procesos = pd.DataFrame({"numero_procedimiento": [f"P{i}" for i in range(10)],
                             "ejercicio": ["2026"] * 10, "nro_saf": ["1"] * 10,
                             "indicadores_disponibles": [6] * 10, "indice_integridad": range(10)})
    monkeypatch.setattr(main.onc_integridad, "obtener_resultado", lambda: {"procesos": procesos})
    resp = main.app.test_client().get("/api/onc/procesos?limit=-1")
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_auditoria_fuente_acota_n_entre_0_y_el_maximo(monkeypatch):
    pedidos = []

    def auditar(n, seed):
        pedidos.append(n)
        return pd.DataFrame()

    monkeypatch.setattr(main, "auditar_muestra", auditar)
    cliente = main.app.test_client()
    for n in (1000, -5, 7):
        assert cliente.get(f"/api/auditoria/fuente?n={n}").status_code == 200
    assert pedidos == [main.MAXIMO_AUDITORIA, 0, 7]


def test_status_responde_sin_calcular_nada():
    resp = main.app.test_client().get("/api/status")
    assert resp.status_code == 200 and resp.get_json()["ok"] is True


def test_home_sirve_el_sitio_con_sus_estaticos():
    cliente = main.app.test_client()
    resp = cliente.get("/")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200 and "integridad." in html
    assert "/static/integridad.js" in html and "/static/integridad.css" in html
    assert cliente.get("/static/integridad.js").status_code == 200


def test_favicon_no_da_404():
    # el navegador pide /favicon.ico por su cuenta; sin ruta quedaba un 404 en consola
    cliente = main.app.test_client()
    html = cliente.get("/").get_data(as_text=True)
    assert 'rel="icon"' in html and "/static/favicon.svg" in html
    for ruta in ("/favicon.ico", "/static/favicon.svg"):
        resp = cliente.get(ruta)
        assert resp.status_code == 200, ruta
        assert resp.mimetype == "image/svg+xml", ruta
        assert resp.get_data(as_text=True).lstrip().startswith("<svg")


def test_dias_de_los_cruces_con_snapshots_esta_acotado(monkeypatch):
    pedidos = {}
    monkeypatch.setattr(main, "tabla_llamado_publicado",
                        lambda **kw: pedidos.update(kw) or pd.DataFrame())
    monkeypatch.setattr(main, "tabla_ejecucion", lambda dias: pedidos.update(ejec=dias) or pd.DataFrame())
    cliente = main.app.test_client()
    assert cliente.get("/api/red_flags/llamado_publicado?dias=100000&ventana_llamado_extra=99999").status_code == 200
    assert pedidos == {"dias": main.MAXIMO_DIAS, "ventana_llamado_extra": main.MAXIMO_VENTANA_LLAMADO_EXTRA}
    cliente.get("/api/ejecucion?dias=-5")
    assert pedidos["ejec"] == 0


def test_publicar_onc_carga_el_env_antes_de_leer_database_url(monkeypatch):
    import importlib
    import dotenv
    import tareas.publicar_onc as p
    llamadas = []
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: llamadas.append(1))
    importlib.reload(p)
    assert llamadas == [1]
