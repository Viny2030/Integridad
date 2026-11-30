"""
indicadores/confiabilidad.py
Ficha de confiabilidad metodologica: consolida en un solo lugar todos los
hallazgos de la meta-auditoria de integridad., que hasta ahora estaban
dispersos en indicadores sueltos que nadie ve juntos en un mismo documento.

Combina dos tipos de contenido, explicitamente separados:
  - Metricas que se RECALCULAN en cada request (benford, concentracion,
    calidad de datos, colinealidad del propio score compuesto de integridad.).
  - Hallazgos de investigaciones PUNTUALES, no recalculables en cada request
    porque implican descargar BORA en vivo (lento) o inspeccionar codigo de
    otro repo (monitor.) — se documentan a mano, con fecha, para que no se
    pierdan ni queden solo en una conversacion.
"""
from datetime import date

from indicadores.benford import analizar_benford
from indicadores.concentracion import concentracion_por_organismo
from indicadores.calidad_datos import auditar_calidad
from indicadores.red_flags import resumen_por_organismo
from indicadores.validacion import detectar_colinealidad

COLUMNAS_SCORE_PROPIO = ["pct_via_directa", "score_apertura", "score_otras_alertas", "score_integridad_compuesto"]

# pct_via_directa y score_apertura correlacionan A PROPOSITO (score_apertura
# = 100 - pct_via_directa: son la misma escala invertida por diseño). Lo que
# importaria encontrar es cualquier OTRO par correlacionado — en particular
# que score_otras_alertas aparezca pegado a alguno de los dos, que seria el
# mismo problema de colinealidad no revelada que encontramos en monitor..
_PAR_ESPERADO = {("pct_via_directa", "score_apertura"), ("score_apertura", "pct_via_directa")}


def _resumen_benford() -> dict:
    df = analizar_benford()
    if df.empty:
        return {"organismos_evaluados": 0, "organismos_con_alerta": 0, "detalle": []}
    alertas = df[df["alerta_benford"]]
    return {
        "organismos_evaluados": int(len(df)),
        "organismos_con_alerta": int(len(alertas)),
        "detalle": alertas[["organismo_canonico", "procesos_analizados", "chi_cuadrado"]].to_dict(orient="records"),
    }


def _resumen_concentracion() -> dict:
    df = concentracion_por_organismo()
    if df.empty:
        return {"organismos_evaluados": 0, "organismos_con_alerta": 0, "detalle": []}
    alertas = df[df["alerta_concentracion"]]
    cols = ["organismo_canonico", "hhi", "cuit_proveedor_principal", "pct_proveedor_principal",
            "proveedores_con_monto_valido"]
    return {
        "organismos_evaluados": int(len(df)),
        "organismos_con_alerta": int(len(alertas)),
        "detalle": alertas[cols].to_dict(orient="records"),
    }


def _resumen_calidad() -> dict:
    df = auditar_calidad()
    if df.empty:
        return {"organismos_evaluados": 0, "indice_completitud_promedio": None, "peor_organismo": None}
    return {
        "organismos_evaluados": int(len(df)),
        "indice_completitud_promedio": round(float(df["indice_completitud"].mean()), 3),
        "peor_organismo": df.iloc[0][["organismo", "indice_completitud"]].to_dict(),
    }


def _resumen_colinealidad_propia() -> dict:
    """Aplica el mismo chequeo que encontro el problema en monitor., mirando
    hacia adentro: ¿el propio score_integridad_compuesto de integridad.
    esconde una colinealidad no revelada entre sus componentes?

    No alcanza con mirar los pares correlacionados aislados: si uno de los
    componentes de base (score_apertura, score_otras_alertas) tiene varianza
    casi nula entre organismos, el COMPUESTO termina moviendose casi
    exclusivamente por el otro componente — y esa dependencia aparece como
    "inesperada" en el detector de pares aunque la formula sea transparente,
    porque el problema no esta en la formula sino en que uno de sus insumos
    casi no varia en los datos actuales."""
    df = resumen_por_organismo()
    pares = detectar_colinealidad(df, COLUMNAS_SCORE_PROPIO, umbral=0.9)
    pares_dict = pares.to_dict(orient="records")
    inesperados = [p for p in pares_dict if (p["dimension_a"], p["dimension_b"]) not in _PAR_ESPERADO]

    # Diagnostico automatico: ¿algun componente de base tiene varianza tan baja
    # que explica por si solo cualquier colinealidad inesperada del compuesto?
    componentes_base = ["score_apertura", "score_otras_alertas"]
    varianza_baja = [
        {"componente": c, "desvio_estandar": round(float(df[c].std()), 2), "valor_mas_frecuente": float(df[c].mode().iloc[0])}
        for c in componentes_base if df[c].std() < 10  # umbral arbitrario: <10 puntos de desvio sobre escala 0-100
    ]

    nota = None
    if inesperados and varianza_baja:
        culpable = varianza_baja[0]["componente"]
        nota = (
            f"Hallazgo real, no un falso positivo del detector: '{culpable}' tiene "
            f"desvio estandar de solo {varianza_baja[0]['desvio_estandar']} puntos entre "
            f"organismos (la mayoria cae en {varianza_baja[0]['valor_mas_frecuente']}), "
            f"asi que score_integridad_compuesto termina moviendose casi exclusivamente "
            f"por el otro componente. Hoy el compuesto no agrega mucha informacion "
            f"independiente mas alla de pct_via_directa, porque muy pocos organismos "
            f"disparan alertas 'otras' distintas de la via directa."
        )

    return {
        "pares_correlacionados": pares_dict,
        "pares_inesperados": inesperados,
        "componentes_con_varianza_baja": varianza_baja,
        "ok": len(inesperados) == 0,
        "nota": nota,
    }

