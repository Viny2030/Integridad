import inspect

from indicadores import onc_integridad
from indicadores.ejemplos_en import agregar_ingles


def test_traduce_las_cinco_plantillas():
    ejemplos = [
        {"titulo": "Las 20 relaciones de mayor monto",
         "descripcion": "Los pares organismo - proveedor por los que pasó más dinero en todo COMPR.AR."},
        {"titulo": "Organismo con más procesos en rojo: X",
         "descripcion": "45,2% de sus 120 procesos tiene al menos una bandera roja (organismos con 100 procesos o más)."},
        {"titulo": "Mayor concentración del gasto: X",
         "descripcion": "ACME SA se lleva el 80,1% de todo lo que adjudicó ese organismo (7 procesos)."},
        {"titulo": "Proveedor en más organismos: ACME SA",
         "descripcion": "Ganó procesos en 30 organismos distintos (200 procesos)."},
        {"titulo": "Bandera roja en mercados distintos (9): ACME SA",
         "descripcion": "El proveedor con más procesos entre los que ganan en demasiados rubros "
                        "para su volumen (indicador 9 en rojo)."},
    ]
    for e in agregar_ingles(ejemplos):
        assert e["titulo_en"] != e["titulo"]
        assert e["descripcion_en"] != e["descripcion"]
    assert agregar_ingles(ejemplos)[1]["descripcion_en"].startswith("45.2%")


def test_hay_una_regla_por_cada_plantilla():
    # si se agrega un ejemplo en ejemplos_red hay que traducirlo
    assert inspect.getsource(onc_integridad.ejemplos_red).count('"titulo":') == 5
