# Compulsa abreviada contra licitación privada, con las ofertas reales

Corrida del 2026-12-21, con las reglas de `CAUSAL_COMPRAS_OFERTAS_PREREGISTRO.md`
(escrito antes de calcular ningún efecto). Datos: `data/causal/compras_ofertas.json`.
Repetir: `python -m tareas.estimar_causal_compras_ofertas --onc DIR`.

## Resultado

**No se encontró que la compulsa abreviada reduzca la competencia. Queda "no
concluyente" en los dos resultados, y el signo de la cantidad de ofertas es el
contrario al esperado.**

2.599 procesos comparables con ofertas (1.280 compulsas, 1.319 privadas), 17,8% con
oferta única. Dentro de estratos con las dos vías (comprador x año x quintil de
monto x modalidad): 110 estratos, 590 procesos.

| Resultado | Compulsa | Privada | Efecto (IC 95%) | Esperado |
|---|---|---|---|---|
| O1. Oferta única | 15,5% | 23,7% | -4,4 pts (-12,1 a +3,3) | subir |
| O2. Cantidad de ofertas | 5,95 | 4,64 | +1,43 (+0,60 a +2,26) | bajar |

| Control | O1 | O2 |
|---|---|---|
| Estrato original, con rubro (122 procesos, 45 estratos) | -9,6 pts (-23 a +3,9) | +0,64 (-0,52 a +1,81) |
| Regresión con efectos fijos (2.599 procesos) | -0,2 pts (-5,1 a +4,8) | +0,47 (-0,07 a +1,01) |
| Permutación dentro de estratos, p | 0,25 | 0,002 |
| Sacando de a un organismo | -5,9 a -3,4 | +1,26 a +1,59 |
| Balance de log(monto) dentro de estratos | -0,02 desvíos | -0,02 desvíos |

Fallan: O1, el IC, la regresión, la permutación y el signo al sacar organismos
(las diferencias son negativas, no positivas); O2, el IC (excluye el cero, pero con
signo contrario al esperado), la regresión y el signo al sacar organismos.

## Cómo leerlo

- **Sin ajustar, las compulsas tienen menos ofertas** (-0,26). Dentro de estratos
  la diferencia se da vuelta (+1,43). Las compulsas son por montos más chicos
  (-0,69 desvíos sin ajustar, -0,02 dentro de estratos): comparar sin estratos
  habría mostrado una competencia menor que no es de la vía.
- **El único efecto estadísticamente claro (O2, permutación p = 0,002) va al revés
  de lo esperado, y no resiste los controles:** con el estrato original da
  +0,64 y con la regresión +0,47, ambos con IC que incluye el cero.
- **No descarta un efecto chico** ni el de organismos puntuales. Con 590 procesos en
  estratos solo se ven diferencias grandes.
- **Qué se puede decir:** con las ofertas realmente presentadas, estos datos no
  muestran que la compulsa abreviada se use con menos competencia que la licitación
  privada del mismo comprador y monto. Esto es coherente con `OFERTA_UNICA.md`
  (la contratación directa no coincide con la oferta única) y deja a los
  indicadores que miden "uso de la compulsa" como medida de uso, no de competencia.

## Límites

- Muestra por organismo (hasta 100 cada uno), 2025-2026, solo adjudicados y sin
  adjudicación simple: **la selección por adjudicación no se puede estudiar**, y no
  se calcularon los límites de Lee del análisis original.
- Se aflojó el estrato (sin rubro) por tamaño de muestra; el original da menos
  precisión, no otra conclusión.
- La cantidad de ofertas puede subir si la vía es más abierta de hecho, o bajar si
  el pliego no tiene requisitos que filtren; no se separó cada cosa.
- Una sola oferta indica poca competencia, no corrupción.
