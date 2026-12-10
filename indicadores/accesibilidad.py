"""
indicadores/accesibilidad.py
Dimension "Data accessibility" de D2.2 (iMonitor 2.0, GTI 2025, seccion
5.2.4): que tan facil es obtener los datos de cada fuente para un tercero
que quiera auditarla. A diferencia de la exactitud (calidad_datos.py y
onc_validacion.py, medibles sobre los datos), la accesibilidad se juzga sobre
la FUENTE.

Escala: las cuatro categorias de D2.2, que se definen por el FORMATO en que
se obtienen los datos:
  ESTRUCTURADO              -- base relacional descargable (bulk o API) a csv/json
  SEMI_ESTRUCTURADO         -- HTML que se puede scrapear y parsear
  NO_LEGIBLE_POR_MAQUINA    -- parte de los datos solo con limpieza manual
                               (ej. documentos escaneados en PDF)
  SIN_PUBLICACION           -- no hay publicacion de datos

Hasta 2026-12-10 se usaba una escala propia de tres niveles que mezclaba
formato con documentacion y headers ("SEMI" = sin documentar o con
User-Agent especial; "NO_ACCESIBLE" = HTML). Con D2.2 eso cambia: contratos.
(CSV via API) es ESTRUCTURADO aunque pida un User-Agent de navegador, y BORA
y comprar.gob.ar (HTML scrapeable) son SEMI_ESTRUCTURADO. Documentacion,
autenticacion, headers y estabilidad siguen como campos tecnicos aparte:
describen la fuente, pero no cambian su categoria.

Fuentes: las que integridad. consume (contratos., comprar., COMPR.AR de
datos.gob.ar, BCRA, ArgentinaDatos, BORA) y las del ecosistema auditadas solo
por su API (decla, monitor.). estable_entre_requests "completar" se resuelve
con el registro diario de tareas/registrar_esquemas.py.
"""

CRITERIO_D22 = ("D2.2 seccion 5.2.4: cuatro categorias segun el formato en que se obtienen los datos. "
                "Documentacion, autenticacion, headers y estabilidad se informan aparte y no cambian la categoria.")

NIVELES = {
    "ESTRUCTURADO": "base relacional descargable (bulk o API) a csv/json",
    "SEMI_ESTRUCTURADO": "HTML que se puede scrapear y parsear",
    "NO_LEGIBLE_POR_MAQUINA": "parte de los datos solo con limpieza manual (ej. PDF escaneados)",
    "SIN_PUBLICACION": "no hay publicacion de datos",
}

