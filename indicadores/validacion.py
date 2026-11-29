import pandas as pd


def detectar_colinealidad(df: pd.DataFrame, columnas: list, umbral: float = 0.9) -> pd.DataFrame:
    """Detecta pares de columnas numericas tan correlacionadas entre si que
    probablemente midan la misma senial subyacente, aunque tengan nombres y
    pesos distintos en un indice compuesto. Este es el problema que encontramos
    en monitor.: 3 de 4 dimensiones del IRI judicial salian de la misma tasa
    de vacancia, solo reescalada con constantes distintas."""
    sub = df[columnas].apply(pd.to_numeric, errors="coerce")
    corr = sub.corr()
    pares = []
    for i, a in enumerate(columnas):
        for b in columnas[i + 1:]:
            r = corr.loc[a, b]
            if pd.notna(r) and abs(r) >= umbral:
                pares.append({"dimension_a": a, "dimension_b": b, "correlacion": round(r, 3)})
    return pd.DataFrame(pares)