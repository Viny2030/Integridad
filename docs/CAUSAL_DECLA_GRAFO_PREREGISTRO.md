# Preregistro: ¿los datos contradicen el grafo de la puerta giratoria?

Escrito el 2026-12-21, antes de correr esta prueba. **No es a ciegas:** se sabe
por R_C del IRI que los organismos difieren mucho en su % de compras por vías
no abiertas (de 1% a 92%), así que se espera que al menos una predicción
resulte contradicha. Esta prueba no cambia ningún veredicto de `CAUSAL_DECLA.md`.

## Qué predice el grafo

Se deducen con `dag.d_separados` todas las independencias entre variables
observadas (organismo, período, sector, paso, vía), condicionando en cualquier
subconjunto de las demás observadas: **18**.

- **6 son entre organismo, período y sector** (organismo y período, organismo y
  sector, período y sector, cada par con y sin la tercera). La unidad del panel es
  el cruce completo organismo x sector x semestre: son independientes por
  construcción y la prueba no dice nada. Se informan como "no probables".
- **12 son vía independiente de organismo, de período y de sector, dado el paso**
  (cada una con las combinaciones de las otras dos). Se prueban las **tres de
  condicionar solo en el paso** (`via ⟂ X | paso`, X = organismo, período,
  sector); las otras nueve son consecuencias de ellas en este grafo.

## Datos y medida

Panel de `causal/puerta_giratoria.py` (organismo x sector x semestre). Vía =
`no_abierto` (% de compulsa abreviada y adjudicación simple del par-semestre,
con 3 procesos o más). Paso = el par ya tuvo un paso declarado (cualquier
sentido) en ese semestre o antes. Medida y regla, las de la ampliación de
compras: R² parcial dentro de cada nivel de paso; **"contradicho" solo si
p < 0,01 y R² >= 0,01**, con 1.000 permutaciones de X dentro de cada nivel de
paso. Que una predicción se cumpla no prueba el grafo.

Si algo se contradice, se informa si agregar esa flecha cambia los confusores
abiertos de paso -> favor (`dag.confusores_abiertos`), sin modificar el grafo
publicado.
