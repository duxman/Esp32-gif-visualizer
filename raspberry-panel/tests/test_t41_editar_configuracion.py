# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 18:20 +01:00
# Función: pruebas unitarias de T-41 (RF-25, RF-22, SEG-7, SEG-8): GET /api/estado y PUT /api/configuracion de la web (WebActions.py y WebServer.py).
"""Pruebas de T-41 (DA-22): editar la configuración desde la API.

Esperado (ficha de T-41, RN-19, RN-15, RF-25, SEG-7, SEG-8, RG-22, RG-28, UAT-26 del análisis; tabla
de la API de la arquitectura, «Interfaces y contratos»):

* ``GET /api/estado`` da ``token`` (el testigo del servidor), ``configuracion`` con solo las 10 claves
  de RN-19 (``repeticiones``, ``repeticiones_gif``, ``velocidad``, ``horas_apagado``, ``ancho``,
  ``alto``, ``panel_hor``, ``panel_ver``, ``primer_led``, ``posicion_vertical``; sin ``directorio``
  ni ``DEBUG``), ``editables`` (las 4 primeras), ``tiempo_en_marcha_s`` (segundos de ``/proc/uptime``,
  o ``null`` si no se puede leer), ``plazo_h`` (``Shutdown.deadline_hours``: 0, ausente o inválido
  dan 5) y ``vencido`` (tiempo en marcha >= plazo, en el límite exacto, sí; RN-15).
* Si la configuración no se puede leer (falta, vacía, JSON roto, no es un objeto…): 200 con
  ``configuracion`` ``null`` y ``error_configuracion`` (texto con el tipo, sin rutas) y no se puede
  guardar nada.
* ``PUT /api/configuracion`` (cuerpo JSON con solo claves editables) cambia solo las claves
  enviadas, conserva las demás (también ``directorio`` y ``DEBUG``) y su orden, responde 200 con
  ``vencido`` calculado con las horas nuevas y deja una línea INFO en ``web.log`` con la IP.
  Editables (RN-19): ``repeticiones`` y ``repeticiones_gif`` (entero 1 a 100), ``velocidad``
  (0,01 a 10), ``horas_apagado`` (0, o 0,25 a 24); los extremos se admiten.
* Un valor fuera de RN-19, ``NaN``, infinito, booleano, texto, ``null`` o una clave no editable da 400
  con ``error`` y ``campo`` y no cambia el archivo (ni crea temporales); una línea WARNING con la
  IP y el campo.
* Se escribe con temporal, modo 0664, ``fsync`` y ``os.replace``: un fallo al escribir deja el
  archivo anterior intacto (RF-25, RG-28).

CONTRATO QUE ESTAS PRUEBAS FIJAN (aparte del de T-38, T-39 y T-40; no está en la arquitectura:
anótalo en la ficha de T-41, «Notas», antes de implementar):

* Las rutas son ``GET /api/estado`` y ``PUT /api/configuracion``; el cuerpo del PUT es un objeto JSON
  (``application/json``). La respuesta de error es ``{"error": <texto>, "campo": <clave>}``; ``campo``
  es la clave que incumple (la primera, si hay varias) y no hace falta si el cuerpo no es un objeto.
* La configuración se localiza con ``Config.config_path()`` (``PANEL_CONFIG``); el tiempo en marcha
  se lee con ``Shutdown.uptime_seconds()`` leyendo ``Shutdown.UPTIME_FILE`` (las pruebas lo
  sustituyen por un archivo temporal) y el plazo sale de ``Shutdown.deadline_hours``.
* El guardado crea el temporal con ``tempfile.mkstemp(dir=<carpeta de la configuración>)`` llamado
  como atributo del módulo ``tempfile``, le pone modo con ``os.fchmod(fd, 0o664)``, hace
  ``os.fsync(fd)`` de ese descriptor y publica con una sola llamada a ``os.replace(temporal,
  <configuración>)``, en ese orden. Todo bajo ``WebActions._lock`` (el único ``threading.Lock`` del
  módulo, T-39): la lectura, la validación y la escritura son una sola sección crítica.
* Un fallo al escribir (cualquiera de los cuatro pasos) responde un 5xx limpio (JSON con ``error``,
  sin traza ni rutas), deja la línea ERROR en ``web.log``, no deja temporales y la siguiente
  operación correcta funciona (R6).
* Los valores recibidos que llegan al registro lo hacen con ``%r`` (sin saltos de línea sin escapar).

Preguntas abiertas que NO se prueban (la especificación no dice qué es correcto): el cuerpo ``{}``
(¿200 sin cambios o 400?); claves repetidas en el JSON; ``repeticiones`` con un float entero
(``2.0``); el valor de ``vencido`` y de ``plazo_h`` con la configuración ilegible o sin tiempo en
marcha; el estado exacto (4xx/5xx) de un PUT con la configuración ilegible; el cuerpo exacto del 200
de PUT (aparte de ``vencido``); el cuerpo más corto que ``Content-Length``; el ``Content-Type``
distinto de JSON; ``GET /api/configuracion`` y ``PUT /api/estado``.

Seguridad de las pruebas: solo se escucha en 127.0.0.1 con puerto efímero; todo se crea y se borra
en carpetas temporales (``mktemp``); ``PANEL_CONFIG`` apunta siempre a una copia temporal, así que
no se toca ``raspberry-panel/panel/configuracion.json``; no hay ``sudo``, ni apagado, ni reinicio.
"""
import json
import logging
import math
import os
import random
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ_PANEL = Path(__file__).resolve().parents[1]
CODIGO = RAIZ_PANEL / "panel"

