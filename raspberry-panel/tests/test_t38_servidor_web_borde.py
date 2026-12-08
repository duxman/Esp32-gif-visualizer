# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 14:23 +01:00
# Función: pruebas unitarias de T-38 (RF-22, SEG-1 a SEG-5, SEG-7, SEG-8, SEG-10, SEG-11): el borde de seguridad de la web local (WebServer.py).
"""Pruebas de T-38 (DA-20): servidor web con la biblioteca estándar y su borde de seguridad.

Esperado (ficha de T-38, DA-20, RN-20, SEG-1..SEG-11 del análisis): ``python3 WebServer.py``
escucha en 0.0.0.0:8080 (solo IPv4). Cada petición pasa, antes de enrutarse, por (1) IP del
cliente en loopback o red privada o de enlace local (si no, 403), (2) ``Host`` igual a la IP
local de la conexión, al nombre del equipo o a ``<nombre>.local`` (si no, 403), (3) en todo
método distinto de GET, ``Origin`` (si viene) igual a ``http://<Host>`` y ``X-CSRF-Token``
igual al testigo del proceso (si no, 403 sin efecto), (4) cuerpo solo con ``Content-Length``
(falta: 411; más de 6 MB: 413 sin leerlo), (5) solo las rutas conocidas (si no, 404), (6) toda
respuesta, también las 400, 414 y 501 de ``http.server``, lleva CSP, ``nosniff`` y
``no-store``, (7) un error interno da 500 genérico sin traza ni rutas y la traza va a
``web.log``. ``web.log`` va en la carpeta de ``config_path()`` (sin PANEL_CONFIG, junto a
``WebServer.py``), con formato, nivel y rotación de ``LOGGING_CONFIG``; nada va a
``animation_panel.log``. Los valores externos se registran con ``%r``.

CONTRATO QUE ESTAS PRUEBAS FIJAN (la arquitectura no da los nombres; hay que anotarlo en la
ficha de T-38, «Notas», antes de implementar):

* ``WebServer.WEB_HOST`` = "0.0.0.0" y ``WebServer.WEB_PORT`` = 8080.
* ``WebServer.make_server(direccion=(WEB_HOST, WEB_PORT))`` devuelve el ``ThreadingHTTPServer``
  sin arrancarlo, con el atributo ``csrf_token`` (``secrets.token_urlsafe(32)``).
* ``WebServer.build_logging_config()`` devuelve el diccionario de ``dictConfig`` de la web y
  ``WebServer.setup_logging()`` lo aplica; ``WebServer.web_log_path()`` da la ruta de ``web.log``.
* ``WebServer.main()`` llama a ``setup_logging()``, ``make_server((WEB_HOST, WEB_PORT))`` y
  ``serve_forever()``, por ese nombre de módulo (se puede sustituir ``make_server``).
* La IP del cliente sale de ``self.client_address[0]`` del manejador; el testigo se compara
  con ``hmac.compare_digest`` a través del módulo ``hmac``.
* Los estáticos salen de la carpeta ``web/`` junto a ``WebServer.py``.

Seguridad de las pruebas: solo se escucha en 127.0.0.1 con puerto efímero; no hay ``sudo``, ni
apagado, ni reinicio. El código se copia a una carpeta temporal (la «copia de panel/» de la
ficha) con sus propios ``web/`` y ``web.log``; no se toca ``animation_panel.log`` real.
"""
import ast
import hmac
import inspect
import logging
import logging.handlers
import os
import random
import re
import shutil
import socket
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ_PANEL = Path(__file__).resolve().parents[1]
CODIGO = RAIZ_PANEL / "panel"

CSP = "default-src 'self'; frame-ancestors 'none'"
LIMITE = 6 * 1024 * 1024
FORMATO_LINEA = re.compile(
    r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} - [^ ]+ - (DEBUG|INFO|WARNING|ERROR|CRITICAL) - ")
ESTATICOS = {
    "index.html": b"<!doctype html><html><body>pagina de prueba</body></html>\n",
    "app.js": b"console.log('prueba');\n",
    "estilo.css": b"body { margin: 0; }\n",
}
RUTA_ESTATICO = {"/": "index.html", "/app.js": "app.js", "/estilo.css": "estilo.css"}
NOMBRE_EQUIPO = socket.gethostname()


# --------------------------------------------------------------------------- utilidades


class Respuesta:
    """Respuesta cruda: estado, cabeceras (claves en minúscula) y cuerpo."""

    def __init__(self, crudo):
        cabeza, _, self.cuerpo = crudo.partition(b"\r\n\r\n")
        lineas = cabeza.decode("latin-1").split("\r\n")
        partes = lineas[0].split(" ", 2)
        self.estado = int(partes[1])
        self.cab = {}
        for linea in lineas[1:]:
            nombre, _, valor = linea.partition(":")
            self.cab[nombre.strip().lower()] = valor.strip()

    @property
    def texto(self):
        return self.cuerpo.decode("utf-8", errors="replace")


