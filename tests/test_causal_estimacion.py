import numpy as np
import pandas as pd
import pytest

from causal import estimacion as e


def simular(efecto, n=20000, semilla=0):
    """z (estrato) sube el tratamiento Y el resultado: sin ajustar, el efecto sale inflado."""
    azar = np.random.default_rng(semilla)
    z = azar.integers(0, 40, n)
    t = (azar.random(n) < 0.2 + 0.015 * z).astype(float)
    y = (azar.random(n) < 0.1 + 0.015 * z + efecto * t).astype(float)
    return pd.DataFrame({"y": y, "t": t, "z": z, "cluster": z % 20, "otro": azar.integers(0, 5, n)})


def test_recupera_el_efecto_que_el_dato_crudo_exagera():
    d = simular(0.10)
    crudo = d[d.t == 1].y.mean() - d[d.t == 0].y.mean()
    r = e.efecto_estratos(d, "y", "t", "z", "cluster")
    assert crudo > 0.15
    assert r["efecto"] == pytest.approx(0.10, abs=0.02)


def test_cobertura_del_intervalo():
    """El IC 95% contiene el valor real cerca del 95% de las veces (una sola
    semilla no dice nada: 1 de cada 20 tiene que fallar)."""
    intervalos = [e.efecto_estratos(simular(0.1, 4000, s), "y", "t", "z", "cluster")["ic95"] for s in range(200)]
    assert 0.88 <= np.mean([a < 0.1 < b for a, b in intervalos]) <= 0.99


def test_sin_efecto_no_lo_inventa():
    d = simular(0.0, semilla=1)
    assert e.permutacion(d, "y", "t", "z", 200)["p"] > 0.05
    assert e.permutacion(simular(0.1), "y", "t", "z", 200)["p"] < 0.01


def test_regresion_con_un_efecto_fijo_es_la_de_estratos():
    d = simular(0.1)
    assert e.efecto_regresion(d, "y", "t", ["z"], "cluster")["efecto"] == pytest.approx(
        e.efecto_estratos(d, "y", "t", "z", "cluster")["efecto"])


def test_regresion_coincide_con_minimos_cuadrados_con_dummies():
    d = simular(0.1, n=600)
    d["x"] = np.random.default_rng(1).normal(size=len(d)) + d.t
    x = pd.concat([d[["t", "x"]], pd.get_dummies(d.z), pd.get_dummies(d.otro, prefix="o")], axis=1).astype(float)
    esperado = np.linalg.lstsq(x.to_numpy(), d.y.to_numpy(), rcond=None)[0][0]
    assert e.efecto_regresion(d, "y", "t", ["z", "otro"], "cluster", ["x"])["efecto"] == pytest.approx(esperado, abs=1e-6)


def test_estratos_sin_comparacion_no_cuentan():
    d = pd.DataFrame({"y": [1, 0, 1, 1], "t": [1, 0, 1, 1], "z": ["a", "a", "b", "b"], "c": [1, 2, 3, 4]})
    assert e.efecto_estratos(d, "y", "t", "z", "c")["n"] == 2
    assert e.efecto_estratos(d[d.z == "b"], "y", "t", "z", "c") == {"n": 0, "efecto": None}


def test_valor_robustez_crece_con_la_asociacion():
    azar = np.random.default_rng(0)
    t, ruido = azar.normal(size=5000), azar.normal(size=5000)
    debil, fuerte = e.valor_robustez(0.05 * t + ruido, t), e.valor_robustez(t + ruido, t)
    assert 0 < debil < fuerte < 1


def test_sacar_de_a_uno_detecta_al_que_mueve_todo():
    d = simular(0.0)
    d.loc[d.cluster == 3, "y"] = d.loc[d.cluster == 3, "t"]
    r = e.sacar_de_a_uno(d, "y", "t", "z", "cluster", "cluster")
    assert r["sin_quien_da_minimo"] == "3"


@pytest.mark.parametrize("st, sc", [(0.8, 0.7), (0.7, 0.8)])
def test_limites_de_lee(st, sc):
    bajo, alto = e.limites_lee(0.05, 0.5, st, sc)
    assert bajo < 0.05 < alto
    assert e.limites_lee(0.05, 0.5, 0.7, 0.7) == pytest.approx([0.05, 0.05])


def test_limites_de_lee_a_mano():
    # 100 y 80 adjudicados por cada 100; media 0,5: sobran 20 de los 100 tratados
    # (50 unos): quedan 30/80 o 50/80 contra un control de 0,4
    assert e.limites_lee(0.1, 0.5, 1.0, 0.8) == pytest.approx([30 / 80 - 0.4, 50 / 80 - 0.4])
