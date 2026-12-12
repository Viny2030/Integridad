"""
tareas/registrar_esquemas.py
Registra una vez por dia la "forma" de cada fuente del ecosistema en
data/historico/esquemas_fuentes.jsonl, para poder responder con evidencia el
campo estable_entre_requests de indicadores/accesibilidad.py (que una sola
sesion no puede observar).

Que se registra de cada fuente:
  contratos.  -- columnas del CSV (/api/contratos.csv)
  comprar.    -- claves del snapshot y columnas de cada clave, del dia mas
                 reciente con filas (fines de semana el snapshot viene vacio)
  decla       -- rutas + schemas de /openapi.json (no consumimos sus datos,
  monitor.       asi que el contrato publico de la API es el proxy disponible)
  COMPR.AR    -- encabezado de Convocatorias.csv y Adjudicaciones.csv de
                 datos.gob.ar (solo la primera linea: no se bajan los 140 MB)
  BCRA        -- claves de la respuesta de /Cotizaciones/USD (una semana)
  ArgentinaDatos -- claves de cada feriado de /v1/feriados/{anio}

Una linea JSON por fuente y por dia: {fecha, fuente, ok, firma, detalle}.
firma = sha256 corto del detalle normalizado; dos dias con la misma firma =
misma forma. Si la fuente ya tiene un registro ok de hoy, no se repite.

    python -m tareas.registrar_esquemas
"""
import hashlib
import io
import json
import os
import sys
from datetime import date, timedelta

import pandas as pd
import requests

from fuentes.contratos_api import CONTRATOS_API_URL, _HEADERS
from fuentes import bcra_cambio, onc_comprar
from fuentes import comprar_licitaciones_api as comprar
from tareas import actualizar_feriados

RUTA_REGISTRO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "data", "historico", "esquemas_fuentes.jsonl")
DECLA_API_URL = os.getenv("DECLA_API_URL", "https://decla.ecosistematransparencia.com.ar")
MONITOR_API_URL = os.getenv("MONITOR_API_URL", "https://monitor.ecosistematransparencia.com.ar")


