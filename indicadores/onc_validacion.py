"""
indicadores/onc_validacion.py
Calidad de datos de COMPR.AR y validacion de los indicadores de
onc_integridad.py, siguiendo D2.2 (iMonitor 2.0, GTI 2025):

  - calidad_datos(): seccion 5.2.3 "Data accuracy" y Apendice 2 "Common
    error types". Faltantes por variable contra la regla practica de D2.2
    (menos de 10% es aceptable), duplicados, contradicciones, formatos y
    valores atipicos. Cada error se cuenta Y se dice que hace el calculo
    con el (se descarta, se corrige o queda): un indice publicado sobre
    datos con errores conocidos tiene que decir cuales son.

  - validar_indicadores(): secciones 6.4 y 6.7. D2.2 valida cada indicador
    contra single bidding y contra los demas antes de sumarlo al indice
    compuesto. COMPR.AR no publica la cantidad de ofertas, asi que la
    validacion contra single bidding no es posible; lo que si se puede es:
      * correlacion entre indicadores (Spearman, por proceso): un par con
        |r| >= UMBRAL_COLINEALIDAD mide lo mismo dos veces y pesa doble en
        el promedio; una correlacion negativa marcada va contra lo esperado
        (todos los indicadores miden integridad en la misma direccion).
      * poder de discriminacion: un indicador que casi nunca marca riesgo
        (bandera roja < MINIMO_PCT_ROJA) aporta poco al promedio y lo
        empuja hacia 100.
"""
import pandas as pd

UMBRAL_FALTANTES_PCT = 10        # D2.2 5.2.3: "less than 10% missing rate ... acceptable"
UMBRAL_COLINEALIDAD = 0.9        # mismo criterio que indicadores/validacion.py
UMBRAL_CORRELACION_NEGATIVA = -0.3
MINIMO_PCT_ROJA = 1.0            # % de procesos con bandera roja

VARIABLES_CONVOCATORIAS = ["numero_procedimiento", "nro_saf", "nro_uoc", "tipo_procedimiento", "modalidad",
                           "ejercicio", "fecha_publicacion", "fecha_apertura", "monto_estimado"]
VARIABLES_ADJUDICACIONES = ["numero_procedimiento", "nro_saf", "nro_uoc", "ejercicio", "fecha_adjudicacion",
                            "rubros", "cuit", "proveedor", "tipo_documento", "monto", "moneda"]


def _pct(parte: int, total: int) -> float:
    return round(parte / total * 100, 2) if total else 0.0


def _faltantes(df: pd.DataFrame, variables: list) -> dict:
    n = len(df)
    out = {}
    for v in variables:
        if v not in df.columns:
            continue
        pct = _pct(int(df[v].isna().sum()), n)
        out[v] = {"pct_faltante": pct, "aceptable": pct < UMBRAL_FALTANTES_PCT}
    return out


