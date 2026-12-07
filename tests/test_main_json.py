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
