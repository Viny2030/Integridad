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
