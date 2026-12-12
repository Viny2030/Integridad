import re
import unicodedata
import requests
import pandas as pd

from fuentes.contratos_api import obtener_contratos, limpiar_monto, _HEADERS

_RE_MONTOS = re.compile(r"\$\s*[\d][\d.,]*")
_RE_CUIT = re.compile(r"(?<!\d)\d{2}-?\d{8}-?\d(?!\d)")


def _norm_cuit(c: str) -> str:
    return re.sub(r"\D", "", str(c))


def _sin_acentos(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _normalizar(s: str) -> str:
    s = _sin_acentos(str(s)).upper()
    s = s.replace(".", "").replace(",", "")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _texto_plano(html: str) -> str:
    texto = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    texto = re.sub(r"<style.*?</style>", " ", texto, flags=re.S)
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = texto.replace("\xa0", " ")
    return re.sub(r"\s+", " ", texto).strip()


def _verificar_fila(fila: pd.Series, timeout: int = 15) -> dict:
    resultado = {
        "link_bora": fila.get("link_bora"),
        "organismo_contratante": fila.get("organismo_contratante"),
        "monto_contratos": fila.get("monto_limpio"),
        "proveedor_contratos": fila.get("proveedor_adjudicado"),
        "cuit_contratos": fila.get("cuit_proveedor"),
    }
    try:
        resp = requests.get(fila["link_bora"], headers=_HEADERS, timeout=timeout)
        if resp.status_code == 429:
            # BORA limita (Retry-After 600) tras ~20 requests: seguir solo
            # alarga el bloqueo, que tambien frena tareas/recuperar_cuits
            resultado["error"] = "BORA limito los pedidos (HTTP 429): muestra cortada"
            resultado["limitado"] = True
            return resultado
        resp.raise_for_status()
    except requests.RequestException as e:
        resultado["error"] = f"no se pudo descargar el aviso: {e}"
        return resultado

    texto = _texto_plano(resp.text)
    texto_norm = _normalizar(texto)

    # monto: busca TODOS los candidatos "$..." del aviso y ve si alguno,
    # limpiado con la misma funcion que usa contratos_api, coincide
    montos_candidatos = [limpiar_monto(m) for m in _RE_MONTOS.findall(texto)]
    montos_candidatos = [m for m in montos_candidatos if m is not None]
    monto_bora = fila.get("monto_limpio")
    resultado["monto_coincide"] = (
        monto_bora is not None
        and any(abs(m - monto_bora) < 0.01 for m in montos_candidatos)
    )
    resultado["montos_encontrados_en_aviso"] = montos_candidatos

    # proveedor: confirma que el nombre normalizado aparece en el texto normalizado
    proveedor = fila.get("proveedor_adjudicado")
    resultado["proveedor_coincide"] = (
        isinstance(proveedor, str) and _normalizar(proveedor) in texto_norm
    )

    # cuit: BORA no es uniforme — a veces lo escribe con guiones (30-71434715-9)
    # y a veces como 11 digitos seguidos (30714347159). Se normalizan ambos
    # lados a solo-digitos antes de comparar, para no marcar como "no coincide"
    # un CUIT que en realidad es identico pero viene en otro formato.
    cuit = fila.get("cuit_proveedor")
    cuits_en_texto = [_norm_cuit(c) for c in _RE_CUIT.findall(texto)]
    if isinstance(cuit, str) and cuit.strip():
        resultado["cuit_coincide"] = _norm_cuit(cuit) in cuits_en_texto
    else:
        resultado["cuit_coincide"] = len(cuits_en_texto) == 0
    resultado["cuits_encontrados_en_aviso"] = cuits_en_texto

    return resultado


def auditar_muestra(n: int = 15, seed: int = None) -> pd.DataFrame:
    """Audita una muestra de n filas de contratos.csv contra el texto real del
    aviso de BORA (link_bora). No re-extrae desde cero (cada organismo redacta
    su aviso distinto): confirma si lo que contratos. declaro (monto, proveedor,
    CUIT) aparece en el aviso real. Es lento (una descarga HTTP por fila)."""
    df = obtener_contratos()
    df = df.dropna(subset=["link_bora"])
    muestra = df.sample(n=min(n, len(df)), random_state=seed)

    filas = []
    for _, fila in muestra.iterrows():
        filas.append(_verificar_fila(fila))
        if filas[-1].get("limitado"):
            break
    resultado = pd.DataFrame(filas)
    if resultado.empty:
        return resultado
    resultado["coincide_todo"] = (
        resultado.get("monto_coincide", False)
        & resultado.get("proveedor_coincide", False)
        & resultado.get("cuit_coincide", False)
    )
    return resultado