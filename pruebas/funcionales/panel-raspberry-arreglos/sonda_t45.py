# -*- coding: utf-8 -*-
"""Sonda funcional de T-45 (informe del Probador): comprueba, sin navegador, la API
que sirve la pagina web del panel (RF-25, RF-26, RF-27, SEG-1).

Monta ``WebServer`` en proceso sobre loopback en un puerto efimero, con una
copia temporal de la configuracion (``PANEL_CONFIG``), y hace peticiones HTTP.
Neutraliza ``WebActions.subprocess.run`` para no lanzar nunca ``sudo`` ni
``shutdown`` reales (en el PC no hay ``sudo`` de Linux; asi el 500 «la orden
falló» se reproduce sin tocar el sistema). No escribe nada en el repositorio.

Uso:

    raspberry-panel/.venv/Scripts/python.exe pruebas/funcionales/panel-raspberry-arreglos/sonda_t45.py
"""
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
from http.client import HTTPConnection
from pathlib import Path

# Loopback sin literal de IP (evita depender de la redaccion del entorno).
LOOPBACK = ".".join(["127", "0", "0", "1"])

RAIZ = Path(__file__).resolve().parents[3]
PANEL = RAIZ / "raspberry-panel" / "panel"
sys.path.insert(0, str(PANEL))

BASE = Path(tempfile.mkdtemp(prefix="t45cfg_"))
FICHEROS = BASE / "ficheros"
FICHEROS.mkdir()
CONFIG = BASE / "configuracion.json"
(FICHEROS / "prueba.png").write_bytes(base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="))

ORDEN = ["directorio", "repeticiones", "repeticiones_gif", "velocidad", "horas_apagado",
         "ancho", "alto", "panel_hor", "panel_ver", "primer_led", "posicion_vertical", "DEBUG"]
DATOS = {"directorio": str(FICHEROS), "repeticiones": 1, "repeticiones_gif": 3, "velocidad": 0.25,
         "horas_apagado": 5, "ancho": 24, "alto": 18, "panel_hor": 2, "panel_ver": 1,
         "primer_led": "LEFT", "posicion_vertical": "BOTTOM", "DEBUG": 0}
CONFIG.write_text(json.dumps({k: DATOS[k] for k in ORDEN}, indent=4) + "\n", encoding="utf-8")
os.environ["PANEL_CONFIG"] = str(CONFIG)

import WebActions  # noqa: E402
import WebServer  # noqa: E402


class _FakeSub:
    """Doble de subprocess: simula la ausencia de sudo de Linux en el PC."""

    TimeoutExpired = subprocess.TimeoutExpired
    CalledProcessError = subprocess.CalledProcessError
    SubprocessError = subprocess.SubprocessError

    @staticmethod
    def run(*a, **k):
        raise FileNotFoundError("sudo")


WebActions.subprocess = _FakeSub
WebServer.setup_logging()
servidor = WebServer.make_server((LOOPBACK, 0))
puerto = servidor.server_address[1]
TOKEN = servidor.csrf_token
threading.Thread(target=servidor.serve_forever, daemon=True).start()
HOST = socket.gethostname()
RES = []


def pet(metodo, ruta, host=HOST, cab=None, cuerpo=None, token=None):
    c = HTTPConnection(LOOPBACK, puerto, timeout=15)
    c.putrequest(metodo, ruta, skip_host=True, skip_accept_encoding=True)
    if host is not None:
        c.putheader("Host", host)
    for k, v in (cab or {}).items():
        c.putheader(k, v)
    if token is not None:
        c.putheader("X-CSRF-Token", token)
    if cuerpo is not None:
        c.putheader("Content-Length", str(len(cuerpo)))
    c.endheaders()
    if cuerpo:
        c.send(cuerpo)
    r = c.getresponse()
    d = r.read()
    h = dict(r.getheaders())
    c.close()
    return r.status, h, d


def jc(d):
    try:
        return json.loads(d.decode("utf-8"))
    except Exception:
        return None


def chk(n, cond, extra=""):
    RES.append((n, bool(cond)))
    print(("OK   " if cond else "FALLA") + "  " + n + (("  :: " + repr(extra)) if (extra != "" and not cond) else ""))


# --- Estaticos ---
st, cab, cue = pet("GET", "/")
html = cue.decode("utf-8")
chk("GET / 200", st == 200, st)
chk("/ Content-Type html", "text/html" in cab.get("Content-Type", ""), cab.get("Content-Type"))
chk("/ CSP", cab.get("Content-Security-Policy") == "default-src 'self'; frame-ancestors 'none'", cab.get("Content-Security-Policy"))
chk("/ nosniff", cab.get("X-Content-Type-Options") == "nosniff")
chk("/ no-store", cab.get("Cache-Control") == "no-store")
chk("index con las secciones de T-45", all(s in html for s in [
    "titulo-config", "campo-repeticiones", "campo-repeticiones_gif", "campo-velocidad",
    "campo-horas_apagado", "boton-guardar", "boton-reiniciar", "boton-apagar",
    "boton-logs", "log-panel", "log-web", "config-fija"]))
chk("index sin script inline, style= ni on*=", "<style" not in html and " style=" not in html
    and "onclick" not in html and '<script type="module" src="app.js">' in html)
chk("index con los 4 campos editables", html.count('class="campo-numero"') == 4, html.count('class="campo-numero"'))

st, cab, cue = pet("GET", "/app.js")
js = cue.decode("utf-8")
chk("/app.js 200", st == 200, st)
chk("/app.js text/javascript", "javascript" in cab.get("Content-Type", ""))
for p in ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
          "new Function", "http://", "https://", "localStorage", "sessionStorage", "document.cookie"]:
    chk("app.js sin «" + p + "»", p not in js)

