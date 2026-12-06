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
- Fase 2: ejecucion.py (requiere scraper nuevo)
- Fase 3: join_proceso.py + red_flags.py completo (requiere scraper/join nuevo)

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
ya existentes.git add README.md
git commit -m "docs: confirmar en codigo fuente que oferente unico y mercados por rubro siguen bloqueados"
git push origin main