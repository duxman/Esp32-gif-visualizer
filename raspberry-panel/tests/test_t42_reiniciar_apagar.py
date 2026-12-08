# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 19:08 +01:00
# Función: pruebas unitarias de T-42 (RF-26, SEG-8, SEG-12): POST /api/reiniciar y POST /api/apagar de la web (WebActions.py y WebServer.py), con subprocess.run sustituido.
"""Pruebas de T-42 (DA-16, DA-22): reiniciar el panel o apagar la Pi desde la API.

Esperado (ficha de T-42, RF-26, SEG-8, SEG-12, UAT-28 del análisis; DA-16 y DA-22 y la tabla de la
API de la arquitectura, «Interfaces y contratos»):

* ``POST /api/reiniciar`` ejecuta ``sudo -n /usr/bin/systemctl restart panel.service`` y
  ``POST /api/apagar`` ejecuta ``sudo -n`` más ``Shutdown.SHUTDOWN_COMMAND``
  (``/usr/sbin/shutdown -h now``): listas fijas, sin ``shell=True``, con tiempo límite y sin ningún
  dato de la petición. ``RESTART_COMMAND`` vive en ``WebActions.py`` (contrato con T-46, RG-24).
* Si va bien, 200. Si la orden falla (código distinto de 0, tiempo vencido, ``sudo`` ausente o
  sin permiso), 500 con «la orden falló» y el código; la salida de error va a ``web.log`` y no a la
  respuesta (SEG-7, R5).
* Sin testigo (o con testigo, ``Origin`` o ``Host`` ajenos) no se ejecuta ninguna orden: 403 (T-38).
* Cada acción deja una línea en ``web.log`` con la IP y el resultado.
* El tiempo límite del reinicio es de al menos 30 s: la unidad ``panel.service`` espera 4 s antes de
  arrancar (dato del Cuestionador en T-26).

CONTRATO QUE ESTAS PRUEBAS FIJAN (no está en la arquitectura: anótalo en la ficha de T-42,
«Notas», antes de implementar):

* Las rutas son ``POST /api/reiniciar`` y ``POST /api/apagar`` (cuerpo vacío, ``Content-Length: 0``).
  Cualquier otro método o variante de la ruta da 404 (o un 4xx/5xx del borde) y no ejecuta nada.
* La orden se lanza con ``subprocess.run`` llamado como atributo del módulo ``subprocess``; el
  primer argumento (posicional o ``args=``) es una **lista** ``["sudo", "-n", *orden]``, sin
  ``shell=True`` y con ``timeout`` numérico > 0 (≥ 30 en el reinicio, ≤ 600 en las dos). Se leen
  ``WebActions.RESTART_COMMAND`` y ``Shutdown.SHUTDOWN_COMMAND`` **en cada llamada** (una sola
  fuente) y no se modifican. Se captura la salida de error (``capture_output`` o ``stderr=PIPE``);
  con ``check=True`` o sin él, el resultado es el mismo (el doble emula las dos formas).
* Respuesta de fallo: 500 ``{"error": "...la orden falló..."}`` y, si hubo código de salida, ese
  número dentro del texto (``str(código)``). Un fallo inesperado de otro tipo (``RuntimeError``…)
  da 500 limpio, sin más exigencia sobre el texto.
* ``web.log``: una línea INFO con la IP y la acción (``reiniciar``/``restart`` o
  ``apagar``/``shutdown``) si va bien; si falla, una línea ERROR con la IP y la acción y la salida
  de error (con ``%r``: nada de saltos de línea sin escapar).
* Una sola orden del sistema a la vez: dos acciones simultáneas (iguales o distintas) nunca se
  ejecutan a la vez; la segunda espera (200) o se rechaza con 409, 429 o 503 sin ejecutarse. No
  se crea ningún ``threading.Lock`` más en ``WebActions`` (el único del módulo, DA-22). Un
  ``GET /api/estado`` responde mientras una orden está en curso.
* Las pruebas NUNCA lanzan ``sudo``, ``systemctl`` ni ``shutdown``: ``subprocess.run`` es un doble y
  ``subprocess.Popen``, ``call``, ``check_call``, ``check_output``, ``os.system`` y ``os.popen`` son
  trampas que anotan el intento y fallan la prueba.

Preguntas abiertas que NO se prueban (la especificación no dice qué es correcto): si la respuesta
HTTP sale antes o después de lanzar la orden (la ficha pide 500 si falla, luego la respuesta es
posterior al resultado); el cuerpo exacto del 200; el texto de las líneas del registro más allá de
IP, acción y nivel; el tamaño máximo de lo que se vuelca de la salida de error al registro; qué
hace el apagado programado si el reinicio del panel llega con el plazo ya vencido (RG-22).

Seguridad de las pruebas: solo se escucha en 127.0.0.1 con puerto efímero; todo se crea y se borra en
carpetas temporales (``mktemp``); ``PANEL_CONFIG`` apunta siempre a una copia temporal.
"""
import json
import logging
import os
import random
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ_PANEL = Path(__file__).resolve().parents[1]
CODIGO = RAIZ_PANEL / "panel"

