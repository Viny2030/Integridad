# Preregistro: ¿los embeddings de texto anticipan la oferta única mejor que TF-IDF?

Escrito el 2026-12-21, antes de calcular ningún embedding ni ajustar ningún modelo.
Se conoce el resultado de `PREDICCION_OFERTA_UNICA.md` (prueba 8: M0 0,777, M1 0,817,
M2 0,813); no se miró nada de embeddings. Sigue a esa corrida: allí se dijo "no se
concluye nada sobre embeddings", y el trabajo de Longobucco, Fazekas y otros (2026,
arXiv:2612.19432, preprint) usa embeddings del texto de los requisitos.

## Datos y partición

Los mismos 4.512 procesos, las mismas columnas y **la misma partición temporal**
(70% más antiguo para entrenar, 30% más reciente para probar) que en
`tareas/prediccion_oferta_unica.py`. Se reutiliza `armar_datos`, sin tocarlo.

## Un solo modelo de embeddings, elegido antes

`paraphrase-multilingual-MiniLM-L12-v2` (sentence-transformers, 384 dimensiones,
multilingüe, incluye español). **No se prueba otro**: si este no mejora, no se busca
uno que sí lo haga. Los vectores se normalizan a norma 1. Los requisitos se cortan
a 256 tokens. Los textos vacíos reciben el vector cero.

## Modelos (regresión logística con L2, C = 0,5 fijo, igual que antes)

- **E1:** M0 + embedding del objeto (reemplaza al TF-IDF del objeto de M1).
- **E2:** E1 + embedding de los requisitos (reemplaza al TF-IDF de M2).
- **E3:** M1 + embedding del objeto (TF-IDF y embedding juntos).

M0, M1 y M2 se vuelven a calcular en la misma corrida como referencia.

## Evaluación

Prueba temporal, AUC con IC 95% por bootstrap de procesos (1.000), y la diferencia
contra M1 con su IC. Se informan también la validación cruzada al azar y el AUC
dentro de cada rubro (rubros con 30 o más procesos y ambas clases), igual que antes.
Como **sensibilidad, no para decidir**, se informa E1 con C = 0,05 y C = 5: sirve para
ver si el resultado depende de la regularización, no para elegir el mejor.

## Regla de decisión

- **Los embeddings mejoran al TF-IDF** solo si, en la prueba temporal, la diferencia
  de AUC de E1 contra M1 es de **0,02 o más** y su IC 95% excluye el cero.
- **Los embeddings empeoran** si esa diferencia es de **-0,02 o menos** con el IC
  por debajo de cero.
- **Los requisitos suman con embeddings** solo si E2 menos E1 cumple la misma regla
  de mejora (0,02 o más, IC sobre cero).
- Si no, **"sin diferencia detectable"**; no se concluye que sean equivalentes.

Una sola oferta indica poca competencia, no corrupción. Un buen AUC no es una lista
de sospechosos. Una sola partición y un solo modelo de embeddings: un resultado nulo
no descarta otros modelos.
