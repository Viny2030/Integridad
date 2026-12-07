# integridad.ecosistematransparencia.com.ar

Monitor de Calidad e Integridad en Compras y Contrataciones,
adaptado de la metodologia iMonitor 2.0 / Opentender.eu.

## Principio de diseno
Este monitor es aislado y aditivo: no modifica ni depende de escribir
en ningun otro repo del ecosistema (comprar., contratos., monitor., decla.).
Todo dato externo se consume SOLO LECTURA, via API publica o scraping propio.

## Fases de construccion
- Fase 0: perfiles.py + calidad_datos.py (sin scraper nuevo, usa API de contratos.)
- Fase 1: red_flags.py basico (parsing sobre texto BORA ya existente)
- Fase 2: ejecucion.py (resuelta parcialmente -- ver nota abajo, no requirio scraper nuevo)
- Fase 3: join_proceso.py + red_flags.py completo (requiere scraper/join nuevo)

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

- Oferente unico: no existe en ningun lado del repo. El scraper de BORA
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
este volumen, y el monitor no esta desplegado todavia.
