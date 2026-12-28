# integridad.ecosistematransparencia.com.ar

Monitor de Calidad e Integridad en Compras y Contrataciones,
adaptado de la metodologia iMonitor 2.0 / Opentender.eu.

## Principio de diseno
Este monitor es aislado y aditivo: no modifica ni depende de escribir
en ningun otro repo del ecosistema (comprar., contratos., monitor., decla.).
Todo dato externo se consume SOLO LECTURA, via API publica o scraping propio.

## Integracion con el Mapa de Transparencia
Hoy el Mapa ya publica en `/inferencia` los analisis calculados aca (inferencia
causal de compras y de la puerta giratoria, oferta unica por organismo y su
prediccion): su generador lee, en solo lectura, los JSON de `data/causal/` y
`data/referencia/`, y falla si cambia un veredicto, para que los textos no
queden desactualizados.

El sitio esta publicado en <https://integridad.ecosistematransparencia.com.ar>
(Railway + PostgreSQL) y desde el 27/12/2026 figura en el Mapa como la plataforma
numero 12 del ecosistema, con pestaña propia. Los datos se recargan solos el dia 3 de
cada mes (`.github/workflows/actualizacion_periodica.yml`, que tambien
actualiza los feriados y cada lunes corre las pruebas y controla la frescura).
Para recargar fuera de fecha: pestaña Actions > Actualizacion periodica >
Run workflow > `onc`. Requiere el secreto `DATABASE_URL`.

## Sitio
`/` sirve una sola pagina (`templates/index.html`, `static/integridad.css`,
`static/integridad.js`) con el mismo diseño que los demas sitios del
ecosistema. Consume solo la API publica: Resumen (`/api/onc/resumen`),
Procesos, Organismos, Proveedores, Ley de Benford, Grafos (red organismo
(SAF) - proveedor sobre todos los procesos, de `/api/onc/red` con `saf`,
`cuit` y `limit`, mas ejemplos elegidos de los datos en
`/api/onc/red/ejemplos`; layout de fuerzas propio y clic en un nodo para
ver su red; red de correlaciones de Spearman entre indicadores, de
`/api/onc/validacion`; y
flujo fuente -> indicador -> indice; SVG sin librerias), Manual de uso en
español e ingles (boton de idioma, recuerda la eleccion en localStorage),
Metodologia (los 11 indicadores de D2.2, alcance y variables minimas),
Calidad y validacion, Fuentes (`/api/accesibilidad`) y Acerca de. Toda la interfaz esta en español e ingles (selector ES/EN en la barra superior); las explicaciones de metodologia, calidad, validacion y fuentes se piden a la API con `?lang=en` (`indicadores/traducciones_en.py`). Cada seccion carga sus datos al La ficha de frescura del ecosistema (de dónde sale el dato, qué período cubre y cuándo se cargó) está en `/api/frescura`.
abrirse, con estados de carga, vacio y error; el primer pedido calcula todo
COMPR.AR (~20 s) y despues queda en memoria. `/api/status` responde sin
calcular nada (healthcheck). Local: `python main.py` y abrir
http://127.0.0.1:5012/.

Con `DATABASE_URL` (PostgreSQL en Railway, o
`sqlite:///data/procesado/integridad.db` en local), `/api/onc/*` lee lo que
publico `python -m tareas.publicar_onc` (`almacen/onc.py`): arranque
inmediato y poca memoria. Si la base esta configurada pero todavia no se
publico, esos endpoints responden 503. Sin `DATABASE_URL` se calcula en
memoria como antes. Hay que volver a publicar cuando la ONC actualice los
datos (cada seis meses).

## Fases de construccion
- Fase 0: perfiles.py + calidad_datos.py (sin scraper nuevo, usa API de contratos.)
- Fase 1: red_flags.py basico (parsing sobre texto BORA ya existente)
- Fase 2: ejecucion.py (resuelta parcialmente -- ver nota abajo, no requirio scraper nuevo)
- Fase 3: join_proceso.py + llamado_publicado.py (join licitacion-adjudicacion
  sobre el snapshot de comprar.; rutas `/api/red_flags/llamado_publicado` y
  `/api/red_flags/llamado_publicado/organismo`). Oferente unico sigue
  bloqueado (ver "Indicadores bloqueados").

