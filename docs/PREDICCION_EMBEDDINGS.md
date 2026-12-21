# ¿Los embeddings anticipan la oferta única mejor que TF-IDF? Resultado

Corrida del 2026-12-21, con las reglas de `PREDICCION_EMBEDDINGS_PREREGISTRO.md`
(commit anterior al cálculo). Mismos 4.512 procesos y misma partición temporal que
`PREDICCION_OFERTA_UNICA.md`. Modelo de embeddings: `paraphrase-multilingual-MiniLM-L12-v2`
(uno solo, elegido antes). Números: `data/referencia/prediccion_embeddings.json`.
Repetir: `python -m tareas.prediccion_embeddings --onc DIR --cache DIR`
(necesita scikit-learn y sentence-transformers).

## Resultado

**Sin diferencia detectable: los embeddings no mejoraron al TF-IDF, y tampoco se
puede decir que empeoren.** Los requisitos con embeddings no suman.

Prueba temporal (entrena con el 70% más antiguo, prueba con el 30% más reciente, 1.354 procesos):

| Modelo | AUC (IC 95%) | Diferencia (IC 95%) |
|---|---|---|
| M0: solo datos | 0,777 (0,744 a 0,811) | — |
| M1: M0 + TF-IDF del objeto | 0,817 (0,788 a 0,849) | +0,041 contra M0 |
| E1: M0 + embedding del objeto | 0,805 (0,777 a 0,837) | **-0,013 (-0,029 a +0,004) contra M1** |
| E2: E1 + embedding de los requisitos | 0,793 (0,764 a 0,824) | -0,012 (-0,019 a -0,006) contra E1 |
| E3: M1 + embedding del objeto | 0,826 (0,798 a 0,857) | +0,008 (-0,001 a +0,018) contra M1 |

Según la regla: E1 no supera a M1 en 0,02 (mejora: no), tampoco queda 0,02 por
debajo con el IC bajo cero (empeora: no). E2 no suma sobre E1.

- **Validación al azar:** M1 0,806, E1 0,783, E3 0,812. **Dentro de cada rubro:** M1 0,680,
  E1 0,643, E3 0,703. Mismo orden que en el tiempo.
- **El embedding del objeto sí aporta sobre los datos solos** (E1 menos M0: +0,028, IC
  +0,014 a +0,043), pero menos que TF-IDF (+0,041).
- **Sensibilidad (no decide):** con C = 0,05 E1 cae a 0,776 (-0,042 contra M1, IC
  -0,061 a -0,024); con C = 5 da 0,803 (-0,015, IC -0,036 a +0,008). El resultado
  depende de la regularización: con C = 0,05 los embeddings quedarían claramente
  peor, y C = 0,5 no se eligió para eso. Hay que leer la diferencia como "no mejora",
  no como "equivale".
- **E3 (TF-IDF y embedding juntos)** es el de mayor AUC (0,826), pero su ventaja
  sobre M1 (+0,008) tiene un IC que incluye el cero y E3 no estaba en la regla de decisión.

## Límites

- Un solo modelo de embeddings, pequeño (384 dimensiones) y de uso general. Un
  resultado nulo no descarta modelos más grandes ni especializados en texto legal.
- Una sola partición temporal, 15 meses de datos, muestra por organismo (hasta 100
  cada uno) de procesos adjudicados.
- Los requisitos se cortaron a 256 tokens. El 8% sin texto propio recibe el vector cero.
- C fijo (0,5) sin ajustar; la sensibilidad muestra que importa.
- Una sola oferta indica poca competencia, no corrupción; esto no es una lista de sospechosos.
