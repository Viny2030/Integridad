import math
import os

import pandas as pd
from flask import Flask, jsonify, request
from flask.json.provider import DefaultJSONProvider

from fuentes.contratos_api import obtener_contratos
from fuentes.normalizar import reporte_fusiones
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
from indicadores.ejecucion import tabla_ejecucion, resumen_ejecucion_por_organismo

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

@app.route("/")
def home():
    return "integridad. - Fase 1 activa"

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

@app.route("/api/auditoria/fuente")
def api_auditoria_fuente():
    # Lento: una descarga HTTP a BORA por cada fila de la muestra. n y seed
    # son parametrizables por query string para no hardcodear una muestra fija.
    n = request.args.get("n", default=15, type=int)
    seed = request.args.get("seed", default=42, type=int)
    return jsonify(auditar_muestra(n=n, seed=seed).to_dict(orient="records"))

@app.route("/api/confiabilidad")
def api_confiabilidad():
    return jsonify(ficha_confiabilidad())

@app.route("/api/accesibilidad")
def api_accesibilidad():
    return jsonify(ficha_accesibilidad())

@app.route("/api/red_flags/llamado_publicado")
def api_llamado_publicado():
    # dias/ventana_llamado_extra parametrizables: el cruce es sensible a la
    # ventana (el llamado es siempre anterior a la adjudicacion), ver docstring
    # de indicadores/llamado_publicado.py.
    dias = request.args.get("dias", default=30, type=int)
    ventana_llamado_extra = request.args.get("ventana_llamado_extra", default=60, type=int)
    tabla = tabla_llamado_publicado(dias=dias, ventana_llamado_extra=ventana_llamado_extra)
    return jsonify(tabla.to_dict(orient="records"))

@app.route("/api/red_flags/llamado_publicado/organismo")
def api_llamado_publicado_organismo():
    dias = request.args.get("dias", default=30, type=int)
    ventana_llamado_extra = request.args.get("ventana_llamado_extra", default=60, type=int)
    resumen = resumen_llamado_publicado_por_organismo(dias=dias, ventana_llamado_extra=ventana_llamado_extra)
    return jsonify(resumen.to_dict(orient="records"))

@app.route("/api/ejecucion")
def api_ejecucion():
    dias = request.args.get("dias", default=30, type=int)
    return jsonify(tabla_ejecucion(dias=dias).to_dict(orient="records"))

@app.route("/api/ejecucion/organismo")
def api_ejecucion_organismo():
    dias = request.args.get("dias", default=30, type=int)
    return jsonify(resumen_ejecucion_por_organismo(dias=dias).to_dict(orient="records"))

if __name__ == "__main__":
    # debug apagado por defecto: el debugger de Werkzeug permite ejecutar
    # codigo arbitrario desde el navegador si el puerto queda expuesto.
    # Para desarrollo local: FLASK_DEBUG=1 en .env.
    app.run(debug=os.getenv("FLASK_DEBUG") == "1", port=5012)