CSP = "default-src 'self'; frame-ancestors 'none'"
AUSENTE = object()
SEMILLA = 20261208
IP = "127.0.0.1"
MARCA = "STDERR-MARCA-7f3a"
MAX_CUERPO_BORDE = 6 * 1024 * 1024  # T-38, SEG-11
TIEMPO_MINIMO_REINICIO = 30
TIEMPO_MAXIMO = 600

REINICIAR = "reiniciar"
APAGAR = "apagar"
RUTAS = {REINICIAR: "/api/reiniciar", APAGAR: "/api/apagar"}
PALABRAS = {REINICIAR: ("reinici", "restart"), APAGAR: ("apag", "shutdown")}
ACCIONES = [REINICIAR, APAGAR]
CODIGOS = [1, 2, 5, 126, 127, 255, -9]


# --------------------------------------------------------------------------- utilidades HTTP


class Respuesta:
    """Respuesta cruda: estado, cabeceras (claves en minúscula) y cuerpo."""

    def __init__(self, crudo):
        cabeza, _, self.cuerpo = crudo.partition(b"\r\n\r\n")
        lineas = cabeza.decode("latin-1").split("\r\n")
        self.estado = int(lineas[0].split(" ", 2)[1])
        self.cab = {}
        for linea in lineas[1:]:
            nombre, _, valor = linea.partition(":")
            self.cab[nombre.strip().lower()] = valor.strip()

    @property
    def texto(self):
        return self.cuerpo.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.cuerpo.decode("utf-8"))


def pedir(puerto, crudo, espera=15.0):
    """Envía bytes crudos y devuelve la Respuesta (R4: falla si el servidor no responde a tiempo)."""
    with socket.create_connection((IP, puerto), timeout=espera) as s:
        try:
            s.sendall(crudo)
            s.shutdown(socket.SHUT_WR)
        except OSError:
            pass  # el servidor pudo responder y cerrar antes de leerlo todo (413)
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
    assert datos.startswith(b"HTTP/"), "sin respuesta HTTP"
    return Respuesta(datos)


def peticion(metodo, ruta, token=None, cuerpo=b"", longitud=None, host=IP, cab=None):
    """Petición cruda; ``longitud``: None = la del cuerpo, AUSENTE = sin cabecera, o un entero."""
    lineas = ["%s %s HTTP/1.1" % (metodo, ruta)]
    if host is not None:
        lineas.append("Host: " + host)
    if token:
        lineas.append("X-CSRF-Token: " + token)
    if longitud is not AUSENTE:
        lineas.append("Content-Length: %d" % (len(cuerpo) if longitud is None else longitud))
    for clave, valor in (cab or {}).items():
        lineas.append("%s: %s" % (clave, valor))
    lineas.append("Connection: close")
    return ("\r\n".join(lineas) + "\r\n\r\n").encode("latin-1") + cuerpo


# --------------------------------------------------------------------------- estado del disco


def arbol(base):
    """Todo el entorno de la prueba (rutas relativas -> tamaño, mtime y contenido), salvo el registro de la web."""
    resultado = {}
    for raiz, carpetas, archivos in os.walk(str(base)):
        for nombre in carpetas + archivos:
            if nombre.startswith("web.log"):
                continue
            p = Path(raiz) / nombre
            st = p.lstat()
            if p.is_dir() and not p.is_symlink():
                resultado[str(p.relative_to(base))] = None  # una carpeta solo por existencia
            else:
                resultado[str(p.relative_to(base))] = (st.st_size, st.st_mtime_ns, p.read_bytes())
    return resultado


def candados_del_modulo(modulo):
    tipo = type(threading.Lock())
    return [v for v in vars(modulo).values() if isinstance(v, tipo)]


def escapada(ruta):
    """Cómo queda una ruta dentro de un ``%r`` del registro."""
    return repr(str(ruta))[1:-1]


# --------------------------------------------------------------------------- el doble de subprocess.run


