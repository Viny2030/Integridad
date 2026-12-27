import math
import os

import pandas as pd
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from flask.json.provider import DefaultJSONProvider

# explicito y primero: antes .env se cargaba solo como efecto de importar
# fuentes/contratos_api.py, y cualquier cambio en el orden de imports dejaba
# DATABASE_URL u ONC_CACHE_DIAS sin leer
load_dotenv()

from fuentes.contratos_api import obtener_contratos  # noqa: E402
from fuentes.normalizar import reporte_fusiones
from indicadores.traducciones_en import traducir
from indicadores.perfiles import perfil_por_organismo, perfil_por_proveedor
from indicadores.calidad_datos import auditar_calidad
from indicadores.red_flags import resumen_por_organismo
from indicadores.validacion import detectar_colinealidad
from indicadores.benford import analizar_benford
from indicadores.concentracion import concentracion_por_organismo
from indicadores.verificacion_fuente import auditar_muestra
from indicadores.confiabilidad import ficha_confiabilidad
from indicadores.accesibilidad import ficha_accesibilidad
from indicadores.llamado_publicado import tabla_llamado_publicado, resumen_llamado_publicado_por_organismo
from cruces.join_proceso import cruce_funcionario_proveedor, resumen_cobertura
from indicadores.ejecucion import tabla_ejecucion, resumen_ejecucion_por_organismo
from indicadores import onc_integridad
from frescura import evaluar
from indicadores.ejemplos_en import agregar_ingles
from almacen import onc as almacen

