# Oferta única en COMPR.AR y las alertas actuales

Muestra leída el 2026-12-20, con el diseño de `OFERTA_UNICA_PREREGISTRO.md`
(escrito antes de leerla). Datos por proceso: `data/referencia/ofertas_muestra.csv`;
resultados: `data/referencia/ofertas_muestra.json`. Para repetirlo:
`python -m tareas.muestra_ofertas --analizar`.

## 1. ¿Se puede leer la cantidad de ofertas?

Sí. La página de cada proceso en COMPR.AR muestra "Proveedores participantes" y
"Ofertas confirmadas". El CSV abierto de la ONC no las trae. Se leyeron los 200
procesos de la muestra y los 24 del piloto, sin ningún error.

Corrige lo que decían `causal/dag.py`, `CAUSAL_COMPRAS.md`, el README y la página
de inferencia del Mapa: "COMPR.AR no publica la cantidad de ofertas".

## 2. ¿Qué parte recibe una sola oferta?

Procesos con apertura entre 2024-09-01 y 2026-06-30, sin adjudicación simple.

| Procedimiento | Una sola oferta | Parte | IC 95% | Sin ofertas | Mediana de ofertas |
|---|---|---|---|---|---|
| Compulsa abreviada por monto | 11 de 48 | 23% | 13%-37% | 2 de 50 | 3 |
| Licitación privada | 12 de 46 | 26% | 16%-40% | 4 de 50 | 4 |
| Licitación pública | 7 de 50 | 14% | 7%-26% | 0 de 50 | 5 |
| **Todos, ponderado** | | **22%** | | | |

El ponderado usa el peso de cada procedimiento en el marco (7.726 compulsas,
11.030 privadas y 5.156 públicas).

## 3. ¿Las alertas señalan los procesos con una sola oferta?

| Alerta | Con la alerta | Sin la alerta | Diferencia | IC 95% | p |
|---|---|---|---|---|---|
| Contratación directa (compulsa) | 11 de 48 (23%) | 19 de 96 (20%) | +3 pts | -10 a +18 | 0,67 |
| Proveedor repetido (ya le ganó a ese comprador en 24 meses) | 14 de 87 (16%) | 6 de 28 (21%) | -5 pts | -25 a +9 | 0,57 |
| Justo bajo el tope, compulsa | 4 de 25 (16%) | 11 de 48 (23%) | -7 pts | -24 a +14 | 0,56 |
| Justo bajo el tope, privada | 5 de 24 (21%) | 12 de 46 (26%) | -5 pts | -24 a +17 | 0,77 |

**Ninguna coincide** con la regla del preregistro: en ningún caso el intervalo
queda entero por encima de cero. Tres de las cuatro diferencias tienen el signo
contrario al esperado.

## Cómo leerlo

- Con grupos de 25 a 96 procesos solo se ven diferencias grandes. Lo que sí
  descarta la muestra es que la contratación directa duplique la oferta única: el
  límite superior es +18 puntos sobre una base del 20%.
- "No coincide" no prueba que las alertas no sirvan. Dice que, en esta muestra,
  no señalan los procesos con menos competencia. Pueden indicar otra cosa.
- Una sola oferta indica poca competencia, no corrupción (lo aclaran también
  Longobucco y otros, 2026). Por eso se excluyó la adjudicación simple, donde un
  solo proveedor es lo esperado.
- "Justo bajo el tope" se midió con el monto **estimado** del llamado. Los sitios
  usan el monto adjudicado.
- En 62 de los 200 procesos (31%) los requisitos solo remiten al pliego ("Según
  pliego..."): para usar el texto de los requisitos, como el paper, en esos casos
  hay que bajar el pliego aparte.

## Qué sigue

- Leer más procesos para separar diferencias de 10 puntos (hacen falta unos 300
  por grupo).
- Probar la oferta única por organismo como indicador del IRI, en lugar del
  porcentaje de contrataciones directas, que esta muestra no vincula con menos
  competencia.
- Pruebas 4 a 8 del listado (predecir la oferta única con datos y con texto), que
  requieren unos 2.000 procesos.