FICHA_ACCESIBILIDAD = {
    "COMPR.AR (datos.gob.ar, ONC)": {
        # fuente de los indicadores iMonitor (/api/onc/*, fuentes/onc_comprar.py)
        "formato": "CSV de descarga masiva (Convocatorias.csv, Adjudicaciones.csv), separador ';', UTF-8 con BOM",
        "requiere_autenticacion": False,
        "requiere_user_agent_no_estandar": False,
        "documentada_publicamente": True,  # ficha del dataset en datos.gob.ar, licencia CC BY 4.0
        "estable_entre_requests": "completar",
        "requiere_convenio_o_pedido": False,
        "nivel": "ESTRUCTURADO",
        "justificacion": (
            "Descarga masiva en CSV del portal de datos abiertos, sin autenticacion: es la categoria "
            "'structured format' de D2.2. La ONC declara actualizacion semestral; no trae cantidad de "
            "ofertas (ver /api/onc/metodologia, variables_minimas)."
        ),
    },
    "BCRA (Estadisticas Cambiarias v1.0)": {
        "formato": "API REST JSON paginada (/Cotizaciones/{moneda})",
        "requiere_autenticacion": False,
        "requiere_user_agent_no_estandar": False,
        "documentada_publicamente": True,  # catalogo de APIs publicas del BCRA
        "estable_entre_requests": "completar",
        "requiere_convenio_o_pedido": False,
        "nivel": "ESTRUCTURADO",
        "justificacion": "API publica en JSON, sin autenticacion (fuentes/bcra_cambio.py).",
    },
    "ArgentinaDatos (feriados)": {
        "formato": "API REST JSON (/v1/feriados/{anio})",
        "requiere_autenticacion": False,
        "requiere_user_agent_no_estandar": False,
        "documentada_publicamente": True,
        "estable_entre_requests": "completar",
        "requiere_convenio_o_pedido": False,
        "nivel": "ESTRUCTURADO",
        "justificacion": (
            "API publica en JSON. Es dato de referencia: se versiona en "
            "data/referencia/feriados_nacionales.csv y se actualiza a mano (tareas/actualizar_feriados.py)."
        ),
    },
    "contratos.": {
        # --- campos tecnicos (observados por integridad. al consumirla) ---
        "formato": "CSV vía HTTP (contratos.csv), delimitado por punto y coma",
        "requiere_autenticacion": False,
        "requiere_user_agent_no_estandar": True,  # sin headers de navegador, devuelve HTTP 403
        "documentada_publicamente": True,  # /api/contratos.csv figura en /docs (OpenAPI), con parametros documentados
        "estable_entre_requests": "completar",  # ¿cambian nombres de columnas/formato entre actualizaciones?
        "requiere_convenio_o_pedido": False,
        # --- categoria D2.2 ---
        "nivel": "ESTRUCTURADO",
        "justificacion": (
            "CSV completo por API, documentado en OpenAPI: categoria 'structured' de D2.2. El User-Agent "
            "de navegador que pide para no responder 403 queda en requiere_user_agent_no_estandar; no "
            "cambia la categoria. Nota (2026-12-05): no se pudo reproducir el 403 ni sin User-Agent ni "
            "con el de python-requests -- puede ser proteccion intermitente o por IP; no reescribir ese "
            "campo sin volver a confirmarlo."
        ),
    },
    "comprar.": {
        # Servicio del ecosistema (comprar.ecosistematransparencia.com.ar,
        # repo gob_bo_comprar_tgn) que integridad. consume en
        # fuentes/comprar_licitaciones_api.py (llamado_publicado, ejecucion).
        "formato": (
            "JSON via HTTP (/api/licitaciones/datos), snapshot por dia via "
            "?fecha=YYYY-MM-DD. Sin CSV (no existe /api/contratos.csv en este "
            "servicio pese al nombre del dominio) y sin endpoint de historico: "
            "armar una serie de varios dias implica pedir un dia a la vez."
        ),
        "requiere_autenticacion": False,
        "requiere_user_agent_no_estandar": False,
        "documentada_publicamente": False,  # el path esta en /docs, pero el schema de respuesta es {} (sin tipar)
        "estable_entre_requests": "completar",
        "requiere_convenio_o_pedido": False,
        "nivel": "ESTRUCTURADO",
        "justificacion": (
            "API en JSON: categoria 'structured' de D2.2. Sus limites van en los campos tecnicos: el "
            "schema de respuesta declarado en /docs es un objeto vacio (documentada_publicamente False) y "
            "no hay historico ni descarga masiva, solo un snapshot por dia."
        ),
    },
    "BORA (boletinoficial.gob.ar)": {
        "formato": "HTML por aviso individual (sin API ni bulk download)",
        "requiere_autenticacion": False,
        "requiere_user_agent_no_estandar": False,
        "documentada_publicamente": False,
        "estable_entre_requests": False,  # al menos 2 formatos de redaccion distintos observados
        "requiere_convenio_o_pedido": False,
        "nivel": "SEMI_ESTRUCTURADO",
        "justificacion": (
            "HTML que se scrapea aviso por aviso (verificacion_fuente.py, cuits_bora.py): 'semi-structured' "
            "en D2.2. Es el caso mas dificil de esa categoria: sin descarga masiva, con redaccion libre "
            "que varia entre organismos y que responde 429 (Retry-After 600) despues de ~20 requests seguidas."
        ),
    },
    "comprar.gob.ar": {
        "formato": "Buscador web ASP.NET WebForms con sesion, sin API publica",
        "requiere_autenticacion": False,  # verificado: no hay login, solo bootstrap de sesion (redirect 302 inicial)
        "requiere_user_agent_no_estandar": False,  # verificado: el redirect de sesion ocurre igual con o sin UA
        "documentada_publicamente": False,
        "estable_entre_requests": False,
        "requiere_convenio_o_pedido": False,
        "nivel": "SEMI_ESTRUCTURADO",
        "justificacion": (
            "HTML scrapeable sin login: 'semi-structured' en D2.2. Las URL llevan un ID de sesion "
            "('(X(1)A(...))' + AspxAutoDetectCookieSupport, tipico de ASP.NET WebForms), asi que los links "
            "no son estables entre sesiones. Los mismos procesos estan en descarga masiva en datos.gob.ar "
            "(ver 'COMPR.AR (datos.gob.ar, ONC)'), que es lo que usa integridad."
        ),
    },
    "decla": {
        "formato": "API REST (FastAPI) + CSVs publicados en el repo",
        "requiere_autenticacion": False,  # verificado: /openapi.json responde 200 sin ningun auth
        "requiere_user_agent_no_estandar": False,  # verificado: responde 200 sin UA y con UA de python-requests
        "documentada_publicamente": True,  # /docs + /openapi.json publicos (titulo real: "Monitor DDJJ" v2.1.0)
        "estable_entre_requests": "completar",
        "requiere_convenio_o_pedido": False,
        "nivel": "ESTRUCTURADO",
        "justificacion": "API documentada via OpenAPI/Swagger, sin autenticacion ni headers especiales.",
    },
    "monitor.": {
        # integridad. no consume datos de monitor. (solo se investigo su codigo/
        # manual para confiabilidad.py) -- estos campos son de ACCESIBILIDAD de
        # la fuente en si, verificados en vivo contra monitor.ecosistematransparencia.com.ar
        "formato": "API REST (FastAPI), JSON. Titulo real: \"Monitor IRI API\" v2.0.0",
        "requiere_autenticacion": False,  # /openapi.json responde 200 sin auth
        "requiere_user_agent_no_estandar": False,  # responde 200 sin UA y con UA de python-requests
        "documentada_publicamente": True,  # /docs + /openapi.json publicos
        "estable_entre_requests": "completar",
        "requiere_convenio_o_pedido": False,
        "nivel": "ESTRUCTURADO",
        "justificacion": (
            "API publica, documentada y sin autenticacion. Independiente del hallazgo de confiabilidad.py "
            "sobre colinealidad en el IRI: ese es un problema de METODOLOGIA del indice, no de "
            "accesibilidad de la fuente."
        ),
    },
}