def firma(detalle) -> str:
    return hashlib.sha256(json.dumps(detalle, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def esquema_contratos() -> dict:
    resp = requests.get(f"{CONTRATOS_API_URL}/api/contratos.csv", headers=_HEADERS, timeout=60)
    resp.raise_for_status()
    columnas = list(pd.read_csv(io.StringIO(resp.text), sep=";", nrows=0).columns)
    return {"columnas": columnas}


def esquema_comprar(dias_atras: int = 10) -> dict:
    for fecha in reversed(comprar.obtener_dias_disponibles()[-dias_atras:]):
        datos = comprar.obtener_datos_dia(fecha)
        listas = {k: v for k, v in datos.items() if isinstance(v, list)}
        if any(listas.values()):
            return {
                "dia_observado": fecha,
                "claves": sorted(datos.keys()),
                "columnas": {k: sorted({c for fila in v for c in fila}) for k, v in sorted(listas.items()) if v},
            }
    raise RuntimeError(f"ningun snapshot con filas en los ultimos {dias_atras} dias")


def esquema_openapi(base_url: str) -> dict:
    resp = requests.get(f"{base_url}/openapi.json", headers=_HEADERS, timeout=30)
    resp.raise_for_status()
    spec = resp.json()
    return {
        "version_declarada": spec.get("info", {}).get("version"),
        "rutas": {ruta: sorted(metodos) for ruta, metodos in sorted(spec.get("paths", {}).items())},
        "schemas": spec.get("components", {}).get("schemas", {}),
    }


def _primera_linea(url: str, timeout: int = 60) -> str:
    """Primera linea de un archivo remoto sin bajarlo entero."""
    with requests.get(url, headers=_HEADERS, timeout=timeout, stream=True) as resp:
        resp.raise_for_status()
        datos = b""
        for bloque in resp.iter_content(chunk_size=8192):
            datos += bloque
            if b"\n" in datos or len(datos) > 1 << 20:
                break
    return datos.split(b"\n", 1)[0].decode("utf-8-sig").strip()


_COLUMNAS_ONC = {"convocatorias": onc_comprar.COLUMNAS_CONVOCATORIAS,
                 "adjudicaciones": onc_comprar.COLUMNAS_ADJUDICACIONES}


def esquema_onc() -> dict:
    """Encabezados de los CSV. Si falta una columna que usa el calculo, falla:
    el registro queda ok=False con el detalle, en vez de enterarse recien
    cuando publicar_onc no puede leer el CSV."""
    detalle = {nombre: _primera_linea(url).split(";") for nombre, url in sorted(onc_comprar.URLS.items())}
    faltan = {n: f for n, cab in detalle.items() if (f := onc_comprar.columnas_faltantes(cab, _COLUMNAS_ONC[n]))}
    if faltan:
        raise onc_comprar.EsquemaCambiado(f"faltan columnas que usa el calculo: {faltan}")
    return detalle


def esquema_bcra() -> dict:
    hasta = date.today()
    resp = requests.get(f"{bcra_cambio.API_URL}/Cotizaciones/USD", timeout=30,
                        params={"fechadesde": (hasta - timedelta(days=7)).isoformat(),
                                "fechahasta": hasta.isoformat(), "limit": 10})
    resp.raise_for_status()
    datos = resp.json()
    resultados = datos.get("results") or []
    detalle = (resultados[0].get("detalle") or [{}]) if resultados else [{}]
    return {"claves": sorted(datos), "claves_resultado": sorted(resultados[0]) if resultados else [],
            "claves_detalle": sorted(detalle[0])}


def esquema_feriados() -> dict:
    resp = requests.get(f"{actualizar_feriados.API_URL}/{date.today().year}", timeout=30)
    resp.raise_for_status()
    return {"claves": sorted({c for f in resp.json() for c in f})}


FUENTES = {
    "contratos.": esquema_contratos,
    "comprar.": esquema_comprar,
    "decla": lambda: esquema_openapi(DECLA_API_URL),
    "monitor.": lambda: esquema_openapi(MONITOR_API_URL),
    # mismos nombres que las fichas de indicadores/accesibilidad.py
    "COMPR.AR (datos.gob.ar, ONC)": esquema_onc,
    "BCRA (Estadisticas Cambiarias v1.0)": esquema_bcra,
    "ArgentinaDatos (feriados)": esquema_feriados,
}


def leer_registro(ruta: str = RUTA_REGISTRO) -> list:
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8") as f:
        return [json.loads(linea) for linea in f if linea.strip()]


def main(ruta: str = RUTA_REGISTRO) -> int:
    """Codigo de salida: 1 si se intento al menos una fuente y fallaron todas
    (antes salia 0 siempre y el workflow quedaba en verde sin registrar nada)."""
    hoy = date.today().isoformat()
    intentadas, ok = 0, 0
    ya_hoy = {r["fuente"] for r in leer_registro(ruta) if r["fecha"] == hoy and r["ok"]}
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "a", encoding="utf-8") as f:
        for fuente, obtener in FUENTES.items():
            if fuente in ya_hoy:
                print(f"{fuente}: ya registrado hoy")
                continue
            try:
                detalle = obtener()
                fila = {"fecha": hoy, "fuente": fuente, "ok": True, "firma": firma(detalle), "detalle": detalle}
            except Exception as e:  # una fuente caida no frena el registro de las demas
                fila = {"fecha": hoy, "fuente": fuente, "ok": False, "firma": None, "detalle": str(e)[:200]}
            f.write(json.dumps(fila, ensure_ascii=False, sort_keys=True) + "\n")
            print(f"{fuente}: ok={fila['ok']} firma={fila['firma']}")
            intentadas += 1
            ok += fila["ok"]
    if intentadas and not ok:
        print(f"ERROR: fallaron las {intentadas} fuentes intentadas")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
