# Puerta giratoria: el grafo contra los datos

Corrida del 2026-12-21, con las reglas de `CAUSAL_DECLA_GRAFO_PREREGISTRO.md`
(escrito antes de correr; no a ciegas, ver ahí). Números: `data/causal/puerta_giratoria_grafo.json`.
Repetir: `python -m tareas.probar_grafo_decla`.

## Resultado

**Las tres independencias que se pueden probar están contradichas por los datos.**
El grafo supone que la vía de compra (% por vías no abiertas) no depende del
organismo, del período ni del sector una vez dado el paso.

| Predicción (dado el paso) | R² | p | Veredicto |
|---|---|---|---|
| vía y organismo | 0,48 | 0,001 | contradicho |
| vía y sector | 0,11 | 0,001 | contradicho |
| vía y período | 0,05 | 0,001 | contradicho |

n = 3.835 pares-semestre. p = 0,001 es el mínimo posible con 1.000 permutaciones.

## Qué significa

- **El grafo estaba incompleto:** cada organismo tiene su propia costumbre de
  compra, y el sector y el período también influyen. Faltan flechas hacia la vía.
- **No cambia los veredictos de `CAUSAL_DECLA.md`.** Agregar esas flechas no altera
  los confusores abiertos entre paso y adjudicaciones, y el diseño ya compara
  dentro de cada par con efectos fijos de organismo y de sector por semestre.
- **18 independencias en total.** Las otras 6 son entre organismo, período y
  sector; el panel es el cruce completo de los tres, así que se cumplen por
  construcción y no se pueden probar. Las 9 restantes de la vía se desprenden de
  estas tres en este grafo.
- Que el grafo falle no prueba que el paso no importe: ya se había concluido que
  no se encontró efecto (`CAUSAL_DECLA.md`).

## Límites

R² alto con 106 organismos refleja en parte la cantidad de niveles; la p sale de
permutar dentro del paso, que lo tiene en cuenta. El grafo publicado no se
modificó.
