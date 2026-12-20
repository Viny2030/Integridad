"""
fuentes/comprar_ofertas.py
Cantidad de ofertas por proceso, leida de la pagina de detalle de COMPR.AR
(VistaPreviaPliegoCiudadano). El CSV abierto de la ONC (fuentes/onc_comprar.py)
no la trae; la pagina si: "Proveedores participantes" y "Ofertas confirmadas".

La pagina no tiene una URL estable por numero de proceso: hay que buscarlo en
BuscarAvanzado.aspx y seguir el link del resultado (dos POST de ASP.NET). Se
consulta de a un proceso, con pausa, y cada HTML queda en data/raw/ofertas/
(ignorado por git) para no volver a pedirlo.

Distingue tres casos que no hay que mezclar:
  ofertas_confirmadas = 0      la pagina lo dice: nadie oferto
  ofertas_confirmadas = None   la pagina no muestra el dato
  estado != "ok"               no se pudo llegar a la pagina
"""
import gzip
import os
import re
import time

import requests
import urllib3
from bs4 import BeautifulSoup

BASE = "https://comprar.gob.ar"
URL_BUSCADOR = f"{BASE}/BuscarAvanzado.aspx"
DIR_RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw", "ofertas")
PAUSA_SEGUNDOS = float(os.getenv("COMPRAR_PAUSA_SEGUNDOS", "1.5"))
REINTENTOS = 3

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
_HEADERS = {"User-Agent": _UA, "Accept-Language": "es-AR,es;q=0.9"}
_HEADERS_AJAX = dict(_HEADERS, **{
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "X-Requested-With": "XMLHttpRequest", "X-MicrosoftAjax": "Delta=true",
    "Cache-Control": "no-cache", "Referer": URL_BUSCADOR, "Origin": BASE,
})
_DXSCRIPT = "1_103,1_105,2_13,2_12,2_7,1_96,1_100,1_83,2_6"
_OCULTOS = ("__VIEWSTATE", "__EVENTVALIDATION", "__VIEWSTATEGENERATOR")


class ErrorComprar(RuntimeError):
    """COMPR.AR respondio con error de servidor en todos los intentos."""


# ── Lectura de la pagina ─────────────────────────────────────────────────────
def _entero_por_id(soup, sufijo: str):
    el = soup.find(id=re.compile(re.escape(sufijo) + "$"))
    texto = el.get_text(strip=True) if el else ""
    return int(texto) if texto.isdigit() else None


def _requisitos(soup) -> str:
    """Texto de "Requisitos minimos de participacion" (I, II y III)."""
    lineas = [x.strip() for x in soup.get_text("\n").split("\n") if x.strip()]
    try:
        ini = lineas.index("Requisitos mínimos de participación") + 1
    except ValueError:
        return ""
    fin = next((i for i in range(ini, len(lineas)) if lineas[i] == "Cláusulas particulares"), len(lineas))
    ruido = {"Nº de requisito", "Descripción", "Tipo de documento", "Requiere adjuntar documentación electrónica"}
    return "\n".join(x for x in lineas[ini:fin]
                     if x not in ruido and not x.isdigit() and not re.match(r"^I{1,3}\. Requisitos", x))


