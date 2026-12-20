import gzip

import pandas as pd
import pytest

from fuentes import comprar_ofertas as co
from tareas import muestra_ofertas as mo

PRE = "ctl00_CPH1_UCVistaPreviaPliego_UC_OfertasProceso_"


def _pagina(numero="1-0001-LPR25", participantes="3", confirmadas="2"):
    return f"""<html><body><h4>Información básica del proceso</h4><label>Nº de proceso</label><p>{numero}</p>
    <h4>Requisitos mínimos de participación</h4><h5>I. Requisitos económicos y financieros</h5>
    <table><tr><th>Nº de requisito</th><th>Descripción</th></tr><tr><td>1</td><td>Según Pliego</td></tr></table>
    <h4>Cláusulas particulares</h4><p>otra cosa</p>
    <span id="{PRE}lblOfertasPresentadas">{participantes}</span>
    <span id="{PRE}lblOfertasConfirmadas">{confirmadas}</span></body></html>"""


def test_parsear_lee_ofertas_y_requisitos():
    assert co.parsear(_pagina()) == {"numero_procedimiento": "1-0001-LPR25", "participantes": 3,
                                     "ofertas_confirmadas": 2, "requisitos": "Según Pliego"}


def test_cero_ofertas_no_es_lo_mismo_que_sin_dato():
    assert co.parsear(_pagina(confirmadas="0"))["ofertas_confirmadas"] == 0
    assert co.parsear(_pagina(confirmadas=""))["ofertas_confirmadas"] is None


def test_solo_acepta_el_numero_exacto_del_buscador():
    link = '<a id="ctl00_CPH1_GridListaPliegos_ctl0{}_lnkNumeroProceso" href="#">{}</a>'
    html = link.format(2, "11-0001-LPR25") + link.format(3, "1-0001-LPR25")
    assert co._control_del_resultado(html, "1-0001-LPR25") == "ctl03"
    assert co._control_del_resultado(html, "1-0001-LPR2") is None


def test_usa_el_html_guardado_y_rechaza_otro_proceso(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "DIR_RAW", str(tmp_path))
    monkeypatch.setattr(co, "nueva_sesion", lambda: pytest.fail("no debe salir a la red"))
    for numero, contenido in (("1-0001-LPR25", _pagina()), ("1-0002-LPR25", _pagina("9-9999-LPR25"))):
        with gzip.open(co._ruta(numero), "wt", encoding="utf-8") as f:
            f.write(contenido)
    a, b = co.leer_ofertas(["1-0001-LPR25", "1-0002-LPR25"], avisar=lambda _: None)
    assert (a["estado"], a["ofertas_confirmadas"]) == ("ok", 2)
    assert (b["estado"], b["ofertas_confirmadas"]) == ("otro_proceso", None)


def test_wilson_y_fisher_contra_valores_conocidos():
    li, ls = mo.wilson(10, 50)
    assert li == pytest.approx(0.1124, abs=1e-4) and ls == pytest.approx(0.3304, abs=1e-4)
    assert mo.fisher(3, 1, 1, 3) == pytest.approx(0.4857, abs=1e-4)  # la dama del te
    assert mo.fisher(5, 5, 5, 5) == pytest.approx(1.0)


def test_coincide_solo_si_el_intervalo_excluye_el_cero():
    s = lambda k, n: pd.Series([True] * k + [False] * (n - k))  # noqa: E731
    assert mo.comparar(s(30, 50), s(10, 50))["coincide"]
    assert not mo.comparar(s(12, 50), s(10, 50))["coincide"]
    assert not mo.comparar(s(10, 50), s(30, 50))["coincide"]
    assert mo.comparar(s(0, 0), s(1, 2))["coincide"] is None


def test_marco_deja_afuera_lo_que_dice_el_preregistro():
    def fila(numero, tipo, apartado, monto, fecha="2025-01-10", operacion="Proceso de Compra"):
        return {"numero_procedimiento": numero, "tipo_procedimiento": tipo, "apartado_directa": apartado,
                "monto_estimado": monto, "fecha_apertura": pd.Timestamp(fecha), "tipo_operacion": operacion}
    d = mo.marco(pd.DataFrame([
        fila("a", "Contratación Directa", mo.COMPULSA_POR_MONTO, 39e6),
        fila("b", "Contratación Directa", "Apartado 3: Adjudicación Simple por Exclusividad", 39e6),
        fila("c", "Licitacion Privada", None, 39e6),
        fila("d", "Licitacion Privada", None, 190e6, fecha="2024-08-31"),
        fila("e", "Licitacion Pública", None, 39e6, operacion="Genera Recursos")])).set_index("numero_procedimiento")
    assert list(d.index) == ["a", "c"]
    assert d["bajo_tope"].to_dict() == {"a": True, "c": False}
