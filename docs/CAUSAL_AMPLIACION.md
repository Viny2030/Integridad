# Ampliación del análisis de compras: grafo, grupos y aprendizaje automático

Corrida del 2026-12-20 sobre los mismos datos de `CAUSAL_COMPRAS.md` (COMPR.AR,
último dato: 2026-09-24). Reglas, escritas antes: `CAUSAL_AMPLIACION_PREREGISTRO.md`.
Números completos: `data/causal/compras_ampliacion.json`.

**Los veredictos publicados no cambian: siguen "no concluyentes".** Lo que cambia es
cuánto se sabe de ellos.

## A. Los datos contradicen parte del grafo

Se probaron cinco independencias que el grafo predice. **Cuatro no se cumplen:**

| | Deberían ser independientes | Dado | R² | p | |
|---|---|---|---|---|---|
| T1 | modalidad y monto | organismo, rubro | 0,031 | 0,001 | contradicho |
| T2 | modalidad e historial | organismo, rubro | 0,035 | 0,001 | contradicho |
| T3 | período y rubro | — | 0,0007 | 0,001 | se sostiene (muy chico) |
| T4 | período y modalidad | — | 0,067 | 0,001 | contradicho |
| T5 | período e historial | — | 0,39 | 0,001 | contradicho |

Al grafo le faltan flechas entre modalidad y monto, modalidad e historial, período
y modalidad, y período e historial. La última tiene una explicación simple: el
historial mira los 24 meses anteriores y el padrón de COMPR.AR se fue llenando.

**Qué implica.** Se agregaron las cuatro flechas en todas las combinaciones de
sentido sin ciclos (9). En todas, controlar lo mismo deja los mismos confusores
abiertos: mercado, urgencia y captura. La estimación no estaba mal hecha por estas
omisiones. Pero el grafo publicado era incompleto, y estas pruebas no dicen nada
sobre los confusores que no se observan.

### Corrección del grafo (2026-12-20, después de ver lo anterior)

Las cuatro flechas ya están en `causal/dag.py` (`AGREGADAS`). Los datos muestran que hay
relación, **no en qué sentido**: el sentido se eligió por lo que ocurre antes o por cómo
funciona la modalidad, y es un supuesto más.

| Flecha | Por qué en ese sentido | Qué se ve en los datos |
|---|---|---|
| período → modalidad | el tiempo no puede ser consecuencia | orden abierta: 12% de los procesos en 2019, 51% en 2026 |
| período → historial | idem | historial medio: 0,34 en 2019, 0,82 en 2026 |
| historial → modalidad | el historial es de los 24 meses anteriores | historial medio: 0,79 con orden abierta, 0,66 sin ella |
| modalidad → monto | la orden abierta suma las compras de un período | percentil de monto medio: 0,56 contra 0,48 |

Al grafo corregido le quedan dos predicciones entre variables medidas por proceso, y las
dos se sostienen: período y rubro (T3) y período y organismo (R² 0,004; exploratoria, 200
permutaciones). Las demás involucran la concentración, que es anual, y no se probaron.

El historial ahora influye en la modalidad y en el resultado. No hace falta controlarlo
aparte, porque hacia el procedimiento pasa por la modalidad, que ya se controla. La
regresión que además lo controla (`con_historial`, ya publicada) da +0,5 puntos (-1,8 a
+2,9) en H1, lo mismo a efectos prácticos.

## B. El efecto cambia según el organismo

| Resultado | Rubro | Organismo | Tercio de monto | Años | Modalidad |
|---|---|---|---|---|---|
| H1 gana un conocido | no | **sí** | no | no | no |
| H2 proveedores que ganan | **sí** | **sí** | no | no | no |

- **H1, organismos.** Entran seis con al menos 300 procesos comparables. En uno, la
  compulsa abreviada se asocia con **5,7 puntos menos** de proveedores conocidos
  (p corregida 0,04), lo contrario de la hipótesis. En ningún organismo, rubro,
  período ni tramo de monto se confirma un aumento. Dos rubros (equipos, +11,7
  puntos, y servicios profesionales, +9,5) apuntan a un aumento, pero no pasan la
  corrección por pruebas múltiples (p corregida 0,06 y 0,10).
- **H2, organismos y rubros.** En uno de los seis organismos hay 0,37 proveedores
  menos por proceso (p corregida 0,01). En bazar y menaje, 0,75 menos (0,05).
- El caso destacado de cada resultado tiene una sola unidad compradora: no se puede
  calcular un intervalo agrupado y se apoya solo en las permutaciones.

El promedio esconde diferencias entre organismos. Los confusores no observados
pueden ser distintos en cada uno, así que esto tampoco prueba un efecto.

## C. Probabilidad de un efecto importante

Se calcula en el Mapa (`scripts/armar_inferencia.py`, función `probabilidad`) con las
estimaciones publicadas, y se muestra en la página de inferencia causal.

## D. El aprendizaje automático da lo mismo

| | Principal (IC 95%) | Double machine learning (IC 95%) | |
|---|---|---|---|
| H1 | +1,0 puntos (-2,3 a +4,2) | +0,1 (-2,6 a +2,7) | coincide |
| H2 | -0,13 (-0,24 a -0,03) | -0,07 (-0,13 a -0,01) | coincide |

En H2 los dos excluyen el cero, pero la regresión publicada no, y esa era una de las
condiciones: sigue "no concluyente". Es una pista algo más firme, no un resultado.

**Lo más útil no es la estimación sino el soporte.** El modelo adivina qué vía se usó
en casi todos los casos: de 56.275 procesos, 37.487 (67%) tenían una
probabilidad menor al 5% o mayor al 95% de ir por compulsa. En esos no hay con quién
comparar, con ningún método. Las conclusiones hablan del tercio restante.

## E. Alertas falsas

No se estima: ninguna fuente registra cuántas alertas pasadas se confirmaron.

## Apartado del preregistro

La prueba conjunta de las cuatro flechas faltantes se agregó después de ver que eran
varias. El preregistro pedía probarlas de a una; de a una dan lo mismo.

## Cómo repetirlo

```
pip install -r requirements-causal.txt
python -m tareas.estimar_causal_ampliacion --onc DIR
```

Tarda unos 25 minutos. No cambia ningún indicador ni lo usa el sitio.
