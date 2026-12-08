# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 16:39 +01:00
# Función: pruebas unitarias de T-40 (RF-23, SEG-8, SEG-9, SEG-11): subir imágenes validadas desde la API de la web (POST /api/imagenes, WebActions.py y WebServer.py).
"""Pruebas de T-40 (DA-22): subir imágenes validadas desde la API.

Esperado (ficha de T-40, DA-22, RN-18, RF-23, SEG-9, SEG-11, RG-26, RG-28, RG-29, UAT-24 del
análisis; tabla de la API de la arquitectura, «Interfaces y contratos»):

* ``POST /api/imagenes?nombre=<nombre>`` (cuerpo ``application/octet-stream``) publica la imagen en
  la carpeta de imágenes (``directorio``; PA-3, igual que T-39) y responde 201. El archivo queda con
  extensión en minúsculas, modo 0664 (``os.fchmod``), publicado con ``os.link(temporal, final)``,
  y deja una línea INFO en ``web.log`` con la IP y el nombre (``%r``).
* 400 con el motivo: nombre que incumple RN-18 (tras decodificar la URL), extensión o tipo falsos,
  contenido corrupto, dimensiones o frames fuera de límite, o ``Animation`` sin ningún frame o con
  ``ImageLoadError``. 409 si el nombre ya existe. Más de 5 242 880 B: rechazo (400 o 413). Sin
  100 MB libres tras guardar: 507. Carpeta inexistente o sin permiso: 503 (la misma resolución de
  T-39, también con ``DEFAULT_IMAGE_DIR`` y su WARNING). En ningún rechazo se crea ni cambia un
  archivo y no queda ningún ``.subida-*``.
* Límites exactos de RN-18, «en el límite exacto se admite»: PNG 10 000 × 1 000 px; GIF
  frames × ancho × alto ≤ 25 000 000 y ≤ 500 frames. Un frame de GIF que se sale de la pantalla
  lógica se rechaza antes de decodificarlo (RG-29).
* Dos subidas simultáneas del mismo nombre guardan una (la otra, 409); el temporal se borra siempre
  (también si algo falla a mitad) y la web borra al arrancar los ``.subida-*`` que queden (RG-28).
* El borde de T-38 sigue valiendo: sin testigo u Origen ajeno 403, sin ``Content-Length`` 411, más
  de 6 MB 413, sin efecto.

CONTRATO QUE ESTAS PRUEBAS FIJAN (aparte del de T-38 y T-39; no está en la arquitectura, anótalo en
la ficha de T-40, «Notas», antes de implementar):

* El nombre llega en el parámetro ``nombre`` de la consulta, decodificado una sola vez. Falta,
  vacío o repetido: 400. La extensión se pasa a minúsculas antes de validar y de guardar
  (``Foto.PNG`` se guarda como ``Foto.png``).
* El temporal se crea con ``tempfile.mkstemp(prefix=".subida-", suffix=<extensión en minúsculas>,
  dir=<carpeta de imágenes>)`` llamado como atributo del módulo ``tempfile``. Se pone modo con
  ``os.fchmod(fd, 0o664)`` (atributo de ``os``; las pruebas lo sustituyen por un doble porque
  Windows no lo tiene) y se publica con una sola llamada a ``os.link(temporal, final)``, después de
  la validación y del ``fchmod``. Nunca ``os.replace`` ni ``os.rename`` hacia el nombre final.
* El espacio libre se mide con ``shutil.disk_usage(<carpeta de imágenes>)`` (atributo del módulo
  ``shutil``) y su campo ``free``. Se exige ``free`` ≥ tamaño del cuerpo + 100 MB. La frontera exacta
  (100 000 000 o 104 857 600) no se prueba: pregunta abierta.
* La validación con el cargador del panel crea ``Animation.Animation(<temporal>, alto, ancho, ...)``
  del módulo ``Animation`` con la ruta del temporal (ya completo, dentro de la carpeta de imágenes,
  con la extensión) y lee ``.frames`` (lista); ``ImageLoadError`` o ``frames`` vacío dan 400. Las
  pruebas sustituyen ``Animation.Animation`` en el módulo (y en ``WebActions`` si lo importó por
  nombre).
* La subida va bajo ``WebActions._lock``, el único ``threading.Lock`` del módulo (T-39).
* ``WebActions.purge_uploads()`` (sin argumentos) borra los archivos ``.subida-*`` de la carpeta de
  imágenes y nunca lanza por un problema de carpeta o de permisos: lo anota en ``web.log`` (nivel
  WARNING o superior, con la ruta en ``%r``). ``WebServer.main()`` la llama tras ``setup_logging()``
  y antes de ``make_server(...)``.
* Un rechazo 400 deja una línea WARNING con la IP y el nombre (``%r``); un 503, una línea ERROR con
  la ruta; un fallo interno, 500 genérico (sin traza ni rutas) y ``logger.exception``.

Preguntas abiertas que NO se prueban (la especificación no dice qué es correcto): el estado
exacto entre 400 y 413 para más de 5 MB; el cuerpo exacto del 201; la frontera exacta de «100 MB»;
extensión en mayúsculas ya existente en disco (``A.PNG``); nombres que Windows no admite
(``con.png``); el estado de un fallo del sistema operativo al publicar (aquí: cualquier 5xx
genérico); nombre existente que difiere solo en mayúsculas; el orden de comprobaciones cuando hay
a la vez nombre no válido y carpeta inexistente.

Seguridad de las pruebas: solo se escucha en 127.0.0.1 con puerto efímero; todo se crea y se
borra en carpetas temporales (``mktemp``); ``DEFAULT_IMAGE_DIR`` se sustituye siempre, así que no
se toca ``/home/pi/ficheros``; no hay ``sudo``, ni apagado, ni reinicio. Las imágenes se generan
en memoria con Pillow.
"""
import collections
import importlib.util
import io
import json
import logging
import os
import random
import re
import shutil
import socket
import struct
import sys
import tempfile
import threading
import time
import zlib
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import pytest
from PIL import Image, ImageFile

RAIZ_PANEL = Path(__file__).resolve().parents[1]
CODIGO = RAIZ_PANEL / "panel"
RAIZ_REPO = RAIZ_PANEL.parent

CSP = "default-src 'self'; frame-ancestors 'none'"
AUSENTE = object()
SEMILLA = 20261206
MENSAJE_NO_EXISTE = "la carpeta de imágenes no existe"
MENSAJE_SIN_PERMISO = "sin permiso en la carpeta de imágenes"
SECRETO = "horas_apagado"  # clave de la configuración: si sale en un cuerpo, se leyó la configuración
MAX_BYTES = 5 * 1024 * 1024  # 5 242 880 (RN-18)
MAX_CUERPO_BORDE = 6 * 1024 * 1024  # T-38, SEG-11
RECHAZO_TAMANO = (400, 413)  # la ficha dice solo «rechazo»: pregunta abierta
Uso = collections.namedtuple("usage", "total used free")


