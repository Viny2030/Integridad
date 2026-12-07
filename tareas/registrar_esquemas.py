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

Una linea JSON por fuente y por dia: {fecha, fuente, ok, firma, detalle}.
firma = sha256 corto del detalle normalizado; dos dias con la misma firma =
misma forma. Si la fuente ya tiene un registro ok de hoy, no se repite.

    python -m tareas.registrar_esquemas
"""
import hashlib
import io
import json
import os
from datetime import date

import pandas as pd
import requests

from fuentes.contratos_api import CONTRATOS_API_URL, _HEADERS
from fuentes import comprar_licitaciones_api as comprar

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


FUENTES = {
    "contratos.": esquema_contratos,
    "comprar.": esquema_comprar,
    "decla": lambda: esquema_openapi(DECLA_API_URL),
    "monitor.": lambda: esquema_openapi(MONITOR_API_URL),
}


def leer_registro(ruta: str = RUTA_REGISTRO) -> list:
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8") as f:
        return [json.loads(linea) for linea in f if linea.strip()]


def main(ruta: str = RUTA_REGISTRO) -> None:
    hoy = date.today().isoformat()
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


if __name__ == "__main__":
    main()