CSP = "default-src 'self'; frame-ancestors 'none'"
AUSENTE = object()
SEMILLA = 20261207
MAX_CUERPO_BORDE = 6 * 1024 * 1024  # T-38, SEG-11
EDITABLES = ("repeticiones", "repeticiones_gif", "velocidad", "horas_apagado")
VISIBLES = EDITABLES + ("ancho", "alto", "panel_hor", "panel_ver", "primer_led", "posicion_vertical")
OCULTAS = ("directorio", "DEBUG")
IP = "127.0.0.1"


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


def peticion_put(cuerpo, token, ruta="/api/configuracion", tipo="application/json", cab=None, longitud=None):
    """PUT con ``cuerpo`` (bytes); ``longitud``: None = la del cuerpo, AUSENTE = sin cabecera, o un entero."""
    lineas = ["PUT %s HTTP/1.1" % ruta, "Host: " + IP]
    if token:
        lineas.append("X-CSRF-Token: " + token)
    lineas.append("Content-Type: " + tipo)
    if longitud is not AUSENTE:
        lineas.append("Content-Length: %d" % (len(cuerpo) if longitud is None else longitud))
    for clave, valor in (cab or {}).items():
        lineas.append("%s: %s" % (clave, valor))
    lineas.append("Connection: close")
    return ("\r\n".join(lineas) + "\r\n\r\n").encode("latin-1") + cuerpo


def peticion_get(ruta, cab=None):
    lineas = ["GET %s HTTP/1.1" % ruta, "Host: " + IP]
    for nombre, valor in (cab or {}).items():
        lineas.append("%s: %s" % (nombre, valor))
    lineas.append("Connection: close")
    return ("\r\n".join(lineas) + "\r\n\r\n").encode("latin-1")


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


def sobrantes(carpeta):
    """Lo que hay en la carpeta de datos aparte de la configuración y el registro (temporales olvidados)."""
    return sorted(n for n in os.listdir(str(carpeta)) if n != "configuracion.json" and not n.startswith("web.log"))


def candados_del_modulo(modulo):
    tipo = type(threading.Lock())
    return [v for v in vars(modulo).values() if isinstance(v, tipo)]


def escapada(ruta):
    """Cómo queda una ruta dentro de un ``%r`` del registro."""
    return repr(str(ruta))[1:-1]


def normal(ruta):
    return os.path.normcase(os.path.abspath(os.fspath(ruta)))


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
    """Servidor real en 127.0.0.1 (puerto efímero), con instrumentos que dejan pasar las llamadas reales."""
    modulos.web.setup_logging()
    servidor = modulos.web.make_server((IP, 0))
    hilo = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    hilo.start()
    ctx = SimpleNamespace(modulos=modulos, acciones=modulos.acciones, servidor=servidor, entorno=entorno,
                          datos=entorno.datos, ruta=entorno.ruta, puerto=servidor.server_address[1],
                          token=servidor.csrf_token, eventos=[], descriptores=[],
                          error_mkstemp=None, error_fchmod=None, error_fsync=None, error_replace=None)
    ctx.pedir = lambda crudo, espera=15.0: pedir(ctx.puerto, crudo, espera)
    ctx.log = lambda: (entorno.datos / "web.log").read_text(encoding="utf-8") \
        if (entorno.datos / "web.log").exists() else ""
    ctx.bytes = lambda: ctx.ruta.read_bytes() if ctx.ruta.exists() else None
    ctx.leer = lambda: json.loads(ctx.ruta.read_text(encoding="utf-8"))
    ctx.pares = lambda: json.loads(ctx.ruta.read_text(encoding="utf-8"), object_pairs_hook=list)

    archivo_uptime = entorno.base / "uptime"

    def uptime(valor):
        if valor is None:
            monkeypatch.setattr(modulos.apagado, "UPTIME_FILE", str(entorno.base / "no-hay-uptime"))
        else:
            archivo_uptime.write_text(valor if isinstance(valor, str) else "%r 0.00\n" % valor, encoding="ascii")
            monkeypatch.setattr(modulos.apagado, "UPTIME_FILE", str(archivo_uptime))

    uptime(7200.0)  # por defecto, 2 h en marcha

    carpeta_datos = normal(entorno.datos)
    en_datos = lambda ruta: normal(ruta).startswith(carpeta_datos)  # noqa: E731
    original_mkstemp, original_fsync, original_replace = tempfile.mkstemp, os.fsync, os.replace
    original_fchmod = getattr(os, "fchmod", None)

    def mkstemp(*a, **k):
        if ctx.error_mkstemp is not None and en_datos(k.get("dir") or ""):
            raise ctx.error_mkstemp
        descriptor, ruta = original_mkstemp(*a, **k)
        if en_datos(ruta):
            ctx.descriptores.append(descriptor)
            ctx.eventos.append(("mkstemp", descriptor, ruta, normal(k.get("dir") or "")))
        return descriptor, ruta

    def fchmod(descriptor, modo):
        if descriptor in ctx.descriptores:
            ctx.eventos.append(("fchmod", descriptor, modo))
            if ctx.error_fchmod is not None:
                raise ctx.error_fchmod
        if original_fchmod is not None:
            return original_fchmod(descriptor, modo)

    def fsync(descriptor):
        if descriptor in ctx.descriptores:
            ctx.eventos.append(("fsync", descriptor))
            if ctx.error_fsync is not None:
                raise ctx.error_fsync
        return original_fsync(descriptor)

    def replace(origen, destino, *a, **k):
        if en_datos(destino):
            ctx.eventos.append(("replace", normal(origen), normal(destino)))
            if ctx.error_replace is not None:
                raise ctx.error_replace
        return original_replace(origen, destino, *a, **k)

    monkeypatch.setattr(tempfile, "mkstemp", mkstemp)
    monkeypatch.setattr(os, "fchmod", fchmod, raising=False)
    monkeypatch.setattr(os, "fsync", fsync)
    monkeypatch.setattr(os, "replace", replace)

    def put_bytes(cuerpo, token=True, **k):
        testigo = ctx.token if token is True else (token or None)
        return ctx.pedir(peticion_put(cuerpo, testigo, **k))

    def put(objeto, token=True, **k):
        return put_bytes(json.dumps(objeto).encode("utf-8"), token, **k)

    def estado():
        r = ctx.pedir(peticion_get("/api/estado"))
        assert r.estado == 200, r.texto[:300]
        return r

    def escribir_config(**cambios):
        config = dict(entorno.config)
        for clave, valor in cambios.items():
            if valor is AUSENTE:
                config.pop(clave, None)
            else:
                config[clave] = valor
        ctx.ruta.write_text(json.dumps(config, indent=4), encoding="utf-8")

    def nuevas(antes):
        return [l for l in ctx.log()[antes:].splitlines() if l.strip()]

    ctx.uptime, ctx.put, ctx.put_bytes, ctx.estado = uptime, put, put_bytes, estado
    ctx.escribir_config, ctx.nuevas = escribir_config, nuevas
    yield ctx
    servidor.shutdown()
    servidor.server_close()
    hilo.join(5)


