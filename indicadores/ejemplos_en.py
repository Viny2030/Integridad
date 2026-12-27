"""Titulo y descripcion en ingles de los grafos de ejemplo.

Se traducen al servirlos (y no en ejemplos_red) para que sirvan tambien los
documentos ya publicados en la base, sin volver a publicar."""
import re

_TITULOS = [
    (r"^Las (\d+) relaciones de mayor monto$", r"The \1 largest relationships by amount"),
    (r"^Organismo con m.s procesos en rojo: (.*)$", r"Agency with the most red-flagged processes: \1"),
    (r"^Mayor concentraci.n del gasto: (.*)$", r"Highest spending concentration: \1"),
    (r"^Proveedor en m.s organismos: (.*)$", r"Supplier present in the most agencies: \1"),
    (r"^Bandera roja en mercados distintos \(9\): (.*)$", r"Red flag on distinct markets (9): \1"),
]
_DESCRIPCIONES = [
    (r"^Los pares organismo - proveedor por los que pas. m.s dinero en todo COMPR\.AR\.$",
     r"The agency - supplier pairs with the most money in all of COMPR.AR."),
    (r"^([\d,]+)% de sus (\d+) procesos tiene al menos una bandera roja \(organismos con (\d+) procesos o m.s\)\.$",
     r"\1% of its \2 processes have at least one red flag (agencies with \3 processes or more)."),
    (r"^(.*) se lleva el ([\d,]+)% de todo lo que adjudic. ese organismo \((\d+) procesos\)\.$",
     r"\1 takes \2% of everything that agency awarded (\3 processes)."),
    (r"^Gan. procesos en (\d+) organismos distintos \((\d+) procesos\)\.$",
     r"Won processes in \1 different agencies (\2 processes)."),
    (r"^El proveedor con m.s procesos entre los que ganan en demasiados rubros para su volumen \(indicador 9 en rojo\)\.$",
     r"The supplier with the most processes among those winning in too many categories for their volume (indicator 9 in red)."),
]


def _traducir(texto: str, reglas: list) -> str:
    for patron, reemplazo in reglas:
        nuevo, n = re.subn(patron, reemplazo, texto)
        if n:
            # 12,5% -> 12.5%
            return re.sub(r"(\d),(\d+)%", r"\1.\2%", nuevo)
    return texto


def agregar_ingles(ejemplos: list) -> list:
    return [{**e, "titulo_en": _traducir(e["titulo"], _TITULOS),
             "descripcion_en": _traducir(e["descripcion"], _DESCRIPCIONES)} for e in ejemplos]