class Doble:
    """Sustituye ``subprocess.run``: anota la llamada y emula el resultado sin ejecutar nada.

    ``comportamiento``: ``("ok",)``, ``("rc", código, bytes_de_stderr)`` o ``("excepcion", fabrica)``,
    donde ``fabrica(orden)`` devuelve la excepción que se lanza.
    """

    def __init__(self):
        self.llamadas = []  # (args, kwargs)
        self.comportamiento = ("ok",)
        self.pausa = 0.0
        self.entrada = threading.Event()
        self.liberar = threading.Event()
        self.liberar.set()
        self.activas = 0
        self.maximo = 0
        self._cerrojo = threading.Lock()

    @staticmethod
    def orden_de(args, kwargs):
        return args[0] if args else kwargs.get("args")

    def __call__(self, *args, **kwargs):
        with self._cerrojo:
            self.llamadas.append((args, kwargs))
            self.activas += 1
            self.maximo = max(self.maximo, self.activas)
        self.entrada.set()
        try:
            if not self.liberar.wait(20):
                raise subprocess.TimeoutExpired(self.orden_de(args, kwargs), 20)
            if self.pausa:
                time.sleep(self.pausa)
            return self._resultado(args, kwargs)
        finally:
            with self._cerrojo:
                self.activas -= 1

    def _resultado(self, args, kwargs):
        orden = self.orden_de(args, kwargs)
        modo = self.comportamiento
        if modo[0] == "excepcion":
            raise modo[1](orden)
        codigo, error = (0, b"") if modo[0] == "ok" else (modo[1], modo[2])
        capturada = bool(kwargs.get("capture_output")) or kwargs.get("stderr") == subprocess.PIPE
        texto = bool(kwargs.get("text") or kwargs.get("universal_newlines") or kwargs.get("encoding")
                     or kwargs.get("errors"))
        salida_error = None
        if capturada:
            salida_error = error.decode(kwargs.get("encoding") or "utf-8", kwargs.get("errors") or "strict") \
                if texto else error
        if kwargs.get("check") and codigo != 0:
            raise subprocess.CalledProcessError(codigo, orden, output=b"" if not texto else "", stderr=salida_error)
        return subprocess.CompletedProcess(orden, codigo, stdout=None, stderr=salida_error)


# --------------------------------------------------------------------------- fixtures


@pytest.fixture
def entorno(tmp_path_factory, monkeypatch):
    """Copia de panel/, carpeta de datos con su configuración y carpeta de imágenes."""
    if not (CODIGO / "WebActions.py").exists():
        pytest.fail("raspberry-panel/panel/WebActions.py no existe (T-39)")
    base = tmp_path_factory.mktemp("w")
    codigo, datos, imagenes = base / "panel", base / "datos", base / "img"
    for carpeta in (codigo, datos, imagenes, codigo / "web"):
        carpeta.mkdir()
    for fichero in CODIGO.glob("*.py"):
        shutil.copy(fichero, codigo)
    shutil.copy(CODIGO / "configuracion.json", codigo)
    config = json.loads((CODIGO / "configuracion.json").read_text(encoding="utf-8"))
    config["directorio"] = str(imagenes)
    ruta = datos / "configuracion.json"
    ruta.write_text(json.dumps(config, indent=4), encoding="utf-8")
    for nombre in ("index.html", "app.js", "estilo.css"):
        (codigo / "web" / nombre).write_bytes(b"x\n")
    (imagenes / "uno.png").write_bytes(b"no-es-una-imagen-real")
    monkeypatch.setenv("PANEL_CONFIG", str(ruta))
    return SimpleNamespace(base=base, codigo=codigo, datos=datos, imagenes=imagenes, config=config, ruta=ruta)


@pytest.fixture
def modulos(entorno, monkeypatch):
    """Importa WebServer, WebActions, Shutdown y Config desde la copia, sin dejar rastro en sys.modules."""
    nombres = [f.stem for f in entorno.codigo.glob("*.py")]
    guardados = {n: sys.modules.pop(n) for n in nombres if n in sys.modules}
    monkeypatch.syspath_prepend(str(entorno.codigo))
    import WebServer  # noqa: E402
    import WebActions  # noqa: E402
    import Shutdown  # noqa: E402
    import Config  # noqa: E402

    assert Path(WebActions.__file__).resolve().parent == entorno.codigo.resolve()
    yield SimpleNamespace(web=WebServer, acciones=WebActions, apagado=Shutdown, config=Config)
    for n in nombres:
        sys.modules.pop(n, None)
    sys.modules.update(guardados)


@pytest.fixture
def registro_restaurado():
    raiz = logging.getLogger()
    manejadores, nivel = raiz.handlers[:], raiz.level
    yield
    for h in [h for h in raiz.handlers if h not in manejadores]:
        h.close()
    raiz.handlers[:] = manejadores
    raiz.setLevel(nivel)


