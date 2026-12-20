# Preregistro: ¿el tipo de procedimiento causa menor competencia?

Escrito el 2026-12-19, antes de calcular ningún resultado. Hasta acá solo se
miró la asignación del tratamiento (cuántos procesos van por cada tipo según el
monto) y los faltantes. Si el análisis se cambia después de ver resultados, se
anota en `CAUSAL_COMPRAS.md` como exploratorio.

## Pregunta

Dado un mismo organismo comprador, año, rubro, tramo de monto y modalidad,
¿usar **compulsa abreviada por monto** en vez de **licitación privada** cambia
quién gana?

Se compara ese par y no "directa contra pública" porque por debajo del tope de
monto el organismo puede usar cualquiera de las dos (desde 2019, 30-50% va por
privada). La adjudicación simple queda fuera: se usa *porque* hay un solo
proveedor posible (exclusividad, especialidad), o sea que la causa iría al revés.

## Datos

COMPR.AR (ONC), procesos de compra publicados entre 2019-01-01 y 180 días antes
del último dato. No se usa contratos.: tiene CUIT en menos de la mitad de las
filas y monto en una fracción menor.

## Resultados medidos

COMPR.AR no publica la cantidad de ofertas. Son aproximaciones:
(Nota del 2026-12-20: esa frase es incorrecta. No está en el CSV abierto, pero sí
en la página de cada proceso. El texto original se deja como se escribió.)

- **H1 (principal)** `recurrente_24m`: el adjudicatario principal ya le había
  ganado a esa misma unidad compradora en los 24 meses previos a la publicación.
  Se espera que la compulsa abreviada la **aumente**.
- **H2** `adjudicatarios`: proveedores distintos adjudicados en el proceso. Se
  espera que la **baje**.
- **H3** HHI anual de la unidad compradora contra el % de procesos no abiertos
  (compulsa o adjudicación simple), con efectos fijos de comprador y año. Se
  espera relación **positiva**. Aunque se cumpla, se informa como asociación.

## Estimación

Principal: comparación dentro de estratos exactos comprador x año x rubro x
quintil de monto (dentro del trimestre) x modalidad; errores agrupados por
comprador. Contraste: regresión con efectos fijos separados.

## Regla de decisión (H1 y H2)

Se informa "compatible con un efecto causal" solo si se cumple todo:

1. El IC 95% principal excluye el cero, con el signo esperado.
2. La regresión da el mismo signo y su IC excluye el cero.
3. Permutando el tipo dentro de cada estrato, p < 0,01.
4. Al sacar de a un organismo (SAF), el signo no cambia nunca.
5. Balance: la diferencia de log(monto) dentro de estratos es menor a 0,1
   desvíos estándar.
6. Los límites de Lee por selección (solo se ve al ganador si hubo
   adjudicación) no cruzan el cero. Solo H1, que es binaria.

Si falla alguna, se informa "no concluyente" y cuál falló. Siempre se informa el
valor de robustez (Cinelli y Hazlett 2020): cuánto tendría que explicar un
confusor no observado para anular el efecto.
