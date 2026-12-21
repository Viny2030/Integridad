# Preregistro: la pregunta causal de compras con las ofertas reales (prueba 9)

Escrito el 2026-12-21, antes de calcular ningún efecto. Hasta acá solo se contó
cuántos estratos tienen compulsa abreviada y licitación privada a la vez (la
asignación del tratamiento), no se miró ningún resultado de ofertas por tipo.
Sigue a `CAUSAL_COMPRAS_PREREGISTRO.md`, que no tenía la cantidad de ofertas
(se creía que COMPR.AR no la publicaba) y la reemplazaba por aproximaciones.

## Pregunta

Dado un mismo comprador, año, tramo de monto y modalidad, ¿usar **compulsa
abreviada por monto** en vez de **licitación privada** cambia la competencia
medida directamente, con las ofertas que realmente se presentaron?

## Datos

Los procesos de la muestra de 4.512 leídos para `OFERTA_UNICA_ORGANISMOS.md`
(adjudicados en 2025-2026, hasta 100 por organismo) que son compulsa abreviada
o licitación privada, con monto estimado positivo y al menos una oferta:
unos 2.600. Los tipos se sortearon dentro de cada organismo, no por tipo.
**El mapa de ofertas no cubre todos los procesos de COMPR.AR**, y toda la muestra
está condicionada a haber sido adjudicada.

## Resultados (se miden directamente)

- **O1 (principal)**: oferta única (ofertas confirmadas = 1). Se espera que la
  compulsa abreviada la **aumente**.
- **O2**: cantidad de ofertas confirmadas. Se espera que la **baje**.

## Estratos

Los estratos originales (comprador x año x rubro x quintil de monto x
modalidad) dejan solo 45 estratos con las dos vías y 122 procesos: no alcanza.
**Se afloja el estrato quitando el rubro** (110 estratos, 590 procesos), y se
informa también el original. Esa es la desviación del diseño anterior. Se
controla el rubro con la regresión de efectos fijos.

## Estimación y regla de decisión

Las mismas funciones y las mismas cinco condiciones que `CAUSAL_COMPRAS.md`:

1. El IC 95% por estratos excluye el cero, con el signo esperado.
2. La regresión con efectos fijos da el mismo signo y su IC excluye el cero.
3. Permutando el tipo dentro de cada estrato, p < 0,01.
4. Al sacar de a un organismo, el signo no cambia nunca.
5. Balance: la diferencia de log(monto) dentro de estratos, menor a 0,1 desvíos.

No se aplican los límites de Lee: toda la muestra está adjudicada, así que la
selección por adjudicación no se puede estudiar y se declara como límite. Si
falla alguna condición, "no concluyente" y cuál. Siempre se informa el valor de
robustez de Cinelli y Hazlett.

Una sola oferta indica poca competencia, no corrupción. Con unos 590 procesos
solo se ven diferencias grandes: un "no concluyente" no descarta un efecto chico.