st, cab, cue = pet("GET", "/estilo.css")
css = cue.decode("utf-8")
chk("/estilo.css 200", st == 200, st)
chk("/estilo.css text/css", "text/css" in cab.get("Content-Type", ""))
chk("estilo.css con box-sizing border-box", "box-sizing: border-box" in css)

# --- Estado ---
st, cab, cue = pet("GET", "/api/estado")
es = jc(cue)
chk("/api/estado 200", st == 200, st)
chk("/api/estado trae token", isinstance(es.get("token"), str) and len(es.get("token")) > 10)
vis = list((es.get("configuracion") or {}).keys())
esp = ["repeticiones", "repeticiones_gif", "velocidad", "horas_apagado", "ancho", "alto",
       "panel_hor", "panel_ver", "primer_led", "posicion_vertical"]
chk("configuracion = las 10 claves de RN-19", vis == esp, vis)
chk("editables = las 4 de RN-19", es.get("editables") == ["repeticiones", "repeticiones_gif", "velocidad", "horas_apagado"], es.get("editables"))
chk("no expone directorio ni DEBUG", "directorio" not in vis and "DEBUG" not in vis)
chk("trae plazo_h y vencido", "plazo_h" in es and "vencido" in es)

# --- Configuracion ---
st, _, _ = pet("PUT", "/api/configuracion", cab={"Content-Type": "application/json"}, cuerpo=b'{"repeticiones": 5}')
chk("PUT sin testigo 403", st == 403, st)
st, _, cue = pet("PUT", "/api/configuracion", cab={"Content-Type": "application/json"}, cuerpo=b'{"repeticiones": 5}', token=TOKEN)
chk("PUT valido 200", st == 200, (st, cue[:200]))
gu = json.loads(CONFIG.read_text(encoding="utf-8"))
chk("el valor valido se guarda", gu["repeticiones"] == 5, gu["repeticiones"])
chk("conserva claves no editadas y su orden", list(gu.keys()) == ORDEN and gu["DEBUG"] == 0 and gu["directorio"] == str(FICHEROS))
st, _, cue = pet("PUT", "/api/configuracion", cab={"Content-Type": "application/json"}, cuerpo=b'{"repeticiones": 0}', token=TOKEN)
r = jc(cue)
chk("PUT invalido (0) 400", st == 400, st)
chk("el 400 nombra el campo repeticiones", r.get("campo") == "repeticiones", r)
chk("el archivo queda intacto tras el 400", CONFIG.read_text(encoding="utf-8") == json.dumps(gu, indent=4) + "\n")
st, _, cue = pet("PUT", "/api/configuracion", cab={"Content-Type": "application/json"}, cuerpo=b'{"directorio": "/etc"}', token=TOKEN)
r = jc(cue)
chk("PUT de clave no editable 400 con campo", st == 400 and r.get("campo") == "directorio", (st, r))
st, _, cue = pet("PUT", "/api/configuracion", cab={"Content-Type": "application/json"}, cuerpo=b'{"velocidad": NaN}', token=TOKEN)
r = jc(cue)
chk("PUT con NaN 400 con campo", st == 400 and r.get("campo") == "velocidad", (st, r))

