"""
fuentes/cuits_bora.py
Recuperacion de CUIT faltantes de contratos. a partir del texto del aviso real
de BORA (link_bora).

Contexto medido en vivo (2026-12-07): 52% de las filas de contratos.csv no
trae cuit_proveedor, y esas filas concentran 55% del monto. Pero solo las que
tienen monto valido mueven el HHI de concentracion.py (68 de 486), y la
mayoria de los avisos de BORA ni siquiera escribe el CUIT del adjudicatario
(en una muestra de 10, solo 1 lo traia). Por eso la recuperacion es
deliberadamente conservadora:

  unico       -- el aviso trae exactamente UN CUIT con digito verificador valido
  por_nombre  -- trae varios, pero solo uno aparece pegado al nombre del
                 proveedor que declara contratos.
  ambiguo     -- varios CUIT y no se puede decidir cual es: NO se usa
  ninguno     -- el aviso no trae CUIT valido
  error       -- no se pudo descargar; se reintenta en la proxima corrida

Solo unico y por_nombre se usan en indicadores, y siempre en una columna
aparte (cuit_recuperado_bora): cuit_proveedor queda intacto para que
calidad_datos.py siga midiendo la completitud REAL de la fuente.
"""
import os
import re

import pandas as pd

from indicadores.verificacion_fuente import _RE_CUIT, _norm_cuit, _normalizar

RUTA_CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "data", "historico", "cuits_bora.csv")
COLUMNAS_CACHE = ["link_bora", "estado", "cuit", "cuits_en_aviso", "consultado"]
ESTADOS_USABLES = ("unico", "por_nombre")
ESTADOS_FINALES = ("unico", "por_nombre", "ambiguo", "ninguno")  # error se reintenta

_PESOS_CUIT = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]


def cuit_valido(cuit: str) -> bool:
    """Digito verificador modulo 11 de AFIP/ARCA."""
    c = _norm_cuit(cuit)
    if len(c) != 11:
        return False
    resto = sum(int(d) * p for d, p in zip(c[:10], _PESOS_CUIT)) % 11
    dv = 0 if resto == 0 else 11 - resto
    return dv != 10 and dv == int(c[10])


def _precedido_por_nombre(texto_norm: str, cuit: str, proveedor_norm: str, ventana: int = 150) -> bool:
    """BORA escribe "a favor de la firma X (CUIT N° ...)": el nombre va ANTES
    del CUIT. Se mira solo el tramo entre el CUIT anterior (o `ventana`
    caracteres) y este, para que en un aviso con varios renglones el nombre
    de un adjudicatario no se le atribuya al CUIT del renglon siguiente."""
    patron = re.compile(r"(?<!\d)" + cuit[:2] + r"-?" + cuit[2:10] + r"-?" + cuit[10] + r"(?!\d)")
    for m in patron.finditer(texto_norm):
        inicio = max(0, m.start() - ventana)
        anteriores = [x.end() for x in _RE_CUIT.finditer(texto_norm, inicio, m.start())]
        if anteriores:
            inicio = anteriores[-1]
        if proveedor_norm in texto_norm[inicio:m.start()]:
            return True
    return False


def extraer_cuit_de_aviso(texto: str, proveedor=None) -> tuple:
    """(estado, cuit, cuits_validos_en_aviso) a partir del texto plano del aviso."""
    validos = sorted({c for c in (_norm_cuit(x) for x in _RE_CUIT.findall(texto)) if cuit_valido(c)})
    if not validos:
        return "ninguno", None, validos
    if len(validos) == 1:
        return "unico", validos[0], validos
    if isinstance(proveedor, str) and len(_normalizar(proveedor)) >= 4:
        texto_norm, prov_norm = _normalizar(texto), _normalizar(proveedor)
        cercanos = [c for c in validos if _precedido_por_nombre(texto_norm, c, prov_norm)]
        if len(cercanos) == 1:
            return "por_nombre", cercanos[0], validos
    return "ambiguo", None, validos


def cargar_cache(ruta: str = RUTA_CACHE) -> pd.DataFrame:
    if not os.path.exists(ruta):
        return pd.DataFrame(columns=COLUMNAS_CACHE)
    return pd.read_csv(ruta, dtype=str, keep_default_na=False)


def agregar_cuits_recuperados(df: pd.DataFrame, cache: pd.DataFrame = None) -> pd.DataFrame:
    """Agrega cuit_recuperado_bora (solo estados usables, solo donde
    cuit_proveedor falta). No toca cuit_proveedor."""
    df = df.copy()
    df["cuit_recuperado_bora"] = None
    if "link_bora" not in df.columns or df.empty:
        return df
    cache = cargar_cache() if cache is None else cache
    if cache.empty:
        return df
    usables = cache[cache["estado"].isin(ESTADOS_USABLES)].drop_duplicates("link_bora", keep="last")
    mapa = dict(zip(usables["link_bora"], usables["cuit"]))
    falta = df["cuit_proveedor"].isna() if "cuit_proveedor" in df.columns else pd.Series(True, index=df.index)
    df["cuit_recuperado_bora"] = pd.Series(
        [mapa.get(link) if f else None for link, f in zip(df["link_bora"], falta)],
        index=df.index, dtype=object)
    return df