def calidad_datos(conv: pd.DataFrame, adj: pd.DataFrame) -> dict:
    """conv y adj crudos de fuentes/onc_comprar.py (antes de cualquier filtro)."""
    from indicadores.onc_integridad import _clave_cuit  # import tardio: onc_integridad importa este modulo

    compras = conv[conv["tipo_operacion"] == "Proceso de Compra"]
    adj_compras = adj[adj["tipo_operacion"] == "Proceso de Compra"]
    directas = compras[compras["tipo_procedimiento"].fillna("").str.contains("Directa")]

    digitos = adj_compras["cuit"].fillna("").str.replace(r"\D", "", regex=True)
    clave = _clave_cuit(adj_compras["cuit"])
    corregidos = int(((digitos.str.len() == 12) & (clave.str.len() == 11)).sum())
    once = int((digitos.str.len() == 11).sum())

    apertura_antes = compras["fecha_apertura"] < compras["fecha_publicacion"]
    primera = adj_compras.groupby("numero_procedimiento")["fecha_adjudicacion"].min()
    adj_antes = compras["numero_procedimiento"].map(primera) < compras["fecha_apertura"]

    duplicadas = int(adj_compras.duplicated().sum())
    sin_conv = int((~adj_compras["numero_procedimiento"].isin(conv["numero_procedimiento"])).sum())

    return {
        "criterio": "D2.2 seccion 5.2.3 y Apendice 2 (tipos de error comunes). Faltantes aceptables: "
                    f"menos de {UMBRAL_FALTANTES_PCT}%.",
        "filas": {"convocatorias_compra": int(len(compras)), "adjudicaciones_compra": int(len(adj_compras))},
        "faltantes": {
            "convocatorias": _faltantes(compras, VARIABLES_CONVOCATORIAS),
            # apartado_directa solo existe en contrataciones directas: medirlo sobre todas daria ~50% falso
            "convocatorias_directas_apartado": _faltantes(directas, ["apartado_directa"]),
            "adjudicaciones": _faltantes(adj_compras, VARIABLES_ADJUDICACIONES),
        },
        "duplicacion": {
            "adjudicaciones_filas_identicas": duplicadas,
            "convocatorias_numero_repetido": int(compras["numero_procedimiento"].duplicated().sum()),
            "tratamiento": "se informan pero no se descartan: el CSV no trae un id de linea y dos solicitudes "
                           "de provision identicas el mismo dia pueden ser legitimas",
        },
        "contradiccion": {
            "apertura_antes_de_publicacion": int(apertura_antes.sum()),
            "adjudicacion_antes_de_apertura": int(adj_antes.sum()),
            "tratamiento": "el plazo afectado queda sin calcular (NaN) y el indicador 4 o 5 de ese proceso "
                           "no puntua",
        },
        "formato": {
            "cuit_11_digitos": once,
            "cuit_dv_repetido_corregido": corregidos,
            "cuit_otro_formato": int(len(adj_compras) - once - corregidos),
            "tratamiento": "las filas SPR escriben el CUIT con el digito verificador repetido "
                           "(30-714347159-9 = 30-71434715-9): se corrige; los demas formatos (proveedores "
                           "del exterior, documentos) se usan tal cual como clave",
        },
        "atipicos": {
            "adjudicaciones_monto_no_positivo": int((adj_compras["monto"] <= 0).sum()),
            "convocatorias_monto_estimado_no_positivo": int((compras["monto_estimado"] <= 0).sum()),
            "tratamiento": "Benford ignora montos no positivos; la participacion los suma tal cual",
        },
        "integridad_referencial": {
            "adjudicaciones_sin_convocatoria": sin_conv,
            "adjudicaciones_de_ventas_del_estado_excluidas": int(len(adj) - len(adj_compras)),
        },
    }


def validar_indicadores(procesos: pd.DataFrame, indicadores: list, roja: pd.DataFrame) -> dict:
    """procesos: resultado["procesos"] de onc_integridad.calcular; roja: bandera_roja(procesos)."""
    corr = procesos[indicadores].corr(method="spearman", min_periods=30)
    pares = []
    for i, a in enumerate(indicadores):
        for b in indicadores[i + 1:]:
            r = corr.loc[a, b]
            if pd.isna(r):
                continue
            n = int((procesos[a].notna() & procesos[b].notna()).sum())
            fila = {"indicador_a": a, "indicador_b": b, "spearman": round(float(r), 3), "procesos": n}
            if abs(r) >= UMBRAL_COLINEALIDAD:
                fila["alerta"] = "colineal: mide lo mismo y pesa doble en el indice"
            elif r <= UMBRAL_CORRELACION_NEGATIVA:
                fila["alerta"] = "correlacion negativa: va contra lo esperado"
            pares.append(fila)

    por_indicador = {}
    for c in indicadores:
        v = procesos[c].dropna()
        pct_roja = round(float(roja.loc[procesos[c].notna(), c].mean() * 100), 2) if len(v) else None
        info = {"procesos_con_valor": int(len(v)), "media": round(float(v.mean()), 1) if len(v) else None,
                "desvio": round(float(v.std()), 1) if len(v) > 1 else None, "pct_bandera_roja": pct_roja}
        if pct_roja is not None and pct_roja < MINIMO_PCT_ROJA:
            info["alerta"] = (f"discrimina poco: marca riesgo en menos del {MINIMO_PCT_ROJA}% de los procesos "
                              "y empuja el indice compuesto hacia 100")
        por_indicador[c] = info

    return {
        "criterio": "D2.2 secciones 6.4 y 6.7. Sin cantidad de ofertas en COMPR.AR no hay validacion contra "
                    "single bidding; se mide la correlacion entre indicadores (Spearman, por proceso) y el "
                    "poder de discriminacion de cada uno.",
        "umbrales": {"colinealidad_abs": UMBRAL_COLINEALIDAD, "correlacion_negativa": UMBRAL_CORRELACION_NEGATIVA,
                     "minimo_pct_bandera_roja": MINIMO_PCT_ROJA},
        "pares": pares,
        "pares_con_alerta": [p for p in pares if "alerta" in p],
        "por_indicador": por_indicador,
        "indicadores_con_alerta": [c for c, i in por_indicador.items() if "alerta" in i],
    }
