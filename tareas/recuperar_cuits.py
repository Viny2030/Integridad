"""
tareas/recuperar_cuits.py
Recorre las filas de contratos.csv sin cuit_proveedor, descarga su aviso de
BORA y guarda el resultado en data/historico/cuits_bora.csv (ver
fuentes/cuits_bora.py para los criterios).

Incremental: solo consulta links que no tienen todavia un estado final en el
cache (los "error" se reintentan). Prioriza las filas con monto valido, que
son las unicas que mueven el HHI. Pausa entre requests para no castigar a BORA.

    python -m tareas.recuperar_cuits --max 150 --pausa 4
"""
import argparse
import csv
import os
import time
from datetime import date

import requests

from fuentes.contratos_api import obtener_contratos, _HEADERS
from fuentes.cuits_bora import (RUTA_CACHE, COLUMNAS_CACHE, ESTADOS_FINALES,
                                cargar_cache, extraer_cuit_de_aviso)
from indicadores.verificacion_fuente import _texto_plano


def candidatos(df, cache) -> list:
    resueltos = set(cache.loc[cache["estado"].isin(ESTADOS_FINALES), "link_bora"])
    pendientes = df[df["cuit_proveedor"].isna() & df["link_bora"].notna()
                    & ~df["link_bora"].isin(resueltos)].copy()
    pendientes["_con_monto"] = pendientes["monto_limpio"].notna()
    pendientes = pendientes.sort_values("_con_monto", ascending=False).drop_duplicates("link_bora")
    return list(pendientes[["link_bora", "proveedor_adjudicado"]].itertuples(index=False, name=None))


class LimiteDeBora(Exception):
    """BORA respondio 429 (Too Many Requests): hay que cortar la corrida."""


def consultar(link: str, proveedor, timeout: int = 20) -> dict:
    """Ante un 429 levanta LimiteDeBora y la corrida termina: BORA pide
    Retry-After: 600 (medido 2026-12-07, limita despues de ~20 requests a
    1/s), asi que esperar dentro de la corrida no tiene sentido; lo que
    quede pendiente se retoma en la corrida del dia siguiente."""
    fila = {"link_bora": link, "consultado": date.today().isoformat()}
    try:
        resp = requests.get(link, headers=_HEADERS, timeout=timeout)
        if resp.status_code == 429:
            raise LimiteDeBora(resp.headers.get("Retry-After", "?"))
        resp.raise_for_status()
    except requests.RequestException as e:
        return {**fila, "estado": "error", "cuit": "", "cuits_en_aviso": str(e)[:120]}
    estado, cuit, validos = extraer_cuit_de_aviso(_texto_plano(resp.text), proveedor)
    return {**fila, "estado": estado, "cuit": cuit or "", "cuits_en_aviso": "|".join(validos)}


def guardar(filas: list, ruta: str = RUTA_CACHE) -> None:
    """Reescribe el cache: una fila por link (el resultado mas nuevo gana),
    ordenado por link para que el diff diario en git sea minimo."""
    cache = cargar_cache(ruta)
    todas = {r["link_bora"]: r for r in cache.to_dict(orient="records")}
    for r in filas:
        todas[r["link_bora"]] = r
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS_CACHE)
        w.writeheader()
        for link in sorted(todas):
            w.writerow({k: todas[link].get(k, "") for k in COLUMNAS_CACHE})


def main(maximo: int, pausa: float, ruta: str = RUTA_CACHE) -> None:
    df = obtener_contratos(forzar_descarga=True)
    pendientes = candidatos(df, cargar_cache(ruta))[:maximo]
    print(f"pendientes a consultar: {len(pendientes)}")
    filas = []
    for i, (link, proveedor) in enumerate(pendientes, 1):
        try:
            filas.append(consultar(link, proveedor))
        except LimiteDeBora as e:
            print(f"BORA limito (429, Retry-After {e}): corto en {i - 1}/{len(pendientes)}, "
                  f"el resto queda para la proxima corrida")
            break
        if i % 25 == 0:
            guardar(filas, ruta)  # guardado parcial: un corte a mitad no pierde lo hecho
            filas = []
            print(f"  {i}/{len(pendientes)}")
        time.sleep(pausa)
    guardar(filas, ruta)
    final = cargar_cache(ruta)
    print("estados en cache:", final["estado"].value_counts().to_dict())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--max", type=int, default=150, dest="maximo")
    p.add_argument("--pausa", type=float, default=4.0)
    a = p.parse_args()
    main(a.maximo, a.pausa)
