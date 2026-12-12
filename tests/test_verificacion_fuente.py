import pandas as pd
import pytest
import requests

from indicadores import verificacion_fuente as vf


class _Resp:
    def __init__(self, text, status=200):
        self.text = text
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


AVISO = (
    "<html><head><script>var x = '$ 999';</script><style>p {}</style></head><body>"
    "<p>Adjudicase a CONSTRUCCIÓN\xa0Y   SERVICIOS S.A. (CUIT 30714347159) "
    "por un total de $ 1.234.567,89 la Licitacion Publica 1/2026.</p></body></html>"
)


def _fila(**kw):
    base = {"link_bora": "https://bora.example/aviso/1", "organismo_contratante": "Org",
            "monto_limpio": 1234567.89, "proveedor_adjudicado": "Construccion y Servicios S.A.",
            "cuit_proveedor": "30-71434715-9"}
    base.update(kw)
    return pd.Series(base)


@pytest.fixture
def aviso(monkeypatch):
    monkeypatch.setattr(vf.requests, "get", lambda *a, **k: _Resp(AVISO))


def test_texto_plano_quita_script_style_y_tags():
    texto = vf._texto_plano(AVISO)
    assert "999" not in texto  # el monto dentro del <script> no es parte del aviso
    assert "<" not in texto and "\xa0" not in texto


def test_coinciden_monto_proveedor_y_cuit_aunque_cambie_el_formato(aviso):
    """Proveedor con/sin acentos y puntos, CUIT con guiones en contratos. y sin
    guiones en BORA: es el falso positivo que tuvo el chequeo al principio."""
    r = vf._verificar_fila(_fila())
    assert r["monto_coincide"] is True
    assert r["proveedor_coincide"] is True
    assert r["cuit_coincide"] is True
    assert r["cuits_encontrados_en_aviso"] == ["30714347159"]


def test_detecta_monto_y_cuit_distintos(aviso):
    r = vf._verificar_fila(_fila(monto_limpio=1000.0, cuit_proveedor="20-12345678-9",
                                 proveedor_adjudicado="Otra Empresa SRL"))
    assert r["monto_coincide"] is False
    assert r["proveedor_coincide"] is False
    assert r["cuit_coincide"] is False


def test_sin_cuit_en_contratos_coincide_solo_si_el_aviso_tampoco_trae(aviso):
    assert vf._verificar_fila(_fila(cuit_proveedor=None))["cuit_coincide"] is False


def test_monto_ausente_no_coincide(aviso):
    assert vf._verificar_fila(_fila(monto_limpio=None))["monto_coincide"] is False


def test_error_de_descarga_se_informa_sin_excepcion(monkeypatch):
    def falla(*a, **k):
        raise requests.ConnectionError("sin red")
    monkeypatch.setattr(vf.requests, "get", falla)
    r = vf._verificar_fila(_fila())
    assert "no se pudo descargar" in r["error"]
    assert "monto_coincide" not in r


def test_auditar_muestra_descarta_filas_sin_link_y_calcula_coincide_todo(monkeypatch):
    df = pd.DataFrame([{"link_bora": "a"}, {"link_bora": None}, {"link_bora": "b"}])
    monkeypatch.setattr(vf, "obtener_contratos", lambda: df)
    respuestas = {"a": dict(monto_coincide=True, proveedor_coincide=True, cuit_coincide=True),
                  "b": dict(monto_coincide=True, proveedor_coincide=False, cuit_coincide=True)}
    monkeypatch.setattr(vf, "_verificar_fila", lambda fila: {"link_bora": fila["link_bora"],
                                                             **respuestas[fila["link_bora"]]})
    r = vf.auditar_muestra(n=10, seed=0).set_index("link_bora")
    assert sorted(r.index) == ["a", "b"]
    assert bool(r.loc["a", "coincide_todo"]) is True
    assert bool(r.loc["b", "coincide_todo"]) is False


def test_auditar_muestra_corta_ante_el_429_de_bora(monkeypatch):
    df = pd.DataFrame({"link_bora": [f"https://bora.example/{i}" for i in range(5)],
                       "monto_limpio": [1.0] * 5, "proveedor_adjudicado": ["X"] * 5, "cuit_proveedor": [None] * 5})
    monkeypatch.setattr(vf, "obtener_contratos", lambda: df)
    pedidos = []

    def get(url, **k):
        pedidos.append(url)
        return _Resp("", status=429)
    monkeypatch.setattr(vf.requests, "get", get)
    r = vf.auditar_muestra(n=5, seed=0)
    assert len(pedidos) == 1 and len(r) == 1
    assert "429" in r.loc[0, "error"]
