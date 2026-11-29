from flask import Flask, jsonify

from fuentes.contratos_api import obtener_contratos
from fuentes.normalizar import reporte_fusiones
from indicadores.perfiles import perfil_por_organismo, perfil_por_proveedor
from indicadores.calidad_datos import auditar_calidad
from indicadores.red_flags import resumen_por_organismo
from indicadores.validacion import detectar_colinealidad
from indicadores.benford import analizar_benford
from indicadores.concentracion import concentracion_por_organismo

app = Flask(__name__)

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

if __name__ == "__main__":
    app.run(debug=True, port=5012)