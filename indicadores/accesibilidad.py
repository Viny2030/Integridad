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
        "documentada_publicamente": "completar",  # ¿hay una pagina/README publico que describa el formato del CSV?
        "estable_entre_requests": "completar",  # ¿cambian nombres de columnas/formato entre actualizaciones?
        "requiere_convenio_o_pedido": False,
        # --- campo de juicio ---
        "nivel": "completar",  # uno de NIVELES
        "justificacion": "completar",
    },
    "decla": {
        "formato": "API REST (FastAPI) + CSVs publicados en el repo",
        "requiere_autenticacion": False,
        "requiere_user_agent_no_estandar": False,
        "documentada_publicamente": "completar",
        "estable_entre_requests": "completar",
        "requiere_convenio_o_pedido": False,
        "nivel": "completar",
        "justificacion": "completar",
    },
    "monitor.": {
        "formato": "completar",  # integridad. no la consume (solo se investigo su codigo/manual)
        "requiere_autenticacion": "completar",
        "requiere_user_agent_no_estandar": "completar",
        "documentada_publicamente": "completar",
        "estable_entre_requests": "completar",
        "requiere_convenio_o_pedido": "completar",
        "nivel": "completar",
        "justificacion": "completar",
    },
    "BORA (boletinoficial.gob.ar)": {
        "formato": "HTML por aviso individual (sin API ni bulk download)",
        "requiere_autenticacion": False,
        "requiere_user_agent_no_estandar": False,
        "documentada_publicamente": False,
        "estable_entre_requests": False,  # al menos 2 formatos de redaccion distintos observados
        "requiere_convenio_o_pedido": False,
        "nivel": "completar",  # probablemente SEMI_ESTRUCTURADA o NO_ACCESIBLE dado lo anterior
        "justificacion": "completar",
    },
    "comprar.gob.ar": {
        "formato": "Buscador web con sesion, sin API publica estable",
        "requiere_autenticacion": "completar",  # ¿requiere login para ver el detalle de un proceso?
        "requiere_user_agent_no_estandar": "completar",
        "documentada_publicamente": False,
        "estable_entre_requests": False,
        "requiere_convenio_o_pedido": "completar",
        "nivel": "completar",
        "justificacion": "completar",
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