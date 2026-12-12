import pandas as pd
import pytest

from fuentes import contratos_api as api
from fuentes.contratos_api import limpiar_monto


@pytest.mark.parametrize("valor, esperado", [
    ("$ 1.234.567,89", 1234567.89),  # formato argentino completo
    ("1.234,5", 1234.5),
    ("1234,5", 1234.5),              # solo coma decimal
    ("1234.56", 1234.56),            # punto decimal (2 decimales)
    ("12.5", 12.5),
    ("1.234.567", 1234567.0),        # solo puntos de miles
    ("1.234", 1234.0),               # punto con 3 digitos detras = miles, no decimal
    ("$1.234,", 1234.0),             # separador colgando al final
    ("-1.234,50", -1234.5),
    (1500, 1500.0),
])
def test_limpiar_monto_formatos_validos(valor, esperado):
    assert limpiar_monto(valor) == esperado


@pytest.mark.parametrize("valor", ["", "00", "abc", None, float("nan"),
                                   # miles con coma (formato EE.UU.): ambiguo en
                                   # datos argentinos, se marca no parseable en vez
                                   # de inventar un monto
                                   "1,234,567"])
def test_limpiar_monto_no_parseable_devuelve_none(valor):
    assert limpiar_monto(valor) is None


@pytest.fixture
def cache_limpio(monkeypatch):
    """Cache vacio, reloj controlable y descarga falsa que cuenta llamadas."""
    monkeypatch.setattr(api, "_cache", {"df": None, "descargado_en": 0.0})
    reloj = {"t": 1000.0}
    monkeypatch.setattr(api.time, "monotonic", lambda: reloj["t"])
    llamadas = {"n": 0}

    def _descarga_falsa():
        llamadas["n"] += 1
        return pd.DataFrame({"monto_limpio": [100.0, 200.0]})

    monkeypatch.setattr(api, "_descargar_contratos", _descarga_falsa)
    monkeypatch.setattr(api, "CONTRATOS_CACHE_TTL_SEGUNDOS", 300)
    return reloj, llamadas


def test_cache_reusa_la_descarga_dentro_del_ttl(cache_limpio):
    reloj, llamadas = cache_limpio
    api.obtener_contratos()
    reloj["t"] += 299
    api.obtener_contratos()
    assert llamadas["n"] == 1


def test_cache_vuelve_a_descargar_al_vencer_el_ttl(cache_limpio):
    reloj, llamadas = cache_limpio
    api.obtener_contratos()
    reloj["t"] += 301
    api.obtener_contratos()
    assert llamadas["n"] == 2


def test_forzar_descarga_ignora_el_cache(cache_limpio):
    _, llamadas = cache_limpio
    api.obtener_contratos()
    api.obtener_contratos(forzar_descarga=True)
    assert llamadas["n"] == 2


def test_cache_devuelve_copia_y_no_se_contamina(cache_limpio):
    # benford.py agrega columnas sin copiar: eso no debe filtrarse al cache.
    df = api.obtener_contratos()
    df["primer_digito"] = 1
    df.loc[0, "monto_limpio"] = -1
    otra = api.obtener_contratos()
    assert "primer_digito" not in otra.columns
    assert otra.loc[0, "monto_limpio"] == 100.0


def test_csv_sin_charset_se_lee_como_utf8(monkeypatch):
    import requests as rq
    from fuentes import contratos_api as ca
    resp = rq.Response()
    resp.status_code = 200
    resp.headers["Content-Type"] = "text/csv"
    resp._content = "organismo_contratante;monto_adjudicado_bora\nMinisterio de Economía;$ 10\n".encode("utf-8")
    # lo que hace el adaptador HTTP real: sin charset, text/* -> ISO-8859-1
    resp.encoding = rq.utils.get_encoding_from_headers(resp.headers)
    monkeypatch.setattr(ca.requests, "get", lambda *a, **k: resp)
    df = ca._descargar_contratos()
    assert df.loc[0, "organismo_contratante"] == "Ministerio de Economía"
