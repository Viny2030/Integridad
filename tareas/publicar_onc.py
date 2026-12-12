"""
tareas/publicar_onc.py
Calcula los indicadores de COMPR.AR (indicadores/onc_integridad.py) y los
guarda en la base de DATABASE_URL (almacen/onc.py), para que el sitio solo
lea. Correrlo cuando la ONC publique datos nuevos (actualiza cada seis
meses). Se corre a mano: todavia no hay una GitHub Action que lo programe.

    DATABASE_URL=postgresql://... python -m tareas.publicar_onc
    DATABASE_URL=sqlite:///data/procesado/integridad.db python -m tareas.publicar_onc

--forzar-descarga vuelve a bajar los CSV aunque el cache local sea reciente.
"""
import argparse
import sys
import time

from dotenv import load_dotenv

# Antes que cualquier os.getenv: DATABASE_URL (almacen) y ONC_CACHE_DIAS
# (fuentes/onc_comprar.py, al importarse) se leian sin .env, porque
# load_dotenv solo corria como efecto de importar fuentes/contratos_api.py.
load_dotenv()

from almacen import onc as almacen  # noqa: E402


def main(forzar_descarga: bool = False) -> int:
    engine = almacen.motor()
    if engine is None:
        print("Falta DATABASE_URL (ej. postgresql://... o sqlite:///data/procesado/integridad.db)")
        return 2
    from fuentes import onc_comprar
    from indicadores import onc_integridad

    inicio = time.time()
    if forzar_descarga:
        for nombre in ("convocatorias", "adjudicaciones"):
            onc_comprar._ruta_local(nombre, forzar_descarga=True)
    resultado = onc_integridad.obtener_resultado(forzar=True)
    print(f"calculado en {time.time() - inicio:.0f} s: {len(resultado['procesos'])} procesos")
    if resultado.get("error_tipo_cambio"):
        print(f"AVISO: sin tipo de cambio del BCRA ({resultado['error_tipo_cambio']}); solo montos en pesos")
    filas = almacen.publicar(resultado, engine)
    print("publicado:", filas)
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--forzar-descarga", action="store_true")
    sys.exit(main(p.parse_args().forzar_descarga))
