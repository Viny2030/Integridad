# Lista corta para revisión humana: solo agregada e interna (prueba 10)

Reglas escritas el 2026-12-21, antes de puntuar ningún proceso abierto.

## Decisión del autor

**Solo agregada y de uso interno.** Por organismo, cuántos procesos que siguen sin
adjudicación tienen alta probabilidad de recibir una sola oferta. **No** se lista
ningún proceso, empresa ni persona, y el resultado **no se publica ni se versiona**:
el código está en el repo; el resultado se guarda fuera de él
(`Documents\Integridad_interno\`). Una sola oferta indica poca competencia, no
corrupción: es una guía para mirar pliegos, no una acusación.

## Método

- Se entrena el modelo M1 de `PREDICCION_OFERTA_UNICA.md` (datos + texto del objeto)
  **sin el rubro**: el rubro sale de la adjudicación y los procesos abiertos no la
  tienen. Variables: organismo, tipo de procedimiento, monto, trimestre, objeto.
- **Condición para usarlo:** con la misma partición temporal (70% antiguo / 30%
  reciente) el AUC sin rubro debe ser de **0,65 o más** y la precisión del 10% de
  mayor puntaje, de **30% o más** (la tasa base es de 16%). Si no, no se genera la
  lista y se informa.
- "Alta probabilidad" = puntaje igual o mayor al percentil 90 de los puntajes de la
  prueba temporal.
- Procesos puntuados: compras de COMPR.AR (sin adjudicación simple) publicadas desde
  el 2026-07-01 **sin adjudicación en los datos de la ONC**. Eso incluye procesos
  abiertos, desiertos y adjudicados después del último dato (la ONC publica con
  meses de atraso): no se puede decir cuáles siguen abiertos.
- Se agrega por organismo solo si tiene 20 procesos puntuados o más y figura en la
  muestra de entrenamiento.