@pytest.fixture
def web(modulos, entorno, monkeypatch, registro_restaurado):
    """Servidor real en 127.0.0.1 (puerto efímero) con ``subprocess.run`` sustituido y trampas para lo demás."""
    doble = Doble()
    prohibidas = []

    def trampa(nombre):
        def _trampa(*args, **kwargs):
            prohibidas.append((nombre, args, kwargs))
            raise AssertionError("las pruebas de T-42 no pueden ejecutar nada real (%s)" % nombre)
        return _trampa

    monkeypatch.setattr(subprocess, "run", doble)
    for nombre in ("Popen", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, nombre, trampa("subprocess." + nombre))
    for nombre in ("system", "popen"):
        monkeypatch.setattr(os, nombre, trampa("os." + nombre))

    modulos.web.setup_logging()
    servidor = modulos.web.make_server((IP, 0))
    hilo = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    hilo.start()
    ctx = SimpleNamespace(modulos=modulos, acciones=modulos.acciones, apagado=modulos.apagado, servidor=servidor,
                          entorno=entorno, datos=entorno.datos, ruta=entorno.ruta,
                          puerto=servidor.server_address[1], token=servidor.csrf_token, doble=doble)
    ctx.pedir = lambda crudo, espera=15.0: pedir(ctx.puerto, crudo, espera)
    ctx.log = lambda: (entorno.datos / "web.log").read_text(encoding="utf-8") \
        if (entorno.datos / "web.log").exists() else ""
    ctx.nuevas = lambda antes: [l for l in ctx.log()[antes:].splitlines() if l.strip()]

    def post(accion, token=True, **k):
        testigo = ctx.token if token is True else (token or None)
        return ctx.pedir(peticion("POST", RUTAS[accion], testigo, **k))

    def esperada(accion):
        orden = ctx.acciones.RESTART_COMMAND if accion == REINICIAR else ctx.apagado.SHUTDOWN_COMMAND
        return ["sudo", "-n"] + list(orden)

    def fallar(codigo=1, error=MARCA.encode("ascii")):
        doble.comportamiento = ("rc", codigo, error)

    def lanzar(fabrica):
        doble.comportamiento = ("excepcion", fabrica)

    ctx.post, ctx.esperada, ctx.fallar, ctx.lanzar = post, esperada, fallar, lanzar
    yield ctx
    doble.liberar.set()
    servidor.shutdown()
    servidor.server_close()
    hilo.join(5)
    assert prohibidas == [], "se intentó ejecutar algo real: %r" % (prohibidas,)


# --------------------------------------------------------------------------- comprobaciones


def comprobar_cabeceras(r):
    assert r.cab.get("content-security-policy") == CSP, r.cab
    assert r.cab.get("x-content-type-options") == "nosniff", r.cab
    assert r.cab.get("cache-control") == "no-store", r.cab


def comprobar_error_limpio(web, r, estados):
    """R1, R3, R5: estado esperado, JSON con «error», cabeceras de seguridad, sin trazas, rutas ni salida de error."""
    assert r.estado in estados, "estado %s no está en %s: %r" % (r.estado, estados, r.texto[:200])
    comprobar_cabeceras(r)
    cuerpo = r.json()
    assert isinstance(cuerpo.get("error"), str) and cuerpo["error"], cuerpo
    for prohibido in ("Traceback", 'File "', MARCA, str(web.entorno.base), escapada(web.entorno.base)):
        assert prohibido not in r.texto, "R5: el cuerpo filtra %r" % prohibido
    return cuerpo


def comprobar_orden(llamada, esperada, minimo=None):
    """La llamada a subprocess.run: lista exacta, sin shell, con tiempo límite y sin extras peligrosos."""
    args, kwargs = llamada
    orden = Doble.orden_de(args, kwargs)
    assert isinstance(orden, list), "la orden debe ser una lista fija, no %r" % (orden,)
    assert all(isinstance(p, str) for p in orden), orden
    assert orden == esperada, "orden %r distinta de la esperada %r" % (orden, esperada)
    assert len(args) <= 1, "solo la orden va como posicional: %r" % (args,)
    assert not kwargs.get("shell"), "shell=True no está permitido"
    tiempo = kwargs.get("timeout")
    assert isinstance(tiempo, (int, float)) and not isinstance(tiempo, bool) and tiempo > 0, \
        "debe llevar un tiempo límite numérico > 0, no %r" % (tiempo,)
    assert tiempo <= TIEMPO_MAXIMO, "R4: tiempo límite excesivo (%r)" % (tiempo,)
    if minimo is not None:
        assert tiempo >= minimo, "el tiempo límite (%r) es menor que %s s" % (tiempo, minimo)


def sin_orden(web):
    assert web.doble.llamadas == [], "no debía ejecutarse ninguna orden: %r" % (web.doble.llamadas,)


def lineas_de_accion(web, antes, accion):
    return [l for l in web.nuevas(antes) if IP in l and any(p in l.lower() for p in PALABRAS[accion])]


# --------------------------------------------------------------------------- las órdenes fijas


def test_restart_command_es_la_lista_fija_de_da_16(web):
    assert web.acciones.RESTART_COMMAND == ["/usr/bin/systemctl", "restart", "panel.service"]


def test_shutdown_command_sigue_siendo_la_lista_fija_de_da_16(web):
    assert web.apagado.SHUTDOWN_COMMAND == ["/usr/sbin/shutdown", "-h", "now"]


