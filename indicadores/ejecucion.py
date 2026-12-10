"""
indicadores/ejecucion.py
Ficha de ejecucion post-adjudicacion -- de las adjudicaciones publicadas,
¿cuales llegaron a mostrar alguna señal de pago en TGN (Tesoreria General de
la Nacion), y cuales quedan adjudicadas sin ningun rastro posterior?

No es uno de los 11 indicadores de D2.2 (iMonitor 2.0), que puntuan solo
las etapas de llamado y adjudicacion. Corresponde a la etapa de ejecucion:
"Contract performance" en las variables minimas de D2.2 (Apendice 1) y el
Paso 2 ("Contract Implementation") del ciclo de monitoreo civico de
iMonitor, que alli se hace con visitas y entrevistas, no con un puntaje.

Fase 2 del README la daba como bloqueada ("requiere scraper nuevo"), pero el
cruce BORA+Comprar+TGN ya existe en gob_bo_comprar_tgn (clave "flujo" de
/api/licitaciones/datos, ver fuentes/comprar_licitaciones_api.obtener_flujo) --
no hace falta un scraper nuevo en integridad., alcanza con consumir ese cruce.

LIMITACION IMPORTANTE (no ocultarla, ver docstring de obtener_flujo): el unico
metodo de cruce TGN observado es por organismo, y el monto_cobrado_tgn que
devuelve ese cruce esta probadamente contaminado entre organismos sin
relacion -- no es el monto ejecutado de ESE contrato. Por eso este indicador
es deliberadamente BINARIO (hubo/no hubo señal de pago para el organismo en
la ventana) y no calcula ningun "% ejecutado" ni expone montos de TGN: hacerlo
daria una precision que los datos de origen no sostienen. Ausencia de señal
tampoco es prueba de incumplimiento -- puede ser un pago real que el cruce por
organismo no alcanzo a matchear, la misma logica que llamado_publicado.py
aplica a pct_sin_llamado_publicado.
"""
import unicodedata

import pandas as pd

from fuentes.comprar_licitaciones_api import obtener_flujo
from fuentes.normalizar import mapear_organismos

_ETAPA_CON_PAGO = "💰 ADJUDICADO + ORGANISMO CON PAGOS TGN"


def _es_si(valor) -> bool:
    """organismo_con_pagos_tgn viene como "✅ SÍ" / "❌ NO" (verificado en vivo
    2026-12-07). Se compara solo el texto, sin emoji ni acentos, para no
    depender del adorno exacto que use el repo de origen."""
    if not isinstance(valor, str):
        return bool(valor) if isinstance(valor, bool) else False
    letras = "".join(c for c in unicodedata.normalize("NFD", valor) if c.isalpha()).upper()
    return letras == "SI"


def _pago_detectado(flujo: pd.DataFrame) -> pd.Series:
    """Señal de pago TGN para el organismo de cada fila.

    Se lee organismo_con_pagos_tgn y NO etapa: en origen etapa prioriza
    "⚠️ SIN CUIT EXTRAÍDO" por encima del pago, asi que una fila sin CUIT cuyo
    organismo SI tiene pagos TGN aparece con etapa "SIN CUIT" (verificado en
    vivo 2026-12-07: 5 de 7 filas con organismo_con_pagos_tgn = SÍ). Como el
    cruce es por organismo, la falta de CUIT no anula la señal. etapa queda
    solo como respaldo si la columna no existe."""
    if "organismo_con_pagos_tgn" in flujo.columns:
        return flujo["organismo_con_pagos_tgn"].apply(_es_si)
    return flujo["etapa"].astype(str).str.contains("ORGANISMO CON PAGOS TGN", regex=False)


def tabla_ejecucion(dias: int = 30, df: pd.DataFrame = None) -> pd.DataFrame:
    """Una fila por proceso en "flujo", con pago_tgn_detectado (bool) derivado
    de organismo_con_pagos_tgn (ver _pago_detectado). No incluye
    monto_cobrado_tgn ni ningun otro campo en pesos de ese cruce -- ver
    limitacion en el docstring del modulo.

    df: para testear sin red, pasar directamente un DataFrame con columna
    "organismo_con_pagos_tgn" o "etapa" (mismo patron que
    concentracion_por_organismo). Si es None, se descarga con
    obtener_flujo(dias)."""
    flujo = obtener_flujo(dias=dias) if df is None else df
    flujo = flujo.copy()
    if flujo.empty:
        flujo["pago_tgn_detectado"] = pd.Series(dtype=bool)
        return flujo

    flujo["pago_tgn_detectado"] = _pago_detectado(flujo)
    columnas = [
        "fecha", "organismo_contratante", "tipo_proceso_bora",
        "proveedor_adjudicado", "cuit_proveedor", "etapa", "organismo_con_pagos_tgn",
        "pago_tgn_detectado", "fecha_snapshot",
    ]
    columnas = [c for c in columnas if c in flujo.columns]
    return flujo[columnas]


def resumen_ejecucion_por_organismo(dias: int = 30, minimo_procesos: int = 2,
                                    df: pd.DataFrame = None) -> pd.DataFrame:
    """Agrega por organismo: de los procesos adjudicados, % sin ninguna señal
    de pago TGN detectada en la ventana. Excluye organismos con menos de
    `minimo_procesos` (mismo criterio que concentracion.py y
    llamado_publicado.py: con 1 solo proceso el % es 0 o 100 y no dice nada
    por si solo).

    revisar_manualmente marca organismos donde NINGUN proceso mostro señal de
    pago en la ventana (0 de N) -- no es una acusacion de incumplimiento, es
    una bandera de "mirar a mano" porque podria ser el organismo cuyo cruce
    con TGN nunca matchea (ver limitacion del cruce por organismo).

    df: para testear sin red, pasar un DataFrame ya con columnas
    "organismo_contratante" y "organismo_con_pagos_tgn" o "etapa" (se le
    aplica tabla_ejecucion igual)."""
    tabla = tabla_ejecucion(dias=dias, df=df)
    if tabla.empty:
        return tabla

    tabla = mapear_organismos(tabla, columna="organismo_contratante")
    g = tabla.groupby("organismo_canonico")
    resumen = pd.DataFrame({
        "procesos_evaluados": g.size(),
        "con_pago_tgn_detectado": g["pago_tgn_detectado"].sum(),
    })
    resumen = resumen[resumen["procesos_evaluados"] >= minimo_procesos]
    if resumen.empty:
        return resumen.reset_index()

    resumen["sin_pago_tgn_detectado"] = resumen["procesos_evaluados"] - resumen["con_pago_tgn_detectado"]
    resumen["pct_sin_pago_tgn_detectado"] = (
            resumen["sin_pago_tgn_detectado"] / resumen["procesos_evaluados"] * 100
    ).round(1)
    resumen["revisar_manualmente"] = resumen["con_pago_tgn_detectado"] == 0
    return resumen.reset_index().sort_values("pct_sin_pago_tgn_detectado", ascending=False)