## Fase 2 (ejecucion.py) -- resuelta parcialmente, 2026-12-06
El README la daba como bloqueada por necesitar un scraper nuevo, pero el
cruce BORA+Comprar+TGN ya existe en gob_bo_comprar_tgn (clave "flujo" de
`/api/licitaciones/datos`) -- alcanzo con consumirlo
(`fuentes/comprar_licitaciones_api.obtener_flujo` +
`indicadores/ejecucion.py`, rutas `/api/ejecucion` y
`/api/ejecucion/organismo`).

Verificado contra el servicio en vivo (~15 dias de muestra) que el campo
`monto_cobrado_tgn` de ese cruce esta contaminado entre organismos sin
relacion entre si (el mismo monto se repite identico para todo lo que
matcheo con el mismo beneficiario_tgn ese dia, incluso cuando el organismo
contratante no tiene nada que ver). Por eso el indicador es deliberadamente
BINARIO: "¿hubo alguna señal de pago TGN para el organismo en la ventana?",
sin exponer montos. No resuelve una ficha de ejecucion con montos reales
por contrato -- eso seguiria bloqueado hasta que el cruce de origen matchee
por algo mas preciso que "organismo".

## Que NO hace
No modifica, no commitea ni hace push a ningun otro repo del ecosistema.
## Indicadores bloqueados (confirmado en codigo fuente, 2026-12-06)
Investigacion directa del codigo fuente de gob_bo_comprar_tgn (no solo su
API publica /api/licitaciones/datos), para descartar que "oferente unico"
o "mercados por rubro" estuvieran calculados ahi pero no expuestos.

- Oferente unico: desde el 2026-12-20 hay un lector de "Ofertas confirmadas"
  en la pagina de cada proceso de COMPR.AR (fuentes/comprar_ofertas.py) y una
  muestra de 200 (docs/OFERTA_UNICA.md); no alimenta ningun indicador. El scraper de BORA
  (diario.py::extraer_bora_licitaciones) y el de Comprar.gob.ar
  (diario.py::extraer_comprar) no extraen cantidad de ofertas por proceso
  porque esa columna no esta en el HTML que scrapean. El unico indicador
  parecido, "Proveedor Unico" en analisis.py (MATRIZ_LICITACIONES), mide
  otra cosa: el mismo CUIT adjudicado en multiples procesos el mismo dia
  (concentracion entre procesos), no "esta licitacion tuvo un solo
  oferente" (competencia dentro de un mismo proceso).
- Mercados por rubro: tampoco existe. El campo categoria de
  bora_licitaciones (diario.py:212) viene de los <h5> del indice de la
  Seccion Tercera del BORA -- son secciones del boletin ("LICITACIONES",
  "ADJUDICACIONES", etc.), no rubros de industria/mercado. La unica
  columna llamada literalmente rubro esta en apis_oficiales.py, funcion
  obtener_sipro_api() (linea ~160): es un placeholder explicito no
  implementado (SIPRO no tiene API publica abierta) que devuelve un
  DataFrame vacio, y esa funcion ni esta conectada a main.py -- es codigo
  muerto. Lo unico de apis_oficiales.py en uso real es validar_cuit_api.

Conclusion: ambos indicadores siguen sin fuente confirmada en el
ecosistema; requieren un scraper/fuente nueva, no una re-lectura de datos
ya existentes.

