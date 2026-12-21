import numpy as np
import pandas as pd

from tareas import oferta_unica_organismos as t


def _adj(filas):
    cols = ["Número Procedimiento", "Descripcion SAF", "Tipo de Procedimiento", "Apartado Directa",
            "Ejercicio", "Tipo de Operación"]
    return pd.DataFrame(filas, columns=cols)


def test_procesos_iri_replica_connector():
    filas = [[f"A{i}", "10 - Organismo A", "Contratación Directa" if i < 5 else "Licitacion Privada", None,
              "2026", "Proceso de Compra"] for i in range(20)]
    filas += [[f"B{i}", "20 - Organismo B", "Licitacion Pública", None, "2026", "Proceso de Compra"] for i in range(19)]
    filas += [["V1", "10 - Organismo A", "Licitacion Privada", None, "2023", "Proceso de Compra"]]  # ejercicio viejo
    filas += [["A0", "10 - Organismo A", "Contratación Directa", None, "2026", "Proceso de Compra"]]  # 2da fila del proceso
    p = t.procesos_iri(_adj(filas + [["X", "30 - C", "Licitacion Pública", None, "2025", "Proceso de Compra"]]))
    assert set(p["saf"]) == {"10"}  # B tiene 19 procesos: menos del mínimo
    assert t.r_c(p).to_dict() == {"10": 25.0}


def test_elegibles_saca_adjudicacion_simple_y_genera_recursos():
    p = pd.DataFrame({"Apartado Directa": ["Apartado 1: Compulsa Abreviada Por Monto",
                                           "Apartado 3: Adjudicación Simple por Exclusividad", None, None],
                      "Tipo de Operación": ["Proceso de Compra"] * 3 + ["Genera Recursos"]})
    assert list(t.elegibles(p).index) == [0, 2]


def test_sortear_toma_hasta_el_maximo_por_organismo():
    e = pd.DataFrame({"Número Procedimiento": [f"P{i}" for i in range(50)], "saf": ["1"] * 40 + ["2"] * 10})
    m = t.sortear(e)
    assert m.groupby("saf").size().to_dict() == {"1": t.POR_ORGANISMO, "2": 10}
    assert m["Número Procedimiento"].is_unique
    assert m.equals(t.sortear(e.sample(frac=1, random_state=3)))  # no depende del orden de entrada


def test_ajustar_acerca_al_promedio_y_es_insesgado():
    azar = np.random.default_rng(7)
    fuerzas, medias = [], []
    for _ in range(200):
        n = azar.integers(12, 31, 77).astype(float)
        k = azar.binomial(n.astype(int), azar.beta(4, 14, 77)).astype(float)
        a, b = t.ajustar(k, n)
        fuerzas.append(a + b)
        medias.append(a / (a + b))
    assert abs(np.mean(medias) - 4 / 18) < 0.01
    assert 10 < np.median(fuerzas) < 35


def test_franjas_y_spearman():
    assert [t.franja(v) for v in (29.9, 30, 59.9, 60)] == ["baja", "media", "media", "alta"]
    rho, ic = t.spearman_ic([1, 2, 3, 4, 5, 6], [2, 4, 6, 8, 10, 12], repeticiones=50)
    assert rho == 1.0 and ic[0] <= ic[1]


def test_veredictos_de_la_prediccion_siguen_la_regla():
    pytest = __import__("pytest")
    pytest.importorskip("sklearn")
    from tareas import prediccion_oferta_unica as t
    base = {"M0": {"auc": 0.70, "ic95": [0.60, 0.80]},
            "M1": {"diferencia_con_M0": 0.03, "diferencia_ic95": [0.01, 0.05]},
            "M2": {"diferencia_con_M0": 0.03, "diferencia_ic95": [-0.01, 0.07]}}
    assert t.veredictos(base) == {"se_anticipa_con_datos": True, "M1_mejora": True, "M2_mejora": False}
    base["M0"] = {"auc": 0.58, "ic95": [0.50, 0.66]}
    assert t.veredictos(base)["se_anticipa_con_datos"] is False