def comprobar_cabeceras(r):
    assert r.cab.get("content-security-policy") == CSP, r.cab
    assert r.cab.get("x-content-type-options") == "nosniff", r.cab
    assert r.cab.get("cache-control") == "no-store", r.cab


def comprobar_error_limpio(web, r, estados):
    """R1, R3, R5: estado esperado, JSON con «error», cabeceras de seguridad, sin trazas ni rutas."""
    assert r.estado in estados, "estado %s no está en %s: %r" % (r.estado, estados, r.texto[:200])
    comprobar_cabeceras(r)
    cuerpo = r.json()
    assert isinstance(cuerpo.get("error"), str) and cuerpo["error"], cuerpo
    for prohibido in ("Traceback", 'File "', str(web.entorno.base), escapada(web.entorno.base)):
        assert prohibido not in r.texto, "R5: el cuerpo filtra %r" % prohibido
    return cuerpo


def rechazada(web, r, campo=None, estados=(400,), antes=None, bytes_antes=None):
    """Un rechazo limpio: estado y cuerpo correctos, nada creado ni cambiado, sin temporales."""
    cuerpo = comprobar_error_limpio(web, r, estados)
    if campo is not None:
        assert cuerpo.get("campo") == campo, cuerpo
    assert sobrantes(web.datos) == [], "R2: no debe quedar ningún temporal"
    if bytes_antes is not None:
        assert web.bytes() == bytes_antes, "R2: un rechazo no cambia el archivo"
    if antes is not None:
        assert arbol(web.entorno.base) == antes, "R2: un rechazo no crea ni cambia ningún archivo"
    return cuerpo


# --------------------------------------------------------------------------- GET /api/estado


def test_estado_da_las_seis_claves_y_las_cabeceras_de_seguridad(web):
    r = web.estado()
    comprobar_cabeceras(r)
    cuerpo = r.json()
    for clave in ("token", "configuracion", "editables", "tiempo_en_marcha_s", "plazo_h", "vencido"):
        assert clave in cuerpo, "falta %r en %r" % (clave, sorted(cuerpo))
    assert cuerpo.get("error_configuracion") in (None, AUSENTE) or "error_configuracion" not in cuerpo


def test_estado_el_token_es_el_del_servidor(web):
    assert web.estado().json()["token"] == web.token


def test_estado_configuracion_trae_solo_las_diez_claves_de_rn19_con_sus_valores(web):
    cuerpo = web.estado().json()["configuracion"]
    assert sorted(cuerpo) == sorted(VISIBLES), sorted(cuerpo)
    for clave in VISIBLES:
        assert cuerpo[clave] == web.entorno.config[clave], clave


def test_estado_editables_son_las_cuatro_claves(web):
    assert set(web.estado().json()["editables"]) == set(EDITABLES)


def test_estado_no_muestra_directorio_ni_debug_ni_rutas(web):
    r = web.estado()
    for prohibido in ('"directorio"', '"DEBUG"', str(web.entorno.imagenes), escapada(web.entorno.imagenes),
                      str(web.entorno.base), escapada(web.entorno.base), "Traceback"):
        assert prohibido not in r.texto, "el estado muestra %r" % prohibido


def test_estado_refleja_el_archivo_en_cada_peticion_sin_guardar_copia(web):
    assert web.estado().json()["configuracion"]["velocidad"] == web.entorno.config["velocidad"]
    web.escribir_config(velocidad=1.5, repeticiones=7)
    cuerpo = web.estado().json()["configuracion"]
    assert cuerpo["velocidad"] == 1.5 and cuerpo["repeticiones"] == 7


def test_estado_es_de_solo_lectura_no_crea_ni_cambia_nada(web):
    antes = arbol(web.entorno.base)
    for _ in range(3):
        web.estado()
    assert arbol(web.entorno.base) == antes


@pytest.mark.parametrize("valor,plazo", [
    (5, 5), (0.25, 0.25), (24, 24), (12.5, 12.5), (0, 5), (AUSENTE, 5), (None, 5),
    (0.24, 5), (24.01, 5), (99, 5), (-1, 5), ("abc", 5), (True, 5), ("", 5), ([1], 5)])
