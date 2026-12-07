from fuentes import comprar_licitaciones_api as api


def test_ultimos_dias_con_cero_o_negativo_no_devuelve_todo(monkeypatch):
    # lista[-0:] es la lista entera: sin guard, dias=0 bajaba todos los snapshots.
    monkeypatch.setattr(api, "obtener_dias_disponibles", lambda: ["d1", "d2", "d3"])
    assert api._ultimos_dias(0) == []
    assert api._ultimos_dias(-5) == []
    assert api._ultimos_dias(2) == ["d2", "d3"]


def test_obtener_flujo_con_cero_dias_no_hace_requests(monkeypatch):
    monkeypatch.setattr(api, "obtener_dias_disponibles", lambda: ["d1", "d2"])
    def _no_llamar(*a, **k):
        raise AssertionError("no deberia pedir ningun dia")
    monkeypatch.setattr(api, "obtener_datos_dia", _no_llamar)
    assert api.obtener_flujo(dias=0).empty
