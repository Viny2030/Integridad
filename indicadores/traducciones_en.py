"""Ingles de las explicaciones que la API arma en español (?lang=en).

Se traduce por texto exacto: si un texto cambia en el codigo, queda en español
y tests/test_traducciones_en.py falla.
"""

TEXTOS = {
    'si (Adjudicaciones.csv)':
        'yes (Adjudicaciones.csv)',
    'parcial: ampliaciones y prorrogas en Adjudicaciones.csv; sin pagos, plazos reales ni calidad (el cruce de pagos TGN de otra fuente esta en /api/ejecucion)':
        'partial: extensions of amount and term in Adjudicaciones.csv; no payments, actual deadlines or quality (the Treasury payment cross-check from another source is in /api/ejecucion)',
    'si (Convocatorias.csv)':
        'yes (Convocatorias.csv)',
    'D2.2 5.2.1 (alcance) y 5.2.2 (profundidad del ciclo de compra)':
        'D2.2 5.2.1 (scope) and 5.2.2 (depth of the procurement cycle)',
    'procesos de compra de bienes y servicios de la Administracion Publica Nacional gestionados en COMPR.AR, incluidas las contrataciones directas por monto (no hay un umbral minimo de monto para figurar en el dataset)':
        'goods and services procurement processes of the national public administration managed in COMPR.AR, including direct awards below the amount threshold (there is no minimum amount to appear in the dataset)',
    'obra publica (CONTRAT.AR, otro sistema y otro dataset)':
        'public works (CONTRAT.AR, a different system and dataset)',
    'provincias y municipios (no usan COMPR.AR)':
        'provinces and municipalities (they do not use COMPR.AR)',
    "ventas del Estado ('Genera Recursos'), excluidas a proposito":
        "State sales ('Genera Recursos'), excluded on purpose",
    '2016 es el anio de puesta en marcha (cobertura parcial) y el ultimo ejercicio esta incompleto: la ONC actualiza el dataset cada seis meses':
        '2016 is the start-up year (partial coverage) and the latest year is incomplete: the Procurement Office updates the dataset every six months',
    'data/referencia/feriados_nacionales.csv (2016-2020: nolaborables + Decreto 923/2017; 2021 en adelante: ArgentinaDatos)':
        'data/referencia/feriados_nacionales.csv (2016-2020: nolaborables + Decree 923/2017; 2021 onwards: ArgentinaDatos)',
    'lunes a viernes que no sean feriado nacional (inamovibles, trasladables en su fecha efectiva, puentes turisticos y feriados especiales por decreto); no se restan los dias no laborables optativos (Jueves Santo)':
        'Monday to Friday excluding national holidays (fixed, movable ones on their actual date, tourism bridge days and special holidays by decree); optional non-working days (Maundy Thursday) are not subtracted',
    '100 sin señal, 50 señal leve, 0 señal de riesgo; indice_integridad = promedio simple de los indicadores disponibles (0-100, 100 = mayor integridad). Un 0 es una bandera para revisar, no una prueba.':
        '100 no signal, 50 weak signal, 0 risk signal; indice_integridad = simple average of the available indicators (0-100, 100 = higher integrity). A 0 is a flag to review, not proof.',
    'COMPR.AR - Oficina Nacional de Contrataciones (datos.gob.ar, CC BY 4.0): https://datos.gob.ar/dataset/sistema-de-contrataciones-electronicas':
        'COMPR.AR - National Procurement Office (datos.gob.ar, CC BY 4.0): https://datos.gob.ar/dataset/sistema-de-contrataciones-electronicas',
    'iMonitor 2.0 / opentender, D2.2 (GTI, 29/12/2025), tabla 2':
        'iMonitor 2.0 / opentender, D2.2 (GTI, 29/12/2025), table 2',
    'montos en otra moneda pasados a pesos con el tipo de cambio del BCRA (API Estadisticas Cambiarias, tipoCotizacion) de la fecha de adjudicacion, o la ultima cotizacion anterior de hasta 7 dias. Participacion del proveedor y monto_adjudicado_ars usan el monto en pesos; Benford usa la cifra en su moneda original (invariante a la escala).':
        'amounts in other currencies are converted to pesos with the Central Bank (BCRA) exchange rate (Exchange Statistics API, tipoCotizacion) of the award date, or the last earlier quote within 7 days. Supplier share and monto_adjudicado_ars use the peso amount; Benford uses the figure in its original currency (scale invariant).',
    'El CSV abierto no trae la cantidad de ofertas. La pagina de cada proceso si: por ahora se leyo una muestra (docs/OFERTA_UNICA.md).':
        'The open CSV does not include the number of bids. Each process page does: for now a sample has been read (docs/OFERTA_UNICA.md).',
    'El modelo de GTI se entrena para predecir single bidding, que por ahora solo se leyo en una muestra (docs/OFERTA_UNICA.md).':
        'The GTI model is trained to predict single bidding, which for now has only been read in a sample (docs/OFERTA_UNICA.md).',
    'Requiere ofertas recibidas y validas por proceso.':
        'Requires bids received and valid bids per process.',
    'Todo proceso de COMPR.AR tiene convocatoria publicada por diseño: el indicador seria 100 siempre. El cruce BORA esta en /api/red_flags/llamado_publicado.':
        'Every COMPR.AR process has a published call by design: the indicator would always be 100. The Official Gazette cross-check is in /api/red_flags/llamado_publicado.',
    'Adjudicaciones no trae pais/domicilio del proveedor (pendiente revisar SIPRO).':
        "Awards do not include the supplier's country or address (SIPRO still to be checked).",
    'participacion del proveedor: puntaje < 25 (mas del 75% del gasto anual del comprador)':
        "supplier share: score < 25 (more than 75% of the buyer's yearly spending)",
    'alerta solo si el desvio es significativo (chi-cuadrado) Y relevante (MAD)':
        'alerts only if the deviation is significant (chi-square) AND material (MAD)',
    'el bloque de valores empatados que queda partido por un corte recibe la parte proporcional de la bandera (puntaje intermedio); la masa roja de cada cola es exactamente el cuantil pedido. Bandera roja en estos indicadores: puntaje < 25':
        'the block of tied values split by a cut-off gets the proportional part of the flag (intermediate score); the red mass of each tail is exactly the requested quantile. Red flag in these indicators: score < 25',
    'D2.2 Apendice 1: informacion minima para una evaluacion integral de riesgo de corrupcion':
        'D2.2 Appendix 1: minimum information for a comprehensive corruption-risk assessment',
    'comprador':
        'buyer',
    'nombre':
        'name',
    'identificador unico':
        'unique identifier',
    'domicilio':
        'address',
    'oferentes':
        'bidders',
    'solo adjudicatarios, no todos los oferentes':
        'winners only, not all bidders',
    'identificador fiscal':
        'tax identifier',
    'solo adjudicatarios; las filas SPR repiten el digito verificador (se corrige)':
        'winners only; SPR rows repeat the check digit (corrected)',
    'impide el indicador 6 (guarida fiscal)':
        'prevents indicator 6 (tax haven)',
    'cantidad de ofertas presentadas':
        'number of bids submitted',
    'impide el indicador 1 (single bidding) y el 10':
        'prevents indicator 1 (single bidding) and 10',
    'cantidad de ofertas excluidas':
        'number of excluded bids',
    'impide el indicador 11':
        'prevents indicator 11',
    'precio ofertado':
        'bid price',
    'solo el monto adjudicado':
        'awarded amount only',
    'hora de presentacion de la oferta':
        'bid submission time',
    'oferta ganadora o perdedora':
        'winning or losing bid',
    'solo se publican las ganadoras':
        'only winning bids are published',
    'beneficiarios finales':
        'beneficial owners',
    'proceso':
        'process',
    'tipo de procedimiento':
        'procedure type',
    'acuerdo marco':
        'framework agreement',
    "valor 'Acuerdo Marco'":
        "value 'Acuerdo Marco'",
    'precio estimado':
        'estimated price',
    'tipo de compra (bienes, servicios, obra)':
        'type of purchase (goods, services, works)',
    'solo bienes y servicios (la obra publica esta en CONTRAT.AR), sin distinguir entre ambos':
        'goods and services only (public works are in CONTRAT.AR), without telling them apart',
    'codigos de mercado (CPV)':
        'market codes (CPV)',
    'rubros del catalogo de la ONC, no CPV; son del proceso, no de cada renglon':
        'categories of the Procurement Office catalogue, not CPV; per process, not per line item',
    'region (NUTS)':
        'region (NUTS)',
    'estado (cancelado, pendiente)':
        'status (cancelled, pending)',
    "'Etapa' es unica/multiple, no el estado del proceso":
        "'Etapa' means single/multiple stage, not the status of the process",
    'fechas':
        'dates',
    'publicacion del llamado':
        'call publication',
    '1/1/1900 = desconocida':
        '1/1/1900 = unknown',
    'cierre de presentacion de ofertas':
        'bid submission deadline',
    'la apertura coincide con el cierre':
        'bid opening coincides with the deadline',
    'inicio y fin del contrato':
        'contract start and end',
    'solo el inicio':
        'start only',
    'publicacion de la adjudicacion':
        'award publication',
    'finalizacion del contrato':
        'contract completion',
    'subcontratacion':
        'subcontracting',
    'subcontratista y su participacion':
        'subcontractor and share',
    'consorcios':
        'consortia',
    'integrantes del consorcio':
        'consortium members',
    'ejecucion':
        'performance',
    'modificaciones del contrato':
        'contract amendments',
    'Ampliación y Prórroga, sin motivo':
        'amount and term extensions, without the reason',
    'cumplimiento, calidad y fecha real de fin':
        'performance, quality and actual end date',
    'pagos solo por el cruce TGN de otra fuente (/api/ejecucion)':
        'payments only through the Treasury cross-check from another source (/api/ejecucion)',
    'apertura mas de 365 dias despues de la publicacion, o cualquier fecha posterior a hoy + 1 anio: se tratan como faltantes (el plazo que dependia de ellas queda sin calcular)':
        'opening more than 365 days after publication, or any date later than today + 1 year: treated as missing (the period that depended on them is not computed)',
    'Benford ignora montos no positivos; la participacion y los montos en pesos suman los ceros y descartan los negativos (con uno negativo la participacion de un proveedor podia superar el 100% y el indicador 8 dar menos de 0)':
        "Benford ignores non-positive amounts; shares and peso amounts add the zeros and drop the negative ones (with a negative one a supplier's share could exceed 100% and indicator 8 fall below 0)",
    'el plazo afectado queda sin calcular (NaN) y el indicador 4 o 5 de ese proceso no puntua':
        'the affected period is not computed (NaN) and indicator 4 or 5 of that process is not scored',
    'D2.2 seccion 5.2.3 y Apendice 2 (tipos de error comunes). Faltantes aceptables: menos de 10%.':
        'D2.2 section 5.2.3 and Appendix 2 (common error types). Acceptable missing values: under 10%.',
    'se informan pero no se descartan: el CSV no trae un id de linea y dos solicitudes de provision identicas el mismo dia pueden ser legitimas (medido 2026-12-12: son filas SPR de licitaciones con decenas o cientos de renglones, 0,02% del monto)':
        'reported but not dropped: the CSV has no line id and two identical supply requests on the same day may be legitimate (measured 2026-12-12: they are SPR rows of tenders with tens or hundreds of line items, 0.02% of the amount)',
    'las filas SPR escriben el CUIT con el digito verificador repetido (30-714347159-9 = 30-71434715-9): se corrige; los demas formatos (proveedores del exterior, documentos) se usan tal cual como clave':
        'SPR rows write the tax ID with a repeated check digit (30-714347159-9 = 30-71434715-9): corrected; other formats (foreign suppliers, ID documents) are used as they are as the key',
    'se suman como cualquier adjudicacion. Es la adjudicacion al oferente siguiente cuando el primero no cumple o desiste (84% va a otro CUIT): si la original no se ejecuto, su monto queda contado dos veces; el CSV no dice si se rescindio':
        'added like any award. It is the award to the next bidder when the first one fails to perform or withdraws (84% goes to another tax ID): if the original was not carried out, its amount is counted twice; the CSV does not say whether it was rescinded',
    'D2.2 secciones 6.4 y 6.7. Sin cantidad de ofertas en el CSV de COMPR.AR no hay validacion contra single bidding; se mide la correlacion entre indicadores (Spearman, por proceso) y el poder de discriminacion de cada uno.':
        'D2.2 sections 6.4 and 6.7. Without the number of bids in the COMPR.AR CSV there is no validation against single bidding; the correlation between indicators (Spearman, per process) and the discriminating power of each are measured.',
    'discrimina poco: marca riesgo en menos del 1.0% de los procesos y empuja el indice compuesto hacia 100':
        'discriminates little: flags risk in less than 1.0% of processes and pushes the composite index towards 100',
    'Por diseño: alerta solo si el desvio es significativo (chi-cuadrado) Y relevante (MAD de Nigrini), para que con datos conformes los falsos rojos queden por debajo de 1,5%. D2.2 lo presenta como indicador de corroboracion; un comprador sin señal no queda perjudicado en el promedio. Se mantiene.':
        "By design: it alerts only if the deviation is significant (chi-square) AND material (Nigrini's MAD), so that with conforming data false reds stay below 1.5%. D2.2 presents it as a corroborating indicator; a buyer with no signal is not penalised in the average. Kept.",
    'Estructural, no un error: D2.2 lo define sobre el gasto TOTAL anual del comprador, y las UOC de COMPR.AR son compradores grandes (mediana de 55 adjudicaciones por anio). Un proveedor supera el 10% del gasto en ~4% de los procesos y el 75% en menos del 0,1%. Calcularlo por rubro discriminaria mas, pero dejaria de ser el indicador de D2.2; sacarlo del promedio romperia la comparabilidad con opentender. Se mantiene.':
        "Structural, not an error: D2.2 defines it on the buyer's TOTAL yearly spending, and COMPR.AR purchasing units are large buyers (median of 55 awards per year). A supplier exceeds 10% of spending in ~4% of processes and 75% in less than 0.1%. Computing it by category would discriminate more, but it would no longer be the D2.2 indicator; leaving it out of the average would break comparability with opentender. Kept.",
    'colineal: mide lo mismo y pesa doble en el indice':
        'collinear: measures the same thing and weighs twice in the index',
    'correlacion negativa: va contra lo esperado':
        'negative correlation: goes against what is expected',
    'D2.2 seccion 5.2.4: cuatro categorias segun el formato en que se obtienen los datos. Documentacion, autenticacion, headers y estabilidad se informan aparte y no cambian la categoria.':
        'D2.2 section 5.2.4: four categories by the format in which the data is obtained. Documentation, authentication, headers and stability are reported separately and do not change the category.',
    'base relacional descargable (bulk o API) a csv/json':
        'downloadable relational base (bulk or API) as csv/json',
    'parte de los datos solo con limpieza manual (ej. PDF escaneados)':
        'part of the data only with manual cleaning (e.g. scanned PDFs)',
    'HTML que se puede scrapear y parsear':
        'HTML that can be scraped and parsed',
    'no hay publicacion de datos':
        'no data publication',
    'ArgentinaDatos (feriados)':
        'ArgentinaDatos (holidays)',
    'API REST JSON (/v1/feriados/{anio})':
        'JSON REST API (/v1/feriados/{anio})',
    'API publica en JSON. Es dato de referencia: se versiona en data/referencia/feriados_nacionales.csv y se actualiza a mano (tareas/actualizar_feriados.py).':
        'Public JSON API. It is reference data: versioned in data/referencia/feriados_nacionales.csv and updated by hand (tareas/actualizar_feriados.py).',
    'BCRA (Estadisticas Cambiarias v1.0)':
        'BCRA (Exchange Statistics v1.0)',
    'API REST JSON paginada (/Cotizaciones/{moneda})':
        'Paginated JSON REST API (/Cotizaciones/{moneda})',
    'API publica en JSON, sin autenticacion (fuentes/bcra_cambio.py).':
        'Public JSON API, no authentication (fuentes/bcra_cambio.py).',
    'HTML por aviso individual (sin API ni bulk download)':
        'HTML per individual notice (no API or bulk download)',
    "HTML que se scrapea aviso por aviso (verificacion_fuente.py, cuits_bora.py): 'semi-structured' en D2.2. Es el caso mas dificil de esa categoria: sin descarga masiva, con redaccion libre que varia entre organismos y que responde 429 (Retry-After 600) despues de ~20 requests seguidas.":
        "HTML scraped notice by notice (verificacion_fuente.py, cuits_bora.py): 'semi-structured' in D2.2. It is the hardest case of that category: no bulk download, free wording that varies across agencies, and it answers 429 (Retry-After 600) after ~20 requests in a row.",
    "CSV de descarga masiva (Convocatorias.csv, Adjudicaciones.csv), separador ';', UTF-8 con BOM":
        "Bulk-download CSV (Convocatorias.csv, Adjudicaciones.csv), ';' separator, UTF-8 with BOM",
    "Descarga masiva en CSV del portal de datos abiertos, sin autenticacion: es la categoria 'structured format' de D2.2. La ONC declara actualizacion semestral; no trae cantidad de ofertas (ver /api/onc/metodologia, variables_minimas).":
        "Bulk CSV download from the open data portal, no authentication: the D2.2 'structured format' category. The Procurement Office declares a six-monthly update; it does not include the number of bids (see /api/onc/metodologia, variables_minimas).",
    'JSON via HTTP (/api/licitaciones/datos), snapshot por dia via ?fecha=YYYY-MM-DD. Sin CSV (no existe /api/contratos.csv en este servicio pese al nombre del dominio) y sin endpoint de historico: armar una serie de varios dias implica pedir un dia a la vez.':
        'JSON over HTTP (/api/licitaciones/datos), daily snapshot via ?fecha=YYYY-MM-DD. No CSV (there is no /api/contratos.csv in this service despite the domain name) and no history endpoint: building a series of several days means asking one day at a time.',
    "API en JSON: categoria 'structured' de D2.2. Sus limites van en los campos tecnicos: el schema de respuesta declarado en /docs es un objeto vacio (documentada_publicamente False) y no hay historico ni descarga masiva, solo un snapshot por dia.":
        "JSON API: D2.2 'structured' category. Its limits are in the technical fields: the response schema declared in /docs is an empty object (documentada_publicamente False) and there is no history or bulk download, only a daily snapshot.",
    'Buscador web ASP.NET WebForms con sesion, sin API publica':
        'ASP.NET WebForms web search with session, no public API',
    "HTML scrapeable sin login: 'semi-structured' en D2.2. Las URL llevan un ID de sesion ('(X(1)A(...))' + AspxAutoDetectCookieSupport, tipico de ASP.NET WebForms), asi que los links no son estables entre sesiones. Los mismos procesos estan en descarga masiva en datos.gob.ar (ver 'COMPR.AR (datos.gob.ar, ONC)'), que es lo que usa integridad.":
        "Scrapeable HTML without login: 'semi-structured' in D2.2. The URLs carry a session ID ('(X(1)A(...))' + AspxAutoDetectCookieSupport, typical of ASP.NET WebForms), so links are not stable across sessions. The same processes are in bulk download at datos.gob.ar (see 'COMPR.AR (datos.gob.ar, ONC)'), which is what integridad. uses.",
    'CSV vía HTTP (contratos.csv), delimitado por punto y coma':
        'CSV over HTTP (contratos.csv), semicolon delimited',
    "CSV completo por API, documentado en OpenAPI: categoria 'structured' de D2.2. El User-Agent de navegador que pide para no responder 403 queda en requiere_user_agent_no_estandar; no cambia la categoria. Nota (2026-12-05): no se pudo reproducir el 403 ni sin User-Agent ni con el de python-requests -- puede ser proteccion intermitente o por IP; no reescribir ese campo sin volver a confirmarlo.":
        "Full CSV via API, documented in OpenAPI: D2.2 'structured' category. The browser User-Agent it requires to avoid a 403 is recorded in requiere_user_agent_no_estandar; it does not change the category. Note (2026-12-05): the 403 could not be reproduced either without User-Agent or with python-requests' one -- it may be intermittent or IP-based protection; do not rewrite that field without confirming it again.",
    'API REST (FastAPI) + CSVs publicados en el repo':
        'REST API (FastAPI) + CSVs published in the repository',
    'API documentada via OpenAPI/Swagger, sin autenticacion ni headers especiales.':
        'API documented via OpenAPI/Swagger, no authentication or special headers.',
    'API REST (FastAPI), JSON. Titulo real: "Monitor IRI API" v2.0.0':
        'REST API (FastAPI), JSON. Actual title: "Monitor IRI API" v2.0.0',
    'API publica, documentada y sin autenticacion. Independiente del hallazgo de confiabilidad.py sobre colinealidad en el IRI: ese es un problema de METODOLOGIA del indice, no de accesibilidad de la fuente.':
        'Public, documented API without authentication. Unrelated to the finding in confiabilidad.py about collinearity in the IRI: that is a problem of the index METHODOLOGY, not of source accessibility.',
}


def traducir(dato):
    """Copia de `dato` con los textos conocidos en ingles. Las claves solo se
    traducen dentro de "fichas" (ahi son el nombre de la fuente)."""
    if isinstance(dato, str):
        return TEXTOS.get(dato, dato)
    if isinstance(dato, list):
        return [traducir(v) for v in dato]
    if isinstance(dato, dict):
        return {k: ({TEXTOS.get(n, n): traducir(f) for n, f in v.items()} if k == "fichas" else traducir(v))
                for k, v in dato.items()}
    return dato
