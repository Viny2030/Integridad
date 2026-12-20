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
