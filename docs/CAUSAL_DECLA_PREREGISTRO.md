# Preregistro: ¿la puerta giratoria favorece al mismo sector?

Escrito el 2026-12-19, antes de calcular ningún resultado. Hasta acá solo se
contaron pasos declarados y cuántos se pueden vincular con COMPR.AR, sin separar
antes y después.

## Por qué no se hace por empresa

Sería lo ideal: seguir a la empresa de la que viene (o a la que va) el
funcionario. De 708 pasos declarados, 37 corresponden a una empresa proveedora en
COMPR.AR y unos 17 tienen adjudicaciones y ventana completa de un año antes y
después. Se fija un mínimo de 50 para estimar: no se llega y no se calcula.

## Pregunta que sí se puede hacer

Después de que alguien de un sector privado entra a un organismo (o sale de él
hacia ese sector), ¿ese organismo le compra más a ese sector, o por vías menos
abiertas?

## Datos

- Pasos: `alertas_puertas_giratorias.csv` de decla. (MAPPAP, Oficina
  Anticorrupción). Se leen solo organismo, sector, sentido y fecha; ni personas
  ni empleadores.
- Resultados: procesos de COMPR.AR adjudicados desde el segundo semestre de 2017.

Unidad: organismo (SAF) x sector x semestre, en semestres con 10 procesos o más.
El sector se traduce a rubros de COMPR.AR con la tabla `SECTORES` de
`causal/puerta_giratoria.py`. "Otro sector", arte y turismo no tienen rubro
equivalente y quedan fuera. Los organismos se vinculan por nombre, más la tabla
`ALIAS_SAF`; los que no compran por COMPR.AR (bancos, empresas públicas, entes)
quedan fuera.

## Hipótesis

Tratamiento: primer paso declarado del par organismo-sector, desde 2019.

- **E** (entrada o actividad simultánea) y **S** (salida al sector privado), cada
  una por separado, sobre dos resultados:
  1. `participacion`: % de los procesos del organismo que son de ese sector.
  2. `no_abierto`: % de los procesos de ese par que fueron compulsa abreviada o
     adjudicación simple (pares-semestre con 3 procesos o más).

En los cuatro casos se espera un **aumento**.

## Estimación

Diferencias en diferencias: antes y después del paso (4 semestres de cada lado,
sin contar el del paso) contra pares sin pasos. Efectos fijos de organismo x
sector, organismo x semestre y sector x semestre. Errores agrupados por organismo.

## Regla de decisión

"Compatible con un efecto causal" solo si se cumple todo:

1. Hay 20 pares tratados o más con datos antes y después. Si no, no se estima.
2. El IC 95% excluye el cero con signo positivo.
3. Sorteando de nuevo qué sectores del mismo organismo tuvieron el paso,
   p < 0,0125 (0,05 repartido entre cuatro pruebas).
4. Sin tendencia previa: comparando los dos semestres previos con los dos
   anteriores a esos, el IC incluye el cero.
5. Al sacar de a un organismo, el signo no cambia.

Si falla alguna, "no concluyente" y cuál.
