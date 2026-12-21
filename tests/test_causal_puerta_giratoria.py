import io

import numpy as np
import pandas as pd
import pytest

from causal import dag, puerta_giratoria as pg


def test_dag():
    e = pg.exportar_dag()
    assert dag.es_aciclico(pg.ARISTAS)
    assert {n for a in pg.ARISTAS for n in a} == set(pg.NODOS)
    assert e["ajuste_suficiente"] is False
    assert e["confusores_no_observados_abiertos"] == ["agenda", "red_previa"]
    assert {"influencia", "via"} <= set(e["no_controlar"])


def test_todo_sector_declarado_tiene_rubros():
    assert set(pg.SECTOR_DECLARADO.values()) == set(pg.SECTORES)
    rubros = [r for lista in pg.SECTORES.values() for r in lista]
    assert len(rubros) == len(set(rubros))


def test_clave_nombre():
    assert pg.clave_nombre("357- Ministerio de Economía") == pg.clave_nombre("Ministerio de Economía (MECON)")
    assert pg.clave_nombre("801 - Instituto Nacional de Cine - INCAA") == "INSTITUTO NACIONAL DE CINE"
    assert pg.clave_nombre(None) == ""


def test_leer_pasos_no_carga_personas_ni_empresas():
    csv = "cuil_funcionario,nombre_funcionario,organismo,sociedad,sector_privado,sentido,fecha_cargo\n1,X,O,E,S,ENTRADA,2020-01-01\n"
    assert set(pg.leer_pasos(io.StringIO(csv)).columns) == set(pg.COLUMNAS_PASOS)


def test_preparar_pasos_cuenta_lo_que_se_pierde():
    conv = pd.DataFrame({"nro_saf": ["357", "1", "2"], "saf": ["357 - Ministerio de Economía", "1 - Repetido", "2 - Repetido"]})
    pasos = pd.DataFrame([["Ministerio de Economía", "Banco, finanzas y seguros", "ENTRADA", "2020-08-01"],
                          ["Repetido", "Banco, finanzas y seguros", "ENTRADA", "2020-08-01"],  # dos SAF: ambiguo
                          ["Ministerio de Economía", "Otro sector", "SALIDA", "2020-01-01"]], columns=pg.COLUMNAS_PASOS)
    d, perdidas = pg.preparar_pasos(pasos, conv)
    assert d.to_dict("records") == [{"nro_saf": "357", "sector": "finanzas", "sentido": "ENTRADA", "semestre": 4041}]
    assert perdidas == {"pasos": 3, "organismo_sin_saf": 1, "sector_sin_rubro": 1, "utilizables": 1}


def test_panel_a_mano():
    n = 20
    procesos = pd.DataFrame({"numero_procedimiento": [f"P{i}" for i in range(n + 1)], "nro_saf": "1", "adjudicado": 1.0,
                             "fecha_adjudicacion": pd.to_datetime(["2020-02-01"] * n + ["2020-08-01"]),
                             "no_abierto": [1.0] * 2 + [0.0] * (n - 1)})
    adj = pd.DataFrame({"numero_procedimiento": [f"P{i}" for i in range(n + 1)],
                        "rubros": ["INFORMATICA;EQUIPOS;"] * 4 + ["EQUIPOS;"] * (n - 3)})
    panel = pg.armar_panel(procesos, adj).set_index("sector")
    assert panel["semestre"].unique().tolist() == [4040]  # el ultimo, incompleto, no entra
    assert panel.loc["informatica", ["participacion", "no_abierto"]].tolist() == [20.0, 50.0]
    assert panel.loc["agro", "participacion"] == 0 and np.isnan(panel.loc["agro", "no_abierto"])


def test_marcar_ventana_y_pasos_viejos():
    panel = pd.DataFrame({"par": ["1|agro"] * 12 + ["2|agro"] * 2 + ["3|agro"] * 2,
                          "semestre": list(range(4036, 4048)) + [4040, 4041] * 2})
    d = pg.marcar(panel, pd.Series({"1|agro": 4041, "2|agro": 4030}))
    assert d[d["par"] == "1|agro"]["distancia"].tolist() == [-4, -3, -2, -1, 1, 2, 3, 4]
    assert "2|agro" not in set(d["par"])                        # paso anterior a 2019
    assert (d[d["par"] == "3|agro"]["despues"] == 0).all()      # control


def _mercado(efecto, tendencia=0.0, semilla=0):
    azar = np.random.default_rng(semilla)
    sectores = list(pg.SECTORES)
    filas, primeros = [], {}
    for saf in range(40):
        tratado, inicio = sectores[saf % len(sectores)], 4040 + saf % 6
        primeros[f"{saf}|{tratado}"] = inicio
        nivel = dict(zip(sectores, azar.uniform(2, 15, len(sectores))))
        for sem in range(4035, 4052):
            comun = azar.normal()
            for s in sectores:
                y = nivel[s] + comun + azar.normal()
                if s == tratado:
                    y += efecto * (sem > inicio) + tendencia * (sem - inicio)
                filas.append((str(saf), s, sem, y))
    d = pd.DataFrame(filas, columns=["nro_saf", "sector", "semestre", "participacion"])
    return d.assign(par=d.nro_saf + "|" + d.sector, saf_semestre=d.nro_saf + "|" + d.semestre.astype(str),
                    sector_semestre=d.sector + "|" + d.semestre.astype(str)), pd.Series(primeros)


def test_encuentra_un_efecto_conocido():
    r = pg.analizar_resultado(*_mercado(2.0), "participacion", repeticiones=100)
    assert r["efecto"]["efecto"] == pytest.approx(2.0, abs=0.4)
    assert r["veredicto"] == "compatible con un efecto causal", r["fallan"]


def test_sin_efecto_no_lo_declara():
    assert pg.analizar_resultado(*_mercado(0.0), "participacion", repeticiones=100)["veredicto"] == "no concluyente"


def test_una_tendencia_previa_no_pasa_por_efecto():
    r = pg.analizar_resultado(*_mercado(0.0, tendencia=0.6), "participacion", repeticiones=100)
    assert r["efecto"]["ic95"][0] > 0
    assert "sin_tendencia_previa" in r["fallan"]


def test_pocos_pares_no_se_estima():
    panel, primeros = _mercado(2.0)
    r = pg.analizar_resultado(panel, primeros.head(5), "participacion")
    assert r == {"pares_tratados": 5, "veredicto": "no se estima", "fallan": ["pares_minimos"]}


def test_el_grafo_predice_18_independencias_y_6_son_de_diseno():
    from tareas import probar_grafo_decla as t
    todas = t.predicciones()
    assert len(todas) == 18
    assert sum("via" not in p[:2] for p in todas) == 6
