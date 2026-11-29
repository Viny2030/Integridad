from flask import Flask, jsonify
from indicadores.perfiles import perfil_por_organismo, perfil_por_proveedor
from indicadores.calidad_datos import auditar_calidad

app = Flask(__name__)

@app.route("/")
def home():
    return "integridad. - Fase 0 activa"

@app.route("/api/perfiles/organismo")
def api_perfil_organismo():
    return jsonify(perfil_por_organismo().to_dict(orient="records"))

@app.route("/api/perfiles/proveedor")
def api_perfil_proveedor():
    return jsonify(perfil_por_proveedor().to_dict(orient="records"))

@app.route("/api/calidad")
def api_calidad():
    return jsonify(auditar_calidad().to_dict(orient="records"))

from indicadores.red_flags import resumen_por_organismo

@app.route("/api/red_flags/organismo")
def api_red_flags_organismo():
    return jsonify(resumen_por_organismo().to_dict(orient="records"))

if __name__ == "__main__":
    app.run(debug=True, port=5012)