# Hallazgos de investigaciones puntuales: no se recalculan en cada request.
HALLAZGOS_AUDITORIA_CRUZADA_BORA = {
    "fecha": "2026-11",
    "metodo": "verificacion_fuente.auditar_muestra(): toma una muestra de filas de "
              "contratos.csv con link_bora, descarga el aviso real del Boletin "
              "Oficial y confirma si el monto/proveedor/CUIT que declara "
              "contratos. aparece efectivamente en el texto del aviso.",
    "hallazgos": [
        {
            "tipo": "CUIT malformado en origen",
            "detalle": "Una fila de P.I.D.A./Ejercito Argentino tiene un CUIT de 13 digitos "
                       "(un digito de mas). No es un problema de formato: el dato esta mal "
                       "en la fuente original.",
        },
        {
            "tipo": "Datos faltantes en filas viejas",
            "detalle": "Tasa alta de proveedor_adjudicado y monto_adjudicado_bora vacios en "
                       "procesos antiguos. Es una limitacion de cobertura historica de la "
                       "fuente, no un error de integridad de los datos que si tiene.",
        },
    ],
    "nota_metodologica": "El propio chequeo tuvo un falso positivo al principio (CUITs sin "
                          "guiones en algunos avisos de BORA no coincidian con el formato "
                          "con guiones de contratos.) — se corrigio normalizando ambos lados "
                          "a solo-digitos antes de comparar.",
}

HALLAZGOS_META_AUDITORIA_MONITOR = {
    "fecha": "2026-11",
    "repo_auditado": "monitor. (Viny2030/monitor) — auditado solo por lectura, nunca modificado",
    "hallazgos": [
        {
            "tipo": "Manual desactualizado respecto al codigo",
            "detalle": "Monitor_IRI_Manual.docx describe el IRI como una suma de pesos fijos "
                       "(Financiero 35% + Contratacion 30% + Operativo 20% + Datos 15%). El "
                       "codigo actual (_iri() en connector.py) ya reponderaba entre los "
                       "componentes disponibles cuando falta alguno — el manual no refleja ese cambio.",
        },
        {
            "tipo": "Colinealidad no revelada en el IRI judicial",
            "detalle": "En el fallback sin lista de magistrados, 3 de 4 dimensiones del IRI "
                       "(r_fin, r_ope, r_dat) son reescalados lineales de la misma "
                       "tasa_vacancia_global (coeficientes distintos: x1.2, x1.5, x1). Confirmado "
                       "via inspeccion directa de connector.py: sigue presente en el codigo actual.",
            "estado": "documentado, no corregido — es codigo de otro repo, no se modifica.",
        },
    ],
}


def ficha_confiabilidad() -> dict:
    return {
        "generado": date.today().isoformat(),
        "metricas_recalculadas_en_vivo": {
            "benford": _resumen_benford(),
            "concentracion_gasto": _resumen_concentracion(),
            "calidad_datos": _resumen_calidad(),
            "colinealidad_score_propio": _resumen_colinealidad_propia(),
        },
        "hallazgos_de_investigacion_puntual": {
            "auditoria_cruzada_bora": HALLAZGOS_AUDITORIA_CRUZADA_BORA,
            "meta_auditoria_monitor": HALLAZGOS_META_AUDITORIA_MONITOR,
        },
    }