def parsear(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    for x in soup(["script", "style"]):
        x.extract()
    texto = soup.get_text("\n", strip=True)
    m = re.search(r"Información básica del proceso\s*\nNº de proceso\s*\n(\S+)", texto)
    return {
        "numero_procedimiento": m.group(1) if m else None,
        "participantes": _entero_por_id(soup, "UC_OfertasProceso_lblOfertasPresentadas"),
        "ofertas_confirmadas": _entero_por_id(soup, "UC_OfertasProceso_lblOfertasConfirmadas"),
        "requisitos": _requisitos(soup),
    }


# ── Busqueda ─────────────────────────────────────────────────────────────────
def nueva_sesion():
    """(session, campos ocultos del formulario). verify=False: el servidor no
    envia el certificado intermedio; solo se leen datos publicos."""
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    s = requests.Session()
    s.verify = False
    for intento in range(1, REINTENTOS + 1):
        r = s.get(URL_BUSCADOR, headers=_HEADERS, timeout=40)
        soup = BeautifulSoup(r.text, "html.parser")
        vs = {c: (soup.find("input", {"id": c}) or {}).get("value", "") for c in _OCULTOS}
        if r.status_code == 200 and vs["__VIEWSTATE"]:
            ids = re.findall(r'id="dxis_\d+"\s+src="/DXR\.axd\?r=([\d_]+)"', r.text)
            vs["DXScript"] = ",".join(ids) or _DXSCRIPT
            return s, vs
        time.sleep(6 * intento)
    raise ErrorComprar(f"BuscarAvanzado respondio {r.status_code} sin __VIEWSTATE")


def _formulario(vs: dict, numero: str, evento: str) -> dict:
    cph = "ctl00$CPH1$"
    p = {"DXScript": vs["DXScript"], "__EVENTTARGET": evento, "__EVENTARGUMENT": "", "__LASTFOCUS": "",
         "__VIEWSTATE": vs["__VIEWSTATE"], "__VIEWSTATEGENERATOR": vs["__VIEWSTATEGENERATOR"],
         "ctl00$ScriptManager1": f"ctl00$ScriptManager1|{evento}",
         cph + "txtNumeroProceso": numero, cph + "txtExpediente": "", cph + "txtNombrePliego": "",
         cph + "devCbPnlNombreProveedor$txtNombreProveedor": "",
         cph + "ddlResultadoOrdenadoPor": "PLI.Pliego.NumeroPliego",
         cph + "hidEstadoListaPliegos": "NOREPORTEEXCEL", cph + "hdnFldIdProveedorSeleccionado": "",
         cph + "devCbPnlPopupListarProveedor$txtPopupNombreProveedor": "",
         cph + "devCbPnlPopupListarProveedor$txtPopupCuitProveedor": ""}
    for campo in ("ddlJurisdicion", "ddlUnidadEjecutora", "ddlTipoProceso", "ddlEstadoProceso",
                  "ddlRubro", "ddlTipoOperacion"):
        p[cph + campo] = "-2"  # todos
    for campo in ("txtUsername$txtTextBox", "txtMail$txtTextBox", "txtMail2$txtTextBox"):
        p["ctl00$CtrlMenuPortal$logIn$" + campo] = ""
    for popup in ("devPopupListarProveedorWS", "devPopupVistaPreviaProcesoCompraCiudadanoWS",
                  "devPopupVistaPreviaPliegoWS"):
        p["ctl00_CPH1_" + popup] = "0:0:-1:0:0:0:0:0:"
    for lado in ("Desde", "Hasta"):  # sin rango de fechas: con rango responde 0|error|500||
        p[f"ctl00_CPH1_devDteEdtFechaApertura{lado}_Raw"] = "N"
        p[f"ctl00_CPH1_devDteEdtFechaApertura{lado}_DDDWS"] = "0:0:-1:0:0:0:0:0:"
        p[f"ctl00_CPH1_devDteEdtFechaApertura{lado}_DDD_C_FNPWS"] = "0:0:-1:0:0:0:0:0:"
        p[f"ctl00$CPH1$devDteEdtFechaApertura{lado}"] = ""
        p[f"ctl00$CPH1$devDteEdtFechaApertura{lado}$DDD$C"] = ""
    if vs.get("__EVENTVALIDATION"):
        p["__EVENTVALIDATION"] = vs["__EVENTVALIDATION"]
    return p


def _hay_error(r) -> bool:
    return r.status_code == 429 or r.status_code >= 500 or bool(re.match(r"\d+\|error\|\d+\|", r.text or ""))


def _control_del_resultado(html_delta: str, numero: str):
    """Control del link cuyo texto es EXACTAMENTE el numero pedido: la busqueda
    puede traer otros y no hay que leer las ofertas de un proceso ajeno."""
    for m in re.finditer(r'id="ctl00_CPH1_GridListaPliegos_(ctl\d+)_lnkNumeroProceso"[^>]*>([^<]+)<', html_delta):
        if m.group(2).strip() == numero:
            return m.group(1)
    return None


def bajar_html(sesion, vs: dict, numero: str):
    """HTML del detalle, o None si el buscador no devuelve ese numero."""
    for intento in range(1, REINTENTOS + 1):
        try:
            boton = "ctl00$CPH1$btnListarPliegoNumero"
            r = sesion.post(URL_BUSCADOR, data=dict(_formulario(vs, numero, boton), __ASYNCPOST="true"),
                            headers=_HEADERS_AJAX, timeout=60)
            if not _hay_error(r):
                for campo in _OCULTOS:
                    m = re.search(rf"\d+\|hiddenField\|{campo}\|(.*?)\|", r.text)
                    if m:
                        vs[campo] = m.group(1)
                ctl = _control_del_resultado(r.text, numero)
                if not ctl:
                    return None
                time.sleep(0.5)
                link = f"ctl00$CPH1$GridListaPliegos${ctl}$lnkNumeroProceso"
                r = sesion.post(URL_BUSCADOR, data=_formulario(vs, numero, link), headers=_HEADERS, timeout=60)
                if not _hay_error(r) and "VistaPreviaPliegoCiudadano" in r.url:
                    return r.text
        except requests.RequestException:
            pass
        time.sleep(6 * intento)
        nueva, campos = nueva_sesion()  # el __VIEWSTATE viejo puede ser la causa
        sesion.cookies = nueva.cookies
        vs.update(campos)
    raise ErrorComprar(numero)


def _ruta(numero: str) -> str:
    return os.path.join(DIR_RAW, re.sub(r"[^\w-]", "_", numero) + ".html.gz")


def leer_ofertas(numeros, avisar=print) -> list:
    """Un dict por numero: estado ok / no_encontrado / error / otro_proceso, y lo leido."""
    os.makedirs(DIR_RAW, exist_ok=True)
    sesion = vs = None
    filas = []
    for i, numero in enumerate(numeros, 1):
        fila = {"numero_procedimiento": numero, "estado": "ok", "participantes": None,
                "ofertas_confirmadas": None, "requisitos": ""}
        html = None
        if os.path.exists(_ruta(numero)):
            with gzip.open(_ruta(numero), "rt", encoding="utf-8") as f:
                html = f.read()
        else:
            try:
                if sesion is None:
                    sesion, vs = nueva_sesion()
                html = bajar_html(sesion, vs, numero)
                fila["estado"] = "ok" if html else "no_encontrado"
            except (ErrorComprar, requests.RequestException) as e:
                fila["estado"] = "error"
                avisar(f"{numero}: {type(e).__name__}: {e}")
            if html:
                with gzip.open(_ruta(numero), "wt", encoding="utf-8") as f:
                    f.write(html)
            time.sleep(PAUSA_SEGUNDOS)
        if html:
            leido = parsear(html)
            if leido["numero_procedimiento"] == numero:
                fila.update(leido)
            else:
                fila["estado"] = "otro_proceso"
        filas.append(fila)
        avisar(f"[{i}] {numero}: {fila['estado']} participantes={fila['participantes']} "
               f"confirmadas={fila['ofertas_confirmadas']}")
    return filas
