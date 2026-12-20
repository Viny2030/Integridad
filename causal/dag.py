"""
causal/dag.py
Grafo causal (DAG) comun de contratos. e integridad.: tipo de procedimiento ->
competencia -> recurrencia y concentracion de proveedores.

El grafo es un SUPUESTO, no un resultado: cada arista tiene escrito por que
esta. Lo que hace el codigo es deducir que se sigue de esos supuestos: que hay
que controlar, que no hay que controlar (mediadores) y que confusores no
observados dejan abierta una explicacion alternativa.
"""
from itertools import combinations

TRATAMIENTO = "procedimiento"
RESULTADO = "recurrencia"

# nodo -> (observado en COMPR.AR, descripcion)
NODOS = {
    "organismo": (True, "Unidad compradora (SAF y UOC)"),
    "periodo": (True, "Fecha: inflacion, cambios de topes y de gestion"),
    "rubro": (True, "Rubro del proceso"),
    "modalidad": (True, "Sin modalidad / orden de compra abierta"),
    "monto": (True, "Monto estimado"),
    "historial": (True, "Recurrencia previa del comprador en ese rubro"),
    "mercado": (False, "Cuantos proveedores capaces existen en ese rubro y zona"),
    "urgencia": (False, "Apuro real de la compra"),
    "captura": (False, "Relacion previa o acuerdo entre comprador y proveedor"),
    "procedimiento": (True, "Tipo de procedimiento (tratamiento)"),
    "difusion": (True, "Dias habiles de publicacion e invitaciones"),
    "oferentes": (False, "Cantidad de ofertas: no esta en el CSV abierto, solo en la pagina de cada proceso"),
    "adjudicado": (True, "El proceso termino en adjudicacion"),
    "recurrencia": (True, "Gana un proveedor que ya le vendia a ese comprador"),
    "concentracion": (True, "HHI anual del comprador"),
}

ARISTAS = {
    ("organismo", "monto"): "Cada organismo compra a otra escala",
    ("organismo", "rubro"): "La mision define que se compra",
    ("organismo", "modalidad"): "Practica administrativa propia",
    ("organismo", "procedimiento"): "Practica administrativa propia",
    ("organismo", "recurrencia"): "Ubicacion y tamanio definen quien le vende",
    ("organismo", "historial"): "Idem, en el pasado",
    ("organismo", "captura"): "Controles internos distintos",
    ("periodo", "monto"): "Inflacion",
    ("periodo", "procedimiento"): "Los topes en modulos cambian con el tiempo",
    ("periodo", "recurrencia"): "Antiguedad del padron de COMPR.AR",
    ("rubro", "monto"): "Precios del rubro",
    ("rubro", "modalidad"): "Insumos de consumo repetido van por orden abierta",
    ("rubro", "procedimiento"): "Rubros estandar o especializados",
    ("rubro", "mercado"): "Cantidad de proveedores del rubro",
    ("rubro", "recurrencia"): "Servicios continuos retienen proveedor",
    ("modalidad", "procedimiento"): "La orden abierta condiciona el tipo",
    ("modalidad", "recurrencia"): "La orden abierta adjudica a varios proveedores",
    ("monto", "procedimiento"): "Topes del Dec. 1030/2016: sobre el tope no hay compulsa por monto",
    ("monto", "oferentes"): "Un monto mayor atrae mas ofertas",
    ("mercado", "procedimiento"): "Con pocos proveedores se elige una via cerrada",
    ("mercado", "oferentes"): "Con pocos proveedores hay pocas ofertas",
    ("mercado", "historial"): "Idem, en el pasado",
    ("urgencia", "procedimiento"): "El apuro lleva a la via corta",
    ("urgencia", "difusion"): "El apuro acorta la publicacion",
    ("captura", "monto"): "Fraccionar para quedar bajo el tope",
    ("captura", "procedimiento"): "Elegir la via que favorece al conocido",
    ("captura", "recurrencia"): "Favorecer al conocido por otros medios (pliego a medida)",
    ("captura", "historial"): "Idem, en el pasado",
    ("historial", "recurrencia"): "Quien ya vende conoce al comprador",
    ("procedimiento", "difusion"): "Cada tipo tiene plazos e invitaciones propios",
    ("procedimiento", "oferentes"): "La compulsa se dirige a invitados",
    ("difusion", "oferentes"): "Mas publicidad, mas ofertas",
    ("oferentes", "recurrencia"): "Mas competencia, menos ventaja del conocido",
    ("oferentes", "adjudicado"): "Sin ofertas el proceso queda desierto",
    ("recurrencia", "concentracion"): "Repetir proveedor concentra el gasto",
}