def _catalogo():
    """Carga tools/valores_hostiles.py por su ruta, sin tocar sys.path."""
    spec = importlib.util.spec_from_file_location("valores_hostiles_t40", RAIZ_REPO / "tools" / "valores_hostiles.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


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
    with socket.create_connection(("127.0.0.1", puerto), timeout=espera) as s:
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


def peticion_subida(nombre, cuerpo, token, metodo="POST", ruta=None, cab=None, longitud=None):
    """POST /api/imagenes?nombre=<nombre>; ``longitud``: None = la del cuerpo, AUSENTE = sin cabecera, o un entero."""
    ruta = ruta if ruta is not None else "/api/imagenes?nombre=" + quote(nombre, safe="")
    lineas = ["%s %s HTTP/1.1" % (metodo, ruta), "Host: 127.0.0.1"]
    if token:
        lineas.append("X-CSRF-Token: " + token)
    lineas.append("Content-Type: application/octet-stream")
    if longitud is not AUSENTE:
        lineas.append("Content-Length: %d" % (len(cuerpo) if longitud is None else longitud))
    for clave, valor in (cab or {}).items():
        lineas.append("%s: %s" % (clave, valor))
    lineas.append("Connection: close")
    return ("\r\n".join(lineas) + "\r\n\r\n").encode("latin-1") + cuerpo


def peticion(metodo, ruta, cab=None):
    lineas = ["%s %s HTTP/1.1" % (metodo, ruta), "Host: 127.0.0.1"]
    for nombre, valor in (cab or {}).items():
        lineas.append("%s: %s" % (nombre, valor))
    lineas.append("Connection: close")
    return ("\r\n".join(lineas) + "\r\n\r\n").encode("latin-1")


def url(nombre):
    return "/api/imagenes/" + quote(nombre, safe="")


# --------------------------------------------------------------------------- imágenes de prueba


def png_bytes(color=(255, 0, 0), ancho=4, alto=3):
    buf = io.BytesIO()
    Image.new("RGB", (ancho, alto), color).save(buf, "PNG")
    return buf.getvalue()


def gif_bytes(color=(0, 0, 255)):
    buf = io.BytesIO()
    a = Image.new("RGB", (4, 3), color)
    b = Image.new("RGB", (4, 3), (0, 255, 0))
    a.save(buf, "GIF", save_all=True, append_images=[b], duration=100, loop=0)
    return buf.getvalue()


def gif_un_frame():
    buf = io.BytesIO()
    Image.new("RGB", (4, 3), (10, 200, 30)).save(buf, "GIF")
    return buf.getvalue()


def _trozo_png(tipo, datos):
    return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)


@lru_cache(maxsize=None)
def png_de_tamano(total):
    """PNG válido de exactamente ``total`` bytes (con un trozo auxiliar privado que Pillow ignora)."""
    base = png_bytes()
    antes_iend = len(base) - 12
    relleno = total - len(base) - 12
    return base[:antes_iend] + _trozo_png(b"prVt", b"\0" * relleno) + base[antes_iend:]


@lru_cache(maxsize=None)
def png_solido(ancho, alto):
    buf = io.BytesIO()
    Image.new("L", (ancho, alto), 7).save(buf, "PNG")
    return buf.getvalue()


def png_con_cabecera(ancho, alto):
    """PNG cuyo IHDR declara ``ancho`` × ``alto`` (con el resto de datos de un PNG pequeño): una bomba."""
    base = png_bytes()
    nuevo = _trozo_png(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0))
    return base[:8] + nuevo + base[8 + 25:]


def _ruido(ancho, alto, semilla):
    r = random.Random(semilla)
    return Image.frombytes("RGB", (ancho, alto), bytes(r.randrange(256) for _ in range(ancho * alto * 3)))