def test_reiniciar_ejecuta_sudo_n_systemctl_restart_panel_service(web):
    r = web.post(REINICIAR)
    assert r.estado == 200, r.texto[:300]
    comprobar_cabeceras(r)
    assert len(web.doble.llamadas) == 1
    comprobar_orden(web.doble.llamadas[0], ["sudo", "-n", "/usr/bin/systemctl", "restart", "panel.service"],
                    minimo=TIEMPO_MINIMO_REINICIO)


def test_apagar_ejecuta_sudo_n_shutdown_h_now(web):
    r = web.post(APAGAR)
    assert r.estado == 200, r.texto[:300]
    comprobar_cabeceras(r)
    assert len(web.doble.llamadas) == 1
    comprobar_orden(web.doble.llamadas[0], ["sudo", "-n", "/usr/sbin/shutdown", "-h", "now"])


def test_reiniciar_usa_la_constante_de_webactions_en_cada_llamada(web, monkeypatch):
    monkeypatch.setattr(web.acciones, "RESTART_COMMAND", ["/ruta/falsa/reinicio", "--marca-1"])
    assert web.post(REINICIAR).estado == 200
    comprobar_orden(web.doble.llamadas[0], ["sudo", "-n", "/ruta/falsa/reinicio", "--marca-1"])


def test_apagar_usa_la_constante_de_shutdown_en_cada_llamada(web, monkeypatch):
    monkeypatch.setattr(web.apagado, "SHUTDOWN_COMMAND", ["/ruta/falsa/apagado", "--marca-2"])
    assert web.post(APAGAR).estado == 200
    comprobar_orden(web.doble.llamadas[0], ["sudo", "-n", "/ruta/falsa/apagado", "--marca-2"])


@pytest.mark.parametrize("accion", ACCIONES)
def test_las_constantes_no_se_modifican_al_ejecutar(web, accion):
    antes = (list(web.acciones.RESTART_COMMAND), list(web.apagado.SHUTDOWN_COMMAND))
    web.post(accion)
    web.fallar(1)
    web.post(accion)
    assert (web.acciones.RESTART_COMMAND, web.apagado.SHUTDOWN_COMMAND) == antes


def test_webactions_tiene_un_unico_candado_de_modulo(web):
    assert len(candados_del_modulo(web.acciones)) == 1, "DA-22: un único threading.Lock en WebActions"


# --------------------------------------------------------------------------- el resultado y los fallos


@pytest.mark.parametrize("accion", ACCIONES)
def test_ok_responde_200_con_json_de_cuerpo_limpio_y_no_toca_el_disco(web, accion):
    antes = arbol(web.entorno.base)
    r = web.post(accion)
    assert r.estado == 200, r.texto[:300]
    comprobar_cabeceras(r)
    for prohibido in ("Traceback", str(web.entorno.base)):
        assert prohibido not in r.texto
    assert arbol(web.entorno.base) == antes, "R2: una orden no crea ni cambia ningún archivo"


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("codigo", CODIGOS)
def test_codigo_distinto_de_cero_da_500_con_la_orden_fallo_y_el_codigo(web, accion, codigo):
    web.fallar(codigo)
    antes = len(web.log())
    r = web.post(accion)
    cuerpo = comprobar_error_limpio(web, r, (500,))
    assert "la orden falló" in cuerpo["error"], cuerpo
    assert str(codigo) in cuerpo["error"], "el error debe llevar el código de salida: %r" % cuerpo
    assert len(web.doble.llamadas) == 1, "un fallo no se reintenta"
    nuevas = web.nuevas(antes)
    assert any(MARCA in l for l in nuevas), "la salida de error debe ir a web.log: %r" % nuevas
    assert any(" - ERROR - " in l for l in nuevas), nuevas
    assert lineas_de_accion(web, antes, accion), "falta la línea con la IP y la acción: %r" % nuevas