def pedir(puerto, crudo, espera=5.0):
    """Envía bytes crudos y devuelve la Respuesta (o None si el servidor cierra sin responder)."""
    with socket.create_connection(("127.0.0.1", puerto), timeout=espera) as s:
        try:
            s.sendall(crudo)
            s.shutdown(socket.SHUT_WR)
        except OSError:
            pass  # el servidor ya respondió y cerró sin leer todo (p. ej. 413 o 414)
        datos = b""
        try:
            while True:
                bloque = s.recv(65536)
                if not bloque:
                    break
                datos += bloque
        except socket.timeout:
            raise AssertionError("R4: el servidor no respondió en %s s" % espera)
        except ConnectionResetError:
            pass
    return Respuesta(datos) if datos.startswith(b"HTTP/") else None


def peticion(metodo="GET", ruta="/", host="127.0.0.1", cab=None, cuerpo=b"", longitud="auto",
             version="HTTP/1.1"):
    """Construye una petición cruda. ``host=None`` omite Host; un valor None en ``cab`` omite la cabecera."""
    lineas = ["%s %s %s" % (metodo, ruta, version)]
    if host is not None:
        lineas.append("Host: %s" % host)
    for nombre, valor in (cab or {}).items():
        if valor is not None:
            lineas.append("%s: %s" % (nombre, valor))
    if longitud == "auto":
        longitud = len(cuerpo) if cuerpo else None
    if longitud is not None:
        lineas.append("Content-Length: %s" % longitud)
    lineas.append("Connection: close")
    return ("\r\n".join(lineas) + "\r\n\r\n").encode("latin-1") + cuerpo


def comprobar_cabeceras(r, donde=""):
    assert r is not None, "sin respuesta %s" % donde
    assert r.cab.get("content-security-policy") == CSP, "CSP %s: %r" % (donde, r.cab)
    assert r.cab.get("x-content-type-options") == "nosniff", "nosniff %s: %r" % (donde, r.cab)
    assert r.cab.get("cache-control") == "no-store", "no-store %s: %r" % (donde, r.cab)


def suplantar_ip(servidor, ip):
    """Hace que el manejador vea ``ip`` como IP del cliente (la conexión real sigue siendo loopback)."""
    original = servidor.get_request

    def get_request():
        conexion, direccion = original()
        return conexion, (ip,) + tuple(direccion[1:])

    servidor.get_request = get_request


# --------------------------------------------------------------------------- fixtures


@pytest.fixture
def entorno(tmp_path_factory, monkeypatch):
    """Copia de panel/ con su web/ de prueba, carpeta de datos y PANEL_CONFIG apuntando a ella."""
    origen = CODIGO / "WebServer.py"
    if not origen.exists():
        pytest.fail("raspberry-panel/panel/WebServer.py no existe todavía (T-38)")
    base = tmp_path_factory.mktemp("w")
    codigo = base / "panel"
    datos = base / "datos"
    otra = base / "otra"
    for carpeta in (codigo, datos, otra, codigo / "web"):
        carpeta.mkdir()
    for fichero in CODIGO.glob("*.py"):
        shutil.copy(fichero, codigo)
    shutil.copy(CODIGO / "configuracion.json", codigo)
    shutil.copy(CODIGO / "configuracion.json", datos / "configuracion.json")
    for nombre, contenido in ESTATICOS.items():
        (codigo / "web" / nombre).write_bytes(contenido)
    (codigo / "web" / "secreto.txt").write_bytes(b"no se sirve")
    monkeypatch.setenv("PANEL_CONFIG", str(datos / "configuracion.json"))
    return SimpleNamespace(base=base, codigo=codigo, datos=datos, otra=otra, web=codigo / "web")


@pytest.fixture
def modulo_web(entorno, monkeypatch):
    """Importa WebServer desde la copia, sin dejar rastro en sys.modules."""
    nombres = [f.stem for f in entorno.codigo.glob("*.py")]
    guardados = {n: sys.modules.pop(n) for n in nombres if n in sys.modules}
    monkeypatch.syspath_prepend(str(entorno.codigo))
    import WebServer  # noqa: E402  (la copia, no la real)

    assert Path(WebServer.__file__).resolve().parent == entorno.codigo.resolve()
    yield WebServer
    for n in nombres:
        sys.modules.pop(n, None)
    sys.modules.update(guardados)


@pytest.fixture
def web(modulo_web, entorno):
    """Servidor real en 127.0.0.1 (puerto efímero) con su registro, ya configurado."""
    raiz = logging.getLogger()
    manejadores, nivel = raiz.handlers[:], raiz.level
    modulo_web.setup_logging()
    servidor = modulo_web.make_server(("127.0.0.1", 0))
    hilo = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    hilo.start()
    ctx = SimpleNamespace(
        modulo=modulo_web, servidor=servidor, entorno=entorno, puerto=servidor.server_address[1],
        token=getattr(servidor, "csrf_token", None), log_ruta=entorno.datos / "web.log")
    ctx.pedir = lambda crudo, espera=5.0: pedir(ctx.puerto, crudo, espera)
    ctx.log = lambda: ctx.log_ruta.read_text(encoding="utf-8") if ctx.log_ruta.exists() else ""
    yield ctx
    servidor.shutdown()
    servidor.server_close()
    hilo.join(5)
    for h in [h for h in raiz.handlers if h not in manejadores]:
        h.close()
    raiz.handlers[:] = manejadores
    raiz.setLevel(nivel)