# Corregido el 2026-12-20: el grafo original daba estos pares por independientes
# y los datos lo contradicen (docs/CAUSAL_AMPLIACION.md, A). Los datos dicen que
# hay relacion, no en que sentido: el sentido tambien es un supuesto.
AGREGADAS = {
    ("periodo", "modalidad"): "El uso de la orden abierta cambia con los anios",
    ("periodo", "historial"): "El padron se fue llenando: antes habia menos pasado que mirar",
    ("historial", "modalidad"): "El historial es anterior; con proveedores habituales conviene la orden abierta",
    ("modalidad", "monto"): "La orden abierta estima lo que se va a comprar en todo un periodo",
}
ORIGINALES = tuple(ARISTAS)     # las que se pusieron a prueba
ARISTAS.update(AGREGADAS)

# lo que controla el estimador principal (causal/compras.py: columna estrato)
AJUSTE = ("organismo", "periodo", "rubro", "modalidad", "monto")


def _padres(aristas, nodo):
    return {a for a, b in aristas if b == nodo}


def ancestros(aristas, nodos) -> set:
    """Los nodos dados y todos sus ancestros."""
    visto, pendientes = set(), list(nodos)
    while pendientes:
        n = pendientes.pop()
        if n not in visto:
            visto.add(n)
            pendientes.extend(_padres(aristas, n))
    return visto


def descendientes(aristas, nodo) -> set:
    return ancestros([(b, a) for a, b in aristas], [nodo]) - {nodo}


def es_aciclico(aristas) -> bool:
    # una arista cierra un ciclo si de su destino se puede volver a su origen
    return not any(a == b or a in descendientes(aristas, b) for a, b in aristas)


def d_separados(aristas, x, y, z=()) -> bool:
    """x e y independientes dado z, por el grafo ancestral moralizado: se deja
    solo a los ancestros de {x, y, z}, se unen los padres de un mismo hijo, se
    saca z y se mira si queda algun camino entre x e y."""
    z = set(z)
    vivos = ancestros(aristas, {x, y} | z)
    vecinos = {n: set() for n in vivos}
    for hijo in vivos:
        padres = _padres(aristas, hijo)
        for a, b in [(p, hijo) for p in padres] + list(combinations(padres, 2)):
            vecinos[a].add(b)
            vecinos[b].add(a)
    visto, pendientes = set(), [x]
    while pendientes:
        n = pendientes.pop()
        if n == y:
            return False
        if n not in visto:
            visto.add(n)
            pendientes.extend(vecinos[n] - z - visto)
    return True


def ajuste_valido(aristas, tratamiento, resultado, z) -> bool:
    """Criterio de la puerta trasera (Pearl): z no incluye descendientes del
    tratamiento y, sin las aristas que salen de el, separa tratamiento y
    resultado."""
    if set(z) & descendientes(aristas, tratamiento):
        return False
    return d_separados([a for a in aristas if a[0] != tratamiento], tratamiento, resultado, z)


def confusores_abiertos(aristas, tratamiento, resultado, z, latentes) -> list:
    """Nodos no observados que, aun controlando z, alcanzan por si solos para
    explicar una asociacion sin efecto causal. Cada uno se prueba sin los otros."""
    abiertos = []
    for latente in latentes:
        # un mediador no observado no es un confusor
        if latente in descendientes(aristas, tratamiento):
            continue
        otros = {l for l in latentes if l != latente and l not in descendientes(aristas, tratamiento)}
        sin_otros = [a for a in aristas if a[0] not in otros and a[1] not in otros]
        if not ajuste_valido(sin_otros, tratamiento, resultado, z):
            abiertos.append(latente)
    return abiertos


def exportar() -> dict:
    """Grafo y conclusiones en JSON, para dibujarlo."""
    latentes = [n for n, (obs, _) in NODOS.items() if not obs]
    aristas = list(ARISTAS)
    return {
        "tratamiento": TRATAMIENTO, "resultado": RESULTADO, "ajuste": list(AJUSTE),
        "nodos": [{"id": n, "observado": obs, "descripcion": d} for n, (obs, d) in NODOS.items()],
        "aristas": [{"origen": a, "destino": b, "motivo": m} for (a, b), m in ARISTAS.items()],
        "ajuste_suficiente": ajuste_valido(aristas, TRATAMIENTO, RESULTADO, AJUSTE),
        "confusores_no_observados_abiertos": confusores_abiertos(aristas, TRATAMIENTO, RESULTADO, AJUSTE, latentes),
        "no_controlar": sorted(descendientes(aristas, TRATAMIENTO)),
    }


def mermaid() -> str:
    """El mismo grafo como diagrama Mermaid (GitHub lo dibuja). Punteado: no observado."""
    lineas = ["graph LR"]
    for n, (obs, _) in NODOS.items():
        lineas.append(f"  {n}[{n}]" if obs else f"  {n}({n}):::latente")
    lineas += [f"  {a} {'-->' if NODOS[a][0] else '-.->'} {b}" for a, b in ARISTAS]
    lineas += ["  classDef latente stroke-dasharray: 5 5",
               f"  style {TRATAMIENTO} stroke-width:3px", f"  style {RESULTADO} stroke-width:3px"]
    return "\n".join(lineas)
