# Puerta giratoria y compras al mismo sector: grafo causal y resultados

Corrida del 2026-12-19: pasos declarados publicados por decla. y COMPR.AR hasta
2026-09-24. Hipótesis y reglas, escritas antes: `CAUSAL_DECLA_PREREGISTRO.md`.
Números completos: `data/causal/puerta_giratoria.json`.

## Resultado

**No se encontró que, después de un paso entre un sector privado y un organismo,
ese organismo le compre más a ese sector ni por vías menos abiertas.**

| Prueba | Pares tratados | Efecto (IC 95%), en puntos | p por sorteo | Veredicto |
|---|---|---|---|---|
| Entrada: participación del sector | 106 | +0,4 (-1,1 a +2,0) | 0,42 | no concluyente |
| Entrada: % por vías no abiertas | 44 | -0,7 (-10,6 a +9,2) | 0,91 | no concluyente |
| Salida: participación del sector | 25 | -3,6 (-7,4 a +0,2) | 0,002 | no concluyente |
| Salida: % por vías no abiertas | 8 | — | — | no se estima (mínimo 20) |

- **Entrada, participación.** La participación del sector ya venía subiendo
  *antes* de que entrara la persona (+1,4; IC +0,3 a +2,5). Es lo que se vería si
  el organismo nombra a alguien del rubro porque ya está comprando más en ese
  rubro. Comparar solo "antes y después" lo tomaría por un efecto.
- **Entrada, vías no abiertas.** El intervalo es muy ancho: no descarta ni un
  aumento ni una baja de 10 puntos.
- **Salida, participación.** El signo es el contrario al esperado. El sorteo lo
  marca como raro, pero el IC incluye el cero y son 25 pares de 15 organismos. No
  se interpreta.

## Por qué no se responde por empresa

El plan proponía decla. por tener "la pieza más cercana a un grafo causal"
(`api/red_pasos.py`). Esa red cuenta declaraciones por organismo y sector: es
descriptiva y no tiene fechas ni adjudicaciones. Al cruzarla con COMPR.AR:

| | Pasos |
|---|---|
| Declarados | 708 |
| De una empresa que es proveedora en COMPR.AR | 37 |
| Con adjudicaciones y un año completo antes y después | 17 |

El CUIT del empleador está en el 35% de los pasos. Con 17 casos no se estima; el
mínimo fijado era 50.

## Grafo

Cada arista es un supuesto; el motivo está en `causal/puerta_giratoria.py`.
Punteado: no observado.

```mermaid
graph LR
  organismo[organismo]
  periodo[periodo]
  sector[sector]
  agenda(agenda):::latente
  red_previa(red_previa):::latente
  paso[paso]
  influencia(influencia):::latente
  via[via]
  favor[favor]
  organismo --> paso
  organismo --> favor
  organismo --> agenda
  organismo --> red_previa
  periodo --> paso
  periodo --> favor
  periodo --> agenda
  sector --> paso
  sector --> favor
  sector --> red_previa
  agenda -.-> paso
  agenda -.-> favor
  red_previa -.-> paso
  red_previa -.-> favor
  paso --> influencia
  influencia -.-> via
  influencia -.-> favor
  via --> favor
  classDef latente stroke-dasharray: 5 5
  style paso stroke-width:3px
  style favor stroke-width:3px
```

Controlar por organismo, período y sector **no alcanza**: quedan abiertas la
agenda del organismo y los vínculos previos con el sector. La tendencia previa de
la primera prueba apunta justamente a la agenda.

## Alcance

- Se usan 398 de los 708 pasos. Quedan fuera 193 de organismos que no se
  encuentran en COMPR.AR (bancos, empresas públicas, entes) y 153 de sectores sin
  rubro equivalente; algunos cumplen las dos cosas.
- El resultado es de todo el sector, no de la empresa. Un favor a una sola empresa
  se diluye y puede no verse: no encontrar un efecto acá no lo descarta.
- La participación se mide en cantidad de procesos, no en monto.
- Al evaluar las entradas no se excluyen los pares que además tuvieron una
  salida, ni al revés.
- Los pasos son los declarados. Un paso no es una infracción.
- Se leen solo organismo, sector, sentido y fecha; ningún dato de personas ni de
  empleadores entra en el análisis ni en el JSON.

## Cómo repetirlo

```
python -m tareas.estimar_causal_decla
```
