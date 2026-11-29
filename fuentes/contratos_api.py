import os
import io
import re
import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()

CONTRATOS_API_URL = os.getenv("CONTRATOS_API_URL", "https://contratos.ecosistematransparencia.com.ar")

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) integridad.ecosistematransparencia.com.ar"
}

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

def obtener_contratos() -> pd.DataFrame:
    url = f"{CONTRATOS_API_URL}/api/contratos.csv"
    resp = requests.get(url, headers=_HEADERS, timeout=30)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text), sep=";")
    df["monto_limpio"] = df["monto_adjudicado_bora"].apply(limpiar_monto)
    return df

def obtener_perfil_proveedor(cuit: str) -> dict:
    url = f"{CONTRATOS_API_URL}/api/proveedores/{cuit}"
    resp = requests.get(url, headers=_HEADERS, timeout=15)
    resp.raise_for_status()
    return resp.json()