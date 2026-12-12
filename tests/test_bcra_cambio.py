import pandas as pd
import pytest

from fuentes import bcra_cambio as b


def _cot(filas):
    return pd.DataFrame([{"codigo": c, "fecha": pd.Timestamp(f), "tipo_cambio": t} for c, f, t in filas])


def _adj(moneda, fecha, monto=10.0):
    return {"moneda": moneda, "monto": monto,
            "fecha_adjudicacion": pd.Timestamp(fecha) if fecha else pd.NaT}


COT = _cot([("USD", "2024-01-05", 812.2),   # viernes
            ("USD", "2024-01-08", 815.0),   # lunes
            ("EUR", "2024-01-05", 890.0)])


def test_pesos_quedan_igual_y_otras_monedas_usan_la_cotizacion_del_dia():
    adj = pd.DataFrame([_adj("Peso Argentino", "2024-01-05", 123.0),
                        _adj("Dolar Estadounidense", "2024-01-08 09:30"),   # la hora no importa
                        _adj("Euro - European Monetary Union", "2024-01-05")])
    r = b.convertir_a_pesos(adj, COT)
    assert r["monto_ars"].tolist() == [123.0, 8150.0, 8900.0]
    assert r.loc[1, "fecha_tipo_cambio"] == pd.Timestamp("2024-01-08")


def test_fin_de_semana_usa_la_ultima_cotizacion_anterior_nunca_una_posterior():
    r = b.convertir_a_pesos(pd.DataFrame([_adj("Dolar Estadounidense", "2024-01-07")]), COT)  # domingo
    assert r.loc[0, "tipo_cambio"] == 812.2
    assert r.loc[0, "fecha_tipo_cambio"] == pd.Timestamp("2024-01-05")


def test_cotizacion_demasiado_vieja_sin_fecha_o_moneda_desconocida_quedan_sin_convertir():
    adj = pd.DataFrame([_adj("Dolar Estadounidense", "2024-02-20"),   # 43 dias despues de la ultima
                        _adj("Dolar Estadounidense", None),
                        _adj("Yen", "2024-01-05"),
                        _adj("Dolar Estadounidense", "2023-12-01")])  # antes de la primera
    r = b.convertir_a_pesos(adj, COT)
    assert r["monto_ars"].isna().all()


def test_sin_cotizaciones_solo_convierte_pesos():
    adj = pd.DataFrame([_adj("Peso Argentino", "2024-01-05", 5.0), _adj("Dolar Estadounidense", "2024-01-05")])
    r = b.convertir_a_pesos(adj, pd.DataFrame(columns=["codigo", "fecha", "tipo_cambio"]))
    assert r.loc[0, "monto_ars"] == 5.0 and pd.isna(r.loc[1, "monto_ars"])


def test_conserva_indice_y_orden_del_dataframe_original():
    adj = pd.DataFrame([_adj("Dolar Estadounidense", "2024-01-08"), _adj("Dolar Estadounidense", "2024-01-05")],
                       index=[10, 3])
    r = b.convertir_a_pesos(adj, COT)
    assert r.index.tolist() == [10, 3]
    assert r["tipo_cambio"].tolist() == [815.0, 812.2]


class _Resp:
    def __init__(self, datos):
        self._datos = datos

    def raise_for_status(self):
        pass

    def json(self):
        return self._datos


def test_descarga_pagina_con_offset_hasta_completar_el_total(monkeypatch):
    paginas = {
        0: [{"fecha": "2024-01-08", "detalle": [{"codigoMoneda": "USD", "tipoCotizacion": 815.0}]},
            {"fecha": "2024-01-05", "detalle": [{"codigoMoneda": "USD", "tipoCotizacion": 812.2}]}],
        2: [{"fecha": "2024-01-04", "detalle": [{"codigoMoneda": "USD", "tipoCotizacion": 811.7}]}],
    }
    pedidos = []

    def get(url, params, timeout):
        pedidos.append(params["offset"])
        return _Resp({"metadata": {"resultset": {"count": 3}}, "results": paginas[params["offset"]]})

    monkeypatch.setattr(b.requests, "get", get)
    df = b.descargar_cotizaciones("USD", "2024-01-01", "2024-01-10")
    assert pedidos == [0, 2]
    assert df["fecha"].tolist() == [pd.Timestamp(d) for d in ("2024-01-04", "2024-01-05", "2024-01-08")]
    assert df["tipo_cambio"].tolist() == [811.7, 812.2, 815.0]


def test_obtener_cotizaciones_reusa_el_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "DIR_RAW", str(tmp_path))
    descargas = []

    def descargar(codigo):
        descargas.append(codigo)
        return pd.DataFrame({"fecha": [pd.Timestamp("2024-01-05")], "tipo_cambio": [812.2]})

    monkeypatch.setattr(b, "descargar_cotizaciones", descargar)
    primera = b.obtener_cotizaciones(["USD"])
    segunda = b.obtener_cotizaciones(["USD"])
    assert descargas == ["USD"]
    assert segunda.to_dict("records") == primera.to_dict("records") == [
        {"codigo": "USD", "fecha": pd.Timestamp("2024-01-05"), "tipo_cambio": 812.2}]


def test_si_el_bcra_no_responde_usa_el_cache_vencido_en_vez_de_fallar(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "DIR_RAW", str(tmp_path))
    pd.DataFrame({"fecha": [pd.Timestamp("2024-01-05")], "tipo_cambio": [812.2]}).to_csv(
        tmp_path / "USD.csv", index=False)
    monkeypatch.setattr(b, "BCRA_CACHE_DIAS", 0)  # cache vencido

    def descargar(codigo):
        raise b.requests.ConnectionError("caido")

    monkeypatch.setattr(b, "descargar_cotizaciones", descargar)
    df = b.obtener_cotizaciones(["USD"])
    assert df.to_dict("records") == [{"codigo": "USD", "fecha": pd.Timestamp("2024-01-05"), "tipo_cambio": 812.2}]


def test_si_el_bcra_no_responde_y_no_hay_cache_falla(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "DIR_RAW", str(tmp_path))

    def descargar(codigo):
        raise b.requests.ConnectionError("caido")

    monkeypatch.setattr(b, "descargar_cotizaciones", descargar)
    with pytest.raises(b.requests.ConnectionError):
        b.obtener_cotizaciones(["USD"])


def test_tras_un_fallo_con_cache_vencido_no_reintenta_en_cada_llamada(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "DIR_RAW", str(tmp_path))
    monkeypatch.setattr(b, "_ultimo_fallo", {})
    pd.DataFrame({"fecha": [pd.Timestamp("2024-01-05")], "tipo_cambio": [812.2]}).to_csv(
        tmp_path / "USD.csv", index=False)
    monkeypatch.setattr(b, "BCRA_CACHE_DIAS", 0)
    intentos = []

    def descargar(codigo):
        intentos.append(codigo)
        raise b.requests.ConnectionError("caido")

    monkeypatch.setattr(b, "descargar_cotizaciones", descargar)
    b.obtener_cotizaciones(["USD"])
    b.obtener_cotizaciones(["USD"])
    assert intentos == ["USD"]
    monkeypatch.setattr(b, "REINTENTO_DESCARGA_SEGUNDOS", 0)  # pasado el intervalo, reintenta
    b.obtener_cotizaciones(["USD"])
    assert intentos == ["USD", "USD"]
