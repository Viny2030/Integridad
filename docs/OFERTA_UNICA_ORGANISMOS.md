# Oferta única por organismo y el componente de compras del IRI

Leído el 2026-12-20 con el diseño de `OFERTA_UNICA_ORGANISMOS_PREREGISTRO.md`
(escrito antes de leer). Datos: `data/referencia/oferta_unica_organismos.csv`;
resultados por organismo: `data/referencia/oferta_unica_organismos.json`. Para
repetirlo: `python -m tareas.oferta_unica_organismos --analizar`.

## Lectura

2.190 procesos de los 77 organismos que hoy tienen R_C (adjudicados en 2025-2026,
sin adjudicación simple), hasta 30 por organismo. Se leyeron los 2.190 sin error.
Todos los organismos quedaron con 15 o más procesos con ofertas (mediana 30).

**Oferta única en el conjunto: 16%.** Es menos que el 22% de la muestra anterior,
que incluía procesos sin adjudicar y otro período.

## Resultado

| | |
|---|---|
| Correlación de Spearman entre oferta única (ajustada) y R_C | **-0,08** (IC 95%: -0,28 a 0,14) |
| Organismos en común entre los 10 más altos de cada medida | **1 de 10** (Instituto Nacional de Vitivinicultura) |
| Oferta única por organismo, cruda | de 0% a 47% |
| Oferta única por organismo, ajustada | de 10% a 28% |

**R_C y la oferta única no ordenan a los organismos de la misma manera.** La
correlación es prácticamente cero, por debajo del 0,3 que el preregistro fijó
como "miden cosas distintas". Ejemplos: la ANSES tiene un 63% de directas y 2
procesos con una sola oferta de 30; el Hospital Posadas, 15% de directas y 10 de
30 con una sola oferta.

## Límites

- **Con 30 procesos por organismo, la oferta única distingue poco entre
  organismos.** El ajuste le da un 62% de peso al promedio común: la mayor parte
  de las diferencias crudas es ruido de muestreo. Solo el Instituto Nacional de
  Vitivinicultura (14 de 30, IC 30%-64%) queda claramente por encima del resto.
- **La comparación por franjas del preregistro no sirve, y fue un error de
  diseño.** Las franjas del IRI (menos de 30, 30 a 60, 60 o más) están pensadas
  para porcentajes que llegan a 100. La oferta única ajustada nunca pasa de 28%,
  así que todos los organismos quedan en "baja". Los 53 "cambios de franja" que
  da el cálculo reflejan esa diferencia de escala, no una diferencia de orden.
- Una sola oferta indica poca competencia, no corrupción. R_C tampoco: la
  contratación directa es un procedimiento legal.

## Qué se puede concluir

- R_C no es una medida de competencia: el % de directas de un organismo no dice
  cuántas de sus compras tuvieron una sola oferta.
- La oferta única tampoco puede reemplazar a R_C tal como está: con esta muestra
  no separa organismos con suficiente precisión. Para hacerlo harían falta unos
  100 procesos por organismo (unas 7.700 lecturas).