def test_estado_plazo_h_sigue_deadline_hours_de_rn15(web, valor, plazo):
    web.escribir_config(horas_apagado=valor)
    assert web.estado().json()["plazo_h"] == plazo


@pytest.mark.parametrize("uptime,horas,vencido", [
    (17999.9, 5, False), (18000.0, 5, True), (18000.1, 5, True),
    (3599.9, 1, False), (3600.0, 1, True), (0.0, 0.25, False), (900.0, 0.25, True),
    (17999.9, 0, False), (18000.0, 0, True), (86400.0, 24, True), (86399.9, 24, False)])
def test_estado_vencido_cuando_el_tiempo_en_marcha_alcanza_el_plazo_incluido_el_limite(web, uptime, horas, vencido):
    web.escribir_config(horas_apagado=horas)
    web.uptime(uptime)
    cuerpo = web.estado().json()
    assert cuerpo["vencido"] is vencido, cuerpo
    assert cuerpo["tiempo_en_marcha_s"] == pytest.approx(uptime)


@pytest.mark.parametrize("contenido", [None, "", "abc", "   ", "\x00\x00", "-"])
def test_estado_sin_tiempo_en_marcha_no_se_cae_y_da_null(web, contenido):
    """«o null fuera de Linux» (arquitectura); un /proc/uptime vacío o roto es lo mismo (R1)."""
    web.uptime(contenido)
    r = web.estado()
    assert r.json()["tiempo_en_marcha_s"] is None, r.texto[:200]
    assert isinstance(r.json()["vencido"], bool)


ILEGIBLES = [
    ("falta", None),
    ("vacio", b""),
    ("json_roto", b'{"directorio": '),
    ("lista", b"[]"),
    ("null", b"null"),
    ("numero", b"3"),
    ("texto", b'"hola"'),
    ("binario", b"\xff\xfe\x00\x01\x02"),
    ("nul", b"\x00" * 64),
]


def _dejar_ilegible(web, contenido):
    if contenido is None:
        web.ruta.unlink()
    else:
        web.ruta.write_bytes(contenido)


@pytest.mark.parametrize("etiqueta,contenido", ILEGIBLES, ids=[e for e, _ in ILEGIBLES])
def test_estado_con_la_configuracion_ilegible_da_null_y_el_tipo_del_error_sin_rutas(web, etiqueta, contenido):
    _dejar_ilegible(web, contenido)
    r = web.estado()
    comprobar_cabeceras(r)
    cuerpo = r.json()
    assert cuerpo["configuracion"] is None, cuerpo
    assert isinstance(cuerpo.get("error_configuracion"), str) and cuerpo["error_configuracion"], cuerpo
    assert cuerpo["token"] == web.token
    for prohibido in (str(web.entorno.base), escapada(web.entorno.base), "Traceback", 'File "', "configuracion.json"):
        assert prohibido not in r.texto, "R5: el estado filtra %r" % prohibido


def test_estado_con_la_configuracion_convertida_en_carpeta_no_se_cae(web):
    web.ruta.unlink()
    web.ruta.mkdir()
    cuerpo = web.estado().json()
    assert cuerpo["configuracion"] is None and cuerpo["error_configuracion"]


def test_estado_con_valores_hostiles_en_el_archivo_responde_200(web):
    """R1: lo que ya hay en el archivo puede ser basura; mostrar el estado no puede caerse."""
    web.escribir_config(horas_apagado="x" * 100000, velocidad=float("nan"), primer_led=[None, {"a": 1}])
    r = web.estado()
    assert r.estado == 200
    assert r.json()["plazo_h"] == 5


# --------------------------------------------------------------------------- PUT: camino correcto

VALIDOS = [
    ("repeticiones", 1), ("repeticiones", 100), ("repeticiones", 50),
    ("repeticiones_gif", 1), ("repeticiones_gif", 100), ("repeticiones_gif", 3),
    ("velocidad", 0.01), ("velocidad", 10), ("velocidad", 10.0), ("velocidad", 1), ("velocidad", 0.25),
    ("horas_apagado", 0), ("horas_apagado", 0.25), ("horas_apagado", 24), ("horas_apagado", 5.5),
    ("horas_apagado", 12)]


@pytest.mark.parametrize("clave,valor", VALIDOS, ids=["%s=%r" % p for p in VALIDOS])
def test_put_valido_cambia_solo_esa_clave_y_conserva_las_demas_y_su_orden(web, clave, valor):
    antes = web.pares()
    r = web.put({clave: valor})
    assert r.estado == 200, r.texto[:300]
    comprobar_cabeceras(r)
    assert isinstance(r.json()["vencido"], bool)
    despues = web.pares()
    assert [k for k, _ in despues] == [k for k, _ in antes], "el orden de las claves cambió"
    for (k, v_antes), (_, v_despues) in zip(antes, despues):
        if k == clave:
            assert v_despues == valor and type(v_despues) is not bool
        else:
            assert v_despues == v_antes, "cambió %r" % k
    assert sobrantes(web.datos) == []


def test_put_varias_claves_a_la_vez_cambia_solo_esas(web):
    r = web.put({"repeticiones": 4, "repeticiones_gif": 9, "velocidad": 2.5, "horas_apagado": 8})
    assert r.estado == 200, r.texto[:300]
    guardado = web.leer()
    assert (guardado["repeticiones"], guardado["repeticiones_gif"], guardado["velocidad"],
            guardado["horas_apagado"]) == (4, 9, 2.5, 8)
    for clave in ("directorio", "ancho", "alto", "panel_hor", "panel_ver", "primer_led", "posicion_vertical", "DEBUG"):
        assert guardado[clave] == web.entorno.config[clave], clave