@pytest.mark.parametrize("accion", ACCIONES)
def test_tiempo_vencido_da_500_con_la_orden_fallo(web, accion):
    web.lanzar(lambda orden: subprocess.TimeoutExpired(orden, 30, stderr=MARCA.encode("ascii")))
    antes = len(web.log())
    r = web.post(accion)
    cuerpo = comprobar_error_limpio(web, r, (500,))
    assert "la orden falló" in cuerpo["error"], cuerpo
    nuevas = web.nuevas(antes)
    assert any(" - ERROR - " in l for l in nuevas), nuevas
    assert lineas_de_accion(web, antes, accion), nuevas


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("fabrica", [
    pytest.param(lambda o: subprocess.CalledProcessError(1, o, output=b"", stderr=MARCA.encode("ascii")),
                 id="CalledProcessError"),
    pytest.param(lambda o: FileNotFoundError(2, "No such file or directory: 'sudo'"), id="sudo-ausente"),
    pytest.param(lambda o: PermissionError(13, "Permission denied"), id="sin-permiso"),
    pytest.param(lambda o: OSError(12, "Cannot allocate memory"), id="OSError"),
])
def test_fallos_de_la_orden_dan_500_con_la_orden_fallo(web, accion, fabrica):
    web.lanzar(fabrica)
    antes = len(web.log())
    r = web.post(accion)
    cuerpo = comprobar_error_limpio(web, r, (500,))
    assert "la orden falló" in cuerpo["error"], cuerpo
    assert any(" - ERROR - " in l for l in web.nuevas(antes))
    assert len(web.doble.llamadas) == 1


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("fabrica", [
    pytest.param(lambda o: RuntimeError("inesperado " + MARCA), id="RuntimeError"),
    pytest.param(lambda o: ValueError("raro " + MARCA), id="ValueError"),
    pytest.param(lambda o: UnicodeDecodeError("utf-8", b"\xff", 0, 1, "salida no UTF-8"), id="UnicodeDecodeError"),
])
def test_un_fallo_inesperado_da_500_limpio_y_el_servidor_sigue(web, accion, fabrica):
    web.lanzar(fabrica)
    r = web.post(accion)
    comprobar_error_limpio(web, r, (500,))
    web.doble.comportamiento = ("ok",)
    assert web.post(accion).estado == 200, "R6: la siguiente orden correcta funciona"


HOSTILES = [
    pytest.param(b"x\n2099-01-01 00:00:00,000 - panel - INFO - FORGED\n", id="linea-falsa"),
    pytest.param(b"abc\x00def\r\n\r\nHTTP/1.1 200 OK\r\n", id="nul-y-crlf"),
    pytest.param(b"\xff\xfe\xfd binario \x80\x81", id="no-utf8"),
    pytest.param(b"<script>alert(1)</script> %s %d {0} ${x} \x1b[31mrojo", id="html-formatos-ansi"),
    pytest.param(b"A" * 100000, id="100000-caracteres"),
    pytest.param("ñandú 日本語 \U0001F468‍\U0001F469 ‮".encode("utf-8"), id="unicode"),
    pytest.param(b"", id="vacia"),
]


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("error", HOSTILES)
def test_salida_de_error_hostil_no_rompe_ni_se_filtra_ni_falsifica_el_registro(web, accion, error):
    web.fallar(1, error)
    antes = len(web.log())
    r = web.post(accion)
    assert r.estado == 500, r.texto[:200]
    comprobar_cabeceras(r)
    for prohibido in ("Traceback", 'File "', "FORGED", "<script>", str(web.entorno.base)):
        assert prohibido not in r.texto, "R5: el cuerpo filtra %r" % prohibido
    assert len(r.cuerpo) < 4096, "R5: la respuesta no puede volcar la salida de error"
    for linea in web.nuevas(antes):
        assert not linea.startswith("2099-"), "SEG-8: línea falsificada en el registro: %r" % linea[:80]
    assert any(" - ERROR - " in l and IP in l for l in web.nuevas(antes)), "falta la línea ERROR con la IP"
    web.doble.comportamiento = ("ok",)
    assert web.post(accion).estado == 200, "R6: tras el error la siguiente orden correcta funciona"


@pytest.mark.parametrize("accion", ACCIONES)
def test_un_fallo_no_cambia_ni_crea_archivos(web, accion):
    web.fallar(1)
    antes = arbol(web.entorno.base)
    assert web.post(accion).estado == 500
    assert arbol(web.entorno.base) == antes


@pytest.mark.parametrize("accion", ACCIONES)
def test_tras_un_fallo_la_siguiente_orden_correcta_funciona(web, accion):
    web.fallar(1)
    assert web.post(accion).estado == 500
    web.doble.comportamiento = ("ok",)
    assert web.post(accion).estado == 200
    assert len(web.doble.llamadas) == 2
    for llamada in web.doble.llamadas:
        comprobar_orden(llamada, web.esperada(accion))


# --------------------------------------------------------------------------- el registro


@pytest.mark.parametrize("accion", ACCIONES)
def test_cada_accion_correcta_deja_una_linea_info_con_la_ip_y_la_accion(web, accion):
    antes = len(web.log())
    assert web.post(accion).estado == 200
    lineas = lineas_de_accion(web, antes, accion)
    assert lineas, "falta la línea con la IP y la acción: %r" % web.nuevas(antes)
    assert any(" - INFO - " in l for l in lineas), lineas


# --------------------------------------------------------------------------- el borde: sin testigo no hay orden


