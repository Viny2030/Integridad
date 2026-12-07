import pandas as pd
import pytest

from fuentes.cuits_bora import COLUMNAS_CACHE
from tareas import recuperar_cuits as rc


class _Resp:
    def __init__(self, status, texto="", headers=None):
        self.status_code, self.text, self.headers = status, texto, headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise rc.requests.HTTPError(f"{self.status_code}")


def test_429_corta_la_corrida_en_vez_de_registrar_error(monkeypatch):
    monkeypatch.setattr(rc.requests, "get", lambda *a, **k: _Resp(429, headers={"Retry-After": "600"}))
    with pytest.raises(rc.LimiteDeBora):
        rc.consultar("L1", None)


def test_aviso_descargado_se_clasifica(monkeypatch):
    html = "<p>a favor de la firma X (CUIT N° 30-71443898-7)</p>"
    monkeypatch.setattr(rc.requests, "get", lambda *a, **k: _Resp(200, html))
    r = rc.consultar("L1", None)
    assert (r["estado"], r["cuit"]) == ("unico", "30714438987")


def test_candidatos_prioriza_monto_y_saltea_resueltos_pero_reintenta_errores():
    df = pd.DataFrame([
        {"link_bora": "SIN_MONTO", "cuit_proveedor": None, "monto_limpio": None, "proveedor_adjudicado": None},
        {"link_bora": "CON_MONTO", "cuit_proveedor": None, "monto_limpio": 10.0, "proveedor_adjudicado": None},
        {"link_bora": "RESUELTO", "cuit_proveedor": None, "monto_limpio": 10.0, "proveedor_adjudicado": None},
        {"link_bora": "CON_ERROR", "cuit_proveedor": None, "monto_limpio": 10.0, "proveedor_adjudicado": None},
        {"link_bora": "TIENE_CUIT", "cuit_proveedor": "30-1", "monto_limpio": 10.0, "proveedor_adjudicado": None},
    ])
    cache = pd.DataFrame([{"link_bora": "RESUELTO", "estado": "ninguno"},
                          {"link_bora": "CON_ERROR", "estado": "error"}], columns=COLUMNAS_CACHE, dtype=str)
    links = [c[0] for c in rc.candidatos(df, cache)]
    assert set(links) == {"CON_MONTO", "CON_ERROR", "SIN_MONTO"}
    assert links[-1] == "SIN_MONTO"


def test_main_guarda_lo_hecho_antes_del_429(monkeypatch, tmp_path):
    ruta = str(tmp_path / "cache.csv")
    df = pd.DataFrame([{"link_bora": f"L{i}", "cuit_proveedor": None, "monto_limpio": 1.0,
                        "proveedor_adjudicado": None} for i in range(3)])
    monkeypatch.setattr(rc, "obtener_contratos", lambda forzar_descarga=False: df)
    respuestas = iter([_Resp(200, "sin cuit"), _Resp(429)])
    monkeypatch.setattr(rc.requests, "get", lambda *a, **k: next(respuestas))
    rc.main(maximo=10, pausa=0, ruta=ruta)
    guardado = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    assert guardado["estado"].tolist() == ["ninguno"]  # 1 consultado, corto en el 429, sin "error" falso
