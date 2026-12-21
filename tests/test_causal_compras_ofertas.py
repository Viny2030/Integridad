"""Tests de causal/compras_ofertas.py. Sin red."""
import numpy as np
import pandas as pd

from causal import compras, compras_ofertas as co


def test_preparar_deja_los_procesos_con_ofertas_y_usa_el_estrato_sin_rubro(monkeypatch):
    base = pd.DataFrame({"numero_procedimiento": ["a", "b", "c"], "estrato": [1, 2, 3], "estrato_sin_rubro": [9, 9, 8],
                         "compulsa": [1.0, 0.0, 1.0]})
    monkeypatch.setattr(compras, "muestra", lambda p, q: base)
    of = pd.DataFrame({"numero_procedimiento": ["a", "b", "c"], "ofertas_confirmadas": ["1", "4", "0"]})
    m = co.preparar(None, None, of)
    assert m["numero_procedimiento"].tolist() == ["a", "b"]          # c no tuvo ofertas
    assert m["oferta_unica"].tolist() == [1.0, 0.0] and m["ofertas"].tolist() == [1, 4]
    assert m["estrato"].tolist() == [9, 9] and m["estrato_original"].tolist() == [1, 2]