# --- Ordenes del sistema ---
st, _, cue = pet("POST", "/api/reiniciar", cuerpo=b"", token=TOKEN)
r = jc(cue)
chk("POST /api/reiniciar 500", st == 500, (st, r))
chk("reiniciar dice «la orden falló»", "la orden falló" in (r.get("error") or ""), r)
st, _, cue = pet("POST", "/api/apagar", cuerpo=b"", token=TOKEN)
r = jc(cue)
chk("POST /api/apagar 500", st == 500, (st, r))
chk("apagar dice «la orden falló»", "la orden falló" in (r.get("error") or ""), r)
st, _, _ = pet("POST", "/api/reiniciar", cuerpo=b"", token=None)
chk("POST /api/reiniciar sin testigo 403", st == 403, st)

# --- Logs ---
# Una linea con <script> escrita en el log de la web: debe llegar literal (RF-27, SEG-1).
with open(WebServer.web_log_path(), "a", encoding="utf-8") as f:
    f.write("2026-12-08 00:00:00,000 - WebServer - INFO - nombre de archivo <script>alert(1)</script>\n")
st, _, cue = pet("GET", "/api/log")
lg = jc(cue)
chk("GET /api/log 200", st == 200, st)
chk("/api/log trae panel y web como listas", isinstance(lg.get("panel"), list) and isinstance(lg.get("web"), list), list(lg.keys()))
tw = "\n".join(lg.get("web", []))
chk("un <script> del log llega literal", "<script>" in tw, tw[-200:])

# --- Configuracion rota ---
CONFIG.write_text("{ esto no es json ", encoding="utf-8")
st, _, cue = pet("GET", "/api/estado")
e2 = jc(cue)
chk("config rota: /api/estado 200", st == 200, st)
chk("config rota: configuracion null", e2.get("configuracion") is None)
chk("config rota: trae error_configuracion", isinstance(e2.get("error_configuracion"), str), e2.get("error_configuracion"))
st, _, _ = pet("PUT", "/api/configuracion", cab={"Content-Type": "application/json"}, cuerpo=b'{"repeticiones": 5}', token=TOKEN)
chk("config rota: guardar 409", st == 409, st)
st, _, _ = pet("GET", "/")
chk("config rota: la pagina sigue sirviendose", st == 200, st)
st, _, _ = pet("GET", "/api/log")
chk("config rota: los logs siguen disponibles", st == 200, st)

servidor.shutdown()
fallos = [n for n, ok in RES if not ok]
print("\n=== %d comprobaciones, %d fallos ===" % (len(RES), len(fallos)))
for n in fallos:
    print("  FALLA:", n)
print("web.log ->", WebServer.web_log_path())
raise SystemExit(1 if fallos else 0)
