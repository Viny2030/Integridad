import pandas as pd

from indicadores import llamado_publicado as lp


def test_resumen_propaga_ventana_llamado_extra(monkeypatch):
    pedidos = {}
    def _lic(dias):
        pedidos["lic"] = dias
        return pd.DataFrame()
    def _adj(dias):
        pedidos["adj"] = dias
        return pd.DataFrame()
    monkeypatch.setattr(lp, "obtener_licitaciones_bora", _lic)
    monkeypatch.setattr(lp, "obtener_adjudicaciones_bora", _adj)
    lp.resumen_llamado_publicado_por_organismo(dias=10, ventana_llamado_extra=5)
    assert pedidos == {"lic": 15, "adj": 10}