def test_put_no_toca_directorio_ni_debug_aunque_el_archivo_los_tenga(web):
    assert web.put({"velocidad": 3}).estado == 200
    guardado = web.leer()
    assert guardado["directorio"] == str(web.entorno.imagenes)
    assert guardado["DEBUG"] == web.entorno.config["DEBUG"]


def test_put_con_claves_extra_en_el_archivo_las_conserva(web):
    web.escribir_config(clave_futura={"a": [1, 2]}, otra="ñandú")
    assert web.put({"velocidad": 0.5}).estado == 200
    guardado = web.leer()
    assert guardado["clave_futura"] == {"a": [1, 2]} and guardado["otra"] == "ñandú"


def test_put_repetir_el_mismo_envio_es_idempotente(web):
    assert web.put({"repeticiones": 7}).estado == 200
    primero = web.leer()
    assert web.put({"repeticiones": 7}).estado == 200
    assert web.leer() == primero


def test_put_el_archivo_guardado_lo_carga_el_panel_y_el_estado_lo_muestra(web, modulos):
    assert web.put({"repeticiones": 6, "repeticiones_gif": 8, "velocidad": 0.75, "horas_apagado": 3}).estado == 200
    cargada = modulos.config.Config(str(web.ruta))
    assert (cargada.repeticiones, cargada.repeticiones_gif, cargada.velocidad, cargada.horas_apagado) == (6, 8, 0.75, 3)
    assert cargada.directorio == str(web.entorno.imagenes)
    mostrado = web.estado().json()["configuracion"]
    assert (mostrado["repeticiones"], mostrado["velocidad"], mostrado["horas_apagado"]) == (6, 0.75, 3)


def test_put_no_modifica_la_configuracion_del_repositorio_ni_deja_nada_en_la_copia_del_codigo(web):
    real = (CODIGO / "configuracion.json").read_bytes()
    copia = (web.entorno.codigo / "configuracion.json").read_bytes()
    assert web.put({"velocidad": 4}).estado == 200
    assert (CODIGO / "configuracion.json").read_bytes() == real
    assert (web.entorno.codigo / "configuracion.json").read_bytes() == copia


@pytest.mark.parametrize("uptime,horas,vencido", [
    (7200.0, 1, True),     # antes 5 h (no vencido); con las horas nuevas sí
    (7200.0, 2, True),     # límite exacto
    (7199.9, 2, False),
    (7200.0, 3, False),
    (7200.0, 0, False),    # 0 = 5 h
    (18000.0, 0, True),    # 0 = 5 h, límite exacto
    (7200.0, 24, False)])
def test_put_vencido_se_calcula_con_las_horas_nuevas(web, uptime, horas, vencido):
    web.uptime(uptime)
    r = web.put({"horas_apagado": horas})
    assert r.estado == 200, r.texto[:300]
    assert r.json()["vencido"] is vencido, r.json()


def test_put_sin_horas_en_el_envio_calcula_vencido_con_las_horas_guardadas(web):
    web.escribir_config(horas_apagado=1)  # 7200 s en marcha >= 1 h
    assert web.put({"velocidad": 2}).json()["vencido"] is True
    web.escribir_config(horas_apagado=6)
    assert web.put({"velocidad": 2}).json()["vencido"] is False


def test_put_deja_una_linea_info_con_la_ip_y_la_clave_sin_secretos(web):
    antes = len(web.log())
    assert web.put({"velocidad": 0.5}).estado == 200
    lineas = [l for l in web.nuevas(antes) if " - INFO - " in l and IP in l and "velocidad" in l]
    assert lineas, web.nuevas(antes)
    assert all(str(web.entorno.imagenes) not in l for l in web.nuevas(antes))


def test_put_la_respuesta_no_filtra_rutas_ni_directorio(web):
    r = web.put({"velocidad": 0.5})
    assert r.estado == 200, r.texto[:200]
    for prohibido in ('"directorio"', '"DEBUG"', str(web.entorno.base), escapada(web.entorno.base), "Traceback"):
        assert prohibido not in r.texto, prohibido


# --------------------------------------------------------------------------- PUT: cómo se escribe


def _eventos(web, tipo):
    return [e for e in web.eventos if e[0] == tipo]


def test_put_escribe_con_temporal_modo_0664_fsync_y_un_solo_replace_en_ese_orden(web):
    assert web.put({"velocidad": 0.5}).estado == 200
    marcas = [e[0] for e in web.eventos]
    assert marcas.count("mkstemp") == 1 and marcas.count("replace") == 1, web.eventos
    creado, = _eventos(web, "mkstemp")
    fd, ruta_temporal, carpeta = creado[1], creado[2], creado[3]
    assert carpeta == normal(web.datos), "el temporal va en la carpeta de la configuración (replace atómico)"
    assert normal(ruta_temporal) != normal(web.ruta)
    asignaciones = [e for e in _eventos(web, "fchmod") if e[1] == fd]
    assert asignaciones and asignaciones[-1][2] == 0o664, web.eventos
    reemplazo, = _eventos(web, "replace")
    assert reemplazo[1] == normal(ruta_temporal) and reemplazo[2] == normal(web.ruta), reemplazo
    indice_replace = web.eventos.index(reemplazo)
    assert web.eventos.index(creado) < web.eventos.index(asignaciones[-1]) < indice_replace
    sincronizaciones = [e for e in _eventos(web, "fsync") if e[1] == fd]
    assert sincronizaciones, "falta el fsync del temporal"
    assert web.eventos.index(sincronizaciones[0]) < indice_replace, "el fsync va antes del replace"
    assert not os.path.exists(ruta_temporal), "tras el replace el temporal ya no existe"
    assert sobrantes(web.datos) == []


