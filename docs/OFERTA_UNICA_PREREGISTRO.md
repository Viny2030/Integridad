# Preregistro: oferta única en COMPR.AR y las alertas actuales

Escrito el 2026-12-20, antes de leer la muestra. Hasta acá se leyeron solo 24
procesos al azar (piloto), para comprobar que la página muestra el dato: lo
mostró en los 24. El piloto no entra en la muestra.

## Preguntas

1. ¿Se puede leer la cantidad de ofertas de un proceso cualquiera?
2. ¿Qué parte de los procesos recibe una sola oferta, por procedimiento?
3. ¿Las alertas actuales señalan procesos con una sola oferta más seguido?

## Marco y muestra

Procesos de compra del CSV de la ONC con apertura entre 2024-09-01 y
2026-06-30. En ese período el módulo es uno solo, $40.000 (Dec. 666/2024), y los
montos estimados del CSV cortan donde corresponde: 1.000 módulos la compulsa
abreviada por monto, 5.000 la licitación privada.

Se excluye la adjudicación simple (exclusividad, especialidad, urgencia,
interadministrativa...): ahí un solo proveedor es la causa del procedimiento, no
una señal. También los procesos "Genera Recursos".

200 procesos, semilla 20261220:

- **Base, 150**: 50 compulsas por monto, 50 licitaciones privadas, 50 públicas.
- **Bajo el tope, 50**: 25 compulsas y 25 privadas con monto estimado entre el
  90% y el 100% de su tope.

## Definiciones

- **Oferta única**: "Ofertas confirmadas" = 1. El denominador son los procesos
  con al menos una oferta; los de cero ofertas se informan aparte.
- **Contratación directa**: compulsa abreviada contra licitación privada y
  pública.
- **Proveedor repetido**: el adjudicatario principal ya le había ganado a esa
  unidad compradora en los 24 meses previos (`recurrente_24m`, el mismo cálculo
  de `CAUSAL_COMPRAS.md`). Solo procesos adjudicados.
- **Justo bajo el tope**: 90-100% del tope contra menos del 90%, dentro del mismo
  procedimiento.

## Lectura

Proporciones con IC 95% de Wilson; diferencias con IC 95% de Newcombe y p de
Fisher. Una alerta "coincide" con la oferta única solo si el IC de la diferencia
excluye el cero y es positiva. El total se pondera por el tamaño de cada
procedimiento.

Con grupos de 50, solo se detectan diferencias grandes (unos 25 puntos). Un "no
coincide" significa "esta muestra no lo muestra", no "la alerta no sirve".

Una sola oferta indica poca competencia. No prueba corrupción.
