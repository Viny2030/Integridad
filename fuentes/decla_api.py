import os
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

DECLA_API_URL = os.getenv("DECLA_API_URL", "https://decla.ecosistematransparencia.com.ar")

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) integridad.ecosistematransparencia.com.ar"
}


def _norm_cuit(valor) -> str:
    """Normaliza un CUIT a solo digitos, tolerando que venga como float
    (ej. 30589428338.0, como lo devuelve decla. en JSON) o como string
    con guiones (ej. 30-58942833-8)."""
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return ""
    if isinstance(valor, float):
        valor = int(valor)
    return "".join(ch for ch in str(valor) if ch.isdigit())


def obtener_alertas_con_sociedad() -> pd.DataFrame:
    """Trae /api/alertas de decla. y se queda solo con los registros que
    declaran el CUIT de una sociedad vinculada al funcionario.

    Limitacion conocida (verificada 2026-12): hoy decla. solo puebla
    cuit_sociedad para alertas tipo PUERTA_GIRATORIA (funcionario que vino
    de una empresa privada poco antes de asumir). Las alertas tipo
    PROVEEDOR_CONTRATISTA_DECLARADO (mas numerosas) indican 'si/no es
    proveedor del Estado' pero no identifican la sociedad en este endpoint
    agregado, asi que no entran en este cruce todavia."""
    url = f"{DECLA_API_URL}/api/alertas"
    resp = requests.get(url, headers=_HEADERS, timeout=30)
    resp.raise_for_status()
    datos = resp.json().get("datos", [])
    df = pd.DataFrame(datos)
    if df.empty or "cuit_sociedad" not in df.columns:
        return pd.DataFrame()
    df = df[df["cuit_sociedad"].notna()].copy()
    df["cuit_sociedad_norm"] = df["cuit_sociedad"].apply(_norm_cuit)
    df = df[df["cuit_sociedad_norm"] != ""]
    return df