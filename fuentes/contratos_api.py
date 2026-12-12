import os
import io
import re
import time
import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()

CONTRATOS_API_URL = os.getenv("CONTRATOS_API_URL", "https://contratos.ecosistematransparencia.com.ar")
# contratos.csv no cambia dentro del dia (se actualiza por una corrida diaria
# del scraper de origen), pero cada request HTTP distinto a /api/* de
# integridad. (perfiles, calidad, red_flags, benford, concentracion...)
# volvia a descargar y parsear el CSV entero por su cuenta. 5 minutos default.
CONTRATOS_CACHE_TTL_SEGUNDOS = int(os.getenv("CONTRATOS_CACHE_TTL_SEGUNDOS", "300"))

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) integridad.ecosistematransparencia.com.ar"
}

_cache = {"df": None, "descargado_en": 0.0}

def limpiar_monto(valor):
    """Tolera los formatos mezclados reales del dataset ($, miles con punto,
    decimal con coma, decimal con punto, sin moneda, o directamente roto)."""
    if pd.isna(valor):
        return None
    s = str(valor).strip().replace("$", "").strip()
    s = s.rstrip(",.")
    if s in ("", "00"):
        return None

    tiene_coma = "," in s
    tiene_punto = "." in s

    if tiene_coma and tiene_punto:
        s = s.replace(".", "").replace(",", ".")
    elif tiene_coma and not tiene_punto:
        s = s.replace(",", ".")
    elif tiene_punto and not tiene_coma:
        partes = s.split(".")
        if not (len(partes) == 2 and len(partes[-1]) <= 2):
            s = s.replace(".", "")

    try:
        return float(s)
    except ValueError:
        return None

def _descargar_contratos() -> pd.DataFrame:
    url = f"{CONTRATOS_API_URL}/api/contratos.csv"
    resp = requests.get(url, headers=_HEADERS, timeout=30)
    resp.raise_for_status()
    # el servicio declara charset=utf-8 (verificado 2026-12-12); si un dia no lo
    # manda, requests asume ISO-8859-1 para text/* y los acentos se rompen
    if "charset" not in resp.headers.get("Content-Type", "").lower():
        resp.encoding = "utf-8"
    df = pd.read_csv(io.StringIO(resp.text), sep=";")
    df["monto_limpio"] = df["monto_adjudicado_bora"].apply(limpiar_monto)
    return df


def obtener_contratos(forzar_descarga: bool = False) -> pd.DataFrame:
    """Cachea en memoria del proceso por CONTRATOS_CACHE_TTL_SEGUNDOS (ver
    arriba). Devuelve siempre una COPIA del DataFrame cacheado, nunca el
    objeto interno: benford.py (y potencialmente otros) le agregan columnas
    sin copiar primero (df["primer_digito"] = ...), y si devolvieramos el
    objeto cacheado tal cual esas mutaciones se filtrarian silenciosamente a
    la proxima llamada, incluso desde un indicador distinto.

    forzar_descarga=True ignora el cache (util para testing o para un
    endpoint de refresco manual si hiciera falta mas adelante)."""
    ahora = time.monotonic()
    vencido = (ahora - _cache["descargado_en"]) > CONTRATOS_CACHE_TTL_SEGUNDOS
    if forzar_descarga or _cache["df"] is None or vencido:
        _cache["df"] = _descargar_contratos()
        _cache["descargado_en"] = ahora
    return _cache["df"].copy()

def obtener_perfil_proveedor(cuit: str) -> dict:
    url = f"{CONTRATOS_API_URL}/api/proveedores/{cuit}"
    resp = requests.get(url, headers=_HEADERS, timeout=15)
    resp.raise_for_status()
    return resp.json()