def con_token(web, **extra):
    cab = {"X-CSRF-Token": web.token}
    cab.update(extra)
    return cab


# --------------------------------------------------------------------------- arranque y contrato


def test_make_server_es_http_ipv4_con_hilos_demonio_y_limite_de_tiempo(web):
    s = web.servidor
    assert isinstance(s, ThreadingHTTPServer)
    assert s.address_family == socket.AF_INET, "solo IPv4"
    assert s.daemon_threads is True
    limite = s.RequestHandlerClass.timeout
    assert isinstance(limite, (int, float)) and not isinstance(limite, bool) and limite > 0, \
        "tiempo límite por conexión en el manejador (atributo timeout)"


def test_el_servidor_escucha_en_todas_las_interfaces_ipv4_puerto_8080(modulo_web, monkeypatch):
    assert modulo_web.WEB_HOST == "0.0.0.0"
    assert modulo_web.WEB_PORT == 8080
    llamadas = []

    class Falso:
        def serve_forever(self, *a, **k):
            llamadas.append("serve_forever")

        def server_close(self):
            llamadas.append("server_close")

    def fabrica(direccion=None):
        llamadas.append(direccion)
        return Falso()

    monkeypatch.setattr(modulo_web, "make_server", fabrica)
    monkeypatch.setattr(modulo_web, "setup_logging", lambda *a, **k: llamadas.append("setup_logging"))
    modulo_web.main()
    assert llamadas[0] == "setup_logging"
    assert ("0.0.0.0", 8080) in llamadas
    assert "serve_forever" in llamadas


def test_make_server_por_defecto_apunta_a_0000_8080(modulo_web):
    parametro = inspect.signature(modulo_web.make_server).parameters
    assert len(parametro) >= 1
    assert list(parametro.values())[0].default == ("0.0.0.0", 8080)


def test_testigo_urlsafe_de_32_bytes_y_distinto_en_cada_servidor(modulo_web):
    a = modulo_web.make_server(("127.0.0.1", 0))
    b = modulo_web.make_server(("127.0.0.1", 0))
    try:
        for s in (a, b):
            assert isinstance(s.csrf_token, str)
            assert re.fullmatch(r"[A-Za-z0-9_-]{43}", s.csrf_token), "secrets.token_urlsafe(32)"
        assert a.csrf_token != b.csrf_token
    finally:
        a.server_close()
        b.server_close()