def test_put_rechazado_no_llega_a_crear_ningun_temporal(web):
    assert web.put({"velocidad": 99}).estado == 400
    assert web.eventos == [], "un rechazo no debe tocar el disco: %r" % web.eventos


def test_put_con_el_candado_unico_tomado_espera_y_al_soltarlo_termina(web):
    candados = candados_del_modulo(web.acciones)
    assert len(candados) == 1 and candados[0] is web.acciones._lock, "WebActions debe tener un único threading.Lock"
    resultado = {}
    hilo = threading.Thread(target=lambda: resultado.setdefault("r", web.put({"velocidad": 0.4})), daemon=True)
    antes = web.bytes()
    with web.acciones._lock:
        hilo.start()
        time.sleep(0.6)
        assert "r" not in resultado, "el PUT debe esperar al candado único"
        assert web.bytes() == antes, "no se escribe sin el candado"
    hilo.join(10)
    assert resultado["r"].estado == 200
    assert web.leer()["velocidad"] == 0.4


def test_put_dos_hilos_sobre_claves_distintas_no_pierden_ninguna_actualizacion(web):
    """R2 y concurrencia: leer-modificar-escribir es una sola sección crítica (RG-28)."""
    resultados = {"a": [], "b": []}

    def hilo(nombre, clave, valores):
        for valor in valores:
            resultados[nombre].append(web.put({clave: valor}).estado)

    a = threading.Thread(target=hilo, args=("a", "repeticiones", list(range(1, 13))))
    b = threading.Thread(target=hilo, args=("b", "velocidad", [round(0.1 * i, 2) for i in range(1, 13)]))
    a.start(), b.start()
    a.join(60), b.join(60)
    assert resultados["a"] == [200] * 12 and resultados["b"] == [200] * 12, resultados
    final = web.leer()
    assert final["repeticiones"] == 12 and final["velocidad"] == 1.2, final
    assert final["directorio"] == str(web.entorno.imagenes)
    assert sobrantes(web.datos) == []


def test_put_muchos_hilos_a_la_vez_dejan_un_archivo_valido_con_uno_de_los_valores(web):
    valores = list(range(1, 25))
    estados = []

    def enviar(valor):
        estados.append(web.put({"repeticiones": valor}).estado)

    hilos = [threading.Thread(target=enviar, args=(v,)) for v in valores]
    [h.start() for h in hilos]
    [h.join(60) for h in hilos]
    assert sorted(estados) == [200] * len(valores)
    assert web.leer()["repeticiones"] in valores
    assert sobrantes(web.datos) == []


# --------------------------------------------------------------------------- PUT: un fallo al escribir (R2, R6)

FALLOS = [
    ("mkstemp", "error_mkstemp", PermissionError(13, "sin permiso")),
    ("fchmod", "error_fchmod", OSError(1, "no se puede cambiar el modo")),
    ("fsync", "error_fsync", OSError(5, "error de entrada y salida")),
    ("replace", "error_replace", PermissionError(13, "no se puede reemplazar")),
    ("disco_lleno", "error_fsync", OSError(28, "No space left on device")),
]


@pytest.mark.parametrize("etiqueta,atributo,error", FALLOS, ids=[f[0] for f in FALLOS])
def test_put_un_fallo_al_escribir_deja_el_archivo_anterior_intacto_y_se_recupera(web, etiqueta, atributo, error):
    antes = arbol(web.entorno.base)
    contenido = web.bytes()
    setattr(web, atributo, error)
    registro = len(web.log())
    r = web.put({"velocidad": 0.5})
    rechazada(web, r, estados=range(500, 600), antes=antes, bytes_antes=contenido)
    assert any(" - ERROR - " in l for l in web.nuevas(registro)), "el fallo debe dejar una línea ERROR en web.log"
    setattr(web, atributo, None)
    r = web.put({"velocidad": 0.5})
    assert r.estado == 200, "R6: tras el error, la siguiente operación correcta funciona: %s" % r.texto[:200]
    assert web.leer()["velocidad"] == 0.5
    assert sobrantes(web.datos) == []


# --------------------------------------------------------------------------- PUT: valores inválidos

INVALIDOS = []
for _clave in ("repeticiones", "repeticiones_gif"):
    for _valor in (0, 101, -1, 1.5, 100.5, 0.5, True, False, "3", "", None, [1], {"a": 1}, 10 ** 30, -10 ** 30, 2 ** 63):
        INVALIDOS.append((_clave, _valor))
for _valor in (0, 0.0099, 0.009, 10.01, 11, -0.5, -10, "1", "0,5", "", None, True, False, [0.5], {"a": 1}, 1e-320, 1e300):
    INVALIDOS.append(("velocidad", _valor))
for _valor in (0.24, 0.01, 24.01, 25, -1, -0.25, "5", "", None, True, False, [5], {"a": 1}, 1e300, -1e300, 10 ** 30):
    INVALIDOS.append(("horas_apagado", _valor))


@pytest.mark.parametrize("clave,valor", INVALIDOS, ids=["%s=%r" % p for p in INVALIDOS])
def test_put_valor_fuera_de_rn19_da_400_con_el_campo_y_no_cambia_nada(web, clave, valor):
    antes = arbol(web.entorno.base)
    registro = len(web.log())
    r = web.put({clave: valor})
    rechazada(web, r, campo=clave, antes=antes)
    lineas = [l for l in web.nuevas(registro) if " - WARNING - " in l and IP in l and clave in l]
    assert lineas, "el rechazo debe dejar una línea WARNING con la IP y el campo: %r" % web.nuevas(registro)
    assert web.eventos == []


