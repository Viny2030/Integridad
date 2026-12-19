import pytest

from causal import dag

CONFUSION = [("z", "t"), ("z", "y"), ("t", "y")]


def test_dag_aciclico_y_nodos_declarados():
    assert dag.es_aciclico(dag.ARISTAS)
    assert {n for a in dag.ARISTAS for n in a} == set(dag.NODOS)
    assert not dag.es_aciclico([("a", "b"), ("b", "a")])


@pytest.mark.parametrize("aristas, z, separados", [
    ([("x", "m"), ("m", "y")], [], False),         # cadena
    ([("x", "m"), ("m", "y")], ["m"], True),
    ([("z", "x"), ("z", "y")], [], False),         # causa comun
    ([("z", "x"), ("z", "y")], ["z"], True),
    ([("x", "c"), ("y", "c")], [], True),          # colisionador: controlarlo ABRE el camino
    ([("x", "c"), ("y", "c")], ["c"], False),
    ([("x", "c"), ("y", "c"), ("c", "d")], ["d"], False),  # y tambien controlar su descendiente
])
def test_d_separacion(aristas, z, separados):
    assert dag.d_separados(aristas, "x", "y", z) is separados


def test_ajuste_valido():
    assert dag.ajuste_valido(CONFUSION, "t", "y", ["z"])
    assert not dag.ajuste_valido(CONFUSION, "t", "y", [])
    con_mediador = CONFUSION + [("t", "m"), ("m", "y")]
    assert not dag.ajuste_valido(con_mediador, "t", "y", ["z", "m"])


def test_confusor_no_observado():
    aristas = CONFUSION + [("u", "t"), ("u", "y")]
    assert dag.confusores_abiertos(aristas, "t", "y", ["z"], ["u"]) == ["u"]
    # un mediador no observado no confunde
    assert dag.confusores_abiertos(CONFUSION + [("t", "u"), ("u", "y")], "t", "y", ["z"], ["u"]) == []


def test_conclusiones_del_dag_de_compras():
    e = dag.exportar()
    # sin latentes el ajuste alcanza; con latentes no, y el JSON tiene que decirlo
    observables = [a for a in dag.ARISTAS if not {"mercado", "urgencia", "captura"} & set(a)]
    assert dag.ajuste_valido(observables, dag.TRATAMIENTO, dag.RESULTADO, dag.AJUSTE)
    assert e["ajuste_suficiente"] is False
    assert e["confusores_no_observados_abiertos"] == ["mercado", "urgencia", "captura"]
    assert {"difusion", "oferentes", "adjudicado"} <= set(e["no_controlar"])
    assert not set(dag.AJUSTE) & set(e["no_controlar"])


def test_mermaid_tiene_todas_las_aristas():
    texto = dag.mermaid()
    assert texto.count("-->") + texto.count("-.->") == len(dag.ARISTAS)
