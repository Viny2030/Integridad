# ¿Se puede anticipar la oferta única? Resultado de las pruebas 4 a 8

Corrida del 2026-12-21, con las reglas de `PREDICCION_OFERTA_UNICA_PREREGISTRO.md`
(escrito antes de armar los modelos). Datos: los 4.512 procesos leídos para
`OFERTA_UNICA_ORGANISMOS.md` (muestra por organismo, no al azar de todo COMPR.AR),
45 rubros, 16,8% con oferta única. Números: `data/referencia/prediccion_oferta_unica.json`.
Repetir: `python -m tareas.prediccion_oferta_unica --onc DIR --cache DIR`
(necesita scikit-learn, `requirements-causal.txt`).

## Resultado

**Sí se anticipa, y el texto del objeto mejora la predicción. El texto de los
requisitos no suma nada más.**

Prueba 8 (la que decide): se entrena con el 70% más antiguo (hasta el 2025-11-18,
3.158 procesos) y se prueba con el 30% más reciente (1.354, 15,7% con oferta única).

| Modelo | AUC (IC 95%) | Diferencia con M0 (IC 95%) |
|---|---|---|
| M0: organismo, tipo, rubro, monto, trimestre | 0,777 (0,744 a 0,811) | — |
| M1: M0 + texto del objeto | 0,817 (0,788 a 0,849) | **+0,041 (+0,026 a +0,055)** |
| M2: M1 + texto de los requisitos | 0,813 (0,783 a 0,845) | +0,037 (+0,021 a +0,052) |

Según la regla: **M0 anticipa** (AUC 0,777, IC por encima de 0,55) y **M1 y M2
mejoran** (diferencia de 0,02 o más con el IC sobre cero).

- **Validación al azar (pruebas 4 a 6):** 0,758 / 0,806 / 0,806. Va en el mismo sentido.
- **Dentro de cada rubro (prueba 7, 22 rubros, 4.173 procesos):** 0,534 / 0,680 /
  0,676. Sin saber el rubro, M0 casi no distingue; el texto sí. Es el mismo patrón
  que el trabajo de Longobucco y otros: la mejora fuerte aparece al comparar
  dentro de un rubro.

## Cómo leerlo

- **M2 no mejora a M1.** Pasa de 0,817 a 0,813 (−0,004, cuenta hecha sobre los
  números de arriba; no estaba en el preregistro y no tiene IC). La mejora de M2
  frente a M0 viene del objeto, no de los requisitos. Solo en los procesos con
  requisitos propios, igual: 0,815 (M1) y 0,810 (M2).
- **Los requisitos casi siempre están.** Solo el 8% de los procesos quedó sin texto
  propio (solo remiten al pliego), con el criterio de la tarea: menos de 40
  caracteres de texto además de "según pliego". Con la muestra de 200 se había
  estimado 31% con otro criterio, más estricto.
- **El texto del objeto puede estar diciendo qué compra y quién.** Palabras como
  "servicio de limpieza" separan rubros y también costumbres de un organismo. Es lo
  que se vio dentro de cada rubro, pero no se probó qué parte es cada cosa.
- **Que se anticipe no es una acusación.** Una sola oferta indica poca competencia,
  no corrupción; este puntaje no es una lista de sospechosos.

## Límites

- TF-IDF, no embeddings: no se concluye nada sobre embeddings.
- La muestra es por organismo (hasta 100 cada uno), solo de procesos adjudicados
  en 2025-2026 y sin adjudicación simple. No dice qué pasa con procesos desiertos
  ni con años anteriores.
- El corte temporal es una sola partición; hay 15 meses de datos en total.
- Los modelos usan C = 0,5 sin ajustar, a propósito: ajustar C con la partición de
  prueba habría sido hacer trampa, y no se separó otra.
- Falta la prueba 10 del listado (lista corta para revisión humana), que el listado
  condicionaba a que el texto superara a los datos: pasó con el objeto.