@pytest.mark.parametrize("literal,campo", [
    (b"NaN", "velocidad"), (b"Infinity", "velocidad"), (b"-Infinity", "velocidad"), (b"1e999", "velocidad"),
    (b"-1e999", "velocidad"), (b"NaN", "horas_apagado"), (b"Infinity", "horas_apagado"),
    (b"1e999", "horas_apagado"), (b"NaN", "repeticiones"), (b"Infinity", "repeticiones_gif"),
    (b"1e999", "repeticiones")])
def test_put_nan_e_infinitos_crudos_del_json_se_rechazan_con_el_campo(web, literal, campo):
    antes = arbol(web.entorno.base)
    r = web.put_bytes(b'{"' + campo.encode() + b'": ' + literal + b"}")
    rechazada(web, r, campo=campo, antes=antes)


@pytest.mark.parametrize("clave", ["ancho", "alto", "panel_hor", "panel_ver", "primer_led", "posicion_vertical",
                                   "directorio", "DEBUG", "desconocida", "Velocidad", "velocidad ", " velocidad",
                                   "REPETICIONES", "horas-apagado", "", "__proto__", "../directorio", "a\x00b"])
def test_put_clave_no_editable_da_400_con_el_campo_y_no_cambia_nada(web, clave):
    antes = arbol(web.entorno.base)
    r = web.put({clave: 7})
    rechazada(web, r, campo=clave, antes=antes)


@pytest.mark.parametrize("clave,valor", [("directorio", "/tmp/otra"), ("DEBUG", 1), ("ancho", 99), ("primer_led", "RIGHT")])
def test_put_clave_oculta_o_visible_no_editable_no_se_acepta_ni_con_valor_valido(web, clave, valor):
    antes = arbol(web.entorno.base)
    r = web.put({clave: valor})
    rechazada(web, r, campo=clave, antes=antes)


def test_put_mezcla_de_valido_e_invalido_no_guarda_ni_lo_valido(web):
    antes = arbol(web.entorno.base)
    r = web.put({"repeticiones": 5, "velocidad": 50, "horas_apagado": 3})
    rechazada(web, r, campo="velocidad", antes=antes)


def test_put_mezcla_de_editable_y_no_editable_no_guarda_nada(web):
    antes = arbol(web.entorno.base)
    r = web.put({"repeticiones": 5, "directorio": "/otra", "velocidad": 1})
    rechazada(web, r, campo="directorio", antes=antes)


def test_put_con_dos_campos_invalidos_nombra_uno_de_ellos_y_no_cambia_nada(web):
    antes = arbol(web.entorno.base)
    r = web.put({"repeticiones": 0, "velocidad": 99})
    rechazada(web, r, antes=antes)
    assert r.json()["campo"] in ("repeticiones", "velocidad")


def test_put_un_valor_hostil_con_saltos_de_linea_no_inyecta_lineas_en_web_log(web):
    antes = arbol(web.entorno.base)
    registro = len(web.log())
    falso = "x\n2026-12-06 00:00:00,000 - FALSO - CRITICAL - boom"
    r = web.put({"velocidad": falso})
    rechazada(web, r, campo="velocidad", antes=antes)
    r = web.put({"clave\n2099-01-01 00:00:00,000 - FALSO - CRITICAL - inyectada": 1})
    rechazada(web, r, antes=antes)
    for linea in web.nuevas(registro):
        assert not linea.startswith(("2026-12-06 00:00:00", "2099-01-01 00:00:00")), linea
    assert "\nFALSO" not in web.log()[registro:] and "\n2099" not in web.log()[registro:]


# --------------------------------------------------------------------------- PUT: cuerpos que no son lo esperado

PROFUNDO = b"[" * 100000 + b"]" * 100000
CUERPOS_MALOS = [
    ("vacio", b""), ("espacios", b"   "), ("llave_abierta", b"{"), ("llave_cerrada", b"}"),
    ("lista_vacia", b"[]"), ("lista_de_objeto", b'[{"velocidad": 1}]'), ("null", b"null"), ("true", b"true"),
    ("numero", b"3"), ("texto", b'"velocidad"'), ("dos_objetos", b'{"velocidad": 1}{"velocidad": 2}'),
    ("coma_final", b'{"velocidad": 1,}'), ("comillas_simples", b"{'velocidad': 1}"), ("sin_comillas", b"{velocidad: 1}"),
    ("basura_al_final", b'{"velocidad": 1} basura'), ("nul_al_final", b'{"velocidad": 1}\x00'),
    ("utf8_roto", b'{"velocidad": 1, "x": "\xff\xfe"}'), ("solo_nul", b"\x00"), ("utf16", '{"velocidad": 1}'.encode("utf-16")),
    ("urlencoded", b"velocidad=1&repeticiones=2"), ("anidado_profundo", PROFUNDO),
    ("objeto_anidado_profundo", b'{"velocidad":' + PROFUNDO + b"}"),
    ("llaves_abiertas_100k", b"{" * 100000), ("entero_de_5000_digitos", b'{"repeticiones": ' + b"9" * 5000 + b"}"),
    ("texto_de_1_mb", b"a" * (1024 * 1024)), ("objeto_de_clave_enorme", b'{"' + b"k" * 200000 + b'": 1}'),
    ("valor_enorme", b'{"velocidad": "' + b"9" * 200000 + b'"}'),
]