def _sin_nan(obj):
    """NaN/inf/NaT -> None, recursivo. Los indicadores devuelven DataFrames
    con faltantes (montos no parseables, dias sin llamado, etc.) y
    json.dumps los escribe como NaN literal: JSON invalido, que JSON.parse
    del navegador rechaza. NaT ademas hace fallar el encoder de Flask (500)."""
    if isinstance(obj, dict):
        return {k: _sin_nan(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sin_nan(v) for v in obj]
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    if obj is pd.NaT:
        return None
    return obj


class _ProveedorJSON(DefaultJSONProvider):
    def dumps(self, obj, **kwargs):
        return super().dumps(_sin_nan(obj), **kwargs)


app = Flask(__name__)
app.json = _ProveedorJSON(app)

@app.context_processor
def _version_estaticos():
    """?v= en los enlaces a static/: cambia con cada modificacion de los
    archivos, asi el navegador no sigue usando un JS o CSS viejo de su cache."""
    carpeta = app.static_folder
    mtimes = [os.path.getmtime(os.path.join(carpeta, f)) for f in os.listdir(carpeta)] if os.path.isdir(carpeta) else [0]
    return {"version_estaticos": int(max(mtimes, default=0))}


@app.route("/")
def home():
    # sitio: una sola pagina que consume /api/* (templates/index.html, static/)
    return render_template("index.html")


@app.route("/favicon.ico")
def favicon():
    # algunos navegadores piden /favicon.ico aunque el <link rel="icon"> apunte
    # al SVG; sin esta ruta quedaba un 404 en consola
    return app.send_static_file("favicon.svg")


@app.route("/api/status")
def api_status():
    # liviano: no dispara el calculo de COMPR.AR (sirve de healthcheck)
    return jsonify({"ok": True, "servicio": "integridad."})

@app.route("/api/frescura")
def api_frescura():
    """Ficha de frescura (formato comun del ecosistema, ver frescura.py). La
    carga de COMPR.AR es manual, cuando la ONC actualiza (cada seis meses)."""
    base = _base()
    carga = hasta = None
    if base is not None:
        carga = (almacen.leer_documento(base, "publicacion") or {}).get("publicado_en")
        hasta = almacen.ultima_publicacion_de_procesos(base)
    return jsonify(evaluar("integridad", [
        {"id": "comprar_onc", "dato": "Indicadores de integridad por proceso de compra",
         "fuente": "COMPR.AR - ONC (datos.gob.ar)",
         "periodo": f"procesos publicados hasta el {hasta[:10]}" if hasta else "sin dato",
         "periodo_fin": hasta, "ultima_carga": carga, "frecuencia": "semestral",
         "max_dias_carga": 220, "max_dias_periodo": 270},
    ]))


@app.route("/api/perfiles/organismo")
def api_perfil_organismo():
    return jsonify(perfil_por_organismo().to_dict(orient="records"))

@app.route("/api/perfiles/proveedor")
def api_perfil_proveedor():
    return jsonify(perfil_por_proveedor().to_dict(orient="records"))

@app.route("/api/calidad")
def api_calidad():
    return jsonify(auditar_calidad().to_dict(orient="records"))

@app.route("/api/red_flags/organismo")
def api_red_flags_organismo():
    return jsonify(resumen_por_organismo().to_dict(orient="records"))

@app.route("/api/validacion/colinealidad")
def api_validacion_colinealidad():
    df = resumen_por_organismo()
    columnas = ["pct_via_directa", "score_apertura", "score_otras_alertas", "score_integridad_compuesto"]
    resultado = detectar_colinealidad(df, columnas, umbral=0.9)
    return jsonify({
        "pares_sospechosos": resultado.to_dict(orient="records"),
        "nota": "pct_via_directa vs score_apertura correlacionado a proposito (misma escala invertida). Lo que importa es que score_otras_alertas NO aparezca."
    })

@app.route("/api/normalizacion/organismos")
def api_normalizacion_organismos():
    df = obtener_contratos()
    return jsonify(reporte_fusiones(df).to_dict(orient="records"))

@app.route("/api/red_flags/benford")
def api_red_flags_benford():
    return jsonify(analizar_benford().to_dict(orient="records"))

@app.route("/api/red_flags/concentracion")
def api_red_flags_concentracion():
    return jsonify(concentracion_por_organismo().to_dict(orient="records"))

MAXIMO_AUDITORIA = 20


@app.route("/api/auditoria/fuente")
def api_auditoria_fuente():
    # Lento: una descarga HTTP a BORA por cada fila de la muestra. n y seed
    # son parametrizables por query string para no hardcodear una muestra fija.
    # Tope MAXIMO_AUDITORIA: BORA responde 429 (Retry-After 600) despues de
    # ~20 requests seguidas, asi que una muestra mas grande solo junta errores
    # y deja a BORA bloqueado para tareas/recuperar_cuits. n < 0 daba 500.
    n = max(0, min(request.args.get("n", default=15, type=int), MAXIMO_AUDITORIA))
    seed = request.args.get("seed", default=42, type=int)
    return jsonify(auditar_muestra(n=n, seed=seed).to_dict(orient="records"))

@app.route("/api/confiabilidad")
def api_confiabilidad():
    return jsonify(ficha_confiabilidad())

@app.route("/api/accesibilidad")
def api_accesibilidad():
    return _explicado(ficha_accesibilidad())

@app.route("/api/cruces/funcionario_proveedor")
def api_cruce_funcionario_proveedor():
    cruce = cruce_funcionario_proveedor()
    return jsonify({
        "cobertura": resumen_cobertura(),
        "coincidencias": cruce.to_dict(orient="records") if not cruce.empty else [],
    })

# Cada dia de ventana es un request HTTP al servicio comprar. (un snapshot por
# dia, en serie): sin tope, ?dias=100000 recorria todo el historico.
MAXIMO_DIAS = 90
MAXIMO_VENTANA_LLAMADO_EXTRA = 120


def _entero_acotado(nombre: str, default: int, maximo: int) -> int:
    return max(0, min(request.args.get(nombre, default=default, type=int), maximo))


def _ventanas() -> dict:
    # el cruce es sensible a la ventana (el llamado es siempre anterior a la
    # adjudicacion), ver docstring de indicadores/llamado_publicado.py
    return {"dias": _entero_acotado("dias", 30, MAXIMO_DIAS),
            "ventana_llamado_extra": _entero_acotado("ventana_llamado_extra", 60, MAXIMO_VENTANA_LLAMADO_EXTRA)}


@app.route("/api/red_flags/llamado_publicado")
def api_llamado_publicado():
    return jsonify(tabla_llamado_publicado(**_ventanas()).to_dict(orient="records"))

@app.route("/api/red_flags/llamado_publicado/organismo")
def api_llamado_publicado_organismo():
    return jsonify(resumen_llamado_publicado_por_organismo(**_ventanas()).to_dict(orient="records"))

@app.route("/api/ejecucion")
def api_ejecucion():
    dias = _entero_acotado("dias", 30, MAXIMO_DIAS)
    return jsonify(tabla_ejecucion(dias=dias).to_dict(orient="records"))

@app.route("/api/ejecucion/organismo")
def api_ejecucion_organismo():
    dias = _entero_acotado("dias", 30, MAXIMO_DIAS)
    return jsonify(resumen_ejecucion_por_organismo(dias=dias).to_dict(orient="records"))

def _registros(df: pd.DataFrame) -> list:
    """Fechas como ISO (el proveedor JSON de Flask las escribiria en formato HTTP)."""
    df = df.copy()
    for c in df.select_dtypes(include="datetime").columns:
        df[c] = df[c].dt.strftime("%Y-%m-%dT%H:%M")
    return df.to_dict(orient="records")


def _explicado(dato):
    """JSON con las explicaciones en ingles si se pide ?lang=en."""
    return jsonify(traducir(dato) if request.args.get("lang") == "en" else dato)


def _sin_sigla_nan(dato):
    """Los documentos ya publicados en la base todavia dicen "(NaN)"."""
    if isinstance(dato, dict):
        return {k: _sin_sigla_nan(v) for k, v in dato.items()}
    if isinstance(dato, list):
        return [_sin_sigla_nan(v) for v in dato]
    return dato.replace(" (NaN)", "") if isinstance(dato, str) else dato


def _limite(default: int, maximo: int = 5000) -> int:
    """limit del query string acotado a [0, maximo]: head(-n) devuelve todas
    las filas MENOS las ultimas n, asi que un limit negativo devolvia casi todo."""
    return max(0, min(request.args.get("limit", default=default, type=int), maximo))


def _filtrar_ejercicio(df: pd.DataFrame) -> pd.DataFrame:
    ejercicio = request.args.get("ejercicio")
    return df[df["ejercicio"] == ejercicio] if ejercicio else df


# --- COMPR.AR: base de datos o calculo en memoria ------------------------------
# Con DATABASE_URL, /api/onc/* lee lo que publico tareas/publicar_onc.py
# (almacen/onc.py): arranque inmediato y poca memoria, como en Railway. Sin
# DATABASE_URL, calcula en memoria como antes (desarrollo local, tests).

_motor = {}


def _base():
    """Engine de la base, o None si no hay DATABASE_URL (se crea una vez)."""
    url = almacen.url_base()
    if not url:
        return None
    if _motor.get("url") != url:
        _motor.update(url=url, engine=almacen.motor(url))
    return _motor["engine"]


class _SinPublicar(Exception):
    pass


@app.errorhandler(_SinPublicar)
def _sin_publicar(_):
    return jsonify({"error": "los indicadores de COMPR.AR todavia no se publicaron en la base "
                             "(correr python -m tareas.publicar_onc)"}), 503


def _documento(clave: str, calcular):
    base = _base()
    if base is None:
        return calcular(onc_integridad.obtener_resultado())
    doc = almacen.leer_documento(base, clave)
    if doc is None:
        raise _SinPublicar()
    return doc


def _tabla(df: pd.DataFrame, base) -> pd.DataFrame:
    if base is not None and df.empty and not almacen.publicado(base):
        raise _SinPublicar()
    return df


@app.route("/api/onc/metodologia")
def api_onc_metodologia():
    return _explicado(_documento("metodologia", onc_integridad.metodologia))


@app.route("/api/onc/procesos")
def api_onc_procesos():
    # 130k procesos: siempre paginado, los de menor indice primero.
    ejercicio, saf = request.args.get("ejercicio"), request.args.get("saf")
    # un indice armado con 1-2 indicadores es fragil para encabezar el ranking
    minimo = request.args.get("minimo_indicadores", default=3, type=int)
    limite = _limite(200)
    base = _base()
    if base is not None:
        return jsonify(_registros(_tabla(almacen.leer_procesos(base, ejercicio, saf, minimo, limite), base)))
    procesos = _filtrar_ejercicio(onc_integridad.obtener_resultado()["procesos"])
    if saf:
        procesos = procesos[procesos["nro_saf"] == saf]
    procesos = procesos[procesos["indicadores_disponibles"] >= minimo]
    # empates por numero de proceso: el mismo orden que la consulta a la base
    orden = procesos.sort_values(["indice_integridad", "numero_procedimiento"], na_position="last", kind="stable")
    return jsonify(_registros(orden.head(limite)))


@app.route("/api/onc/organismos")
def api_onc_organismos():
    minimo = request.args.get("minimo_procesos", default=30, type=int)
    base = _base()
    if base is not None:
        return jsonify(_registros(_tabla(almacen.leer_organismos(base, request.args.get("ejercicio"), minimo), base)))
    procesos = _filtrar_ejercicio(onc_integridad.obtener_resultado()["procesos"])
    return jsonify(_registros(onc_integridad.resumen_por_organismo(procesos, minimo_procesos=minimo)))


@app.route("/api/onc/proveedores")
def api_onc_proveedores():
    limite = _limite(100)
    base = _base()
    if base is not None:
        return jsonify(_registros(_tabla(almacen.leer_proveedores(base, limite), base)))
    prov = onc_integridad.obtener_resultado()["proveedores"]
    orden = prov.sort_values(["ind_mercados_distintos", "rubros_por_proceso", "cuit"], ascending=[True, False, True],
                             na_position="last", kind="stable")
    return jsonify(_registros(orden.head(limite)))


@app.route("/api/onc/resumen")
def api_onc_resumen():
    # portada del sitio: totales, evolucion por ejercicio, distribucion del indice
    return jsonify(_documento("resumen", lambda r: onc_integridad.resumen_general(r["procesos"])))


@app.route("/api/onc/calidad")
def api_onc_calidad():
    # D2.2 5.2.3 / Apendice 2: faltantes, duplicados, contradicciones, formatos, atipicos
    return _explicado(_sin_sigla_nan(_documento("calidad", lambda r: r["calidad_datos"])))


@app.route("/api/onc/validacion")
def api_onc_validacion():
    # D2.2 6.4 / 6.7: correlacion entre indicadores y poder de discriminacion
    return _explicado(_documento("validacion", lambda r: r["validacion"]))


@app.route("/api/onc/benford")
def api_onc_benford():
    # detalle por unidad compradora: chi-cuadrado, MAD y conformidad de Nigrini
    base = _base()
    if base is not None:
        return jsonify(_registros(_tabla(almacen.leer_benford(base), base)))
    return jsonify(_registros(onc_integridad.obtener_resultado()["benford_compradores"]))


@app.route("/api/onc/red")
def api_onc_red():
    # grafo organismo (SAF) - proveedor: de un SAF (?saf=), de un proveedor
    # (?cuit=) o, sin filtro, las aristas de mayor monto. {nodos, aristas}
    saf, cuit = request.args.get("saf"), request.args.get("cuit")
    limite = request.args.get("limit", default=20, type=int)
    base = _base()
    if base is not None:
        aristas = almacen.leer_red(base, saf, cuit, limite)
        if aristas.empty and not almacen.publicado(base):
            raise _SinPublicar()
    else:
        aristas = onc_integridad.aristas_red(onc_integridad.obtener_resultado()["red"], saf, cuit, limite)
    return jsonify(onc_integridad.grafo_red(aristas))


@app.route("/api/onc/red/ejemplos")
def api_onc_red_ejemplos():
    return jsonify(agregar_ingles(
        _documento("red_ejemplos", lambda r: onc_integridad.ejemplos_red(r["red"], r["procesos"]))))


@app.route("/api/onc/publicacion")
def api_onc_publicacion():
    # cuando se publico lo que sirve la base (null si se calcula en memoria)
    base = _base()
    return jsonify(almacen.leer_documento(base, "publicacion") if base is not None else None)


if __name__ == "__main__":
    # debug apagado por defecto: el debugger de Werkzeug permite ejecutar
    # codigo arbitrario desde el navegador si el puerto queda expuesto.
    # Para desarrollo local: FLASK_DEBUG=1 en .env.
    app.run(debug=os.getenv("FLASK_DEBUG") == "1", port=5012)