# Tipo de procedimiento y competencia: grafo causal y resultados

Corrida del 2026-12-19 sobre COMPR.AR (último dato: 2026-09-24).
Hipótesis y reglas, escritas antes: `CAUSAL_COMPRAS_PREREGISTRO.md`.
Números completos: `data/causal/compras.json`.

## Resultado

**No se encontró que usar compulsa abreviada en vez de licitación privada haga
ganar más a los proveedores conocidos.** Las dos hipótesis de proceso quedan como
"no concluyente" según la regla fijada de antemano.

| Hipótesis | Sin ajustar | Dentro de estratos (IC 95%) | Regresión (IC 95%) | Veredicto |
|---|---|---|---|---|
| H1 gana un proveedor de los últimos 24 meses | -7,4 puntos | +1,0 (-2,3 a +4,2) | -0,5 (-2,7 a +1,7) | no concluyente |
| H2 proveedores adjudicados por proceso | -0,39 | -0,13 (-0,24 a -0,03) | -0,02 (-0,10 a +0,07) | no concluyente |
| H3 HHI por cada punto de procesos no abiertos | r = 0,04 | — | +9,0 (-0,9 a +19,0) | asociación no distinguible de cero |

- **H1.** La diferencia sin ajustar (la compulsa repite *menos* proveedor)
  desaparece al comparar procesos parecidos: venía de qué organismos y montos
  usan cada vía. Los intervalos dejan fuera un aumento mayor a unos 4 puntos.
  Fallan el IC, la regresión y la permutación (p = 0,28).
- **H2.** Dentro de estratos hay algo menos de adjudicatarios, pero la regresión
  no lo confirma. Es una pista, no un resultado.
- **H3.** Además, el porcentaje del año siguiente, que no puede causar el HHI de
  este, da un valor del mismo orden (+5,3), también impreciso.

Pasaron en H1 y H2 el balance de monto (-0,01 desvíos dentro de estratos,
-0,60 sin ajustar) y la exclusión de a un organismo.

## Grafo

Cada arista es un supuesto; el motivo está en `causal/dag.py`. Punteado: no
observado en COMPR.AR.

```mermaid
graph LR
  organismo[organismo]
  periodo[periodo]
  rubro[rubro]
  modalidad[modalidad]
  monto[monto]
  historial[historial]
  mercado(mercado):::latente
  urgencia(urgencia):::latente
  captura(captura):::latente
  procedimiento[procedimiento]
  difusion[difusion]
  oferentes(oferentes):::latente
  adjudicado[adjudicado]
  recurrencia[recurrencia]
  concentracion[concentracion]
  organismo --> monto
  organismo --> rubro
  organismo --> modalidad
  organismo --> procedimiento
  organismo --> recurrencia
  organismo --> historial
  organismo --> captura
  periodo --> monto
  periodo --> procedimiento
  periodo --> recurrencia
  rubro --> monto
  rubro --> modalidad
  rubro --> procedimiento
  rubro --> mercado
  rubro --> recurrencia
  modalidad --> procedimiento
  modalidad --> recurrencia
  monto --> procedimiento
  monto --> oferentes
  mercado -.-> procedimiento
  mercado -.-> oferentes
  mercado -.-> historial
  urgencia -.-> procedimiento
  urgencia -.-> difusion
  captura -.-> monto
  captura -.-> procedimiento
  captura -.-> recurrencia
  captura -.-> historial
  historial --> recurrencia
  procedimiento --> difusion
  procedimiento --> oferentes
  difusion --> oferentes
  oferentes -.-> recurrencia
  oferentes -.-> adjudicado
  recurrencia --> concentracion
  periodo --> modalidad
  periodo --> historial
  historial --> modalidad
  modalidad --> monto
  classDef latente stroke-dasharray: 5 5
  style procedimiento stroke-width:3px
  style recurrencia stroke-width:3px
```

**Corregido el 2026-12-20.** El grafo original daba por independientes cuatro pares que
los datos relacionan (`CAUSAL_AMPLIACION.md`, A). Se agregaron esas flechas: período y
modalidad, período e historial, historial y modalidad, modalidad y monto. Lo que hay que
controlar es lo mismo, así que los resultados de arriba no cambian.

Lo que se deduce de él:

- Se controla por organismo, período, rubro, modalidad y monto.
- No se controla por difusión, oferentes ni adjudicación: son parte del efecto.
- **No alcanza para identificar el efecto.** Quedan abiertos el tamaño del
  mercado, la urgencia y la captura. Por eso un resultado positivo tampoco
  hubiera probado nada por sí solo.

## Alcance

- Compara compulsa abreviada por monto contra licitación privada, desde 2019. No
  dice nada de la adjudicación simple ni de la licitación pública.
- De 56.275 procesos adjudicados, 13.727 tienen con quién compararse dentro de su
  estrato exacto (73 compradores). La regresión usa todos.
- El CSV abierto no trae la cantidad de ofertas: "gana un conocido" y "cuántos
  ganan" son aproximaciones a la competencia. (Corregido el 2026-12-20: antes
  decía que COMPR.AR no la publica. La página de cada proceso sí la muestra, ver
  `OFERTA_UNICA.md`. Este análisis no la usa.)
- Cerca del 78% de los procesos comparados los gana un proveedor conocido. Con
  una base tan alta, la medida distingue mal diferencias chicas.
- Los límites de Lee de H1 son sobre la estimación puntual, sin sumar el error
  de muestreo.

## Por qué no se estima con contratos.

El grafo es el mismo, pero los datos no alcanzan. El máximo aceptable de
faltantes es 10% (D2.2).

| Fuente | Filas | Sin CUIT | Sin monto |
|---|---|---|---|
| contratos. (`/api/contratos.csv`) | 972 | 52% | 62% |
| monitor_contratos_v2 (205 reportes diarios, al 18/12/2026) | 920 | 59% | 91% |

Los faltantes dependen de cómo redacta el aviso cada organismo, así que tampoco
se puede suponer que son al azar.

## Cómo repetirlo

```
python -m tareas.estimar_causal
```

Es aparte del índice: no cambia ningún indicador ni lo usa el sitio.
