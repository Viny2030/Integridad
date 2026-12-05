"""
indicadores/accesibilidad.py
Dimension "Accessibility" de la matriz de calidad de datos (iMonitor/Opentender):
a diferencia de Accuracy (calidad_datos.py, medible con codigo sobre los datos
ya descargados), Accessibility mide que tan accesible es la FUENTE en si misma
para un tercero que quiera auditarla de forma independiente — y eso es
irreductiblemente un juicio cualitativo, no algo que se calcule solo con pandas.

Esta plantilla separa los campos TECNICOS (observables objetivamente, ya
completados abajo en base a como integridad. consume cada fuente) de los
campos de JUICIO (marcados "completar": requieren una evaluacion humana,
no una medicion).

Escala (igual en espiritu a Opentender):
  ESTRUCTURADA       — API/CSV documentado, sin auth, formato estable
  SEMI_ESTRUCTURADA  — datos descargables pero sin documentar, formato
                       inestable, o requiere headers/workarounds no oficiales
  NO_ACCESIBLE       — solo scraping HTML fragil, PDF escaneado, o requiere
                       autenticacion/convenio para acceder
"""

NIVELES = ["ESTRUCTURADA", "SEMI_ESTRUCTURADA", "NO_ACCESIBLE"]

FICHA_ACCESIBILIDAD = {
    "contratos.": {
        # --- campos tecnicos (observados por integridad. al consumirla) ---
        "formato": "CSV vía HTTP (contratos.csv), delimitado por punto y coma",
        "requiere_autenticacion": False,
        "requiere_user_agent_no_estandar": True,  # sin headers de navegador, devuelve HTTP 403
        "documentada_publicamente": True,  # /api/contratos.csv figura en /docs (OpenAPI), con parametros documentados
        "estable_entre_requests": "completar",  # ¿cambian nombres de columnas/formato entre actualizaciones?
        "requiere_convenio_o_pedido": False,
        # --- campo de juicio ---
        "nivel": "SEMI_ESTRUCTURADA",
        "justificacion": (
            "Tiene OpenAPI/Swagger publico (/docs) y el endpoint del CSV esta "
            "documentado con sus parametros -- eso pesa a favor de ESTRUCTURADA. "
            "Pero requiere un User-Agent no estandar para no recibir 403 (code "
            "ya lo maneja), que es exactamente el 'requiere headers/workarounds "
            "no oficiales' que la escala define como SEMI_ESTRUCTURADA. Nota: "
            "en esta sesion (2026-12-05) no pude reproducir el 403 ni sin ningun "
            "User-Agent ni con el de python-requests -- puede ser proteccion "
            "intermitente/por IP, no algo desactivado; no reescribir este campo "
            "sin volver a confirmarlo."
        ),
    },
    "decla": {
        "formato": "API REST (FastAPI) + CSVs publicados en el repo",
        "requiere_autenticacion": False,  # verificado: /openapi.json responde 200 sin ningun auth
        "requiere_user_agent_no_estandar": False,  # verificado: responde 200 sin UA y con UA de python-requests
        "documentada_publicamente": True,  # /docs + /openapi.json publicos (titulo real: "Monitor DDJJ" v2.1.0)
        "estable_entre_requests": "completar",  # no observado longitudinalmente en esta sesion
        "requiere_convenio_o_pedido": False,
        "nivel": "ESTRUCTURADA",
        "justificacion": (
            "API documentada via OpenAPI/Swagger, sin autenticacion ni headers "
            "especiales verificados en vivo. Lo unico que falta para confirmar "
            "ESTRUCTURADA sin reservas es observar el formato a lo largo del "
            "tiempo (estable_entre_requests), que una sola sesion no puede probar."
        ),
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
        "nivel": "ESTRUCTURADA",
        "justificacion": (
            "En cuanto a ACCESIBILIDAD (API publica, documentada, sin auth) es "
            "ESTRUCTURADA. Esto es independiente del hallazgo de "
            "confiabilidad.py sobre colinealidad no revelada en el calculo del "
            "IRI -- ese es un problema de METODOLOGIA del indice, no de "
            "accesibilidad de la fuente."
        ),
    },
    "BORA (boletinoficial.gob.ar)": {
        "formato": "HTML por aviso individual (sin API ni bulk download)",
        "requiere_autenticacion": False,
        "requiere_user_agent_no_estandar": False,
        "documentada_publicamente": False,
        "estable_entre_requests": False,  # al menos 2 formatos de redaccion distintos observados
        "requiere_convenio_o_pedido": False,
        "nivel": "NO_ACCESIBLE",
        "justificacion": (
            "Scraping HTML fragil sobre avisos individuales, sin API ni "
            "descarga masiva, sin documentacion publica del formato, y con "
            "formato de redaccion que ya varia entre avisos -- encaja con la "
            "definicion de NO_ACCESIBLE ('solo scraping HTML fragil')."
        ),
    },
    "comprar.gob.ar": {
        "formato": "Buscador web ASP.NET WebForms con sesion, sin API publica",
        "requiere_autenticacion": False,  # verificado: no hay login, solo bootstrap de sesion (redirect 302 inicial)
        "requiere_user_agent_no_estandar": False,  # verificado: el redirect de sesion ocurre igual con o sin UA
        "documentada_publicamente": False,
        "estable_entre_requests": False,
        "requiere_convenio_o_pedido": False,
        "nivel": "NO_ACCESIBLE",
        "justificacion": (
            "No pide login, pero reescribe cada URL con un ID de sesion "
            "('(X(1)A(...))' + AspxAutoDetectCookieSupport) tipico de ASP.NET "
            "WebForms -- los links no son estables ni bookmarkeables entre "
            "sesiones, y no hay API: solo scraping de un buscador con estado."
        ),
    },
    "comprar.": {
        # Servicio del ecosistema (comprar.ecosistematransparencia.com.ar,
        # repo gob_bo_comprar_tgn) que integridad. SI consume directamente
        # desde fuentes/comprar_licitaciones_api.py (indicador llamado_publicado).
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
        "nivel": "SEMI_ESTRUCTURADA",
        "justificacion": (
            "Tiene /docs (Swagger) y el path /api/licitaciones/datos figura "
            "ahi, pero el schema de respuesta que declara es un objeto vacio "
            "({}) -- la forma real (claves bora_licitaciones/bora_adjudicaciones/"
            "comprar/tgn, y que columnas trae cada una) solo se descubre "
            "inspeccionando datos reales, que es justo lo que se hizo para "
            "construir comprar_licitaciones_api.py. 'Documentado pero sin "
            "tipar' + 'sin bulk/historico' es el caso de libro de "
            "SEMI_ESTRUCTURADA."
        ),
    },
}


def ficha_accesibilidad() -> dict:
    pendientes = [
        fuente for fuente, campos in FICHA_ACCESIBILIDAD.items()
        if any(v == "completar" for v in campos.values())
    ]
    return {
        "niveles_posibles": NIVELES,
        "fichas": FICHA_ACCESIBILIDAD,
        "fuentes_con_campos_pendientes": pendientes,
    }