DIAS_MINIMOS_ESTABILIDAD = 7


def estabilidad_observada(registros: list, fuente: str, dias_minimos: int = DIAS_MINIMOS_ESTABILIDAD) -> dict:
    """Resuelve estable_entre_requests con el registro diario de
    tareas/registrar_esquemas.py. Con menos de `dias_minimos` dias observados
    no se afirma nada (queda "observando"); despues: True si la firma nunca
    cambio, False si cambio al menos una vez (con las fechas de cada cambio)."""
    ok = sorted((r for r in registros if r.get("fuente") == fuente and r.get("ok")), key=lambda r: r["fecha"])
    por_dia = {}
    for r in ok:
        por_dia[r["fecha"]] = r["firma"]  # si hubo dos corridas el mismo dia, gana la ultima
    dias = sorted(por_dia)
    cambios = [d for anterior, d in zip(dias, dias[1:]) if por_dia[d] != por_dia[anterior]]
    evidencia = {
        "dias_observados": len(dias),
        "desde": dias[0] if dias else None,
        "hasta": dias[-1] if dias else None,
        "firmas_distintas": len(set(por_dia.values())),
        "fechas_de_cambio": cambios,
    }
    if cambios:
        valor = False  # un cambio ya prueba inestabilidad, sin esperar el minimo de dias
    elif len(dias) >= dias_minimos:
        valor = True
    else:
        valor = f"observando ({len(dias)} de {dias_minimos} dias)"
    return {"valor": valor, "evidencia": evidencia}


def _es_pendiente(v) -> bool:
    return v == "completar" or (isinstance(v, str) and v.startswith("observando"))


def ficha_accesibilidad(registros: list = None) -> dict:
    if registros is None:
        from tareas.registrar_esquemas import leer_registro
        registros = leer_registro()
    fichas = {}
    for fuente, campos in FICHA_ACCESIBILIDAD.items():
        campos = dict(campos)
        if campos.get("estable_entre_requests") == "completar":
            obs = estabilidad_observada(registros, fuente)
            campos["estable_entre_requests"] = obs["valor"]
            campos["estable_entre_requests_evidencia"] = obs["evidencia"]
        fichas[fuente] = campos
    pendientes = [fuente for fuente, campos in fichas.items() if any(_es_pendiente(v) for v in campos.values())]
    return {
        "criterio": CRITERIO_D22,
        "niveles_posibles": NIVELES,
        "fichas": fichas,
        "fuentes_con_campos_pendientes": pendientes,
    }