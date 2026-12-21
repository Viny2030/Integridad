import pytest

pytest.importorskip("sklearn", reason="requiere scikit-learn (requirements-causal.txt)")

from tareas.prediccion_embeddings import veredictos


def _t(e1, e2, ic1=(-0.03, 0.01), ic2=(-0.02, 0.0)):
    return {"E1_menos_M1": {"diferencia": e1, "ic95": list(ic1)}, "E2_menos_E1": {"diferencia": e2, "ic95": list(ic2)}}


def test_sin_diferencia_detectable():
    v = veredictos(_t(-0.013, -0.012, (-0.029, 0.004)))
    assert v == {"embeddings_mejoran_al_tfidf": False, "embeddings_empeoran": False, "requisitos_suman_con_embeddings": False}


def test_mejora_exige_umbral_e_ic_sobre_cero():
    assert veredictos(_t(0.03, 0, (0.01, 0.05)))["embeddings_mejoran_al_tfidf"]
    assert not veredictos(_t(0.03, 0, (-0.01, 0.05)))["embeddings_mejoran_al_tfidf"]
    assert not veredictos(_t(0.01, 0, (0.001, 0.02)))["embeddings_mejoran_al_tfidf"]


def test_empeora_exige_umbral_e_ic_bajo_cero():
    assert veredictos(_t(-0.03, 0, (-0.05, -0.01)))["embeddings_empeoran"]
    assert not veredictos(_t(-0.03, 0, (-0.05, 0.01)))["embeddings_empeoran"]
