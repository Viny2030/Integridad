# Preregistro: oferta única por organismo como componente de compras del IRI

Escrito el 2026-12-20, antes de leer la muestra. Sigue a `OFERTA_UNICA.md`: en 200
procesos, ninguna de las alertas actuales (contratación directa incluida)
coincidió con la oferta única.

## Pregunta

¿La parte de procesos con una sola oferta de cada organismo ordena a los
organismos distinto que el componente de compras actual del IRI (R_C, % de
contrataciones directas)?

No se decide acá si reemplaza a R_C: se informa para que lo decida el autor.

## Organismos y procesos

Los mismos que usa hoy el IRI (`monitor/connector.py`): organismos (SAF) con 20
procedimientos o más en las adjudicaciones de COMPR.AR de los dos últimos
ejercicios del archivo (2025 y 2026). Son 77.

De cada organismo, hasta **30 procesos al azar** (semilla 20261221) entre sus
procesos adjudicados de esos ejercicios, sin adjudicación simple (exclusividad,
especialidad, interadministrativa y demás: ahí una sola oferta es lo esperado) y
sin "Genera Recursos". Si tiene menos de 30, todos. Unas 2.190 lecturas.

Los procesos ya leídos en la muestra anterior se reusan si caen en el sorteo.

## Medidas

- **Oferta única del organismo**: procesos con "Ofertas confirmadas" = 1 sobre
  los que tienen al menos una. IC 95% de Wilson.
- **Estimación ajustada**: la misma, acercada al promedio de todos los
  organismos según cuántos procesos tiene (beta-binomial, prior por método de
  momentos). Es la que se usaría para ordenar: con 30 procesos el dato crudo de
  un organismo es ruidoso.
- **R_C**: % de directas del organismo, calculado como en `connector.py`.

## Comparación

1. Correlación de Spearman entre la oferta única ajustada y R_C, con IC 95% por
   bootstrap de organismos (2.000 repeticiones).
2. Cuántos organismos cambian de franja (menos de 30, 30 a 60, 60 o más) si
   se usa la oferta única ajustada, en puntos sobre 100, en lugar de R_C.
3. Los 10 organismos con más oferta única y los 10 con más R_C: cuántos se
   repiten.

## Lectura

- Correlación menor a 0,3: miden cosas distintas, y R_C no sirve como sustituto
  de la competencia.
- Mayor a 0,7: dicen casi lo mismo.
- Los organismos con menos de 15 procesos con ofertas se informan aparte.

Una sola oferta indica poca competencia, no corrupción. Tampoco R_C la indica:
la contratación directa es un procedimiento legal.

## Agregado: hasta 100 procesos por organismo

Escrito el 2026-12-20, después de leer la muestra de 30 y antes de leer esta.
Con 30 procesos la oferta única distinguía poco entre organismos (el ajuste
pesaba 62% el promedio común). Se amplía a **hasta 100 por organismo**, con el
mismo orden al azar: los 30 ya leídos quedan incluidos. 59 de los 77 organismos
tienen menos de 100 procesos elegibles, así que en ellos se leen todos
(4.512 procesos en total).

Mismas medidas y misma comparación (Spearman con IC, los 10 más altos). La
comparación por franjas no se repite: con la muestra de 30 se vio que no sirve,
porque la oferta única no llega a la escala de las franjas del IRI. En su lugar
se informa el **orden**: cuántos organismos quedan en el tercio superior con una
medida y no con la otra.

Además, cuánta de la diferencia entre organismos es real: la fuerza del prior
del ajuste comparada con la cantidad de procesos por organismo. La oferta única
se considera candidata a reemplazar a R_C solo si:

1. el ajuste pesa menos de 50% el promedio común en el organismo típico, y
2. al menos 10 organismos tienen un IC 95% que queda entero por encima o por
   debajo de la oferta única del conjunto.

Si no se cumplen, se informa como dato descriptivo y no como componente.