## Concentracion (HHI) como rango, 2026-12-07
52% de las filas de contratos.csv no trae CUIT (55% del monto), asi que
`/api/red_flags/concentracion` publica `hhi_min` (cada adjudicacion sin CUIT
como un proveedor distinto) y `hhi_max` (todas como uno solo, el valor que
se publicaba antes). La alerta se dispara solo con `hhi_min > 2500`;
`dato_insuficiente` marca organismos con mas de la mitad del monto sin CUIT.
El HHI no es el indicador 8 de D2.2 (participacion de cada proveedor en el
gasto de su comprador, puntaje por proceso): ese se calcula sobre COMPR.AR
en `/api/onc/*`. El HHI queda como complemento de la plataforma contratos.,
fuera del indice compuesto. Del mismo modo, `/api/ejecucion` no es un
indicador de D2.2 sino la etapa de ejecucion (Apendice 1, "Contract
performance"), y `/api/red_flags/llamado_publicado` es una adaptacion del
indicador 2 sobre BORA.
Antes de calcular se usan los CUIT recuperados de BORA cuando la
recuperacion fue inequivoca (`fuentes/cuits_bora.py`).

## Registro diario (GitHub Actions)
`.github/workflows/registro_diario.yml` corre todos los dias a las 09:00
(hora argentina, tambien a mano desde la pestaña Actions) y commitea en
`main` lo que cambie en `data/historico/`:
- `esquemas_fuentes.jsonl` (`tareas/registrar_esquemas.py`): forma de
  contratos., comprar., decla y monitor.; con 7 dias sin cambios,
  `estable_entre_requests` de `/api/accesibilidad` pasa a True, y con un
  cambio pasa a False.
- `cuits_bora.csv` (`tareas/recuperar_cuits.py`): hasta 15 avisos por dia.
  BORA limita con 429 (Retry-After 600) despues de ~20 requests seguidos;
  ante un 429 la corrida corta y sigue al dia siguiente.

Sin base de datos ni Docker: archivos de texto versionados alcanzan para
este volumen.

## Fuente principal: COMPR.AR (ONC) con indicadores iMonitor, 2026-12-07
Marco: iMonitor 2.0 / opentender, "Corruption Risk Indicators in Public
Procurement: An updated opentender.eu framework" (D2.2, GTI, 29/12/2025).
Fuente: datos abiertos de COMPR.AR de la Oficina Nacional de Contrataciones
(https://datos.gob.ar/dataset/sistema-de-contrataciones-electronicas, CC BY
4.0): ~131 mil procesos 2016-2026 con CUIT y rubros completos
(`fuentes/onc_comprar.py`, descarga a `data/raw/onc/`, no versionado).

`indicadores/onc_integridad.py` calcula, en la escala 0/50/100 de iMonitor:
tipo de procedimiento (3), plazo de publicacion (4), plazo de decision (5),
Benford por unidad compradora (7), participacion del proveedor en el gasto
del comprador (8, con otras monedas pasadas a pesos, ver abajo) y mercados distintos (9); `indice_integridad` es el
promedio simple de los disponibles. Plazos en dias habiles (lunes a viernes
que no sean feriado nacional, ver abajo). Umbrales: estadisticos por tipo de procedimiento; los minimos
legales del Reglamento (Dec. 1030/2016, arts. 46/47) quedan como parametro
`PLAZOS_MINIMOS_LEGALES` en None hasta verificar el texto integro.
No calculables con esta fuente: single bidding (1), guarida fiscal (6), NLP
(10) y exclusion de ofertas (11); call for tenders (2) es 100 por diseño.

Rutas: `/api/onc/metodologia`, `/api/onc/procesos` (`ejercicio`, `saf`,
`limit`, `minimo_indicadores`), `/api/onc/organismos` (`ejercicio`,
`minimo_procesos`), `/api/onc/proveedores`, `/api/onc/calidad`,
`/api/onc/validacion`. El primer request carga y calcula
todo (~15-20 s); despues queda en memoria hasta que cambien los CSV.

### Ley de Benford: significativo Y relevante (2026-12-07)
El chi-cuadrado solo marcaba en "leve" al 20% de los procesos de COMPR.AR:
con miles de montos rechaza desvios irrelevantes (un comprador con 45 mil
montos y MAD 0.0018, conformidad "cercana" segun Nigrini, arrastraba al 15%
de los procesos). El MAD solo tampoco sirve con muestras chicas (simulando
datos que SI siguen Benford, marca "no conforme" al 92% con n=100). La regla
vigente (`indicadores/benford.py`, compartida por ONC y contratos.) exige
ambas cosas: rojo si chi2 > 20.09 (p<0.01) y MAD > 0.015; leve si chi2 >
15.51 (p<0.05) y MAD > 0.012. Con datos conformes, falsos rojos <= 1.5% para
cualquier n. Detalle por comprador en `/api/onc/benford`.

### Montos en otra moneda: tipo de cambio BCRA (2026-12-09)
El 4,5% de las adjudicaciones de COMPR.AR esta en dolares, euros, libras o
francos suizos. `fuentes/bcra_cambio.py` baja la serie diaria de la API
publica del BCRA (Estadisticas Cambiarias v1.0, `tipoCotizacion` = pesos por
unidad; cache en `data/raw/bcra/`) y convierte al tipo de cambio de la fecha
de adjudicacion, o la ultima cotizacion anterior de hasta 7 dias (fines de
semana, feriados). Sin fecha o sin cotizacion, la fila queda sin convertir:
hoy 11 de 9.501. La participacion del proveedor (ind. 8) y
`monto_adjudicado_ars` usan el monto en pesos. Benford (ind. 7) usa la cifra
en su moneda original: es el numero que alguien escribio, y al multiplicarlo
por el tipo de cambio del dia el patron de digitos se pierde (la ley es
invariante a la escala, asi que mezclar monedas no la sesga). Si el BCRA no
responde, se calcula solo con pesos y `/api/onc/metodologia` lo informa en
`monedas.error_tipo_cambio`.

### Dias habiles con feriados nacionales (2026-12-09)
`data/referencia/feriados_nacionales.csv` (versionado, 225 fechas 2016-2027)
lista los feriados que se restan al contar dias habiles: inamovibles,
trasladables en su fecha efectiva, puentes turisticos (desde 2025 "dias no
laborables con fines turisticos", en los que la APN no atiende) y feriados
especiales por decreto (censo 2022, 2/9/2022, 20/12/2022, visita papal
2026). No se restan los no laborables optativos como Jueves Santo.
Fuentes: 2016-2020 de nolaborables (github.com/pjnovas/nolaborables, BSD-2),
con los puentes contrastados contra los Decretos 1768/2013, 923/2017 y
717/2019 (le faltaba el 30/4/2018); 2021 en adelante de ArgentinaDatos.
Para sumar el anio siguiente o un feriado nuevo:
`python -m tareas.actualizar_feriados` (reescribe solo 2021 en adelante).

Efecto sobre COMPR.AR: el plazo de publicacion en rojo pasa de 9.960 a 5.513
procesos e indice promedio 84,33 -> 84,98. Casi todo es un efecto de empate
en el umbral: el percentil 10 de contratacion directa baja de 4 a 3 dias
habiles, y como la comparacion es estricta las ~3.100 directas con
exactamente 3 dias (2.640 ya tenian 3 antes) dejan de ser rojas. El
indicador 4 era sensible a donde cae el percentil cuando hay muchos empates
(resuelto en la seccion siguiente).

### Empates en el umbral de los indicadores por cuantiles (2026-12-09)
Plazos (4, 5) y mercados distintos (9) se puntuan por cuantiles dentro de
cada tipo de procedimiento, sobre valores con bloques de miles de empates
(dias habiles enteros). Cualquier corte duro mete o saca el bloque entero:
con `v < percentil` el rojo de publicacion iba de 9.960 a 5.513 procesos
solo por sumar feriados, y el rango medio tampoco era estable (licitacion
privada de 6,9% a 10,9%). Ahora el bloque partido por el corte recibe la
parte proporcional de la bandera: si ocupa el tramo (a, b] de la
distribucion y el corte rojo esta en c, le toca la fraccion (c-a)/(b-a) del
rojo (`_puntaje_cola`, puntaje = 100 - 50*f_leve - 50*f_rojo). La masa roja
de cada cola es exactamente el cuantil pedido y el puntaje varia de forma
continua: al sumar feriados, los procesos que cambian 50 puntos o mas pasan
de 11,8% a 1,0%. Solo los bloques del corte quedan con puntaje intermedio
(`umbrales.*.puntaje_parcial` en `/api/onc/metodologia`; ej. directas con 3
dias habiles: 0,9). Bandera roja en estos tres indicadores = puntaje < 25
(mas de la mitad del bloque dentro del rojo); en los demas, solo el 0.

Resultado: bandera roja por plazo de publicacion 12.916 procesos (9,9%), por
plazo de decision 8.900 y por mercados distintos 1.527; indice promedio
84,98 -> 83,45, porque las colas ahora marcan su cuantil completo en vez de
quedar por debajo por los empates.

### Calidad de datos y validacion de indicadores, segun D2.2 (2026-12-10)
`indicadores/onc_validacion.py` aplica dos secciones de D2.2 que faltaban:

- Calidad de datos (5.2.3 y Apendice 2), en `/api/onc/calidad`. Ninguna
  variable supera el 10% de faltantes que D2.2 da como aceptable (el
  apartado de directas se mide solo sobre directas: 1,1%). Errores
  encontrados y que se hace con cada uno: 55.747 CUIT de filas SPR con el
  digito verificador repetido (30-714347159-9 = 30-71434715-9), que se
  corrigen; antes partian al mismo proveedor en dos claves en los
  indicadores 8 y 9 (952 CUIT de otro formato, en general proveedores del
  exterior, quedan tal cual). 122 procesos con apertura anterior a la
  publicacion y 79 con adjudicacion anterior a la apertura: ese plazo no
  puntua. 220 adjudicaciones identicas en todas las columnas: se informan
  pero no se descartan, porque el CSV no trae id de linea. 1.493
  adjudicaciones de ventas del Estado ("Genera Recursos") ya no entran en
  Benford, participacion ni mercados (antes solo se excluian de
  convocatorias).
- Validacion (6.4 y 6.7), en `/api/onc/validacion`. Sin cantidad de
  ofertas en el CSV no hay validacion contra single bidding; se mide la correlacion
  de Spearman entre indicadores y cuanto discrimina cada uno. Ningun par
  es colineal (todas |r| < 0,2): cada indicador aporta informacion propia.
  Dos discriminan poco: participacion del proveedor (ind. 8, puntaje
  continuo, nunca llega a 0 a nivel UOC) y Benford (0,3% de procesos en
  rojo). Pesan en el promedio casi siempre como 100 y lo empujan hacia
  arriba; `/api/onc/metodologia` lo resume en `validacion`.
  Decision (2026-12-10): se mantienen los dos en el indice, tal como los
  define D2.2. El 8 discrimina poco porque las UOC son compradores grandes
  (mediana de 55 adjudicaciones por anio; un proveedor supera el 75% del
  gasto anual en 59 procesos); calcularlo por rubro marcaria mas, pero ya no
  seria el indicador de D2.2, y sacar 7 y 8 del promedio (83,4 -> 75,6)
  romperia la comparabilidad con opentender. La alerta de
  `/api/onc/validacion` trae esa explicacion. Lo que si cambio: la bandera
  roja del 8, que exigia puntaje 0 exacto (100% del gasto, nunca ocurre),
  pasa a puntaje < 25 como en los indicadores por cuantiles: 59 procesos,
  19 de ellos sin otra bandera roja. El indice no cambia.

### Accesibilidad, alcance y variables minimas, segun D2.2 (2026-12-10)
- Accesibilidad (5.2.4): `/api/accesibilidad` usa ahora las cuatro
  categorias de D2.2, definidas por el formato: ESTRUCTURADO (bulk o API a
  csv/json), SEMI_ESTRUCTURADO (HTML scrapeable), NO_LEGIBLE_POR_MAQUINA y
  SIN_PUBLICACION. La escala anterior mezclaba formato con documentacion y
  headers; con D2.2, contratos. pasa a ESTRUCTURADO (el User-Agent sigue
  informado aparte) y BORA y comprar.gob.ar a SEMI_ESTRUCTURADO. Se suman
  las fuentes que usan los indicadores iMonitor: COMPR.AR de datos.gob.ar,
  BCRA y ArgentinaDatos, tambien al registro diario de esquemas (de
  COMPR.AR solo se lee el encabezado de cada CSV).
- Alcance y profundidad (5.2.1, 5.2.2): `alcance` en `/api/onc/metodologia`
  dice que cubre (bienes y servicios de la APN en COMPR.AR, sin umbral de
  monto, 2016-2026), que no (obra publica, provincias y municipios, ventas
  del Estado) y que etapas del ciclo de compra estan (llamado y
  adjudicacion si; ejecucion parcial).
- Variables minimas (Apendice 1): `variables_minimas` en
  `/api/onc/metodologia` compara las 28 variables de D2.2 con las columnas
  de COMPR.AR: 8 disponibles, 6 parciales y 14 ausentes. Las ausentes
  explican los indicadores que no se calculan: sin cantidad de ofertas no
  hay 1, 10 ni 11; sin domicilio del proveedor no hay 6.