@pytest.mark.parametrize("accion", ACCIONES)
def test_sin_testigo_da_403_y_no_ejecuta_nada(web, accion):
    r = web.post(accion, token=False)
    assert r.estado == 403, r.texto[:200]
    comprobar_cabeceras(r)
    sin_orden(web)


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("testigo", ["", "0" * 43, "X" * 5000, "ñ", None], ids=["vacio", "falso", "enorme", "no-ascii", "otro"])
def test_testigo_incorrecto_da_403_y_no_ejecuta_nada(web, accion, testigo):
    if testigo is None:
        testigo = web.token[:-1] + ("A" if web.token[-1] != "A" else "B")
    crudo = peticion("POST", RUTAS[accion], None, cab={"X-CSRF-Token": testigo.encode("utf-8").decode("latin-1")})
    r = web.pedir(crudo)
    assert r.estado == 403, r.texto[:200]
    sin_orden(web)


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("origen", ["http://evil.com", "null", "https://127.0.0.1", "http://127.0.0.1.evil.com", ""])
def test_origin_ajeno_con_testigo_correcto_da_403_y_no_ejecuta_nada(web, accion, origen):
    r = web.post(accion, cab={"Origin": origen})
    assert r.estado == 403, r.texto[:200]
    sin_orden(web)


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("host", ["evil.com", "localhost", "127.0.0.1.evil.com", "0.0.0.0"])
def test_host_ajeno_con_testigo_correcto_da_403_y_no_ejecuta_nada(web, accion, host):
    r = web.post(accion, host=host)
    assert r.estado == 403, r.texto[:200]
    sin_orden(web)


@pytest.mark.parametrize("accion", ACCIONES)
def test_origin_propio_si_viene_se_acepta(web, accion):
    r = web.post(accion, cab={"Origin": "http://127.0.0.1"})
    assert r.estado == 200, r.texto[:200]
    assert len(web.doble.llamadas) == 1


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("metodo", ["GET", "PUT", "DELETE"])
def test_otros_metodos_dan_404_y_no_ejecutan_nada(web, accion, metodo):
    if metodo == "GET":
        crudo = peticion("GET", RUTAS[accion], None, longitud=AUSENTE)
    else:
        crudo = peticion(metodo, RUTAS[accion], web.token, longitud=None)
    r = web.pedir(crudo)
    assert r.estado == 404, r.texto[:200]
    sin_orden(web)


@pytest.mark.parametrize("accion", ACCIONES)
def test_head_no_ejecuta_nada(web, accion):
    r = web.pedir(peticion("HEAD", RUTAS[accion], web.token, longitud=AUSENTE))
    assert r.estado != 200
    sin_orden(web)


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("sufijo", ["/", "%20", "/..", ";x", "%2e", "/x", "%00", "\\", "."])
def test_rutas_parecidas_dan_4xx_y_no_ejecutan_nada(web, accion, sufijo):
    r = web.pedir(peticion("POST", RUTAS[accion] + sufijo, web.token, longitud=None))
    assert 400 <= r.estado < 500, r.texto[:200]
    sin_orden(web)


@pytest.mark.parametrize("ruta", ["//api/reiniciar", "/api/Reiniciar", "/API/APAGAR", "/api/%72einiciar",
                                  "/api/apagar/../reiniciar", "/api/../api/apagar", "/api/reiniciar/apagar",
                                  "/reiniciar", "/apagar", "/api/reboot", "/api/poweroff", "/api/shutdown"])
def test_variantes_de_la_ruta_dan_4xx_y_no_ejecutan_nada(web, ruta):
    r = web.pedir(peticion("POST", ruta, web.token, longitud=None))
    assert 400 <= r.estado < 500, r.texto[:200]
    sin_orden(web)


@pytest.mark.parametrize("accion", ACCIONES)
def test_post_sin_content_length_da_411_y_no_ejecuta_nada(web, accion):
    r = web.pedir(peticion("POST", RUTAS[accion], web.token, longitud=AUSENTE))
    assert r.estado == 411, r.texto[:200]
    sin_orden(web)


@pytest.mark.parametrize("accion", ACCIONES)
def test_cuerpo_por_encima_del_maximo_da_413_y_no_ejecuta_nada(web, accion):
    r = web.pedir(peticion("POST", RUTAS[accion], web.token, longitud=MAX_CUERPO_BORDE + 1))
    assert r.estado == 413, r.texto[:200]
    sin_orden(web)


# --------------------------------------------------------------------------- nada del cliente entra en la orden


CONSULTAS = [
    "?comando=poweroff&x=%3B%20rm%20-rf%20%2F",
    "?a=1&&b=$(reboot)",
    "?%00=%00",
    "?orden=sudo%20-n%20/bin/sh",
    "?" + "A" * 4000,
]


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("consulta", CONSULTAS, ids=["poweroff", "sustitucion", "nul", "sudo-sh", "larga"])
def test_la_consulta_no_cambia_la_orden(web, accion, consulta):
    r = web.pedir(peticion("POST", RUTAS[accion] + consulta, web.token, longitud=None))
    assert r.estado in (200, 400, 404, 414), r.texto[:200]
    assert len(web.doble.llamadas) == (1 if r.estado == 200 else 0)
    for llamada in web.doble.llamadas:
        comprobar_orden(llamada, web.esperada(accion))


