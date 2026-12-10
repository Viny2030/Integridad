import re
import unicodedata
import pandas as pd

_SUFIJOS_RUIDO = [
    r"\bADJUDICACIONES?\s+[A-ZÁÉÍÓÚÑ/]+\s*\d{4}\b.*$",
    r"\bLISTADO\s+[ÓO]RDENES?\s+DE\s+COMPRA.*$",
    r"\bCONTRATACIONES?\s+(VARIAS|DIRECTAS)\b.*$",
    r"\bLICITACIONES?\s+P[ÚU]BLICAS?\b.*$",
    r"\bSOLICITUD(ES)?\s+DE\s+PROVISI[ÓO]N\b.*$",
]
_PREFIJOS_RUIDO = [
    r"^NOTA\s+ACLARATORIA\s*-\s*",
]


def _sin_acentos(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _limpiar(nombre: str) -> str:
    if not isinstance(nombre, str):
        return ""
    s = nombre.strip().upper()
    s = re.sub(r"\s*-\s*-\s*", " - ", s)
    s = re.sub(r"\s{2,}", " ", s)
    for patron in _PREFIJOS_RUIDO:
        s = re.sub(patron, "", s)
    for patron in _SUFIJOS_RUIDO:
        s = re.sub(patron, "", s)
    return s.strip(" -")


def clave_organismo(nombre: str) -> str:
    """Clave robusta para agrupar (sin acentos, sin texto de listado/periodo pegado)."""
    limpio = _limpiar(nombre)
    return _sin_acentos(limpio) or "SIN_ORGANISMO"

def _elegir_canonico(serie: pd.Series) -> str:
    conteos = serie.value_counts()
    if conteos.empty:
        # grupo cuyos nombres son todos nulos (clave SIN_ORGANISMO): value_counts
        # descarta los NaN y min() sobre una lista vacia tiraba ValueError,
        # tumbando cualquier indicador con una sola fila sin organismo.
        return "SIN_ORGANISMO"
    maximo = conteos.max()
    candidatos = conteos[conteos == maximo].index.tolist()
    # entre los empatados en frecuencia, preferir el mas corto (menos texto de listado pegado)
    return min(candidatos, key=len)


def mapear_organismos(df: pd.DataFrame, columna: str = "organismo_contratante") -> pd.DataFrame:
    df = df.copy()
    if df.empty:
        # groupby().agg() sobre un DataFrame vacio devuelve un DataFrame en vez
        # de una Series segun las columnas presentes, y la asignacion falla.
        df["organismo_clave"] = pd.Series(dtype=object)
        df["organismo_canonico"] = pd.Series(dtype=object)
        return df
    df["organismo_clave"] = df[columna].apply(clave_organismo)
    canon = df.groupby("organismo_clave")[columna].agg(_elegir_canonico)
    df["organismo_canonico"] = df["organismo_clave"].map(canon)
    return df

def reporte_fusiones(df: pd.DataFrame, columna: str = "organismo_contratante") -> pd.DataFrame:
    """Muestra que variantes se fusionaron bajo cada nombre canonico —
    para que la fusion sea auditable, no una caja negra."""
    df = mapear_organismos(df, columna)
    filas = []
    for _, grupo in df.groupby("organismo_clave"):
        variantes = grupo[columna].unique().tolist()
        if len(variantes) > 1:
            filas.append({
                "organismo_canonico": grupo["organismo_canonico"].iloc[0],
                "variantes_fusionadas": len(variantes),
                "nombres_originales": variantes,
            })
    # sin ninguna fusion, sort_values tiraria KeyError (DataFrame sin columnas)
    columnas = ["organismo_canonico", "variantes_fusionadas", "nombres_originales"]
    return pd.DataFrame(filas, columns=columnas).sort_values("variantes_fusionadas", ascending=False)