def test_solo_biblioteca_estandar_y_modulos_del_panel(entorno):
    arbol = ast.parse((entorno.codigo / "WebServer.py").read_text(encoding="utf-8"))
    locales = {f.stem for f in entorno.codigo.glob("*.py")}
    importados = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            importados.update(a.name.split(".")[0] for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
            importados.add(nodo.module.split(".")[0])
    ajenos = {m for m in importados if m not in sys.stdlib_module_names and m not in locales}
    assert not ajenos, "dependencias nuevas no permitidas (AC-3): %s" % sorted(ajenos)


def test_sin_shell_ni_sudo_en_el_borde(entorno):
    texto = (entorno.codigo / "WebServer.py").read_text(encoding="utf-8")
    assert "shell=True" not in texto
    assert "os.system" not in texto


# --------------------------------------------------------------------------- (1) IP del cliente

PERMITIDAS = ["127.0.0.1", "127.255.255.254", "10.0.0.1", "10.255.255.255", "172.16.0.1", "172.31.255.255",
              "192.168.0.1", "192.168.255.255", "169.254.0.1", "169.254.255.254"]
DENEGADAS = ["8.8.8.8", "1.1.1.1", "203.0.113.7", "9.255.255.255", "11.0.0.1", "172.15.255.255", "172.32.0.1",
             "192.167.255.255", "192.169.0.1", "169.253.255.255", "169.255.0.1", "100.64.0.1", "0.0.0.0",
             "255.255.255.255"]


@pytest.mark.parametrize("ip", PERMITIDAS)
def test_cliente_local_entra_sin_identificarse(web, ip):
    suplantar_ip(web.servidor, ip)
    r = web.pedir(peticion("GET", "/"))
    assert r.estado == 200
    assert "www-authenticate" not in r.cab, "SEG-3: sin contraseña"
    assert r.cuerpo == ESTATICOS["index.html"]


@pytest.mark.parametrize("ip", DENEGADAS)
def test_ip_fuera_de_loopback_y_redes_privadas_recibe_403_en_toda_ruta(web, ip):
    suplantar_ip(web.servidor, ip)
    casos = [
        peticion("GET", "/"),
        peticion("GET", "/ruta-que-no-existe"),
        peticion("POST", "/x", cab=con_token(web), longitud=0),
        peticion("GET", "/app.js", host="evil.com"),
    ]
    for crudo in casos:
        r = web.pedir(crudo)
        assert r.estado == 403, crudo
        comprobar_cabeceras(r, "403 por IP")
        assert b"pagina de prueba" not in r.cuerpo
        assert web.token.encode() not in r.cuerpo


# --------------------------------------------------------------------------- (2) Host

HOSTS_VALIDOS = [
    "127.0.0.1", "127.0.0.1:8080", NOMBRE_EQUIPO, NOMBRE_EQUIPO.upper(), NOMBRE_EQUIPO + ".local",
    NOMBRE_EQUIPO.upper() + ".LOCAL", NOMBRE_EQUIPO + ".local:8080",
]
HOSTS_INVALIDOS = [
    "", "evil.com", "evil.com:8080", "127.0.0.1.evil.com", "8.8.8.8", "127.0.0.2", "127.0.0.1@evil.com",
    "127.0.0.1:abc", "127.0.0.1 evil.com", "0x7f.0.0.1", "2130706433", "127.1", "[::1]",
    NOMBRE_EQUIPO + ".evil.com", NOMBRE_EQUIPO + ".local.evil.com", "x" + NOMBRE_EQUIPO + ".local",
    "a" * 5000,
]


@pytest.mark.parametrize("host", HOSTS_VALIDOS)
def test_host_con_la_ip_local_el_nombre_o_nombre_local_se_acepta(web, host):
    r = web.pedir(peticion("GET", "/", host=host))
    assert r.estado == 200


@pytest.mark.parametrize("host", HOSTS_INVALIDOS)
def test_host_ajeno_recibe_403(web, host):
    r = web.pedir(peticion("GET", "/", host=host))
    assert r.estado == 403
    comprobar_cabeceras(r, "403 por Host")
    assert b"pagina de prueba" not in r.cuerpo


def test_peticion_sin_host_recibe_403_contra_dns_rebinding(web):
    r = web.pedir(peticion("GET", "/", host=None, version="HTTP/1.0"))
    assert r.estado == 403
    comprobar_cabeceras(r, "403 sin Host")


# --------------------------------------------------------------------------- (3) Origin y testigo

METODOS = ["POST", "PUT", "DELETE"]


@pytest.mark.parametrize("metodo", METODOS)
def test_metodo_distinto_de_get_sin_testigo_recibe_403(web, metodo):
    r = web.pedir(peticion(metodo, "/x", longitud=0))
    assert r.estado == 403
    comprobar_cabeceras(r, "403 sin testigo")


@pytest.mark.parametrize("metodo", METODOS)
def test_testigo_incorrecto_vacio_o_casi_correcto_recibe_403(web, metodo):
    t = web.token
    malos = ["", " ", "x", t[:-1], t + "A", t.swapcase(), "0" * len(t), t[::-1]]
    for malo in malos:
        r = web.pedir(peticion(metodo, "/x", cab={"X-CSRF-Token": malo}, longitud=0))
        assert r.estado == 403, repr(malo)


@pytest.mark.parametrize("metodo", METODOS)
def test_testigo_correcto_pasa_el_borde_y_llega_a_la_ruta(web, metodo):
    r = web.pedir(peticion(metodo, "/ruta-que-no-existe", cab=con_token(web), longitud=0))
    assert r.estado == 404, "pasó el borde y la ruta no existe"
    comprobar_cabeceras(r, "404")


@pytest.mark.parametrize("origen", [
    "http://evil.com", "https://127.0.0.1", "http://127.0.0.1.evil.com", "http://127.0.0.1:9999", "null", "",
    "127.0.0.1", "http://evil.com/http://127.0.0.1", "http://127.0.0.1@evil.com"])
def test_origin_distinto_de_http_host_recibe_403_aun_con_testigo(web, origen):
    r = web.pedir(peticion("POST", "/x", cab=con_token(web, Origin=origen), longitud=0))
    assert r.estado == 403, repr(origen)
    comprobar_cabeceras(r, "403 por Origin")


def test_origin_igual_a_http_host_se_acepta(web):
    r = web.pedir(peticion("POST", "/x", cab=con_token(web, Origin="http://127.0.0.1"), longitud=0))
    assert r.estado == 404
    r = web.pedir(peticion("POST", "/x", host="127.0.0.1:8080",
                           cab=con_token(web, Origin="http://127.0.0.1:8080"), longitud=0))
    assert r.estado == 404


def test_get_no_exige_testigo_ni_origin(web):
    r = web.pedir(peticion("GET", "/", cab={"Origin": "http://evil.com"}))
    assert r.estado == 200


def test_el_403_por_testigo_no_filtra_el_testigo_ni_cambia_el_estado(web):
    r = web.pedir(peticion("POST", "/x", cab={"X-CSRF-Token": "mal"}, longitud=0))
    assert r.estado == 403
    assert web.token.encode() not in r.cuerpo
    assert web.token not in " ".join(r.cab.values())
    assert web.pedir(peticion("GET", "/")).estado == 200


# --------------------------------------------------------------------------- (4) cuerpo y tamaño


@pytest.mark.parametrize("metodo", ["POST", "PUT"])
def test_cuerpo_sin_content_length_recibe_411(web, metodo):
    r = web.pedir(peticion(metodo, "/x", cab=con_token(web), longitud=None))
    assert r.estado == 411
    comprobar_cabeceras(r, "411")


def test_transfer_encoding_chunked_sin_content_length_recibe_411(web):
    crudo = peticion("POST", "/x", cab=con_token(web, **{"Transfer-Encoding": "chunked"}), longitud=None,
                     cuerpo=b"5\r\nhola!\r\n0\r\n\r\n")
    r = web.pedir(crudo)
    assert r.estado == 411


def test_mas_de_6_mb_recibe_413_sin_leer_el_cuerpo(web):
    inicio = time.monotonic()
    r = web.pedir(peticion("POST", "/x", cab=con_token(web), longitud=LIMITE + 1), espera=4.0)
    assert r.estado == 413
    comprobar_cabeceras(r, "413")
    assert time.monotonic() - inicio < 3.0, "R4: responde sin esperar un cuerpo que no se envía"


def test_justo_6_mb_no_es_413(web):
    r = web.pedir(peticion("POST", "/x", cab=con_token(web), longitud=LIMITE), espera=4.0)
    assert r.estado == 404, "el límite es «como máximo 6 MB»: llega a la ruta"


@pytest.mark.parametrize("longitud", [10 ** 20, 2 ** 63, 2 ** 64, LIMITE * 1000])
def test_content_length_enorme_recibe_413(web, longitud):
    r = web.pedir(peticion("PUT", "/x", cab=con_token(web), longitud=longitud), espera=4.0)
    assert r.estado == 413


@pytest.mark.parametrize("longitud", ["abc", "-1", "1.5", "0x10", "1e3", "\xd9\xa3", "1 2", "+5"])
def test_content_length_invalido_se_rechaza_con_un_error_de_cliente(web, longitud):
    r = web.pedir(peticion("POST", "/x", cab=con_token(web), longitud=longitud), espera=4.0)
    assert r is not None
    assert r.estado in (400, 411, 413), "R3: rechazo claro, nunca 5xx ni aceptado (%r)" % longitud
    comprobar_cabeceras(r, "Content-Length inválido")


def test_sin_testigo_el_403_va_antes_que_el_411_y_el_413(web):
    assert web.pedir(peticion("POST", "/x", longitud=None)).estado == 403
    assert web.pedir(peticion("POST", "/x", longitud=LIMITE + 1)).estado == 403


# --------------------------------------------------------------------------- (5) rutas y estáticos


@pytest.mark.parametrize("ruta", list(RUTA_ESTATICO))
def test_los_tres_estaticos_salen_de_web(web, ruta):
    fichero = RUTA_ESTATICO[ruta]
    r = web.pedir(peticion("GET", ruta))
    assert r.estado == 200
    assert r.cuerpo == ESTATICOS[fichero]
    assert int(r.cab["content-length"]) == len(ESTATICOS[fichero])
    tipo = r.cab["content-type"].lower()
    esperado = {"index.html": "text/html", "app.js": "javascript", "estilo.css": "text/css"}[fichero]
    assert esperado in tipo, "SEG-1 con nosniff: tipo correcto, no %r" % tipo
    comprobar_cabeceras(r, "200 " + ruta)


@pytest.mark.parametrize("ruta", [
    "/index.html", "/app.js/", "//app.js", "/APP.JS", "/Estilo.css", "/web/app.js", "/../app.js",
    "/x/../app.js", "/./app.js", "/%2e%2e/WebServer.py", "/..%2fWebServer.py", "/..%5cWebServer.py",
    "/%2e%2e%2f%2e%2e%2fconfiguracion.json", "/app.js%00", "/app.js%00.png", "/estilo.css%20", "/%61pp.js/",
    "/secreto.txt", "/web/secreto.txt", "/WebServer.py", "/configuracion.json", "/animation_panel.log",
    "/web.log", "/api", "/.git/config", "/ruta-que-no-existe", "/app.js/..", "/.%2e/", "/%252e%252e/app.js"])
def test_ruta_desconocida_o_con_salto_de_carpeta_da_404(web, ruta):
    r = web.pedir(peticion("GET", ruta))
    assert r.estado == 404, ruta
    comprobar_cabeceras(r, "404 " + ruta)
    assert b"no se sirve" not in r.cuerpo and b"console.log" not in r.cuerpo
    assert "Traceback" not in r.texto


def test_estatico_que_falta_en_disco_da_404_y_los_demas_siguen(web, entorno):
    (entorno.web / "estilo.css").unlink()
    r = web.pedir(peticion("GET", "/estilo.css"))
    assert r.estado == 404
    comprobar_cabeceras(r, "404 estático ausente")
    assert "Traceback" not in r.texto and str(entorno.base) not in r.texto
    assert web.pedir(peticion("GET", "/app.js")).estado == 200


def test_el_estatico_se_lee_del_disco_en_cada_peticion_o_al_menos_coincide_con_web(web, entorno):
    nuevo = b"console.log('otra');\n"
    (entorno.web / "app.js").write_bytes(nuevo)
    r = web.pedir(peticion("GET", "/app.js"))
    assert r.estado == 200
    assert r.cuerpo in (nuevo, ESTATICOS["app.js"])


# --------------------------------------------------------------------------- (6) cabeceras en toda respuesta

RESPUESTAS = {
    "400 http.server": (b"GARBAGE\r\n\r\n", 400),
    "414 http.server": (b"GET /" + b"a" * 70000 + b" HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n", 414),
    "501 OPTIONS": (peticion("OPTIONS", "/"), 501),
    "403 Host": (peticion("GET", "/", host="evil.com"), 403),
    "404": (peticion("GET", "/nada"), 404),
    "411": (None, 411),
    "413": (None, 413),
}


@pytest.mark.parametrize("nombre", list(RESPUESTAS))
def test_toda_respuesta_lleva_csp_nosniff_y_no_store(web, nombre):
    crudo, estado = RESPUESTAS[nombre]
    if nombre == "411":
        crudo = peticion("POST", "/x", cab=con_token(web), longitud=None)
    elif nombre == "413":
        crudo = peticion("POST", "/x", cab=con_token(web), longitud=LIMITE + 1)
    r = web.pedir(crudo)
    assert r is not None and r.estado == estado
    comprobar_cabeceras(r, nombre)


def test_cabeceras_demasiado_largas_o_numerosas_se_rechazan_con_cabeceras_de_seguridad(web):
    larga = peticion("GET", "/", cab={"X-Larga": "a" * 100000})
    muchas = peticion("GET", "/", cab={"X-%d" % i: "v" for i in range(300)})
    for crudo in (larga, muchas):
        r = web.pedir(crudo)
        assert r is not None
        assert 400 <= r.estado < 500, "R3: rechaza con un error de cliente"
        comprobar_cabeceras(r, "cabeceras excesivas")


# --------------------------------------------------------------------------- (7) error interno


def test_error_interno_da_500_generico_sin_traza_ni_rutas_y_deja_la_traza_en_el_registro(web, entorno):
    def explota(*a, **k):
        raise RuntimeError("secreto-interno en %s" % entorno.codigo)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(hmac, "compare_digest", explota)
        r = web.pedir(peticion("POST", "/x", cab=con_token(web), longitud=0))
    assert r.estado == 500
    comprobar_cabeceras(r, "500")
    cuerpo = r.texto
    for prohibido in ("Traceback", "RuntimeError", "secreto-interno", str(entorno.base), ".py", "File \""):
        assert prohibido not in cuerpo, prohibido
    log = web.log()
    assert "Traceback" in log and "RuntimeError" in log and "secreto-interno" in log
    assert re.search(r" - ERROR - ", log)
    # R6: tras el error, la siguiente petición correcta funciona.
    assert web.pedir(peticion("GET", "/")).estado == 200
    assert web.pedir(peticion("POST", "/x", cab=con_token(web), longitud=0)).estado == 404


# --------------------------------------------------------------------------- web.log


def test_web_log_va_en_la_carpeta_de_panel_config(web, entorno):
    assert Path(web.modulo.web_log_path()).resolve() == (entorno.datos / "web.log").resolve()
    web.pedir(peticion("GET", "/", host="evil.com"))
    assert (entorno.datos / "web.log").exists()
    assert (entorno.datos / "web.log").stat().st_size > 0


def test_sin_panel_config_web_log_va_junto_a_webserver_sea_cual_sea_la_carpeta_de_trabajo(modulo_web, entorno,
                                                                                         monkeypatch):
    monkeypatch.delenv("PANEL_CONFIG", raising=False)
    monkeypatch.chdir(entorno.otra)
    assert Path(modulo_web.web_log_path()).resolve() == (entorno.codigo / "web.log").resolve()
    monkeypatch.setenv("PANEL_CONFIG", "")
    assert Path(modulo_web.web_log_path()).resolve() == (entorno.codigo / "web.log").resolve()


@pytest.mark.parametrize("contenido", [b"{{{ no es json", b"", None])
def test_la_web_arranca_aunque_la_configuracion_no_se_pueda_leer(modulo_web, entorno, monkeypatch, contenido):
    ruta = entorno.datos / "ilegible.json"
    if contenido is not None:
        ruta.write_bytes(contenido)
    monkeypatch.setenv("PANEL_CONFIG", str(ruta))
    raiz = logging.getLogger()
    manejadores, nivel = raiz.handlers[:], raiz.level
    try:
        modulo_web.setup_logging()
        servidor = modulo_web.make_server(("127.0.0.1", 0))
        hilo = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        hilo.start()
        try:
            r = pedir(servidor.server_address[1], peticion("GET", "/"))
            assert r.estado == 200
        finally:
            servidor.shutdown()
            servidor.server_close()
            hilo.join(5)
        assert Path(modulo_web.web_log_path()).resolve() == (entorno.datos / "web.log").resolve()
    finally:
        for h in [h for h in raiz.handlers if h not in manejadores]:
            h.close()
        raiz.handlers[:] = manejadores
        raiz.setLevel(nivel)


def test_main_no_falla_con_la_configuracion_ilegible(modulo_web, entorno, monkeypatch):
    (entorno.datos / "ilegible.json").write_bytes(b"{{{")
    monkeypatch.setenv("PANEL_CONFIG", str(entorno.datos / "ilegible.json"))
    llamadas = []

    class Falso:
        def serve_forever(self, *a, **k):
            llamadas.append("serve")

        def server_close(self):
            pass

    monkeypatch.setattr(modulo_web, "make_server", lambda direccion=None: Falso())
    raiz = logging.getLogger()
    manejadores, nivel = raiz.handlers[:], raiz.level
    try:
        modulo_web.main()
    finally:
        for h in [h for h in raiz.handlers if h not in manejadores]:
            h.close()
        raiz.handlers[:] = manejadores
        raiz.setLevel(nivel)
    assert llamadas == ["serve"]


def _gestor_unico(config):
    assert len(config["handlers"]) == 1
    return next(iter(config["handlers"].values()))


def test_web_log_tiene_formato_nivel_y_rotacion_de_logging_config(modulo_web):
    # Con la fixture modulo_web, este import resuelve a la COPIA de panel/ (es idéntica a la real:
    # se copian todos los *.py), no al módulo real ya cargado por otras pruebas.
    import LedMatrixAnimation

    panel = LedMatrixAnimation.LOGGING_CONFIG
    web_cfg = modulo_web.build_logging_config()
    assert web_cfg["version"] == 1
    assert web_cfg["formatters"] == panel["formatters"], "RG-23: mismo formato"
    g_web, g_panel = _gestor_unico(web_cfg), _gestor_unico(panel)
    for clave in ("class", "level", "formatter", "maxBytes", "backupCount", "encoding"):
        assert g_web[clave] == g_panel[clave], clave
    assert web_cfg["root"]["level"] == panel["root"]["level"]
    assert os.path.basename(g_web["filename"]) == "web.log"
    assert os.path.basename(g_panel["filename"]) == "animation_panel.log"
    assert web_cfg["root"]["handlers"] == [next(iter(web_cfg["handlers"]))]


def test_nada_va_a_animation_panel_log(web, entorno):
    web.pedir(peticion("GET", "/"))
    web.pedir(peticion("GET", "/", host="evil.com"))
    web.pedir(peticion("POST", "/x", longitud=0))
    ficheros = [h.baseFilename for h in logging.getLogger().handlers if hasattr(h, "baseFilename")]
    assert ficheros, "hay un gestor de archivo"
    assert all(os.path.basename(f) == "web.log" for f in ficheros), ficheros
    assert not (entorno.codigo / "animation_panel.log").exists()
    assert not (entorno.datos / "animation_panel.log").exists()


def test_cada_rechazo_deja_una_linea_con_la_ip_y_el_valor_externo_con_percent_r(web):
    antes = web.log()
    web.pedir(peticion("GET", "/", host="evil.com"))
    web.pedir(peticion("GET", "/no-existe-123"))
    web.pedir(peticion("POST", "/x", cab={"X-CSRF-Token": "mal"}, longitud=0))
    web.pedir(peticion("POST", "/x", cab=con_token(web), longitud=None))
    web.pedir(peticion("POST", "/x", cab=con_token(web), longitud=LIMITE + 1))
    nuevo = web.log()[len(antes):]
    lineas = [l for l in nuevo.splitlines() if l.strip()]
    assert len(lineas) >= 5, "una línea por rechazo (403 Host, 404, 403 testigo, 411, 413): %r" % lineas
    assert all("127.0.0.1" in l for l in lineas), lineas
    assert "'evil.com'" in nuevo, "el Host externo, con %r"
    assert "'/no-existe-123'" in nuevo, "la ruta externa, con %r"


def test_rechazo_por_ip_registra_la_ip_del_cliente(web):
    suplantar_ip(web.servidor, "8.8.8.8")
    web.pedir(peticion("GET", "/"))
    assert any("8.8.8.8" in l for l in web.log().splitlines())


def test_valores_hostiles_no_inyectan_lineas_ni_controles_en_el_registro(web):
    hostiles = ["evil\x0bFORGED - ERROR - falso\x85otra\x1c\x1b[31m", "a\x0cb\x1e\x1d\x01\x7f"]
    for valor in hostiles:
        web.pedir(peticion("GET", "/", host=valor))
        web.pedir(peticion("POST", "/x", cab=con_token(web, Origin=valor), longitud=0))
    web.pedir(peticion("GET", "/x%0aFORGED - 127.0.0.1 - ERROR - falso%0d%0a"))
    log = web.log()
    assert log
    for lin in log.splitlines():
        assert FORMATO_LINEA.match(lin), "línea inyectada o rota: %r" % lin
    for ctl in ("\x0b", "\x0c", "\x1b", "\x1c", "\x1d", "\x1e", "\x85", "\x01", "\x7f"):
        assert ctl not in log, "control sin escapar: %r" % ctl
    assert "\\x1b" in log, "escapado por %r"


def test_las_peticiones_correctas_no_llenan_el_registro_a_nivel_info(web):
    antes = web.log()
    for ruta in RUTA_ESTATICO:
        assert web.pedir(peticion("GET", ruta)).estado == 200
    assert web.log() == antes


def test_ni_los_rechazos_ni_las_peticiones_llegan_a_stderr(web, capfd):
    capfd.readouterr()
    web.pedir(peticion("GET", "/"))
    web.pedir(peticion("GET", "/nada"))
    web.pedir(peticion("GET", "/", host="evil.com"))
    web.pedir(b"GARBAGE\r\n\r\n")
    web.pedir(peticion("OPTIONS", "/"))
    web.pedir(b"GET /" + b"a" * 70000 + b" HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
    time.sleep(0.3)
    salida = capfd.readouterr()
    assert salida.err == "", salida.err
    assert "GET /" not in salida.out


def test_los_errores_de_http_server_se_registran_como_warning_con_la_ip(web):
    antes = web.log()
    web.pedir(b"GARBAGE\r\n\r\n")
    web.pedir(peticion("OPTIONS", "/"))
    nuevo = web.log()[len(antes):]
    avisos = [l for l in nuevo.splitlines() if " - WARNING - " in l]
    assert len(avisos) >= 2, nuevo
    assert all("127.0.0.1" in l for l in avisos)
    assert "'GARBAGE'" in nuevo or "GARBAGE" in nuevo


# --------------------------------------------------------------------------- robustez


def test_veinte_clientes_a_la_vez_reciben_la_pagina(web):
    resultados = []

    def cliente():
        resultados.append(pedir(web.puerto, peticion("GET", "/app.js"), espera=10.0))

    hilos = [threading.Thread(target=cliente) for _ in range(20)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(15)
    assert len(resultados) == 20
    assert all(r is not None and r.estado == 200 and r.cuerpo == ESTATICOS["app.js"] for r in resultados)


def test_una_conexion_a_medias_no_bloquea_a_los_demas_clientes(web):
    lentas = []
    try:
        for trozo in (b"GET / HTT", b"POST /x HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: 1000\r\n\r\nabc", b""):
            s = socket.create_connection(("127.0.0.1", web.puerto), timeout=5)
            if trozo:
                s.sendall(trozo)
            lentas.append(s)
        inicio = time.monotonic()
        r = web.pedir(peticion("GET", "/"), espera=4.0)
        assert r.estado == 200
        assert time.monotonic() - inicio < 3.0
    finally:
        for s in lentas:
            s.close()
    time.sleep(0.2)
    assert web.pedir(peticion("GET", "/")).estado == 200


def test_una_conexion_inactiva_se_cierra_por_el_limite_de_tiempo(web, monkeypatch):
    monkeypatch.setattr(web.servidor.RequestHandlerClass, "timeout", 0.5)
    inicio = time.monotonic()
    with socket.create_connection(("127.0.0.1", web.puerto), timeout=5) as s:
        s.settimeout(4)
        try:
            dato = s.recv(100)
        except ConnectionResetError:
            dato = b""
        assert dato in (b"", ) or dato.startswith(b"HTTP/"), "el servidor cierra (o responde 408) al vencer el límite"
    assert time.monotonic() - inicio < 3.5, "R4: no se cuelga con un cliente mudo"
    assert web.pedir(peticion("GET", "/")).estado == 200


def test_fuzz_con_semilla_nunca_da_500_ni_se_cae_y_siempre_pone_las_cabeceras(web):
    semilla = 20261206
    azar = random.Random(semilla)
    metodos = [b"GET", b"POST", b"PUT", b"DELETE", b"HEAD", b"OPTIONS", b"PATCH", b"TRACE", b"CONNECT", b"get",
               b"", b"G\x00T", b"\xff\xfe"]
    versiones = [b"HTTP/1.1", b"HTTP/1.0", b"HTTP/0.9", b"HTTP/2.0", b"HTTP/9.9", b"", b"HTP/1.1", b"\x00"]
    for i in range(60):
        ruta = bytes(azar.choice(range(0x21, 0x100)) for _ in range(azar.randint(0, 40)))
        if azar.random() < 0.4:
            ruta = b"/" + ruta
        crudo = b"%s %s %s\r\n" % (azar.choice(metodos), ruta, azar.choice(versiones))
        for _ in range(azar.randint(0, 5)):
            nombre = bytes(azar.choice(range(0x21, 0x7f)) for _ in range(azar.randint(1, 12)))
            valor = bytes(azar.randint(0, 255) for _ in range(azar.randint(0, 30)))
            crudo += nombre + b": " + valor.replace(b"\n", b"") + b"\r\n"
        if azar.random() < 0.7:
            crudo += b"Host: 127.0.0.1\r\n"
        if azar.random() < 0.5:
            crudo += b"X-CSRF-Token: " + web.token.encode() + b"\r\n"
        crudo += b"Connection: close\r\n\r\n"
        r = pedir(web.puerto, crudo, espera=6.0)
        if r is not None:
            assert r.estado != 500 and r.estado < 600, "semilla %s iteración %d: %r" % (semilla, i, crudo)
            comprobar_cabeceras(r, "fuzz %d (semilla %s) %r" % (i, semilla, crudo))
            assert "Traceback" not in r.texto
    assert web.pedir(peticion("GET", "/")).estado == 200, "R6: se recupera tras el fuzz (semilla %s)" % semilla
    assert not any("Traceback" in l for l in web.log().splitlines()), "el fuzz no debe provocar errores internos"