@pytest.mark.parametrize("accion", ACCIONES)
@pytest.mark.parametrize("cuerpo", [
    b'{"comando": "rm -rf /", "orden": ["sudo", "poweroff"], "shell": true}',
    b"; reboot #",
    b"\x00\xff\xfe" * 100,
    b"A" * 2000,
], ids=["json", "shell", "binario", "relleno"])
def test_el_cuerpo_y_las_cabeceras_no_cambian_la_orden(web, accion, cuerpo):
    cab = {"X-Forwarded-For": "1.2.3.4; reboot", "User-Agent": "$(poweroff)", "Referer": "http://x/;shutdown",
           "Content-Type": "text/plain", "X-Comando": "poweroff"}
    r = web.pedir(peticion("POST", RUTAS[accion], web.token, cuerpo=cuerpo, cab=cab))
    assert r.estado in (200, 400), r.texto[:200]
    assert len(web.doble.llamadas) == (1 if r.estado == 200 else 0)
    for llamada in web.doble.llamadas:
        comprobar_orden(llamada, web.esperada(accion))


# --------------------------------------------------------------------------- concurrencia y robustez


@pytest.mark.parametrize("par", [(REINICIAR, REINICIAR), (APAGAR, APAGAR), (REINICIAR, APAGAR)],
                         ids=["dos-reinicios", "dos-apagados", "reinicio-y-apagado"])
def test_dos_acciones_a_la_vez_nunca_se_ejecutan_a_la_vez(web, par):
    web.doble.pausa = 0.4
    resultados = [None, None]

    def lanzar(i):
        resultados[i] = web.post(par[i])

    hilos = [threading.Thread(target=lanzar, args=(i,)) for i in range(2)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(30)
    assert all(r is not None for r in resultados), "R4: una petición no respondió"
    estados = sorted(r.estado for r in resultados)
    assert estados[0] == 200, "al menos una acción debe ejecutarse: %r" % estados
    for r in resultados:
        assert r.estado in (200, 409, 429, 503), r.texto[:200]
        comprobar_cabeceras(r)
    assert web.doble.maximo == 1, "R2: dos órdenes del sistema se ejecutaron a la vez"
    assert len(web.doble.llamadas) == sum(1 for r in resultados if r.estado == 200)


def test_una_orden_en_curso_no_bloquea_la_lectura_del_estado(web):
    web.doble.liberar.clear()
    resultado = []
    hilo = threading.Thread(target=lambda: resultado.append(web.post(REINICIAR)))
    hilo.start()
    assert web.doble.entrada.wait(10), "la orden no llegó a lanzarse"
    r = web.pedir(peticion("GET", "/api/estado", None, longitud=AUSENTE), espera=5.0)
    assert r.estado == 200, r.texto[:200]
    web.doble.liberar.set()
    hilo.join(30)
    assert resultado and resultado[0].estado == 200


@pytest.mark.parametrize("accion", ACCIONES)
def test_repetir_la_accion_ejecuta_cada_vez_una_sola_orden_exacta(web, accion):
    for _ in range(20):
        assert web.post(accion).estado == 200
    assert len(web.doble.llamadas) == 20
    assert web.doble.maximo == 1
    for llamada in web.doble.llamadas:
        comprobar_orden(llamada, web.esperada(accion))


def test_fuzz_de_peticiones_con_semilla_cumple_los_invariantes(web):
    azar = random.Random(SEMILLA)
    comportamientos = {
        "ok": ("ok",),
        "rc": ("rc", 3, MARCA.encode("ascii")),
        "vence": ("excepcion", lambda o: subprocess.TimeoutExpired(o, 30)),
        "sin-sudo": ("excepcion", lambda o: FileNotFoundError(2, "sudo")),
    }
    esperadas = 0
    for _ in range(60):
        accion = azar.choice(ACCIONES)
        modo = azar.choice(["ok", "ninguno", "malo", "origen"])
        clave = azar.choice(sorted(comportamientos))
        web.doble.comportamiento = comportamientos[clave]
        cab = {"Origin": "http://evil.com"} if modo == "origen" else None
        token = {"ok": web.token, "origen": web.token, "ninguno": None, "malo": "z" * 43}[modo]
        r = web.pedir(peticion("POST", RUTAS[accion], token, cab=cab))
        if modo in ("ok",):
            esperadas += 1
            assert r.estado == (200 if clave == "ok" else 500), (accion, clave, r.estado, r.texto[:150])
            if clave != "ok":
                comprobar_error_limpio(web, r, (500,))
        else:
            assert r.estado == 403, (accion, modo, r.estado)
    assert len(web.doble.llamadas) == esperadas, "solo las peticiones con testigo válido lanzan la orden"
    assert web.doble.maximo == 1
    web.doble.comportamiento = ("ok",)
    assert web.post(REINICIAR).estado == 200, "R6: el servidor sigue funcionando"
