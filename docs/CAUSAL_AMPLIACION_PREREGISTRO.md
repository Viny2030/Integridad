# Preregistro: ampliación del análisis de compras

Escrito el 2026-12-20, antes de correr estas pruebas. **No es un preregistro a
ciegas:** los resultados de `CAUSAL_COMPRAS.md` ya se conocían, así que los
umbrales se eligieron sabiendo esas estimaciones. Nada de lo que salga acá cambia
los veredictos ya publicados. Lo que se agregue después de ver resultados se
anota en `CAUSAL_AMPLIACION.md` como exploratorio.

Datos, muestra y tratamiento: los mismos de `causal/compras.py`.

## A. ¿Los datos contradicen el grafo?

Un grafo predice qué variables deberían ser independientes. Las predicciones se
deducen con `dag.d_separados`, no a mano. Se prueban las que relacionan variables
medidas por proceso:

| | Predicción | Dado |
|---|---|---|
| T1 | modalidad y monto | organismo, rubro |
| T2 | modalidad e historial | organismo, rubro |
| T3 | período y rubro | — |
| T4 | período y modalidad | — |
| T5 | período e historial | — |

El monto se mide como percentil dentro del trimestre, para no confundirlo con la
inflación. `concentracion` es anual por comprador y queda afuera.

Medida: porción de la variación que explica la otra variable (R² parcial). Con
decenas de miles de casos cualquier diferencia da significativa, así que se dice
**"contradicho" solo si p < 0,01 y R² >= 0,01**. La p sale de 1.000 permutaciones
(dentro de organismo y rubro en T1 y T2).

Si algo se contradice: se agrega esa flecha en las dos direcciones y se mira si el
conjunto de ajuste sigue teniendo los mismos confusores abiertos. Que una
predicción se cumpla no prueba que el grafo sea correcto.

## B. ¿El efecto cambia según el grupo?

H1 y H2, con el mismo estimador por estratos, dentro de cada grupo de: rubro,
organismo (SAF), tercio de monto, años (2019-2021, 2022-2023, 2024-2026) y modalidad.
Entran grupos con al menos 300 procesos comparables.

- Homogeneidad: dispersión de los efectos entre grupos contra la que sale
  permutando el tipo dentro de cada estrato bajo un efecto constante (2.000
  permutaciones).
- Cada grupo: p de permutación, corregida por Holm entre todos los grupos del
  mismo resultado.

Se informa **"cambia según X"** solo si la homogeneidad da p < 0,01 y al menos un
grupo queda con p corregida < 0,05. Los organismos se cuentan, no se nombran.

## C. Probabilidad de un efecto importante

Para cada resultado "no concluyente": probabilidad de que el efecto supere, en
cada sentido, un tamaño importante. Verosimilitud normal con la estimación y el
error estándar publicados, y dos puntos de partida: uno plano y uno escéptico,
normal centrado en cero con desvío igual al tamaño importante.

Tamaños importantes: 5 puntos en H1 y en la participación del sector, 0,2
proveedores en H2, 10 puntos en compras no abiertas y en ausencias.

**No se calcula donde ya falló una prueba de sesgo** (entradas de la puerta
giratoria: tendencia previa; gasto: control falso): la cuenta supone que la
estimación no está corrida. En el resto, tampoco incluye confusores no observados.

## D. Contraste con aprendizaje automático

Double machine learning, modelo parcialmente lineal: árboles potenciados
(`HistGradientBoosting`, parámetros fijados de antemano: 300 iteraciones, tasa
0,05, 31 hojas) para predecir el resultado y el tipo de procedimiento con comprador,
rubro, modalidad, año, trimestre, log del monto y percentil de monto. Cinco partes
cruzadas, cinco semillas, mediana; errores agrupados por comprador.

Se excluyen los procesos cuya probabilidad estimada de ir por compulsa esté fuera
de 0,05 a 0,95, y se informa cuántos son. Se dice que **"coincide"** si su
intervalo se superpone con el principal y los dos incluyen o los dos excluyen el
cero. No reemplaza al principal ni cambia su veredicto: controla lo mismo, de una
forma más flexible, y tampoco ve los confusores no observados.

## E. Alertas falsas

No se estima. Hace falta saber cuántas alertas pasadas se confirmaron y ninguna
fuente de la red lo registra.
