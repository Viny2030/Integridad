"""
fuentes/comprar_licitaciones_api.py
Fuente de datos del servicio "Comprar" del ecosistema (comprar.ecosistematransparencia.com.ar,
repo gob_bo_comprar_tgn). A diferencia de contratos. (que expone un CSV plano en
/api/contratos.csv), este servicio expone JSON en /api/licitaciones/datos, con
un snapshot DIARIO que agrupa varias fuentes bajo claves separadas:

    {"fecha": "...", "bora_licitaciones": [...], "bora_adjudicaciones": [...],
     "comprar": [...], "tgn": [...], "totales": {...}, ...}

Verificado contra el servicio en vivo (2026-12-05): "fecha_publicacion" existe
en bora_licitaciones y en bora_adjudicaciones, pero NO en comprar (comprar.gob.ar
trae "fecha_apertura" en su lugar) ni en tgn. No hay ninguna columna de
"proveedor unico" ni "rubro" ya calculada en ningun array -- quien reutilice
esta fuente para esos indicadores tiene que calcularlos en integridad., no
asumir que vienen resueltos.

Como no hay un endpoint de historico (solo snapshots por dia via ?fecha=),
armar una serie de varios dias implica pedir un dia a la vez y concatenar.
"""
import os
import time

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()

COMPRAR_API_URL = os.getenv("COMPRAR_API_URL", "https://comprar.ecosistematransparencia.com.ar")

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) integridad.ecosistematransparencia.com.ar"
}


def obtener_dias_disponibles() -> list:
    """Dias para los que el servicio tiene snapshot guardado (mas reciente al final)."""
    url = f"{COMPRAR_API_URL}/api/dias-disponibles"
    resp = requests.get(url, headers=_HEADERS, timeout=20)
    resp.raise_for_status()
    datos = resp.json()
    return datos.get("dias_todos", [])


def obtener_datos_dia(fecha: str = None) -> dict:
    """Snapshot crudo de un dia puntual (el mas reciente si fecha es None)."""
    url = f"{COMPRAR_API_URL}/api/licitaciones/datos"
    params = {"fecha": fecha} if fecha else {}
    resp = requests.get(url, headers=_HEADERS, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def _ultimos_dias(dias: int) -> list:
    """Los ultimos `dias` snapshots disponibles. dias <= 0 devuelve lista
    vacia: sin este guard, lista[-0:] es la lista ENTERA (todos los snapshots
    historicos, una request HTTP por dia), y `dias` llega directo del query
    string de los endpoints."""
    if dias <= 0:
        return []
    return obtener_dias_disponibles()[-dias:]


# Snapshots por fecha cacheados en memoria: cada request a llamado_publicado
# o ejecucion pedia 30-90 snapshots en serie, y dos endpoints de la misma
# seccion los volvian a pedir. TTL corto porque el snapshot del dia en curso
# puede seguir cambiando; tope de entradas para acotar la memoria.
SNAPSHOT_TTL_SEGUNDOS = 3600
SNAPSHOT_MAXIMO_ENTRADAS = 250
_snapshots = {}


def _datos_dia_cacheado(fecha: str) -> dict:
    ahora = time.monotonic()
    guardado = _snapshots.get(fecha)
    if guardado and ahora - guardado[0] < SNAPSHOT_TTL_SEGUNDOS:
        return guardado[1]
    datos = obtener_datos_dia(fecha)
    if len(_snapshots) >= SNAPSHOT_MAXIMO_ENTRADAS:
        _snapshots.pop(min(_snapshots, key=lambda f: _snapshots[f][0]))  # el mas viejo
    _snapshots[fecha] = (ahora, datos)
    return datos


def _concatenar_clave(dias: list, clave: str) -> pd.DataFrame:
    filas = []
    for fecha in dias:
        datos = _datos_dia_cacheado(fecha)
        for fila in datos.get(clave, []) or []:
            fila = dict(fila)
            fila.setdefault("fecha_snapshot", datos.get("fecha", fecha))
            filas.append(fila)
    return pd.DataFrame(filas)


def obtener_licitaciones_bora(dias: int = 30) -> pd.DataFrame:
    """Concatena bora_licitaciones de los ultimos `dias` snapshots disponibles.
    Trae fecha_publicacion, organismo, tipo_proceso, categoria, aviso_id."""
    disponibles = _ultimos_dias(dias)
    return _concatenar_clave(disponibles, "bora_licitaciones")


def obtener_adjudicaciones_bora(dias: int = 30) -> pd.DataFrame:
    """Concatena bora_adjudicaciones de los ultimos `dias` snapshots disponibles.
    Trae fecha_publicacion, organismo_contratante, tipo_proceso, proveedor_adjudicado,
    cuit_proveedor, monto_adjudicado (string, sin limpiar -- no es el mismo formato
    que limpiar_monto() de contratos_api.py, no reusar esa funcion sin revisarla)."""
    disponibles = _ultimos_dias(dias)
    return _concatenar_clave(disponibles, "bora_adjudicaciones")


def obtener_flujo(dias: int = 30) -> pd.DataFrame:
    """Concatena la clave "flujo" de los ultimos `dias` snapshots disponibles:
    el cruce ya hecho en origen entre BORA (llamado/adjudicacion), Comprar.gob.ar
    y pagos TGN. Trae fecha, organismo_contratante, tipo_proceso_bora,
    proveedor_adjudicado, cuit_proveedor, monto_adjudicado_bora (string), y las
    columnas del cruce TGN: cobro_en_tgn, organismo_con_pagos_tgn,
    beneficiario_tgn, monto_cobrado_tgn, metodo_cruce_tgn, etapa.

    ADVERTENCIA verificada contra el servicio en vivo (2026-12-06), ~15 dias de
    muestra: cuando metodo_cruce_tgn == "organismo" (el unico metodo observado
    con match positivo), monto_cobrado_tgn NO es el monto cobrado por ESE
    proceso -- es un total ya agregado del organismo TGN que matcheo, y
    aparece IDENTICO repetido en todas las filas que cruzaron con el mismo
    beneficiario_tgn ese dia, incluso cuando organismo_contratante y
    beneficiario_tgn son organismos sin relacion aparente (ej. una Direccion
    Regional de ARCA cruzada contra pagos de "Administracion de Parques
    Nacionales"). No usar monto_cobrado_tgn como monto ejecutado de un
    contrato puntual -- da una precision falsa. Lo unico confiable de esta
    columna es el booleano "hubo o no algun pago TGN detectado para el
    organismo en la ventana", que es lo que expone indicadores/ejecucion.py."""
    disponibles = _ultimos_dias(dias)
    return _concatenar_clave(disponibles, "flujo")