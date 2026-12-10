"""
indicadores/llamado_publicado.py
Indicador 2 de D2.2 (iMonitor 2.0), "Call for tenders is published"
(100 si hubo llamado publicado, 0 si no), adaptado: "proceso de contratacion
publicamente verificable" --
por cada adjudicacion, ¿existe un llamado a oferta publicado con anterioridad
y rastreable en el Boletin Oficial? Una adjudicacion sin llamado previo
visible es una senial de opacidad independiente de la via (directa/licitada):
incluso una Licitacion Publica nominal pierde su sentido competitivo si nadie
pudo enterarse del llamado a tiempo.

Se excluyen los procesos de via "directa": por definicion esa modalidad no
siempre implica un llamado publico previo, y esa senial ya la mide
pct_via_directa en red_flags.py -- incluirla aca duplicaria el mismo hallazgo
bajo otro nombre (mismo criterio que red_flags._flags_independientes).

Limitacion conocida (no ocultarla): el cruce es por texto (organismo + numero
de proceso), no por un ID compartido entre el aviso de llamado y el de
adjudicacion -- no existe tal ID en los datos de origen. Verificado con datos
reales: solo una fraccion de las adjudicaciones encuentra su llamado (en una
prueba con ventana de 75 dias, 7 de 43). Las causas mas probables NO son
necesariamente opacidad: el llamado puede haberse publicado antes de la
ventana consultada, en una seccion de BORA que el scraper de origen no cubre,
o con un numero de proceso escrito distinto entre ambos avisos. Por eso
pct_sin_llamado_publicado es un LIMITE SUPERIOR ("no pudimos encontrarlo"),
no una afirmacion de que el llamado no existio -- tratarlo como tal seria
una acusacion que estos datos no sostienen.
"""
import pandas as pd

from fuentes.comprar_licitaciones_api import obtener_licitaciones_bora, obtener_adjudicaciones_bora
from cruces.join_proceso import cruzar_llamado_adjudicacion


def _es_directa(tipo_proceso: str) -> bool:
    return isinstance(tipo_proceso, str) and "directa" in tipo_proceso.lower()


def tabla_llamado_publicado(dias: int = 30, ventana_llamado_extra: int = 60) -> pd.DataFrame:
    """Una fila por adjudicacion (excluyendo via directa), con llamado_publicado
    (bool) y dias_entre_llamado_y_adjudicacion cuando se pudo determinar.

    El llamado siempre es ANTERIOR a la adjudicacion que genera, asi que la
    ventana de licitaciones tiene que mirar mas atras que la de adjudicaciones
    o se pierden los llamados reales por quedar fuera de rango (con la misma
    ventana para ambas, un llamado publicado hace 45 dias para una adjudicacion
    de ayer aparece como "sin llamado" por un problema de ventana, no porque
    no haya existido)."""
    licitaciones = obtener_licitaciones_bora(dias=dias + ventana_llamado_extra)
    adjudicaciones = obtener_adjudicaciones_bora(dias=dias)
    if adjudicaciones.empty:
        return adjudicaciones

    cruzado = cruzar_llamado_adjudicacion(licitaciones, adjudicaciones)
    return cruzado[~cruzado["tipo_proceso"].apply(_es_directa)].reset_index(drop=True)


def resumen_llamado_publicado_por_organismo(dias: int = 30, minimo_procesos: int = 2,
                                            ventana_llamado_extra: int = 60) -> pd.DataFrame:
    """Agrega por organismo: % de adjudicaciones (no-directas) sin llamado
    previo rastreable. Excluye organismos con menos de `minimo_procesos`
    adjudicaciones evaluables -- con 1 solo proceso, el % es 0 o 100 y no dice
    nada por si solo (mismo criterio de concentracion.py)."""
    tabla = tabla_llamado_publicado(dias=dias, ventana_llamado_extra=ventana_llamado_extra)
    if tabla.empty:
        return tabla

    g = tabla.groupby("organismo_canonico")
    resumen = pd.DataFrame({
        "procesos_evaluados": g.size(),
        "con_llamado_publicado": g["llamado_publicado"].sum(),
        "dias_promedio_llamado_a_adjudicacion": g["dias_entre_llamado_y_adjudicacion"].mean().round(1),
    })
    resumen = resumen[resumen["procesos_evaluados"] >= minimo_procesos]
    if resumen.empty:
        return resumen.reset_index()

    resumen["sin_llamado_publicado"] = resumen["procesos_evaluados"] - resumen["con_llamado_publicado"]
    resumen["pct_sin_llamado_publicado"] = (
        resumen["sin_llamado_publicado"] / resumen["procesos_evaluados"] * 100
    ).round(1)
    # Umbral arbitrario, mismo espiritu que alerta_concentracion en concentracion.py:
    # mas de dos tercios sin match es una señal para revisar manualmente ese
    # organismo (¿llamados fuera de ventana? ¿numeracion distinta entre avisos?),
    # no una acusacion de opacidad -- ver limitacion del cruce en el docstring
    # del modulo antes de interpretar esta columna.
    resumen["revisar_manualmente"] = resumen["pct_sin_llamado_publicado"] > 66
    return resumen.reset_index().sort_values("pct_sin_llamado_publicado", ascending=False)
