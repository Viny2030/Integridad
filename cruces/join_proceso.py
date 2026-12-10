"""
cruces/join_proceso.py
Cruza bora_licitaciones (avisos de llamado a oferta) con bora_adjudicaciones
(avisos de adjudicacion), ambos obtenidos de fuentes/comprar_licitaciones_api.py.
Es el join que el README (Fase 3) dejaba pendiente como "requiere join nuevo".

No hay un identificador comun entre ambos avisos (cada uno tiene su propio
aviso_id de BORA), asi que el cruce es por clave compuesta organismo
normalizado + tipo_proceso (texto que SI se repite igual entre el aviso de
llamado y el de adjudicacion del mismo proceso, ej. "Licitacion Publica 11/26").
No es perfecto -- dos procesos distintos del mismo organismo con el mismo
numero en anios distintos podrian confundirse si ambos snapshots cayeran en
la misma ventana de dias consultada -- pero es la unica clave disponible sin
tener que scrapear el contenido del aviso.
"""
import pandas as pd

from fuentes.normalizar import mapear_organismos


def cruzar_llamado_adjudicacion(licitaciones: pd.DataFrame, adjudicaciones: pd.DataFrame) -> pd.DataFrame:
    """Para cada adjudicacion, busca si existe un llamado (licitacion) previo
    con el mismo organismo normalizado + tipo_proceso. Devuelve adjudicaciones
    con columnas agregadas: llamado_publicado, fecha_publicacion_llamado,
    dias_entre_llamado_y_adjudicacion (None si no hay llamado o si el llamado
    aparece DESPUES de la adjudicacion, lo que indica que no es el mismo par
    y el match es espurio)."""
    adj = adjudicaciones.copy()
    if adj.empty:
        adj["llamado_publicado"] = pd.Series(dtype=bool)
        adj["fecha_publicacion_llamado"] = pd.Series(dtype=object)
        adj["dias_entre_llamado_y_adjudicacion"] = pd.Series(dtype=float)
        return adj

    adj = mapear_organismos(adj, columna="organismo_contratante")

    if licitaciones.empty:
        lic_por_clave = {}
    else:
        lic = mapear_organismos(licitaciones, columna="organismo")
        # Si un mismo (organismo, tipo_proceso) aparece mas de una vez (ej.
        # republicado), nos quedamos con la fecha de publicacion MAS TEMPRANA:
        # es la que corresponde al llamado original, no a una republicacion.
        # min() sobre fechas parseadas, no sobre el texto ("2026-9-30" > "2026-10-01").
        # Se cruza por organismo_clave y no por organismo_canonico: el canonico
        # se elige por frecuencia DENTRO de cada DataFrame, asi que el mismo
        # organismo puede quedar con grafias canonicas distintas en cada fuente.
        # Se devuelve el texto original de esa fila (no el Timestamp) para no
        # cambiar el formato de fecha_publicacion_llamado en la API.
        lic = lic.assign(_fecha=pd.to_datetime(lic["fecha_publicacion"], errors="coerce"))
        lic = lic.dropna(subset=["_fecha"]).sort_values("_fecha", kind="stable")
        primeras = lic.drop_duplicates(["organismo_clave", "tipo_proceso"], keep="first")
        lic_por_clave = dict(zip(zip(primeras["organismo_clave"], primeras["tipo_proceso"]),
                                 primeras["fecha_publicacion"]))

    fechas_llamado = []
    for _, fila in adj.iterrows():
        clave = (fila["organismo_clave"], fila["tipo_proceso"])
        fechas_llamado.append(lic_por_clave.get(clave))

    adj["fecha_publicacion_llamado"] = fechas_llamado
    fecha_llamado_dt = pd.to_datetime(adj["fecha_publicacion_llamado"], errors="coerce")
    fecha_adj_dt = pd.to_datetime(adj["fecha_publicacion"], errors="coerce")
    dias = (fecha_adj_dt - fecha_llamado_dt).dt.days

    # Un llamado "encontrado" pero posterior a la adjudicacion es un match
    # espurio de la clave (otro proceso con el mismo numero), no un llamado
    # real para ESTA adjudicacion.
    valido = dias.notna() & (dias >= 0)
    adj["dias_entre_llamado_y_adjudicacion"] = dias.where(valido)
    adj["fecha_publicacion_llamado"] = adj["fecha_publicacion_llamado"].where(valido)
    adj["llamado_publicado"] = valido

    return adj
