import pandas as pd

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
    assert fila["monto_estimado"] == 152937100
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
