# Preregistro: ¿se puede anticipar la oferta única? (pruebas 4 a 8)

Escrito el 2026-12-21, antes de armar ningún modelo. Se conoce la tasa de oferta
única de la muestra (16,8%) y que los organismos difieren (de 0% a 38%); no se
miró ningún resultado de predicción. Idea del trabajo de Longobucco, Fazekas y
otros (2026, arXiv:2612.19432, preprint): el texto de los requisitos ayuda a
anticipar la oferta única antes de que se presenten las empresas.

## Datos

Los 4.512 procesos leídos para `OFERTA_UNICA_ORGANISMOS.md` (adjudicados en
2025-2026, sin adjudicación simple, hasta 100 por organismo), unidos por número
de procedimiento a la convocatoria de la ONC. **Es una muestra por organismo, no
al azar de todo COMPR.AR**: los organismos chicos pesan más que en el total.
Resultado: **oferta única** = "Ofertas confirmadas" = 1, entre los procesos con al
menos una. Solo se usan datos conocidos antes de que se presenten las empresas.

## Modelos (regresión logística con L2, C = 0,5 fijo, sin ajustarlo)

- **M0 (prueba 4), solo datos:** organismo, tipo de procedimiento, rubro, logaritmo
  del monto estimado, trimestre de apertura.
- **M1 (prueba 5):** M0 + texto del objeto.
- **M2 (prueba 6):** M1 + texto de los requisitos de participación de la página del
  proceso. En los procesos donde los requisitos solo remiten al pliego, ese texto
  queda vacío; se informa qué parte son y también el resultado solo en los demás.

Texto: TF-IDF de palabras y pares de palabras (mínimo 5 procesos). **No son los
embeddings del trabajo**: es el reemplazo simple que hay; si TF-IDF no mejora, no
se concluye nada sobre embeddings.

## Evaluación

- Medida: AUC (0,5 es azar).
- **Prueba 4 a 6:** validación cruzada de 5 grupos al azar, repetida 3 veces.
- **Prueba 7:** AUC dentro de cada rubro (rubros con 30 o más procesos y ambas
  clases), promediado con el peso de cada rubro.
- **Prueba 8, la que decide:** se entrena con el 70% más antiguo (por fecha de
  apertura) y se prueba con el 30% más reciente. Nunca se mezclan.
- IC 95% por bootstrap de procesos (1.000), también para la diferencia contra M0.

## Regla de decisión

Se dice que **el texto mejora** solo si, en la prueba 8, la diferencia de AUC contra
M0 es de **0,02 o más** y su IC 95% excluye el cero. Se dice que **la oferta única
se puede anticipar con datos** solo si el AUC de M0 en la prueba 8 es de **0,60 o
más** con el IC por encima de 0,55. Si no, "no se muestra". Una mejora en la
validación al azar que no aparece en el tiempo no cuenta.

Una sola oferta indica poca competencia, no corrupción. Un buen AUC no sería una
lista de sospechosos.
