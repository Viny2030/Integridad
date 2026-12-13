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

Nota de rendimiento: las cuatro funciones de abajo (benford, concentracion,
calidad, red_flags) aceptan un DataFrame opcional y, si no los reciben,
descargan contratos.csv por su cuenta. Para no pagar 4 descargas HTTP
completas en una sola request a /api/confiabilidad, se descarga UNA vez
aca y se pasa el mismo DataFrame a las cuatro (todas lo copian internamente
antes de modificarlo, asi que compartir el objeto es seguro).
"""
from datetime import date

from fuentes.contratos_api import obtener_contratos
from indicadores.benford import analizar_benford
from indicadores.concentracion import concentracion_por_organismo
from indicadores.calidad_datos import auditar_calidad
from indicadores.red_flags import resumen_por_organismo
from indicadores.validacion import detectar_colinealidad
from cruces.join_proceso import cruce_funcionario_proveedor, resumen_cobertura

COLUMNAS_SCORE_PROPIO = ["pct_via_directa", "score_apertura", "score_otras_alertas", "score_integridad_compuesto"]

# pct_via_directa y score_apertura correlacionan A PROPOSITO (score_apertura
# = 100 - pct_via_directa: son la misma escala invertida por diseño). Lo que
# importaria encontrar es cualquier OTRO par correlacionado — en particular
# que score_otras_alertas aparezca pegado a alguno de los dos, que seria el
# mismo problema de colinealidad no revelada que encontramos en monitor..
_PAR_ESPERADO = {("pct_via_directa", "score_apertura"), ("score_apertura", "pct_via_directa")}


def _resumen_benford(df) -> dict:
    r = analizar_benford(df)
    if r.empty:
        return {"organismos_evaluados": 0, "organismos_con_alerta": 0, "detalle": []}
    alertas = r[r["alerta_benford"]]
    return {
        "organismos_evaluados": int(len(r)),
        "organismos_con_alerta": int(len(alertas)),
        "criterio": "alerta si el desvio es significativo (chi-cuadrado p<0.05) y relevante "
                    "(MAD > 0.012, umbral marginal de Nigrini)",
        "detalle": alertas[["organismo_canonico", "procesos_analizados", "chi_cuadrado", "mad",
                            "conformidad_nigrini"]].to_dict(orient="records"),
    }


def _resumen_concentracion(df) -> dict:
    r = concentracion_por_organismo(df)
    if r.empty:
        return {"organismos_evaluados": 0, "organismos_con_alerta": 0, "detalle": []}
    alertas = r[r["alerta_concentracion"]]
    cols = ["organismo_canonico", "hhi_min", "hhi_max", "pct_monto_sin_cuit", "dato_insuficiente",
            "cuit_proveedor_principal", "pct_proveedor_principal", "proveedores_con_monto_valido"]
    return {
        "organismos_evaluados": int(len(r)),
        "organismos_con_alerta": int(len(alertas)),
        "organismos_con_dato_insuficiente": int(r["dato_insuficiente"].sum()),
        "criterio": "alerta solo si hhi_min > 2500 (concentrado aun tratando cada adjudicacion "
                    "sin CUIT como un proveedor distinto)",
        "detalle": alertas[cols].to_dict(orient="records"),
    }


def _resumen_calidad(df) -> dict:
    r = auditar_calidad(df)
    if r.empty:
        return {"organismos_evaluados": 0, "indice_completitud_promedio": None, "peor_organismo": None}
    return {
        "organismos_evaluados": int(len(r)),
        "indice_completitud_promedio": round(float(r["indice_completitud"].mean()), 3),
        "peor_organismo": r.iloc[0][["organismo", "indice_completitud"]].to_dict(),
    }


def _resumen_colinealidad_propia(df) -> dict:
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
    resumen = resumen_por_organismo(df)
    pares = detectar_colinealidad(resumen, COLUMNAS_SCORE_PROPIO, umbral=0.9)
    pares_dict = pares.to_dict(orient="records")
    inesperados = [p for p in pares_dict if (p["dimension_a"], p["dimension_b"]) not in _PAR_ESPERADO]

    componentes_base = ["score_apertura", "score_otras_alertas"]
    varianza_baja = [
        {"componente": c, "desvio_estandar": round(float(resumen[c].std()), 2),
         "valor_mas_frecuente": float(resumen[c].mode().iloc[0])}
        for c in componentes_base if resumen[c].std() < 10  # umbral arbitrario: <10 puntos sobre escala 0-100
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


def _resumen_cruce_funcionario_proveedor(df) -> dict:
    """Cruza funcionarios con sociedad declarada (decla.) contra proveedores
    adjudicados (contratos.), por CUIT normalizado (ver cruces/join_proceso.py).

    Precaucion de lectura: un resultado aca NO es automaticamente un conflicto
    de interes. Cualquier coincidencia encontrada debe revisarse a mano antes
    de citarla como hallazgo -- ya se detecto al menos un caso de CUIT mal
    cargado en origen (un proveedor comparte por error el CUIT de otra entidad)
    que generaba coincidencias espurias. Tambien un resultado VACIO es esperable:
    decla. solo expone cuit_sociedad para alertas tipo PUERTA_GIRATORIA
    (cobertura baja hoy), asi que vacio no implica 'sin riesgo'."""
    cobertura = resumen_cobertura()
    try:
        cruce = cruce_funcionario_proveedor(df_contratos=df)
    except Exception as e:
        return {
            "cobertura": cobertura,
            "coincidencias_encontradas": None,
            "error": f"no se pudo completar el cruce con decla. ({e})",
        }
    return {
        "cobertura": cobertura,
        "coincidencias_encontradas": int(len(cruce)),
        "detalle": cruce.to_dict(orient="records") if not cruce.empty else [],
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
    df = obtener_contratos()  # una sola descarga, compartida por las 4 metricas en vivo
    return {
        "generado": date.today().isoformat(),
        "metricas_recalculadas_en_vivo": {
            "benford": _resumen_benford(df),
            "concentracion_gasto": _resumen_concentracion(df),
            "calidad_datos": _resumen_calidad(df),
            "colinealidad_score_propio": _resumen_colinealidad_propia(df),
            "cruce_funcionario_proveedor": _resumen_cruce_funcionario_proveedor(df),
        },
        "hallazgos_de_investigacion_puntual": {
            "auditoria_cruzada_bora": HALLAZGOS_AUDITORIA_CRUZADA_BORA,
            "meta_auditoria_monitor": HALLAZGOS_META_AUDITORIA_MONITOR,
        },
    }