def png_corrupto():
    """PNG con la cabecera bien y los datos de imagen rotos."""
    buf = io.BytesIO()
    _ruido(40, 40, 1).save(buf, "PNG")
    datos = bytearray(buf.getvalue())
    for i in range(len(datos) // 2, len(datos) // 2 + 8):
        datos[i] ^= 0xFF
    return bytes(datos)


def png_truncado():
    buf = io.BytesIO()
    _ruido(40, 40, 2).save(buf, "PNG")
    datos = buf.getvalue()
    return datos[: len(datos) // 2]


def gif_truncado():
    """GIF con cabecera y descriptor bien, cortado en medio del primer frame."""
    marcos = [_ruido(30, 30, 10 + i) for i in range(3)]
    buf = io.BytesIO()
    marcos[0].save(buf, "GIF", save_all=True, append_images=marcos[1:], duration=100, loop=0)
    datos = buf.getvalue()
    inicio = datos.index(b"\x2c", 13 + 768)
    return datos[: inicio + 40]


def jpeg_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (1, 2, 3)).save(buf, "JPEG")
    return buf.getvalue()


@lru_cache(maxsize=None)
def gif_de_frames(n, ancho=1, alto=1):
    """GIF animado de ``n`` frames distintos."""
    marcos = [Image.new("RGB", (ancho, alto), (i % 256, (i // 256) % 256, 7)) for i in range(n)]
    buf = io.BytesIO()
    marcos[0].save(buf, "GIF", save_all=True, append_images=marcos[1:], duration=20, loop=0)
    datos = buf.getvalue()
    comprobar = Image.open(io.BytesIO(datos))
    assert comprobar.n_frames == n, "precondición de la prueba: el GIF debe tener %d frames" % n
    return datos


@lru_cache(maxsize=None)
def gif_dos_frames_grandes(ancho, alto):
    """GIF de dos frames distintos de ``ancho`` × ``alto`` (pantalla lógica de ese tamaño)."""
    marcos = []
    for indice in (0, 1):
        im = Image.new("P", (ancho, alto), indice)
        im.putpalette([0, 0, 0, 255, 0, 0] + [0] * 762)
        marcos.append(im)
    buf = io.BytesIO()
    marcos[0].save(buf, "GIF", save_all=True, append_images=marcos[1:], duration=100, loop=0)
    datos = buf.getvalue()
    comprobar = Image.open(io.BytesIO(datos))
    assert comprobar.size == (ancho, alto) and comprobar.n_frames == 2, "precondición de la prueba"
    return datos


@lru_cache(maxsize=None)
def gif_frame_desbordado():
    """RG-29: pantalla lógica de 10 × 10 y un 2.º frame que declara 4 000 × 4 000."""

    def uno(tamano, indice):
        im = Image.new("P", tamano, indice)
        im.putpalette([0, 0, 0, 255, 0, 0] + [0] * 762)
        buf = io.BytesIO()
        im.save(buf, "GIF")
        return buf.getvalue()

    def bloques(datos):
        indicadores = datos[10]
        tabla = 7 + 3 * (2 << (indicadores & 7)) if indicadores & 0x80 else 7
        return datos[6 + tabla:]

    datos = uno((10, 10), 0)[:-1] + bloques(uno((4000, 4000), 1))
    comprobar = Image.open(io.BytesIO(datos))
    assert comprobar.size == (10, 10) and comprobar.n_frames == 2, "precondición de la prueba"
    comprobar.seek(1)
    assert comprobar.tile[0][1] == (0, 0, 4000, 4000), "precondición: el frame 2 declara 4000x4000"
    return datos


# --------------------------------------------------------------------------- estado del disco


def instantanea(carpeta):
    """Nombre -> (tamaño, mtime, contenido) de todo lo que hay en la carpeta (sin seguir enlaces)."""
    resultado = {}
    for p in sorted(Path(carpeta).iterdir()):
        st = p.lstat()
        contenido = p.read_bytes() if p.is_file() and not p.is_symlink() else None
        resultado[p.name] = (st.st_size, st.st_mtime_ns, contenido)
    return resultado


def arbol(base):
    """Todo el entorno de la prueba (rutas relativas -> tamaño y mtime), salvo el registro de la web."""
    resultado = {}
    for raiz, carpetas, archivos in os.walk(str(base)):
        for nombre in carpetas + archivos:
            if nombre.startswith("web.log"):
                continue
            p = Path(raiz) / nombre
            st = p.lstat()
            # las carpetas solo por existencia: crear o borrar un temporal cambia su mtime
            resultado[str(p.relative_to(base))] = None if p.is_dir() and not p.is_symlink() else (st.st_size, st.st_mtime_ns)
    return resultado


def temporales(carpeta):
    return sorted(n for n in os.listdir(str(carpeta)) if n.startswith(".subida-"))


def candados_del_modulo(modulo):
    tipo = type(threading.Lock())
    return [v for v in vars(modulo).values() if isinstance(v, tipo)]


def escapada(ruta):
    """Cómo queda una ruta dentro de un ``%r`` del registro."""
    return repr(str(ruta))[1:-1]


# --------------------------------------------------------------------------- fixtures


@pytest.fixture
def entorno(tmp_path_factory, monkeypatch):
    """Copia de panel/, carpeta de datos con su configuración, carpeta de imágenes y carpeta por defecto."""
    if not (CODIGO / "WebActions.py").exists():
        pytest.fail("raspberry-panel/panel/WebActions.py no existe (T-39)")
    base = tmp_path_factory.mktemp("w")
    codigo, datos, imagenes, defecto = base / "panel", base / "datos", base / "img", base / "def"
    for carpeta in (codigo, datos, imagenes, defecto, codigo / "web"):
        carpeta.mkdir()
    for fichero in CODIGO.glob("*.py"):
        shutil.copy(fichero, codigo)
    shutil.copy(CODIGO / "configuracion.json", codigo)
    config = json.loads((CODIGO / "configuracion.json").read_text(encoding="utf-8"))
    config["directorio"] = str(imagenes)
    (datos / "configuracion.json").write_text(json.dumps(config), encoding="utf-8")
    for nombre in ("index.html", "app.js", "estilo.css"):
        (codigo / "web" / nombre).write_bytes(b"x\n")
    monkeypatch.setenv("PANEL_CONFIG", str(datos / "configuracion.json"))
    return SimpleNamespace(base=base, codigo=codigo, datos=datos, imagenes=imagenes, defecto=defecto, config=config)


@pytest.fixture
def modulos(entorno, monkeypatch):
    """Importa WebServer, WebActions y Animation desde la copia, sin dejar rastro en sys.modules."""
    nombres = [f.stem for f in entorno.codigo.glob("*.py")]
    guardados = {n: sys.modules.pop(n) for n in nombres if n in sys.modules}
    monkeypatch.syspath_prepend(str(entorno.codigo))
    import WebServer  # noqa: E402
    import WebActions  # noqa: E402
    import Animation  # noqa: E402

    assert Path(WebActions.__file__).resolve().parent == entorno.codigo.resolve()
    monkeypatch.setattr(WebActions, "DEFAULT_IMAGE_DIR", str(entorno.defecto))
    yield SimpleNamespace(web=WebServer, acciones=WebActions, animacion=Animation)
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
    servidor = modulos.web.make_server(("127.0.0.1", 0))
    hilo = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    hilo.start()
    ctx = SimpleNamespace(modulos=modulos, acciones=modulos.acciones, servidor=servidor, entorno=entorno,
                          imagenes=entorno.imagenes, defecto=entorno.defecto, datos=entorno.datos,
                          puerto=servidor.server_address[1], token=servidor.csrf_token,
                          enlaces=[], fchmods=[], mkstemps=[], usos=[], reemplazos=[], eventos=[],
                          libre=10 * 1024 ** 3, error_mkstemp=None, error_enlace=None, error_fchmod=None)
    ctx.pedir = lambda crudo, espera=15.0: pedir(ctx.puerto, crudo, espera)
    ctx.log = lambda: (entorno.datos / "web.log").read_text(encoding="utf-8") \
        if (entorno.datos / "web.log").exists() else ""

    def en_carpeta(ruta, carpeta=None):
        try:
            return os.path.normcase(os.path.abspath(os.fspath(ruta))).startswith(
                os.path.normcase(os.path.abspath(str(carpeta or entorno.imagenes))))
        except TypeError:
            return False

    original_link, original_fchmod = os.link, getattr(os, "fchmod", None)
    original_mkstemp, original_uso = tempfile.mkstemp, shutil.disk_usage

    def enlace(origen, destino, *a, **k):
        carpeta = Path(os.fspath(destino)).parent
        ctx.enlaces.append(SimpleNamespace(
            origen=os.fspath(origen), destino=os.fspath(destino),
            tamano_origen=os.path.getsize(os.fspath(origen)) if os.path.exists(os.fspath(origen)) else None,
            destino_existia=os.path.lexists(os.fspath(destino)),
            visibles=sorted(p.name for p in carpeta.iterdir()
                            if not p.name.startswith(".") and p.suffix.lower() in (".png", ".gif"))))
        if ctx.error_enlace is not None:
            raise ctx.error_enlace
        return original_link(origen, destino, *a, **k)

    def fchmod(descriptor, modo):
        ctx.fchmods.append((descriptor, modo, len(ctx.enlaces)))
        if ctx.error_fchmod is not None:
            raise ctx.error_fchmod
        if original_fchmod is not None:
            return original_fchmod(descriptor, modo)

    def mkstemp(*a, **k):
        if ctx.error_mkstemp is not None and en_carpeta(k.get("dir", "")):
            raise ctx.error_mkstemp
        descriptor, ruta = original_mkstemp(*a, **k)
        ctx.mkstemps.append(SimpleNamespace(args=a, kwargs=k, ruta=ruta))
        return descriptor, ruta

    def uso(ruta, *a, **k):
        ctx.usos.append(os.fspath(ruta))
        return Uso(ctx.libre * 2, ctx.libre // 2, ctx.libre)

    def vigilar(nombre):
        original = getattr(os, nombre)

        def envuelta(origen, destino, *a, **k):
            ctx.reemplazos.append((nombre, os.fspath(origen), os.fspath(destino)))
            return original(origen, destino, *a, **k)

        monkeypatch.setattr(os, nombre, envuelta)

    monkeypatch.setattr(os, "link", enlace)
    monkeypatch.setattr(os, "fchmod", fchmod, raising=False)
    monkeypatch.setattr(tempfile, "mkstemp", mkstemp)
    monkeypatch.setattr(shutil, "disk_usage", uso)
    vigilar("replace")
    vigilar("rename")

    def subir(nombre, cuerpo, token=True, **k):
        testigo = ctx.token if token is True else (token or None)
        return ctx.pedir(peticion_subida(nombre, cuerpo, testigo, **k))

    def get(ruta, cab=None):
        return ctx.pedir(peticion("GET", ruta, cab))

    def escribir_config(**cambios):
        config = dict(entorno.config)
        for clave, valor in cambios.items():
            if valor is AUSENTE:
                config.pop(clave, None)
            else:
                config[clave] = valor
        (entorno.datos / "configuracion.json").write_text(json.dumps(config), encoding="utf-8")

    def sustituir_animacion(clase):
        monkeypatch.setattr(modulos.animacion, "Animation", clase)
        if isinstance(getattr(modulos.acciones, "Animation", None), type):
            monkeypatch.setattr(modulos.acciones, "Animation", clase)

    ctx.subir, ctx.get, ctx.escribir_config, ctx.sustituir_animacion = subir, get, escribir_config, sustituir_animacion
    ctx.en_carpeta = en_carpeta
    yield ctx
    servidor.shutdown()
    servidor.server_close()
    hilo.join(5)


def comprobar_cabeceras(r):
    assert r.cab.get("content-security-policy") == CSP, r.cab
    assert r.cab.get("x-content-type-options") == "nosniff", r.cab
    assert r.cab.get("cache-control") == "no-store", r.cab


def comprobar_error_limpio(web, r, estados):
    """R1, R3, R5: estado esperado, JSON con «error», cabeceras de seguridad, sin trazas, rutas ni configuración."""
    assert r.estado in estados, "estado %s no está en %s: %r" % (r.estado, estados, r.texto[:200])
    comprobar_cabeceras(r)
    cuerpo = r.json()
    assert isinstance(cuerpo.get("error"), str) and cuerpo["error"], cuerpo
    for prohibido in ("Traceback", SECRETO, str(web.entorno.base), escapada(web.entorno.base)):
        assert prohibido not in r.texto, "R5: el cuerpo filtra %r" % prohibido


def rechazada(web, r, estados=(400,), antes=None):
    """Un rechazo limpio: estado y cuerpo correctos, nada creado ni cambiado en todo el entorno, sin temporales."""
    comprobar_error_limpio(web, r, estados)
    assert temporales(web.imagenes) == [], "el temporal .subida-* debe borrarse siempre"
    if antes is not None:
        assert arbol(web.entorno.base) == antes, "R2: un rechazo no crea ni cambia ningún archivo"


class AnimacionFalsa:
    """Doble de Animation.Animation que graba lo que recibe."""

    llamadas = []

    def __init__(self, fichero, *args, **kwargs):
        self.fichero, self.args, self.kwargs = fichero, args, kwargs
        self.existe = os.path.exists(fichero)
        self.tamano = os.path.getsize(fichero) if self.existe else None
        self.visibles = sorted(p.name for p in Path(fichero).parent.iterdir()
                               if not p.name.startswith(".") and p.suffix.lower() in (".png", ".gif"))
        type(self).llamadas.append(self)
        self.frames = self.generar()

    def generar(self):
        return [object()]


def animacion(frames=1, error=None, excepcion=None):
    class Falsa(AnimacionFalsa):
        llamadas = []

        def generar(self):
            if error is not None:
                raise error
            if excepcion is not None:
                raise excepcion
            return [object() for _ in range(frames)]

    return Falsa


# --------------------------------------------------------------------------- subir: camino correcto


def test_subir_un_png_valido_lo_publica_con_201_con_los_mismos_bytes_y_deja_una_linea_info(web):
    cuerpo = png_bytes((9, 8, 7), 6, 5)
    antes = web.log()
    r = web.subir("foto nueva.png", cuerpo)
    assert r.estado == 201, r.texto[:200]
    comprobar_cabeceras(r)
    assert (web.imagenes / "foto nueva.png").read_bytes() == cuerpo
    assert temporales(web.imagenes) == []
    assert sorted(os.listdir(str(web.imagenes))) == ["foto nueva.png"]
    nuevo = web.log()[len(antes):]
    lineas = [l for l in nuevo.splitlines() if "127.0.0.1" in l and repr("foto nueva.png") in l and " - INFO - " in l]
    assert lineas, "falta la línea INFO con la IP y el nombre (con %%r) en web.log: %r" % nuevo
    # y la API de T-39 la ve
    assert {"nombre": "foto nueva.png", "bytes": len(cuerpo)} in web.get("/api/imagenes").json()
    servida = web.get(url("foto nueva.png"))
    assert servida.estado == 200 and servida.cuerpo == cuerpo


def test_subir_un_gif_animado_y_uno_de_un_solo_frame(web):
    animado, quieto = gif_bytes(), gif_un_frame()
    assert web.subir("anim.gif", animado).estado == 201
    assert web.subir("quieto.gif", quieto).estado == 201
    assert (web.imagenes / "anim.gif").read_bytes() == animado
    assert (web.imagenes / "quieto.gif").read_bytes() == quieto
    assert temporales(web.imagenes) == []


def test_subir_guarda_la_extension_en_minusculas(web):
    assert web.subir("Foto.PNG", png_bytes()).estado == 201
    assert web.subir("Otra.GiF", gif_bytes()).estado == 201
    assert sorted(os.listdir(str(web.imagenes))) == ["Foto.png", "Otra.gif"]


def test_subir_admite_espacios_guiones_puntos_y_los_100_caracteres(web):
    largo = "a" * 96 + ".png"
    assert len(largo) == 100
    for nombre in ("a b-c_d.e.png", largo, "x.png.png", "1.gif"):
        cuerpo = gif_bytes() if nombre.endswith(".gif") else png_bytes()
        assert web.subir(nombre, cuerpo).estado == 201, nombre
        assert (web.imagenes / nombre).exists(), nombre


def test_subir_pone_modo_0664_con_fchmod_antes_de_publicar(web):
    assert web.subir("modo.png", png_bytes()).estado == 201
    assert len(web.fchmods) == 1, "un único os.fchmod por subida (RG-26)"
    _, modo, enlaces_antes = web.fchmods[0]
    assert modo == 0o664
    assert enlaces_antes == 0, "el modo se pone al temporal, antes de publicarlo con os.link"
    if os.name == "posix":
        assert (web.imagenes / "modo.png").stat().st_mode & 0o777 == 0o664


def test_subir_publica_con_un_unico_os_link_desde_un_temporal_completo(web):
    animacion_falsa = animacion(frames=1)
    web.sustituir_animacion(animacion_falsa)
    cuerpo = png_bytes((1, 2, 3), 7, 7)
    assert web.subir("p.png", cuerpo).estado == 201
    assert len(web.enlaces) == 1
    e = web.enlaces[0]
    assert os.path.dirname(os.path.abspath(e.origen)) == os.path.abspath(str(web.imagenes))
    assert os.path.basename(e.origen).startswith(".subida-") and e.origen.endswith(".png")
    assert os.path.abspath(e.destino) == os.path.abspath(str(web.imagenes / "p.png"))
    assert e.tamano_origen == len(cuerpo), "se publica el temporal entero, nunca a medias"
    assert e.destino_existia is False
    assert e.visibles == [], "mientras se valida, el panel no ve ningún .png ni .gif (glob del panel)"
    assert [x for x in web.reemplazos if x[2].startswith(str(web.imagenes))] == [], \
        "ni os.replace ni os.rename hacia la carpeta: sobrescribirían un nombre existente (DA-22, b)"
    # Animation vio el temporal completo, antes de publicar, con su extensión
    assert len(animacion_falsa.llamadas) == 1
    visto = animacion_falsa.llamadas[0]
    assert os.path.abspath(visto.fichero) == os.path.abspath(e.origen)
    assert visto.existe and visto.tamano == len(cuerpo) and visto.visibles == []


def test_subir_crea_el_temporal_con_prefijo_y_extension_en_la_carpeta_de_imagenes(web):
    assert web.subir("T.GIF", gif_bytes()).estado == 201
    assert len(web.mkstemps) == 1
    m = web.mkstemps[0]
    assert m.kwargs.get("prefix") == ".subida-" and m.kwargs.get("suffix") == ".gif", m.kwargs
    assert os.path.dirname(os.path.abspath(m.ruta)) == os.path.abspath(str(web.imagenes))
    assert not os.path.exists(m.ruta), "el temporal se borra siempre"


def test_subir_mide_el_espacio_libre_en_la_carpeta_de_imagenes(web):
    assert web.subir("e.png", png_bytes()).estado == 201
    assert web.usos, "shutil.disk_usage no se consultó"
    assert all(os.path.abspath(u) == os.path.abspath(str(web.imagenes)) or web.en_carpeta(u) for u in web.usos), web.usos


def test_subir_sin_tocar_nada_mas_deja_el_resto_de_la_carpeta_intacto(web):
    (web.imagenes / "vieja.png").write_bytes(png_bytes((5, 5, 5)))
    (web.imagenes / "nota.txt").write_bytes(b"texto")
    (web.imagenes / ".oculta.png").write_bytes(b"o")
    previo = instantanea(web.imagenes)
    assert web.subir("nueva.png", png_bytes()).estado == 201
    despues = instantanea(web.imagenes)
    assert {n: v for n, v in despues.items() if n != "nueva.png"} == previo


# --------------------------------------------------------------------------- límites de RN-18


def test_el_tamano_exacto_de_5_mb_se_admite(web):
    cuerpo = png_de_tamano(MAX_BYTES)
    assert len(cuerpo) == MAX_BYTES
    r = web.subir("justo.png", cuerpo)
    assert r.estado == 201, r.texto[:200]
    assert (web.imagenes / "justo.png").stat().st_size == MAX_BYTES


def test_un_byte_por_encima_de_5_mb_se_rechaza_sin_crear_nada(web):
    cuerpo = png_de_tamano(MAX_BYTES + 1)
    antes = arbol(web.entorno.base)
    rechazada(web, web.subir("grande.png", cuerpo), RECHAZO_TAMANO, antes)


def test_un_cuerpo_por_encima_de_6_mb_da_413_sin_leerlo_ni_crear_nada(web):
    antes = arbol(web.entorno.base)
    r = web.pedir(peticion_subida("enorme.png", b"", web.token, longitud=MAX_CUERPO_BORDE + 1))
    rechazada(web, r, (413,), antes)


def test_png_en_el_limite_exacto_de_10000_por_1000_se_admite(web):
    r = web.subir("ancho.png", png_solido(10000, 1000))
    assert r.estado == 201, r.texto[:200]


@pytest.mark.parametrize("ancho,alto", [(10001, 1), (10000, 1001), (1, 1001), (10001, 1001)])
def test_png_por_encima_del_limite_de_dimensiones_se_rechaza(web, ancho, alto):
    antes = arbol(web.entorno.base)
    rechazada(web, web.subir("dim.png", png_solido(ancho, alto)), (400,), antes)


def test_png_que_declara_dimensiones_gigantes_se_rechaza_sin_caerse(web):
    antes = arbol(web.entorno.base)
    rechazada(web, web.subir("bomba.png", png_con_cabecera(60000, 60000)), (400,), antes)
    assert web.subir("despues.png", png_bytes()).estado == 201  # R6


def test_gif_de_500_frames_se_admite_y_el_de_501_se_rechaza(web):
    r = web.subir("f500.gif", gif_de_frames(500))
    assert r.estado == 201, r.texto[:200]
    antes = arbol(web.entorno.base)
    rechazada(web, web.subir("f501.gif", gif_de_frames(501)), (400,), antes)


def test_gif_en_el_limite_exacto_de_25_millones_de_pixeles_se_admite(web):
    cuerpo = gif_dos_frames_grandes(5000, 2500)  # 2 × 5000 × 2500 = 25 000 000
    r = web.subir("limite.gif", cuerpo)
    assert r.estado == 201, r.texto[:200]


def test_gif_por_encima_de_25_millones_de_pixeles_se_rechaza(web):
    cuerpo = gif_dos_frames_grandes(5000, 2501)  # 25 010 000
    antes = arbol(web.entorno.base)
    rechazada(web, web.subir("pasado.gif", cuerpo), (400,), antes)


def test_gif_con_un_frame_fuera_de_la_pantalla_logica_se_rechaza_antes_de_decodificarlo(web, monkeypatch):
    cuerpo = gif_frame_desbordado()
    cargados = []
    original = ImageFile.ImageFile.load

    def vigilante(self, *a, **k):
        cargados.append(tuple(self.size))
        return original(self, *a, **k)

    monkeypatch.setattr(ImageFile.ImageFile, "load", vigilante)
    antes = arbol(web.entorno.base)
    r = web.subir("desborde.gif", cuerpo)
    rechazada(web, r, (400,), antes)
    assert (4000, 4000) not in cargados, "RG-29: el frame de 4000x4000 no se decodifica: %s" % cargados[-5:]


# --------------------------------------------------------------------------- nombres inválidos y hostiles


NOMBRES_INVALIDOS = [
    ("ruta relativa", "../x.png"), ("ruta con barra invertida", "..\\x.png"), ("subcarpeta", "a/b.png"),
    ("barra invertida", "a\\b.png"), ("ruta absoluta", "/etc/passwd.png"), ("oculto", ".oculta.png"),
    ("solo extensión", ".png"), ("otra extensión", "x.txt"), ("sin extensión", "x"), ("doble extensión", "x.png.exe"),
    ("extensión jpg", "x.jpg"), ("acabado en espacio", "x.png "), ("101 caracteres", "a" * 97 + ".png"),
    ("eñe", "ñ.png"), ("NUL", "a\x00b.png"), ("salto de línea", "a\nb.png"), ("tabulador", "a\tb.png"),
    ("porcentaje", "a%b.png"), ("doble codificado", "%2e%2e%2fx.png"), ("coma", "a,b.png"),
    ("punto y coma", "a;b.png"), ("emoji", "😀.png"), ("RLO", "a‮gnp.png"), ("dos puntos", "a:b.png"),
    ("comodín", "a*.png"), ("comillas", "a'b.png"), ("html", "<b>.png"),
]


@pytest.mark.parametrize("etiqueta,nombre", NOMBRES_INVALIDOS, ids=[e for e, _ in NOMBRES_INVALIDOS])
def test_nombre_que_incumple_rn18_da_400_y_no_toca_nada(web, etiqueta, nombre):
    (web.imagenes / "previa.png").write_bytes(png_bytes())
    antes = arbol(web.entorno.base)
    rechazada(web, web.subir(nombre, png_bytes()), (400,), antes)


def test_un_rechazo_por_nombre_deja_un_warning_con_la_ip_y_el_nombre_con_repr(web):
    antes = web.log()
    assert web.subir("x.txt", png_bytes()).estado == 400
    nuevo = web.log()[len(antes):]
    assert [l for l in nuevo.splitlines() if " - WARNING - " in l and "127.0.0.1" in l and repr("x.txt") in l], nuevo


def test_el_nombre_no_inyecta_lineas_falsas_en_el_registro(web):
    web.subir("a\nFORGED - 127.0.0.1 - ERROR - falso.png", png_bytes())
    web.subir("a%0d%0aFORGED.png", png_bytes())
    for linea in web.log().splitlines():
        assert not linea.startswith("FORGED"), "línea inyectada: %r" % linea


@pytest.mark.parametrize("consulta", ["/api/imagenes", "/api/imagenes?", "/api/imagenes?nombre=", "/api/imagenes?otro=a.png",
                                      "/api/imagenes?nombre=a.png&nombre=b.png", "/api/imagenes?nombre=a.png&nombre="],
                         ids=["sin consulta", "consulta vacía", "nombre vacío", "otro parámetro", "nombre repetido", "repetido y vacío"])
def test_falta_el_nombre_o_viene_repetido_da_400_y_no_crea_nada(web, consulta):
    antes = arbol(web.entorno.base)
    r = web.pedir(peticion_subida("", png_bytes(), web.token, ruta=consulta))
    rechazada(web, r, (400,), antes)


def test_valores_hostiles_del_catalogo_como_nombre_no_crean_nada_ni_se_caen(web):
    catalogo = _catalogo()
    valores = [(e, v) for e, v in catalogo.textos_hostiles() + catalogo.ataques_web() if isinstance(v, str) and len(v) < 3000]
    valores.append(("5000 caracteres", "a" * 5000 + ".png"))
    antes = arbol(web.entorno.base)
    for etiqueta, valor in valores:
        r = web.subir(valor, png_bytes())
        assert 400 <= r.estado < 500, "%s: estado %s" % (etiqueta, r.estado)
        assert "Traceback" not in r.texto and str(web.entorno.base) not in r.texto, etiqueta
    assert arbol(web.entorno.base) == antes and temporales(web.imagenes) == []
    assert web.subir("tras-los-hostiles.png", png_bytes()).estado == 201  # R6


def test_fuzz_de_nombres_con_semilla_solo_se_guardan_los_que_cumplen_rn18(web):
    azar = random.Random(SEMILLA)
    alfabeto = "ab. _-/\\%9ñ\n;"
    vistos = set()
    for i in range(60):
        base = "".join(azar.choice(alfabeto) for _ in range(azar.randint(0, 6)))
        extension = azar.choice([".png", ".PNG", ".gif", ".Gif", ".jpg", ".png ", ""])
        nombre = base + extension
        valido = (re.fullmatch(r"[A-Za-z0-9_ .\-]{1,100}", nombre, re.ASCII) is not None and not nombre.startswith(".")
                  and nombre[-4:].lower() in (".png", ".gif"))
        cuerpo = gif_bytes() if nombre[-4:].lower() == ".gif" else png_bytes()
        r = web.subir(nombre, cuerpo)
        assert r.estado < 500, "semilla %d, %r: R1" % (SEMILLA, nombre)
        if not valido:
            assert r.estado == 400, "semilla %d, %r debía rechazarse" % (SEMILLA, nombre)
            continue
        clave = nombre[:-4] + nombre[-4:].lower()
        if clave.lower() in vistos:
            assert r.estado == 409, "semilla %d, %r ya existe" % (SEMILLA, nombre)
        else:
            assert r.estado == 201, "semilla %d, %r debía guardarse (%s)" % (SEMILLA, nombre, r.texto[:100])
            assert (web.imagenes / clave).exists(), clave
            vistos.add(clave.lower())
    assert len(os.listdir(str(web.imagenes))) == len(vistos) and temporales(web.imagenes) == []
    assert sorted(os.listdir(str(web.entorno.base))) == ["datos", "def", "img", "panel"], "nada fuera de la carpeta"


# --------------------------------------------------------------------------- contenido inválido


CONTENIDOS_FALSOS = [
    ("vacío", "a.png", lambda: b""), ("texto como png", "a.png", lambda: b"esto no es una imagen\n" * 20),
    ("html como png", "a.png", lambda: b"<html><script>alert(1)</script></html>"),
    ("svg como png", "a.png", lambda: b'<svg xmlns="http://www.w3.org/2000/svg"/>'),
    ("jpeg como png", "a.png", jpeg_bytes), ("gif como png", "a.png", gif_bytes), ("png como gif", "a.gif", png_bytes),
    ("jpeg como gif", "a.gif", jpeg_bytes), ("ceros", "a.png", lambda: b"\0" * 4096),
    ("cabecera png sola", "a.png", lambda: b"\x89PNG\r\n\x1a\n"), ("cabecera gif sola", "a.gif", lambda: b"GIF89a"),
    ("png truncado", "a.png", png_truncado), ("png con datos rotos", "a.png", png_corrupto),
    ("gif truncado", "a.gif", gif_truncado), ("png más basura delante", "a.png", lambda: b"junk" + png_bytes()),
    ("binario aleatorio", "a.png", lambda: bytes(random.Random(SEMILLA).randrange(256) for _ in range(5000))),
]


@pytest.mark.parametrize("etiqueta,nombre,generar", CONTENIDOS_FALSOS, ids=[e for e, _, _ in CONTENIDOS_FALSOS])
def test_contenido_falso_o_corrupto_da_400_y_no_deja_nada(web, etiqueta, nombre, generar):
    antes = arbol(web.entorno.base)
    rechazada(web, web.subir(nombre, generar()), (400,), antes)


def test_un_rechazo_por_contenido_deja_un_warning_con_la_ip_y_el_nombre(web):
    antes = web.log()
    assert web.subir("falso.png", b"no soy una imagen").estado == 400
    nuevo = web.log()[len(antes):]
    assert [l for l in nuevo.splitlines() if " - WARNING - " in l and "127.0.0.1" in l and repr("falso.png") in l], nuevo


def test_cuerpo_mas_corto_que_su_content_length_da_400_sin_colgarse(web):
    antes = arbol(web.entorno.base)
    cuerpo = png_bytes()
    inicio = time.monotonic()
    r = web.pedir(peticion_subida("corto.png", cuerpo, web.token, longitud=len(cuerpo) + 500), espera=8.0)
    assert time.monotonic() - inicio < 8.0, "R4"
    rechazada(web, r, (400,), antes)
    assert web.subir("luego.png", png_bytes()).estado == 201  # R6


def test_animation_con_image_load_error_o_sin_frames_da_400_y_con_un_frame_se_publica(web):
    antes = arbol(web.entorno.base)
    web.sustituir_animacion(animacion(error=web.modulos.animacion.ImageLoadError("no carga")))
    rechazada(web, web.subir("a.png", png_bytes()), (400,), antes)
    web.sustituir_animacion(animacion(frames=0))
    rechazada(web, web.subir("a.png", png_bytes()), (400,), antes)
    web.sustituir_animacion(animacion(frames=1))
    assert web.subir("a.png", png_bytes()).estado == 201


def test_una_excepcion_inesperada_en_animation_no_publica_ni_deja_temporal_ni_filtra(web):
    antes = arbol(web.entorno.base)
    web.sustituir_animacion(animacion(excepcion=RuntimeError("fallo interno con /ruta/secreta")))
    r = web.subir("b.png", png_bytes())
    assert r.estado in (400, 500), r.estado
    comprobar_error_limpio(web, r, (400, 500))
    assert "secreta" not in r.texto
    assert arbol(web.entorno.base) == antes and temporales(web.imagenes) == []


# --------------------------------------------------------------------------- nombre existente


def test_nombre_existente_da_409_y_no_cambia_el_archivo_anterior(web):
    anterior = png_bytes((1, 1, 1))
    (web.imagenes / "x.png").write_bytes(anterior)
    antes = arbol(web.entorno.base)
    rechazada(web, web.subir("x.png", png_bytes((2, 2, 2))), (409,), antes)
    assert (web.imagenes / "x.png").read_bytes() == anterior
    rechazada(web, web.subir("x.PNG", png_bytes((3, 3, 3))), (409,), antes)  # la extensión se normaliza antes


def test_nombre_que_ya_es_una_carpeta_da_409_o_400_y_no_cambia_nada(web):
    (web.imagenes / "carpeta.png").mkdir()
    antes = arbol(web.entorno.base)
    rechazada(web, web.subir("carpeta.png", png_bytes()), (400, 409), antes)


# --------------------------------------------------------------------------- espacio libre


def test_sin_100_mb_libres_tras_guardar_da_507_y_no_crea_nada(web):
    cuerpo = png_bytes()
    web.libre = len(cuerpo) + 99_999_999
    antes = arbol(web.entorno.base)
    rechazada(web, web.subir("lleno.png", cuerpo), (507,), antes)
    web.libre = 0
    rechazada(web, web.subir("lleno.png", cuerpo), (507,), antes)


def test_con_espacio_de_sobra_se_publica(web):
    cuerpo = png_bytes()
    web.libre = len(cuerpo) + 105_000_000
    assert web.subir("justo.png", cuerpo).estado == 201


# --------------------------------------------------------------------------- borde (T-38) sin efecto


def test_sin_testigo_o_con_otro_origen_da_403_sin_efecto(web):
    antes = arbol(web.entorno.base)
    cuerpo = png_bytes()
    assert web.subir("a.png", cuerpo, token=False).estado == 403
    assert web.subir("a.png", cuerpo, token="otro").estado == 403
    assert web.subir("a.png", cuerpo, cab={"Origin": "http://ajeno.example"}).estado == 403
    assert arbol(web.entorno.base) == antes and temporales(web.imagenes) == []


def test_sin_content_length_da_411_sin_efecto(web):
    antes = arbol(web.entorno.base)
    r = web.pedir(peticion_subida("a.png", png_bytes(), web.token, longitud=AUSENTE))
    assert r.estado == 411
    assert arbol(web.entorno.base) == antes and temporales(web.imagenes) == []


@pytest.mark.parametrize("metodo,ruta", [("POST", "/api/imagenes/a.png"), ("PUT", "/api/imagenes?nombre=a.png"),
                                         ("PUT", "/api/imagenes/a.png"), ("DELETE", "/api/imagenes?nombre=a.png"),
                                         ("POST", "/api/imagenes/")])
def test_otros_metodos_y_rutas_no_suben_nada(web, metodo, ruta):
    antes = arbol(web.entorno.base)
    r = web.pedir(peticion_subida("a.png", png_bytes(), web.token, metodo=metodo, ruta=ruta))
    assert 400 <= r.estado < 500, r.estado
    assert arbol(web.entorno.base) == antes and temporales(web.imagenes) == []


# --------------------------------------------------------------------------- carpeta de imágenes (PA-3)


def test_carpeta_inexistente_da_503_sin_ruta_en_el_cuerpo_y_no_la_crea(web):
    inexistente = web.entorno.base / "no-existe" / "img"
    web.escribir_config(directorio=str(inexistente))
    r = web.subir("a.png", png_bytes())
    comprobar_error_limpio(web, r, (503,))
    assert r.json()["error"] == MENSAJE_NO_EXISTE
    assert not inexistente.exists() and not inexistente.parent.exists(), "no se crean carpetas"
    assert escapada(inexistente) in web.log(), "la ruta va a web.log"
    assert [l for l in web.log().splitlines() if " - ERROR - " in l and escapada(inexistente) in l]


def test_directorio_que_es_un_archivo_da_503(web):
    archivo = web.entorno.base / "archivo.png"
    archivo.write_bytes(b"x")
    web.escribir_config(directorio=str(archivo))
    comprobar_error_limpio(web, web.subir("a.png", png_bytes()), (503,))
    assert archivo.read_bytes() == b"x" and temporales(web.entorno.base) == []


def test_sin_permiso_en_la_carpeta_da_503_y_no_deja_nada(web):
    web.error_mkstemp = PermissionError(13, "Permission denied (prueba)")
    antes = arbol(web.entorno.base)
    r = web.subir("a.png", png_bytes())
    comprobar_error_limpio(web, r, (503,))
    assert r.json()["error"] == MENSAJE_SIN_PERMISO
    assert arbol(web.entorno.base) == antes and temporales(web.imagenes) == []


@pytest.mark.parametrize("etiqueta,texto", [("JSON roto", "{no es json"), ("vacío", ""), ("lista", "[1, 2]"),
                                            ("binario", "\x00\x01\x02")])
def test_con_la_configuracion_ilegible_sube_a_default_image_dir_con_warning(web, etiqueta, texto):
    (web.datos / "configuracion.json").write_text(texto, encoding="utf-8")
    antes = web.log()
    r = web.subir("d.png", png_bytes())
    assert r.estado == 201, (etiqueta, r.texto[:200])
    assert (web.defecto / "d.png").exists() and not (web.imagenes / "d.png").exists()
    nuevo = web.log()[len(antes):]
    assert [l for l in nuevo.splitlines() if " - WARNING - " in l], nuevo


@pytest.mark.parametrize("etiqueta,valor", [("relativo", "ficheros"), ("vacío", ""), ("número", 7), ("nulo", None)])
def test_con_el_directorio_relativo_o_de_otro_tipo_sube_a_default_image_dir(web, etiqueta, valor):
    web.escribir_config(directorio=valor)
    assert web.subir("r.png", png_bytes()).estado == 201, etiqueta
    assert (web.defecto / "r.png").exists()
    assert not (Path.cwd() / "ficheros" / "r.png").exists(), "no se usa la carpeta de trabajo"
    assert not (web.entorno.codigo / "ficheros" / "r.png").exists(), "ni la carpeta del código"


def test_con_la_configuracion_ausente_sube_a_default_image_dir(web):
    web.escribir_config(directorio=AUSENTE)
    assert web.subir("s.png", png_bytes()).estado == 201
    assert (web.defecto / "s.png").exists()


def test_con_la_configuracion_ilegible_y_sin_carpeta_por_defecto_da_503(web, monkeypatch):
    (web.datos / "configuracion.json").write_text("{roto", encoding="utf-8")
    monkeypatch.setattr(web.acciones, "DEFAULT_IMAGE_DIR", str(web.entorno.base / "no-hay-default"))
    comprobar_error_limpio(web, web.subir("a.png", png_bytes()), (503,))
    assert not (web.entorno.base / "no-hay-default").exists()


def test_arreglar_la_configuracion_vale_sin_reiniciar_la_web(web):
    (web.datos / "configuracion.json").write_text("{roto", encoding="utf-8")
    assert web.subir("uno.png", png_bytes()).estado == 201 and (web.defecto / "uno.png").exists()
    web.escribir_config()
    assert web.subir("dos.png", png_bytes()).estado == 201 and (web.imagenes / "dos.png").exists()


# --------------------------------------------------------------------------- concurrencia y candado


def _en_paralelo(tareas):
    barrera = threading.Barrier(len(tareas))
    resultados = [None] * len(tareas)

    def correr(i, tarea):
        barrera.wait(10)
        try:
            resultados[i] = tarea()
        except BaseException as error:  # noqa: BLE001 (se informa en la aserción)
            resultados[i] = error

    hilos = [threading.Thread(target=correr, args=(i, t)) for i, t in enumerate(tareas)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(60)
    assert all(not h.is_alive() for h in hilos), "R4: alguna subida no terminó"
    return resultados


def test_ocho_subidas_simultaneas_del_mismo_nombre_guardan_una_y_el_resto_da_409(web):
    cuerpos = [png_bytes((i * 20, 0, 0), 4 + i, 3) for i in range(8)]
    resultados = _en_paralelo([lambda c=c: web.subir("mismo.png", c) for c in cuerpos])
    assert all(isinstance(r, Respuesta) for r in resultados), resultados
    estados = sorted(r.estado for r in resultados)
    assert estados == [201] + [409] * 7, estados
    guardado = (web.imagenes / "mismo.png").read_bytes()
    assert guardado in cuerpos, "el archivo es entero uno de los enviados, no una mezcla"
    assert os.listdir(str(web.imagenes)) == ["mismo.png"], os.listdir(str(web.imagenes))


def test_seis_subidas_simultaneas_de_nombres_distintos_se_guardan_todas(web):
    resultados = _en_paralelo([lambda i=i: web.subir("n%d.png" % i, png_bytes((i * 30, 5, 5), 3 + i, 3)) for i in range(6)])
    assert [getattr(r, "estado", r) for r in resultados] == [201] * 6, resultados
    assert sorted(os.listdir(str(web.imagenes))) == ["n%d.png" % i for i in range(6)]


def test_la_subida_espera_al_candado_unico_del_modulo(web):
    candados = candados_del_modulo(web.acciones)
    assert len(candados) == 1
    resultado = []
    candados[0].acquire()
    try:
        hilo = threading.Thread(target=lambda: resultado.append(web.subir("c.png", png_bytes())))
        hilo.start()
        time.sleep(0.8)
        assert resultado == [], "la subida debe esperar al candado: se completó mientras estaba tomado"
        assert not (web.imagenes / "c.png").exists()
    finally:
        candados[0].release()
    hilo.join(15)
    assert resultado and resultado[0].estado == 201 and (web.imagenes / "c.png").exists()


def test_una_subida_no_deja_el_candado_tomado_ni_tras_un_rechazo(web):
    web.subir("a.txt", b"x")
    web.subir("a.png", b"no es imagen")
    web.subir("b.png", png_bytes())
    candado = candados_del_modulo(web.acciones)[0]
    assert candado.acquire(timeout=2), "el candado quedó tomado"
    candado.release()


# --------------------------------------------------------------------------- fallos a mitad


@pytest.mark.parametrize("fallo", ["enlace", "fchmod"])
def test_un_fallo_a_mitad_no_publica_ni_deja_temporal_y_la_siguiente_subida_funciona(web, fallo):
    antes = arbol(web.entorno.base)
    if fallo == "enlace":
        web.error_enlace = OSError(28, "No space left on device (prueba)")
    else:
        web.error_fchmod = OSError(1, "Operation not permitted (prueba)")
    r = web.subir("m.png", png_bytes())
    assert 500 <= r.estado < 600, r.estado
    comprobar_error_limpio(web, r, (r.estado,))
    assert "No space" not in r.texto and "Operation not permitted" not in r.texto, "R5"
    assert arbol(web.entorno.base) == antes and temporales(web.imagenes) == []
    web.error_enlace = web.error_fchmod = None
    assert web.subir("m.png", png_bytes()).estado == 201  # R6


def test_la_web_sigue_viva_tras_muchas_subidas_malas_seguidas(web):
    for i in range(25):
        assert 400 <= web.subir("mala%d.png" % i, b"basura %d" % i).estado < 500
    assert temporales(web.imagenes) == [] and os.listdir(str(web.imagenes)) == []
    assert web.subir("buena.png", png_bytes()).estado == 201


# --------------------------------------------------------------------------- purga de .subida-* al arrancar


def _falso_servidor(modulos, monkeypatch, carpeta=None):
    """Sustituye make_server para que main() no abra el puerto; anota qué temporales quedaban en ese momento."""
    estado = SimpleNamespace(llamado=False, temporales=None)

    class Falso:
        def serve_forever(self, *a, **k):
            return None

        def server_close(self):
            return None

    def crear(*a, **k):
        estado.llamado = True
        estado.temporales = temporales(carpeta) if carpeta is not None and Path(carpeta).is_dir() else None
        return Falso()

    monkeypatch.setattr(modulos.web, "make_server", crear)
    return estado


def _ensuciar(carpeta):
    for nombre in (".subida-aaa.png", ".subida-bbb.gif", ".subida-ccc.png"):
        (carpeta / nombre).write_bytes(b"a medias")
    for nombre in ("a.png", "b.gif", ".oculta.png", "subida-sin-punto.png", ".subidax.png", "nota.txt"):
        (carpeta / nombre).write_bytes(b"sigue")


def test_al_arrancar_main_borra_los_subida_antes_de_abrir_el_puerto_y_solo_esos(modulos, entorno, monkeypatch, registro_restaurado):
    _ensuciar(entorno.imagenes)
    estado = _falso_servidor(modulos, monkeypatch, entorno.imagenes)
    modulos.web.main()
    assert estado.llamado, "main() debe seguir creando el servidor"
    assert estado.temporales == [], "la purga va antes de make_server"
    assert sorted(os.listdir(str(entorno.imagenes))) == sorted(
        ["a.png", "b.gif", ".oculta.png", "subida-sin-punto.png", ".subidax.png", "nota.txt"])


def test_purge_uploads_borra_solo_los_subida_y_no_lanza_aunque_no_haya_ninguno(modulos, entorno, registro_restaurado):
    modulos.acciones.purge_uploads()  # carpeta vacía
    _ensuciar(entorno.imagenes)
    modulos.acciones.purge_uploads()
    assert temporales(entorno.imagenes) == []
    assert (entorno.imagenes / "a.png").read_bytes() == b"sigue" and (entorno.imagenes / ".oculta.png").exists()


def test_la_purga_usa_la_carpeta_por_defecto_si_la_configuracion_no_se_lee_y_lo_anota(modulos, entorno, monkeypatch, registro_restaurado):
    (entorno.datos / "configuracion.json").write_text("{roto", encoding="utf-8")
    _ensuciar(entorno.defecto)
    _ensuciar(entorno.imagenes)
    modulos.web.setup_logging()
    modulos.acciones.purge_uploads()
    assert temporales(entorno.defecto) == [] and temporales(entorno.imagenes) != [], "solo la carpeta resuelta"
    log = (entorno.datos / "web.log").read_text(encoding="utf-8")
    assert [l for l in log.splitlines() if " - WARNING - " in l], log


def test_la_web_arranca_aunque_la_carpeta_de_imagenes_no_exista_y_lo_anota(modulos, entorno, monkeypatch, registro_restaurado):
    inexistente = entorno.base / "no-existe"
    config = dict(entorno.config, directorio=str(inexistente))
    (entorno.datos / "configuracion.json").write_text(json.dumps(config), encoding="utf-8")
    estado = _falso_servidor(modulos, monkeypatch)
    modulos.web.main()  # AC-10: no lanza
    assert estado.llamado and not inexistente.exists()
    log = (entorno.datos / "web.log").read_text(encoding="utf-8")
    assert [l for l in log.splitlines() if (" - WARNING - " in l or " - ERROR - " in l) and escapada(inexistente) in l], log


def test_la_web_arranca_aunque_no_pueda_borrar_los_subida_y_lo_anota(modulos, entorno, monkeypatch, registro_restaurado):
    _ensuciar(entorno.imagenes)
    estado = _falso_servidor(modulos, monkeypatch)

    def denegado(*a, **k):
        raise PermissionError(13, "Permission denied (prueba)")

    monkeypatch.setattr(os, "remove", denegado)
    monkeypatch.setattr(os, "unlink", denegado)
    modulos.web.main()
    assert estado.llamado
    log = (entorno.datos / "web.log").read_text(encoding="utf-8")
    assert [l for l in log.splitlines() if " - WARNING - " in l or " - ERROR - " in l], log
    assert (entorno.imagenes / "a.png").exists(), "no se borra nada más"
