"""causal/ampliacion.py sobre datos inventados donde se conoce la respuesta."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from causal import ampliacion as am

RAIZ = Path(__file__).resolve().parent.parent


def _muestra(efecto_a=0.0, efecto_b=0.0, n=6000, semilla=1):
    azar = np.random.default_rng(semilla)
    rubro = azar.choice(["a", "b"], n)
    estrato = azar.integers(0, 60, n) + np.where(rubro == "a", 0, 100)
    t = azar.random(n) < 0.3 + 0.4 * (estrato % 2)
    y = 0.02 * (estrato % 7) + np.where(rubro == "a", efecto_a, efecto_b) * t + azar.normal(0, 0.3, n)
    return pd.DataFrame({"rubro": rubro, "estrato": estrato.astype(float), "compulsa": t.astype(float), "y": y,
                         "comprador": (estrato // 3).astype(str)})


def test_detecta_que_el_efecto_cambia_por_grupo():
    r = am.efectos_por_grupo(_muestra(0.3, 0.0), "y", "rubro", 300)
    assert r["p_homogeneidad"] < 0.01
    efectos = {f["grupo"]: f["efecto"] for f in r["grupos"]}
    assert efectos["a"] == pytest.approx(0.3, abs=0.05) and efectos["b"] == pytest.approx(0, abs=0.05)


def test_un_efecto_igual_para_todos_no_es_heterogeneidad():
    r = am.efectos_por_grupo(_muestra(0.3, 0.3), "y", "rubro", 300)
    assert r["p_homogeneidad"] > 0.05
    assert all(f["p"] < 0.01 for f in r["grupos"])


def test_no_informa_grupos_chicos():
    assert am.efectos_por_grupo(_muestra(n=500), "y", "rubro", 10) == {"grupos": []}


def test_holm():
    assert am.holm(np.array([0.04, 0.01, 0.03])).tolist() == pytest.approx([0.06, 0.03, 0.06])


def test_prediccion_contradicha_y_cumplida():
    azar = np.random.default_rng(3)
    anio = azar.integers(2019, 2023, 3000)
    d = pd.DataFrame({"anio": anio, "historial": 0.2 * (anio == 2020) + azar.normal(0, 0.3, 3000)})
    assert am.probar_prediccion(d, "historial", "periodo", repeticiones=200)["contradicho"]
    d["historial"] = azar.normal(0, 0.3, 3000)
    assert not am.probar_prediccion(d, "historial", "periodo", repeticiones=200)["contradicho"]


def test_r2_parcial_descuenta_los_estratos():
    e = np.repeat([0, 1], 50)
    y = e.astype(float)[:, None] + np.tile([0.0, 0.1], 50)[:, None]
    assert am.r2_parcial(y, e[:, None].astype(float), e) == pytest.approx(0)
    assert am.r2_parcial(y, np.tile([0.0, 1.0], 50)[:, None], e) == pytest.approx(1)


def test_las_predicciones_salen_del_grafo():
    for clave, y, x, dado in am.PREDICCIONES:
        assert am.dag.d_separados(list(am.dag.ORIGINALES), y, x, dado), clave


def test_coincide():
    assert am.coincide([-1, 2], [0, 3]) and not am.coincide([-1, 2], [0.5, 3])


def test_dml_recupera_un_efecto_conocido():
    pytest.importorskip("sklearn")
    d = _muestra(0.2, 0.2, 3000)
    azar = np.random.default_rng(5)
    d["modalidad"], d["anio"], d["trimestre"] = "x", 2020, 1
    d["log_monto"] = azar.normal(10, 1, len(d)) + d["compulsa"]
    d["percentil_monto"] = d["log_monto"].rank(pct=True)
    r = am.dml(d, "y", semillas=2, partes=3)
    assert r["efecto"] == pytest.approx(0.2, abs=0.05)
    assert r["n"] + r["fuera_de_soporte"] == r["n_total"]


def test_corregir_agrega_flechas_sin_ciclos():
    latentes = [n for n, (obs, _) in am.dag.NODOS.items() if not obs]
    antes = am.dag.confusores_abiertos(list(am.dag.ORIGINALES), am.dag.TRATAMIENTO, am.dag.RESULTADO, am.dag.AJUSTE, latentes)
    r = am.corregir([["monto", "modalidad"], ["historial", "periodo"]], antes, latentes)
    assert r["flechas_agregadas"] == 2 and 1 <= r["versiones_sin_ciclos"] <= 4


def test_el_grafo_corregido_ya_no_predice_lo_que_los_datos_contradicen():
    r = json.loads((RAIZ / "data" / "causal" / "compras_ampliacion.json").read_text(encoding="utf-8"))["grafo"]
    contradichos = {frozenset(p["variables"]) for p in r["pruebas"] if p["contradicho"]}
    assert contradichos == {frozenset(a) for a in am.dag.AGREGADAS}
    assert r["corregido"]["mismos_confusores_abiertos"]


def test_el_json_publicado_tiene_el_grafo_actual():
    publicado = json.loads((RAIZ / "data" / "causal" / "compras.json").read_text(encoding="utf-8"))["dag"]
    assert publicado == am.dag.exportar()
