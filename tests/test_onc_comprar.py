import pandas as pd
import pytest

from fuentes import onc_comprar as oc
from fuentes.onc_comprar import leer_adjudicaciones, leer_convocatorias

# Encabezados exactos de los CSV de datos.gob.ar (2026-12)
_CAB_CONV = ("Número Procedimiento;Nro SAF;Descripcion SAF;Nro UOC;Descripcion UOC;Tipo de Procedimiento;"
             "Modalidad;Apartado Directa;Ejercicio;Fecha de Publicación;Fecha de Apertura;Etapa;Alcance;"
             "Nombre del Procedimiento;Objeto del Procedimiento;Monto Estimado;Tipo de Operación")
_CAB_ADJ = ("Número Procedimiento;Nro SAF;Descripcion SAF;Nro UOC;Descripcion UOC;Unidad Ejecutora;"
            "Tipo de Procedimiento;Modalidad;Apartado Directa;Ejercicio;Fecha de Adjudicación;Rubros;CUIT;"
            "Descripción Proveedor;Documento Contractual;Tipo;Monto;Moneda;Tipo de Operación;"
            "Fecha de perfeccionamiento OC")


def _escribir(tmp_path, nombre, cabecera, filas):
    ruta = tmp_path / nombre
    ruta.write_text("﻿" + cabecera + "\n" + "\n".join(filas) + "\n", encoding="utf-8")
    return str(ruta)


def test_convocatorias_renombra_y_parsea_fechas_y_montos(tmp_path):
    ruta = _escribir(tmp_path, "c.csv", _CAB_CONV, [
        "66-0029-CDI21;904;904 - ANMAT;66;66/00 - Compras;Contratación Directa;Sin Modalidad;"
        "Apartado 1: Compulsa Abreviada Por Monto;2021;3/5/2021 10:00;14/5/2021 11:00;Única;Nacional;X;X;152937100;Proceso de Compra",
    ])
    df = leer_convocatorias(ruta)
    fila = df.iloc[0]
    assert fila["numero_procedimiento"] == "66-0029-CDI21"
    assert fila["fecha_publicacion"] == pd.Timestamp("2021-05-03 10:00")
    assert fila["monto_estimado"] == 1529371.00  # el CSV lo trae en centavos
    assert "Etapa" not in df.columns  # solo las columnas usadas


def test_fecha_de_relleno_1900_es_faltante(tmp_path):
    ruta = _escribir(tmp_path, "c.csv", _CAB_CONV, [
        "38/35-1216-LPR21;379;379 - Armada;38;38/35 - Escuela;Licitacion Privada;Sin Modalidad;;2021;"
        "1/1/1900 12:00;1/1/1900 12:00;Única;Nacional;X;X;38790000;Proceso de Compra",
    ])
    df = leer_convocatorias(ruta)
    assert df["fecha_publicacion"].isna().all() and df["fecha_apertura"].isna().all()


def test_adjudicaciones_parsea_monto_y_limpia_cuit(tmp_path):
    ruta = _escribir(tmp_path, "a.csv", _CAB_ADJ, [
        '101-0003-LPR19;622;622 - INPI;101;101 - Compras;101 - Compras;Licitacion Privada;Sin Modalidad;;2019;'
        '26/9/2019 04:00;"SERV. PROFESIONAL Y COMERCIAL;";30-68901181-7 ;Transportadora SA;101-1015-OC19;Original;'
        '2772000.00;Peso Argentino;Proceso de Compra;26/9/2019 12:00',
    ])
    fila = leer_adjudicaciones(ruta).iloc[0]
    assert fila["monto"] == 2772000.0
    assert fila["cuit"] == "30-68901181-7"
    assert fila["tipo_documento"] == "Original"
    assert fila["rubros"] == "SERV. PROFESIONAL Y COMERCIAL;"


def _csv_vencido(tmp_path, monkeypatch, nombre="convocatorias"):
    import os, time
    ruta = tmp_path / f"{nombre}.csv"
    ruta.write_text("viejo", encoding="utf-8")
    viejo = time.time() - 30 * 86400
    os.utime(ruta, (viejo, viejo))
    monkeypatch.setattr(oc, "DIR_RAW", str(tmp_path))
    monkeypatch.setattr(oc, "_ultimo_fallo", {})
    return ruta


def _requests_caido(monkeypatch):
    intentos = []

    def get(*a, **k):
        intentos.append(a)
        raise oc.requests.ConnectionError("caido")
    monkeypatch.setattr(oc.requests, "get", get)
    return intentos


def test_csv_vencido_y_onc_caida_usa_el_csv_local_y_no_reintenta_en_cada_llamada(tmp_path, monkeypatch):
    ruta = _csv_vencido(tmp_path, monkeypatch)
    intentos = _requests_caido(monkeypatch)
    assert oc._ruta_local("convocatorias") == str(ruta)
    assert oc._ruta_local("convocatorias") == str(ruta)
    assert len(intentos) == 1
    assert ruta.read_text(encoding="utf-8") == "viejo"
    assert not (tmp_path / "convocatorias.csv.descargando").exists()


def test_forzar_descarga_con_onc_caida_falla(tmp_path, monkeypatch):
    _csv_vencido(tmp_path, monkeypatch)
    _requests_caido(monkeypatch)
    with pytest.raises(oc.requests.ConnectionError):
        oc._ruta_local("convocatorias", forzar_descarga=True)


def test_sin_csv_local_y_onc_caida_falla(tmp_path, monkeypatch):
    monkeypatch.setattr(oc, "DIR_RAW", str(tmp_path))
    monkeypatch.setattr(oc, "_ultimo_fallo", {})
    _requests_caido(monkeypatch)
    with pytest.raises(oc.requests.ConnectionError):
        oc._ruta_local("convocatorias")


def test_columna_renombrada_por_la_onc_da_un_error_que_dice_cual_falta(tmp_path):
    cab = _CAB_CONV.replace("Fecha de Apertura", "Fecha Apertura")
    ruta = _escribir(tmp_path, "c.csv", cab, [])
    with pytest.raises(oc.EsquemaCambiado, match="Fecha de Apertura"):
        leer_convocatorias(ruta)
