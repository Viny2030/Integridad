import numpy as np
import pandas as pd
import pytest

from causal import compras

CAM = ("Contratación Directa", "Apartado 1: Compulsa Abreviada Por Monto")


def _conv(filas):
    d = pd.DataFrame(filas, columns=["numero_procedimiento", "tipo_procedimiento", "apartado_directa", "fecha_publicacion"])
    d["fecha_publicacion"] = pd.to_datetime(d["fecha_publicacion"])
    return d.assign(nro_saf="1", saf="1 - X", nro_uoc="1", uoc="1 - U", modalidad="Sin Modalidad",
                    monto_estimado=100.0, tipo_operacion="Proceso de Compra")


def _adj(filas):
    d = pd.DataFrame(filas, columns=["numero_procedimiento", "cuit", "fecha_adjudicacion", "monto", "tipo_documento"])
    d["fecha_adjudicacion"] = pd.to_datetime(d["fecha_adjudicacion"])
    return d.assign(nro_saf="1", saf="1 - X", nro_uoc="1", rubros="EQUIPOS;", moneda="Peso Argentino",
                    tipo_operacion="Proceso de Compra", proveedor="p", ejercicio="2020")


A, B = "30-68901181-7", "30-71434715-9"


def test_tratamiento():
    assert compras.tratamiento(*CAM) == 1
    assert compras.tratamiento("Licitacion Privada", np.nan) == 0
    assert np.isnan(compras.tratamiento("Contratación Directa", "Apartado 3: Adjudicación Simple por Exclusividad"))
    assert np.isnan(compras.tratamiento("Contratación Directa", "Apartado 5: Compulsa Abreviada por Urgencia"))
    assert np.isnan(compras.tratamiento("Licitacion Pública", None))


def test_recurrencia_mira_solo_premios_anteriores_a_publicar():
    conv = _conv([("P1", *CAM, "2020-01-01"), ("P2", *CAM, "2020-06-01"), ("P3", *CAM, "2020-01-15"),
                  ("P4", *CAM, "2023-06-01")])
    adj = _adj([("P1", A, "2020-02-01", 10, "Original"), ("P2", A, "2020-07-01", 10, "Original"),
                ("P3", A, "2020-03-01", 10, "Original"), ("P4", A, "2023-07-01", 10, "Original")])
    p = compras.armar_base(conv, adj)[0].set_index("numero_procedimiento")
    assert p.loc["P1", "recurrente_24m"] == 0
    assert p.loc["P2", "recurrente_24m"] == 1
    assert p.loc["P3", "recurrente_24m"] == 0  # P1 se adjudico despues de publicar P3
    assert p.loc["P4", "recurrente_24m"] == 0  # fuera de la ventana de 24 meses


def test_principal_desierto_y_prorroga():
    conv = _conv([("P1", *CAM, "2020-01-01"), ("P2", *CAM, "2020-06-01"), ("P3", *CAM, "2020-07-01")])
    adj = _adj([("P1", A, "2020-02-01", 10, "Original"), ("P1", B, "2020-02-01", 90, "SPR"),
                ("P2", A, "2020-07-01", 10, "Prórroga")])
    p = compras.armar_base(conv, adj)[0].set_index("numero_procedimiento")
    assert p.loc["P1", "cuit_principal"] == "30714347159"
    assert p.loc["P1", "adjudicatarios"] == 2
    assert p.loc[["P2", "P3"], "adjudicado"].tolist() == [0, 0]
    assert p.loc["P3", "recurrente_24m"] != p.loc["P3", "recurrente_24m"]  # NaN: sin ganador no es "no recurrente"


def test_hhi_a_mano():
    conv = _conv([(f"P{i}", *CAM, "2020-01-01") for i in range(20)])
    adj = _adj([(f"P{i}", A if i < 15 else B, "2020-02-01", 10, "Original") for i in range(20)])
    panel = compras.panel_hhi(*compras.armar_base(conv, adj))
    assert panel["hhi"].tolist() == pytest.approx([6250.0])  # 75^2 + 25^2
    assert panel["pct_no_abierto"].tolist() == [100.0]


def _simulado(efecto, n=6000, semilla=3):
    """Mercado artificial: un proveedor instalado por comprador; la compulsa sube en `efecto` que gane el."""
    azar = np.random.default_rng(semilla)
    saf, t = azar.integers(0, 12, n), azar.random(n) < 0.5
    pub = pd.Timestamp("2018-01-01") + pd.to_timedelta(azar.integers(0, 2000, n), unit="D")
    gana = azar.random(n) < 0.4 + efecto * t
    conv = pd.DataFrame({"numero_procedimiento": [f"P{i}" for i in range(n)], "nro_saf": saf.astype(str), "nro_uoc": "1",
                         "tipo_procedimiento": np.where(t, CAM[0], "Licitacion Privada"),
                         "apartado_directa": np.where(t, CAM[1], ""), "fecha_publicacion": pub, "modalidad": "Sin Modalidad",
                         "monto_estimado": azar.lognormal(10, 1, n), "tipo_operacion": "Proceso de Compra"})
    adj = conv[["numero_procedimiento", "nro_saf", "nro_uoc", "tipo_operacion"]].assign(
        cuit=[f"instalado{s}" if g else f"nuevo{i}" for i, (s, g) in enumerate(zip(saf, gana))], rubros="EQUIPOS;",
        fecha_adjudicacion=pub + pd.Timedelta(days=20), monto=1.0, moneda="Peso Argentino", tipo_documento="Original")
    return conv, adj


def test_veredicto_de_punta_a_punta():
    """Con efecto conocido lo encuentra; sin efecto no lo declara."""
    con = compras.analizar(*_simulado(0.15), repeticiones=200)["H1_recurrente_24m"]
    assert con["principal"]["efecto"] == pytest.approx(0.15, abs=0.04)
    assert con["veredicto"] == "compatible con un efecto causal", con["fallan"]
    sin = compras.analizar(*_simulado(0.0), repeticiones=200)["H1_recurrente_24m"]
    assert sin["veredicto"] == "no concluyente"


def test_estimable():
    assert compras.estimable(pd.DataFrame({"cuit_proveedor": ["a"] * 10, "monto_limpio": [1.0] * 10}))["estimable"]
    r = compras.estimable(pd.DataFrame({"cuit_proveedor": ["a", None], "monto_limpio": [1.0, 1.0]}))
    assert r["faltantes_pct"]["cuit_proveedor"] == 50 and not r["estimable"]
    assert not compras.estimable(pd.DataFrame())["estimable"]