@pytest.mark.parametrize("etiqueta,cuerpo", CUERPOS_MALOS, ids=[c[0] for c in CUERPOS_MALOS])
def test_put_cuerpo_que_no_es_un_objeto_json_valido_da_400_limpio_y_no_cambia_nada(web, etiqueta, cuerpo):
    antes = arbol(web.entorno.base)
    r = web.put_bytes(cuerpo)
    rechazada(web, r, antes=antes)
    assert web.eventos == []
    assert web.put({"velocidad": 0.5}).estado == 200, "R6: tras el error, la siguiente operación funciona"


# --------------------------------------------------------------------------- PUT: el borde y la configuración ilegible


def test_put_sin_testigo_o_con_testigo_ajeno_da_403_y_no_cambia_nada(web):
    antes = arbol(web.entorno.base)
    for token in (None, "", "x" * 43, web.token[:-1] + ("A" if web.token[-1] != "A" else "B"), web.token + "x"):
        r = web.put_bytes(b'{"velocidad": 0.5}', token=token)
        assert r.estado == 403, (token, r.texto[:200])
        comprobar_cabeceras(r)
    assert arbol(web.entorno.base) == antes


@pytest.mark.parametrize("origen", ["http://evil.example", "http://127.0.0.1:1", "null", "https://127.0.0.1"])
def test_put_con_origin_ajeno_da_403_y_no_cambia_nada(web, origen):
    antes = arbol(web.entorno.base)
    r = web.put({"velocidad": 0.5}, cab={"Origin": origen})
    assert r.estado == 403, r.texto[:200]
    assert arbol(web.entorno.base) == antes


def test_put_sin_content_length_da_411_y_no_cambia_nada(web):
    antes = arbol(web.entorno.base)
    r = web.put_bytes(b'{"velocidad": 0.5}', longitud=AUSENTE)
    assert r.estado == 411, r.texto[:200]
    assert arbol(web.entorno.base) == antes


def test_put_de_mas_de_6_mb_da_413_sin_cambiar_nada(web):
    antes = arbol(web.entorno.base)
    cuerpo = b'{"velocidad": 0.5}' + b" " * (MAX_CUERPO_BORDE + 1)
    r = web.put_bytes(cuerpo)
    assert r.estado == 413, r.texto[:200]
    assert arbol(web.entorno.base) == antes


@pytest.mark.parametrize("etiqueta,contenido", ILEGIBLES, ids=[e for e, _ in ILEGIBLES])
def test_put_con_la_configuracion_ilegible_no_guarda_nada(web, etiqueta, contenido):
    _dejar_ilegible(web, contenido)
    antes = arbol(web.entorno.base)
    r = web.put({"velocidad": 0.5})
    rechazada(web, r, estados=range(400, 600), antes=antes)
    assert web.eventos == [], "no se debe crear ni reemplazar nada si no se puede leer la configuración"
    assert web.estado().json()["configuracion"] is None


def test_put_se_recupera_cuando_la_configuracion_vuelve_a_ser_legible(web):
    contenido = web.bytes()
    web.ruta.write_bytes(b"{roto")
    assert web.put({"velocidad": 0.5}).estado >= 400
    web.ruta.write_bytes(contenido)
    assert web.put({"velocidad": 0.5}).estado == 200


# --------------------------------------------------------------------------- PUT: fuzzing con semilla (R1 a R6)


def _valido(clave, valor):
    """Reglas de RN-19 escritas aparte, para no deducir el esperado del código."""
    if clave not in EDITABLES or isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return False
    if isinstance(valor, float) and not math.isfinite(valor):
        return False
    if clave in ("repeticiones", "repeticiones_gif"):
        return isinstance(valor, int) and 1 <= valor <= 100
    if clave == "velocidad":
        return 0.01 <= valor <= 10
    return valor == 0 or 0.25 <= valor <= 24


def _generar(azar):
    claves = list(EDITABLES) * 3 + ["ancho", "directorio", "DEBUG", "otra", "", "velocidad "]
    valores = [lambda: azar.randint(-5, 120), lambda: azar.choice([0, 1, 100, 101, 0.25, 24, 10]),
               lambda: round(azar.uniform(-1, 30), 3) + 0.0007, lambda: azar.choice(["1", "x", "", "NaN"]),
               lambda: None, lambda: azar.choice([True, False]), lambda: [azar.randint(0, 3)],
               lambda: {"a": azar.randint(0, 3)}, lambda: azar.choice([0.01, 10, 0.009, 10.01, 0.24, 24.01])]
    return {azar.choice(claves): azar.choice(valores)() for _ in range(azar.randint(1, 4))}


def test_put_fuzz_con_semilla_solo_guarda_lo_valido_y_el_archivo_siempre_es_coherente(web):
    azar = random.Random(SEMILLA)
    modelo = web.leer()
    claves_orden = list(modelo)
    guardados = 0
    for i in range(160):
        cuerpo = _generar(azar)
        esperado_ok = all(_valido(k, v) for k, v in cuerpo.items())
        antes = web.bytes()
        r = web.put(cuerpo)
        contexto = "semilla %d, iteración %d, cuerpo %r" % (SEMILLA, i, cuerpo)
        if esperado_ok:
            assert r.estado == 200, contexto + " -> " + r.texto[:200]
            modelo.update(cuerpo)
            guardados += 1
        else:
            assert r.estado == 400, contexto + " -> %s %s" % (r.estado, r.texto[:200])
            assert web.bytes() == antes, "R2: " + contexto
        actual = web.leer()
        assert actual == modelo, contexto
        assert list(actual) == claves_orden, "el orden de las claves cambió: " + contexto
        assert sobrantes(web.datos) == [], contexto
    assert guardados >= 5, "la semilla debe producir envíos válidos para que la prueba compruebe algo"
