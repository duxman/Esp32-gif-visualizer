# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 14:39 +01:00
# Función: pruebas unitarias de T-39 (RF-24, SEG-1, SEG-4, SEG-8): listar, entregar y borrar las imágenes guardadas desde la API de la web (WebActions.py y sus rutas en WebServer.py).
"""Pruebas de T-39 (DA-22): gestión de las imágenes guardadas desde la API.

Esperado (ficha de T-39, DA-22, RN-18, RF-24, UAT-25 del análisis; tabla de la API de la
arquitectura, «Interfaces y contratos»):

* ``GET /api/imagenes`` da ``[{nombre, bytes}, ...]`` de cada ``.png`` y ``.gif`` de
  ``directorio``, sin los que empiezan por punto. JSON en UTF-8.
* ``GET /api/imagenes/<nombre>`` entrega el archivo solo como ``image/png`` o ``image/gif``.
* ``DELETE /api/imagenes/<nombre>`` borra solo ese archivo, deja una línea en ``web.log`` con la
  IP y responde 200; si no existe, 404. Sin ``X-CSRF-Token`` no tiene efecto (T-38).
* ``<nombre>`` llega codificado en la URL y se valida después de decodificarlo con RN-18 (1 a 100
  caracteres de ``A-Z a-z 0-9 _ - .`` y espacio, sin empezar por punto, extensión ``.png`` o
  ``.gif``): si no, 400 sin leer ni borrar nada. Un enlace simbólico o algo que no es un archivo
  regular no se entrega ni se borra.
* Carpeta de imágenes (PA-3, opción A; DA-22): el ``directorio`` de la configuración
  (``config_path()``, leído por cada operación, así que arreglarlo vale sin reiniciar). Si la
  configuración no se puede leer, o ``directorio`` falta, no es un texto no vacío o es relativo,
  se usa ``WebActions.DEFAULT_IMAGE_DIR`` (= ``/home/pi/ficheros``, igual que el ``directorio`` de
  ``configuracion.json`` del repositorio, RG-30) y cada uso deja un WARNING en ``web.log``.
  Carpeta inexistente (o no carpeta): 503 ``{"error": "la carpeta de imágenes no existe"}``;
  ``PermissionError``: 503 ``{"error": "sin permiso en la carpeta de imágenes"}``; sin ruta en el
  cuerpo (SEG-7) y con la ruta en ``web.log``.
* Notas de la ficha: funciones de ``WebActions`` sin HTTP; un único ``threading.Lock`` del módulo
  serializa el borrado y las lecturas no lo usan.

CONTRATO QUE ESTAS PRUEBAS FIJAN (aparte del de T-38; no está en la arquitectura, anótalo en la
ficha de T-39, «Notas», antes de implementar):

* El módulo ``WebActions`` está junto a ``WebServer.py`` y define ``DEFAULT_IMAGE_DIR``; el código
  la lee de la global del módulo en cada operación (las pruebas la sustituyen con ``monkeypatch``).
* ``WebActions`` tiene exactamente un ``threading.Lock`` como atributo de módulo (se localiza por
  su tipo, sin depender de su nombre) y no importa nada de ``http``.
* Un ``PermissionError`` de ``os.scandir``, ``os.listdir``, ``os.lstat``, ``os.stat``,
  ``os.remove``, ``os.unlink`` o ``open`` sobre la carpeta o sus archivos se traduce en el 503 de
  «sin permiso» (las pruebas lo provocan envolviendo esas funciones; no hay forma portable de
  quitar permisos en Windows).
* Los valores externos van a ``web.log`` con ``%r`` (SEG-8, como en T-38).

Preguntas abiertas que NO se prueban (la especificación no dice qué es correcto): extensión en
mayúsculas ya existente en disco (``A.PNG``), si la lista incluye carpetas o enlaces con nombre
``*.png``, el orden de la lista, y el 503 de ``POST`` (lo trae T-40).

Seguridad de las pruebas: solo se escucha en 127.0.0.1 con puerto efímero; todo se crea y se
borra en carpetas temporales (``mktemp``); ``DEFAULT_IMAGE_DIR`` se sustituye siempre, así que no
se toca ``/home/pi/ficheros``; no hay ``sudo``, ni apagado, ni reinicio.
"""
import ast
import builtins
import io
import json
import logging
import os
import random
import re
import shutil
import socket
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import pytest
from PIL import Image

RAIZ_PANEL = Path(__file__).resolve().parents[1]
CODIGO = RAIZ_PANEL / "panel"

CSP = "default-src 'self'; frame-ancestors 'none'"
AUSENTE = object()
SEMILLA = 20261206
MENSAJE_NO_EXISTE = "la carpeta de imágenes no existe"
MENSAJE_SIN_PERMISO = "sin permiso en la carpeta de imágenes"
SECRETO = "horas_apagado"  # clave de la configuración: si sale en un cuerpo, se leyó la configuración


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


def pedir(puerto, crudo, espera=5.0):
    """Envía bytes crudos y devuelve la Respuesta (R4: falla si el servidor no responde a tiempo)."""
    with socket.create_connection(("127.0.0.1", puerto), timeout=espera) as s:
        try:
            s.sendall(crudo)
            s.shutdown(socket.SHUT_WR)
        except OSError:
            pass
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


def peticion(metodo, ruta, cab=None):
    lineas = ["%s %s HTTP/1.1" % (metodo, ruta), "Host: 127.0.0.1"]
    for nombre, valor in (cab or {}).items():
        lineas.append("%s: %s" % (nombre, valor))
    lineas.append("Connection: close")
    return ("\r\n".join(lineas) + "\r\n\r\n").encode("latin-1")


def url(nombre):
    """Ruta de un nombre de archivo, codificado como lo haría un navegador."""
    return "/api/imagenes/" + quote(nombre, safe="")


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


def instantanea(carpeta):
    """Nombre -> (tamaño, mtime, contenido) de todo lo que hay en la carpeta (sin seguir enlaces)."""
    resultado = {}
    for p in sorted(Path(carpeta).iterdir()):
        st = p.lstat()
        contenido = p.read_bytes() if p.is_file() and not p.is_symlink() else None
        resultado[p.name] = (st.st_size, st.st_mtime_ns, contenido)
    return resultado


def candados_del_modulo(modulo):
    tipo = type(threading.Lock())
    return [v for v in vars(modulo).values() if isinstance(v, tipo)]


def denegar_carpeta(monkeypatch, carpeta):
    """Hace que listar la carpeta o tocar sus archivos dé PermissionError (sin chmod, que en Windows no sirve)."""
    base = os.path.normcase(os.path.abspath(str(carpeta)))

    def ruta_de(a, k):
        valor = a[0] if a else k.get("path", k.get("file", "."))
        try:
            return os.path.normcase(os.path.abspath(os.fspath(valor)))
        except TypeError:
            return None  # descriptor de archivo

    def envolver(original, tambien_carpeta):
        def envuelta(*a, **k):
            p = ruta_de(a, k)
            if p is not None and (p.startswith(base + os.sep) or (tambien_carpeta and p == base)):
                raise PermissionError(13, "Permission denied (prueba)")
            return original(*a, **k)

        return envuelta

    for nombre, carpeta_tambien in (("scandir", True), ("listdir", True), ("lstat", False), ("stat", False),
                                    ("remove", False), ("unlink", False)):
        monkeypatch.setattr(os, nombre, envolver(getattr(os, nombre), carpeta_tambien))
    monkeypatch.setattr(builtins, "open", envolver(builtins.open, False))


# --------------------------------------------------------------------------- fixtures


@pytest.fixture
def entorno(tmp_path_factory, monkeypatch):
    """Copia de panel/, carpeta de datos con su configuración, carpeta de imágenes y carpeta por defecto."""
    if not (CODIGO / "WebActions.py").exists():
        pytest.fail("raspberry-panel/panel/WebActions.py no existe todavía (T-39)")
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
    """Importa WebServer y WebActions desde la copia, sin dejar rastro en sys.modules."""
    nombres = [f.stem for f in entorno.codigo.glob("*.py")]
    guardados = {n: sys.modules.pop(n) for n in nombres if n in sys.modules}
    monkeypatch.syspath_prepend(str(entorno.codigo))
    import WebServer  # noqa: E402
    import WebActions  # noqa: E402

    assert Path(WebActions.__file__).resolve().parent == entorno.codigo.resolve()
    monkeypatch.setattr(WebActions, "DEFAULT_IMAGE_DIR", str(entorno.defecto))
    yield SimpleNamespace(web=WebServer, acciones=WebActions)
    for n in nombres:
        sys.modules.pop(n, None)
    sys.modules.update(guardados)


@pytest.fixture
def web(modulos, entorno):
    """Servidor real en 127.0.0.1 (puerto efímero) con su registro y utilidades para las pruebas."""
    raiz = logging.getLogger()
    manejadores, nivel = raiz.handlers[:], raiz.level
    modulos.web.setup_logging()
    servidor = modulos.web.make_server(("127.0.0.1", 0))
    hilo = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    hilo.start()
    ctx = SimpleNamespace(modulos=modulos, acciones=modulos.acciones, servidor=servidor, entorno=entorno,
                          imagenes=entorno.imagenes, defecto=entorno.defecto, datos=entorno.datos,
                          puerto=servidor.server_address[1], token=servidor.csrf_token)
    ctx.pedir = lambda crudo, espera=5.0: pedir(ctx.puerto, crudo, espera)
    ctx.log = lambda: (entorno.datos / "web.log").read_text(encoding="utf-8") \
        if (entorno.datos / "web.log").exists() else ""
    ctx.avisos = lambda: sum(1 for linea in ctx.log().splitlines() if " - WARNING - " in linea)

    def get(ruta, cab=None):
        return ctx.pedir(peticion("GET", ruta, cab))

    def borrar(ruta, token=True, cab=None):
        c = {"X-CSRF-Token": ctx.token} if token else {}
        c.update(cab or {})
        return ctx.pedir(peticion("DELETE", ruta, c))

    def crear(nombre, contenido=None, carpeta=None):
        ruta = Path(carpeta or entorno.imagenes) / nombre
        if contenido is None:
            contenido = gif_bytes() if nombre.lower().endswith(".gif") else png_bytes()
        ruta.write_bytes(contenido)
        return ruta

    def escribir_config(**cambios):
        config = dict(entorno.config)
        for clave, valor in cambios.items():
            if valor is AUSENTE:
                config.pop(clave, None)
            else:
                config[clave] = valor
        (entorno.datos / "configuracion.json").write_text(json.dumps(config), encoding="utf-8")

    ctx.get, ctx.borrar, ctx.crear, ctx.escribir_config = get, borrar, crear, escribir_config
    yield ctx
    servidor.shutdown()
    servidor.server_close()
    hilo.join(5)
    for h in [h for h in raiz.handlers if h not in manejadores]:
        h.close()
    raiz.handlers[:] = manejadores
    raiz.setLevel(nivel)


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
    for prohibido in ("Traceback", SECRETO, str(web.entorno.base), str(web.entorno.base).replace("\\", "\\\\")):
        assert prohibido not in r.texto, "R5: el cuerpo filtra %r" % prohibido


def rellenar(web):
    """Tres imágenes y los archivos que no se deben ver, sin tocar nada fuera de la carpeta de imágenes."""
    web.crear("a.png", png_bytes((255, 0, 0)))
    web.crear("b.gif", gif_bytes())
    web.crear("c d.png", png_bytes((0, 255, 0), 5, 2))


# --------------------------------------------------------------------------- contrato


def test_default_image_dir_coincide_con_el_directorio_de_la_configuracion_inicial(modulos):
    inicial = json.loads((CODIGO / "configuracion.json").read_text(encoding="utf-8"))["directorio"]
    # el valor real del módulo, no el sustituido por la fixture
    fuente = (CODIGO / "WebActions.py").read_text(encoding="utf-8")
    arbol = ast.parse(fuente)
    valores = []
    for n in arbol.body:
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) \
                and any(isinstance(t, ast.Name) and t.id == "DEFAULT_IMAGE_DIR" for t in n.targets):
            valores.append(n.value.value)
        elif isinstance(n, ast.AnnAssign) and isinstance(n.value, ast.Constant) \
                and isinstance(n.target, ast.Name) and n.target.id == "DEFAULT_IMAGE_DIR":
            valores.append(n.value.value)
    assert valores == [inicial] and inicial == "/home/pi/ficheros", (valores, inicial)


def test_web_actions_no_depende_de_http_y_tiene_un_unico_candado(modulos):
    arbol = ast.parse((CODIGO / "WebActions.py").read_text(encoding="utf-8"))
    importados = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            importados.update(a.name.split(".")[0] for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            importados.add(nodo.module.split(".")[0])
    assert not importados & {"http", "socketserver", "WebServer"}, "las funciones de WebActions van sin HTTP: %s" % importados
    assert len(candados_del_modulo(modulos.acciones)) == 1, "un único threading.Lock del módulo (DA-22)"


# --------------------------------------------------------------------------- listar


def test_listar_da_nombre_y_bytes_de_cada_png_y_gif_sin_los_ocultos_ni_otros_tipos(web):
    rellenar(web)
    web.crear(".oculta.png")
    web.crear(".subida-abc.gif")
    web.crear("nota.txt", b"texto")
    web.crear("foto.jpg", b"jpg")
    web.crear("sin-extension", b"x")
    web.crear("vacia.png", b"")
    antes = instantanea(web.imagenes)
    r = web.get("/api/imagenes")
    assert r.estado == 200
    comprobar_cabeceras(r)
    assert r.cab["content-type"].lower().replace(" ", "") == "application/json;charset=utf-8"
    lista = r.json()
    assert isinstance(lista, list) and all(set(e) == {"nombre", "bytes"} for e in lista), lista
    esperado = {"a.png": (web.imagenes / "a.png").stat().st_size, "b.gif": (web.imagenes / "b.gif").stat().st_size,
                "c d.png": (web.imagenes / "c d.png").stat().st_size, "vacia.png": 0}
    assert {e["nombre"]: e["bytes"] for e in lista} == esperado and len(lista) == len(esperado)
    assert instantanea(web.imagenes) == antes, "R2: listar no cambia nada"


def test_listar_carpeta_vacia_da_lista_vacia(web):
    r = web.get("/api/imagenes")
    assert r.estado == 200 and r.json() == []


def test_listar_muchas_imagenes_las_da_todas(web):
    for i in range(300):
        (web.imagenes / ("img%03d.png" % i)).write_bytes(b"x" * i)
    lista = web.get("/api/imagenes").json()
    assert len(lista) == 300 and {e["nombre"]: e["bytes"] for e in lista}["img299.png"] == 299


def test_listar_no_se_cae_con_una_carpeta_o_un_enlace_llamados_como_imagen(web):
    rellenar(web)
    (web.imagenes / "carpeta.png").mkdir()
    try:
        os.symlink(web.datos / "configuracion.json", web.imagenes / "enlace.png")
    except (OSError, NotImplementedError):
        pass
    r = web.get("/api/imagenes")
    assert r.estado == 200, "R1"
    nombres = {e["nombre"] for e in r.json()}
    assert {"a.png", "b.gif", "c d.png"} <= nombres
    assert SECRETO not in r.texto


def test_listar_no_exige_testigo_porque_es_un_get(web):
    rellenar(web)
    assert web.get("/api/imagenes").estado == 200  # GET no lleva testigo (T-38)


# --------------------------------------------------------------------------- entregar


def test_entregar_un_png_y_un_gif_con_su_tipo_y_sus_bytes(web):
    rellenar(web)
    for nombre, tipo in (("a.png", "image/png"), ("b.gif", "image/gif"), ("c d.png", "image/png")):
        r = web.get(url(nombre))
        assert r.estado == 200, nombre
        comprobar_cabeceras(r)
        assert r.cab["content-type"].split(";")[0].strip() == tipo, (nombre, r.cab["content-type"])
        assert r.cuerpo == (web.imagenes / nombre).read_bytes()
        assert int(r.cab["content-length"]) == len(r.cuerpo)


def test_entregar_no_cambia_nada_en_la_carpeta(web):
    rellenar(web)
    antes = instantanea(web.imagenes)
    web.get(url("a.png"))
    web.get(url("no-esta.png"))
    assert instantanea(web.imagenes) == antes


def test_entregar_una_imagen_que_no_existe_da_404(web):
    rellenar(web)
    comprobar_error_limpio(web, web.get(url("no-esta.png")), (404,))


def test_entregar_un_nombre_de_100_caracteres_si_existe_y_uno_de_101_da_400(web):
    largo = "a" * 96 + ".png"
    assert len(largo) == 100
    web.crear(largo)
    assert web.get(url(largo)).estado == 200
    comprobar_error_limpio(web, web.get(url("a" * 97 + ".png")), (400,))
    comprobar_error_limpio(web, web.get(url("a" * 5000 + ".png")), (400,))


def test_entregar_un_archivo_que_no_es_png_ni_gif_no_lo_sirve(web):
    web.crear("nota.txt", b"contenido privado")
    web.crear("foto.jpg", b"contenido privado")
    web.crear("sin-extension", b"contenido privado")
    for nombre in ("nota.txt", "foto.jpg", "sin-extension"):
        r = web.get(url(nombre))
        assert r.estado in (400, 404), nombre
        assert b"contenido privado" not in r.cuerpo, "solo se entrega como image/png o image/gif"


def test_entregar_con_la_imagen_borrada_a_la_vez_da_404_y_no_500(web):
    rellenar(web)
    resultados = []

    def leer():
        for _ in range(15):
            resultados.append(web.get(url("a.png")).estado)

    hilo = threading.Thread(target=leer)
    hilo.start()
    time.sleep(0.05)
    web.borrar(url("a.png"))
    hilo.join(30)
    assert set(resultados) <= {200, 404}, "las lecturas toleran que el archivo desaparezca: %s" % set(resultados)


# --------------------------------------------------------------------------- borrar


def test_borrar_elimina_solo_ese_archivo_y_deja_una_linea_con_la_ip(web):
    rellenar(web)
    web.crear("nota.txt", b"texto")
    otros = {n: v for n, v in instantanea(web.imagenes).items() if n != "a.png"}
    antes = web.log()
    r = web.borrar(url("a.png"))
    assert r.estado == 200
    comprobar_cabeceras(r)
    assert not (web.imagenes / "a.png").exists()
    assert instantanea(web.imagenes) == otros, "R2: lo demás sigue intacto"
    nuevo = web.log()[len(antes):]
    lineas = [l for l in nuevo.splitlines() if "127.0.0.1" in l and repr("a.png") in l and " - INFO - " in l]
    assert lineas, "falta la línea INFO con la IP y el nombre (con %%r) en web.log: %r" % nuevo
    assert web.get(url("a.png")).estado == 404 and web.borrar(url("a.png")).estado == 404


def test_borrar_funciona_con_el_nombre_codificado_y_con_espacios(web):
    rellenar(web)
    assert web.borrar("/api/imagenes/c%20d.png").estado == 200
    assert not (web.imagenes / "c d.png").exists() and (web.imagenes / "a.png").exists()


def test_borrar_lo_que_no_existe_da_404_y_no_cambia_nada(web):
    rellenar(web)
    antes = instantanea(web.imagenes)
    comprobar_error_limpio(web, web.borrar(url("no-esta.png")), (404,))
    assert instantanea(web.imagenes) == antes


def test_borrar_sin_testigo_o_con_otro_origen_no_tiene_efecto(web):
    rellenar(web)
    antes = instantanea(web.imagenes)
    assert web.borrar(url("a.png"), token=False).estado == 403
    assert web.borrar(url("a.png"), cab={"X-CSRF-Token": "otro"}).estado == 403
    assert web.borrar(url("a.png"), cab={"Origin": "http://ajeno.example"}).estado == 403
    assert instantanea(web.imagenes) == antes


def test_borrar_un_oculto_o_la_configuracion_de_la_misma_carpeta_se_rechaza(web):
    web.escribir_config(directorio=str(web.datos))  # la carpeta de imágenes contiene configuracion.json y web.log
    web.crear("x.png", carpeta=web.datos)
    web.crear(".oculta.png", carpeta=web.datos)
    antes = instantanea(web.datos)
    for nombre in ("configuracion.json", "web.log", ".oculta.png", "web.log.1"):
        r = web.borrar(url(nombre))
        assert r.estado in (400, 404), nombre
    assert instantanea(web.datos).keys() == antes.keys()
    assert (web.datos / "configuracion.json").read_bytes() == antes["configuracion.json"][2]
    assert web.get(url("configuracion.json")).estado in (400, 404)
    assert SECRETO.encode() not in web.get(url("configuracion.json")).cuerpo


def test_borrar_un_enlace_simbolico_no_borra_ni_el_enlace_ni_el_destino(web):
    destino = web.datos / "configuracion.json"
    enlace = web.imagenes / "enlace.png"
    try:
        os.symlink(destino, enlace)
    except (OSError, NotImplementedError):
        pytest.skip("este equipo no deja crear enlaces simbólicos")
    antes = destino.read_bytes()
    r = web.borrar(url("enlace.png"))
    assert r.estado in (400, 404)
    assert enlace.is_symlink() and destino.read_bytes() == antes
    r = web.get(url("enlace.png"))
    assert r.estado in (400, 404) and SECRETO.encode() not in r.cuerpo


def test_borrar_o_entregar_una_carpeta_con_nombre_de_imagen_se_rechaza(web):
    carpeta = web.imagenes / "carpeta.png"
    carpeta.mkdir()
    (carpeta / "dentro.txt").write_bytes(b"dentro")
    assert web.borrar(url("carpeta.png")).estado in (400, 404)
    assert web.get(url("carpeta.png")).estado in (400, 404)
    assert carpeta.is_dir() and (carpeta / "dentro.txt").read_bytes() == b"dentro"


def test_dos_borrados_a_la_vez_del_mismo_archivo_dan_un_200_y_el_resto_404(web):
    rellenar(web)
    estados, barrera = [], threading.Barrier(8)

    def borrar():
        barrera.wait(5)
        estados.append(web.borrar(url("a.png")).estado)

    hilos = [threading.Thread(target=borrar) for _ in range(8)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(30)
    assert sorted(estados) == [200] + [404] * 7, estados
    assert not (web.imagenes / "a.png").exists() and (web.imagenes / "b.gif").exists()


def test_borrar_espera_al_candado_unico_y_las_lecturas_no_lo_usan(web):
    rellenar(web)
    candados = candados_del_modulo(web.acciones)
    assert len(candados) == 1
    candado = candados[0]
    resultado = {}
    hilo = threading.Thread(target=lambda: resultado.setdefault("r", web.borrar(url("a.png"))))
    candado.acquire()
    try:
        hilo.start()
        time.sleep(0.7)
        assert hilo.is_alive() and (web.imagenes / "a.png").exists(), "el borrado va bajo el candado"
        assert web.get("/api/imagenes", None).estado == 200, "las lecturas no esperan al candado"
        assert web.get(url("b.gif")).estado == 200
    finally:
        candado.release()
    hilo.join(10)
    assert resultado["r"].estado == 200 and not (web.imagenes / "a.png").exists()


# --------------------------------------------------------------------------- hostiles


NOMBRES_NO_VALIDOS = [
    "..%2Fconfiguracion.json", "%2E%2E%2Fconfiguracion.json", "..%5Cconfiguracion.json",
    "..%2F..%2F..%2Fetc%2Fpasswd", "%2Fetc%2Fpasswd", "%5CWindows%5Cwin.ini", "C%3A%5Cx.png",
    "%252e%252e%252fconfiguracion.json", "..%252F..%252Fx.png", "a%2Fb.png", "a%5Cb.png", "a%3Ab.png",
    "a%00.png", "a.png%00.txt", "%00", ".oculta.png", "%2Eoculta.png", ".png", "..png", "...png",
    "%C3%B1.png", "%EF%BD%81.png", "%D9%A3.png", "%EF%BC%8E%EF%BC%8E%EF%BC%8Fx.png", "%C0%AE%C0%AE%2Fx.png",
    "a%0d%0aINYECTADO%20-%20ERROR%20-%20x.png", "a%0Ab.png", "a%09b.png", "a%FF.png", "%FF%FE.png",
    "a+b.png", "a*.png", "a%3F.png", "a%23.png", "a%25.png", "a%22.png", "a%27.png", "a%3C.png", "a%7C.png",
    "a;b.png", "a%2C.png", "%E2%80%AEgnp.exe", "a%E2%80%8B.png", "%EF%BB%BFa.png", "%3Cscript%3E.png",
    "%24%7BHOME%7D.png", "%60id%60.png", "%25s%25n.png", "x" * 101 + ".png", "%20", "",
]
NOMBRES_DE_OTRO_TIPO = ["nota.txt", "foto.jpg", "sin-extension", "a.png.txt", "a.png.exe", "a.PNG.php", "a.png%20"]


def preparar_hostiles(web):
    rellenar(web)
    web.crear("nota.txt", b"contenido privado")
    web.crear("foto.jpg", b"contenido privado")
    web.crear("sin-extension", b"contenido privado")
    web.crear("a b.png")
    return instantanea(web.imagenes), (web.datos / "configuracion.json").read_bytes()


@pytest.mark.parametrize("metodo", ["GET", "DELETE"])
@pytest.mark.parametrize("segmento", NOMBRES_NO_VALIDOS)
def test_un_nombre_que_incumple_rn18_da_400_sin_leer_ni_borrar(web, metodo, segmento):
    antes, config = preparar_hostiles(web)
    ruta = "/api/imagenes/" + segmento
    r = web.get(ruta) if metodo == "GET" else web.borrar(ruta)
    if segmento == "":
        assert r.estado in (400, 404)  # ruta sin nombre: la especificación no dice cuál (pregunta abierta)
    else:
        comprobar_error_limpio(web, r, (400,))
    assert instantanea(web.imagenes) == antes, "R2: nada cambia en la carpeta"
    assert (web.datos / "configuracion.json").read_bytes() == config
    assert b"contenido privado" not in r.cuerpo
    assert "\nINYECTADO" not in web.log(), "SEG-8: un valor externo no inyecta líneas en web.log"
    assert "Traceback" not in web.log()
    assert web.get("/api/imagenes").estado == 200, "R6: la siguiente operación correcta funciona"


@pytest.mark.parametrize("metodo", ["GET", "DELETE"])
@pytest.mark.parametrize("nombre", NOMBRES_DE_OTRO_TIPO)
def test_un_nombre_de_otro_tipo_no_se_entrega_ni_se_borra(web, metodo, nombre):
    antes, _ = preparar_hostiles(web)
    ruta = url(nombre)
    r = web.get(ruta) if metodo == "GET" else web.borrar(ruta)
    comprobar_error_limpio(web, r, (400, 404))
    assert b"contenido privado" not in r.cuerpo
    assert instantanea(web.imagenes) == antes


@pytest.mark.parametrize("metodo", ["GET", "DELETE"])
@pytest.mark.parametrize("ruta", ["/api/imagenes/../configuracion.json", "/api/imagenes/../../etc/passwd",
                                  "/api/imagenes/./a.png/..", "/api/imagenes/a.png/", "/api/imagenes//a.png",
                                  "/api/imagenes/a.png/../b.gif", "/api/imagenes/a.png?nombre=b.gif"])
def test_una_ruta_con_separadores_sin_codificar_no_llega_a_otro_archivo(web, metodo, ruta):
    antes, config = preparar_hostiles(web)
    r = web.get(ruta) if metodo == "GET" else web.borrar(ruta)
    assert r.estado in (200, 400, 404), "R1: %s" % r.estado
    if r.estado == 200 and metodo == "DELETE":
        # solo es aceptable si lo borrado es exactamente a.png (la consulta se ignora)
        despues = instantanea(web.imagenes)
        assert set(antes) - set(despues) == {"a.png"}
    else:
        assert instantanea(web.imagenes) == antes
    assert (web.datos / "configuracion.json").read_bytes() == config
    assert SECRETO.encode() not in r.cuerpo and b"contenido privado" not in r.cuerpo


def test_fuzz_de_nombres_con_semilla_no_da_5xx_ni_cambia_la_carpeta(web):
    antes, config = preparar_hostiles(web)
    rng = random.Random(SEMILLA)
    alfabeto = list("aA1_-. ./\\%:;*?<>|\"'\n\r\t\x00é٣ａ…") + ["..", "%2e", "%2f", "‮", "﻿", "\U0001f600"]
    for i in range(120):
        nombre = "".join(rng.choice(alfabeto) for _ in range(rng.randint(0, 130)))
        for metodo in ("GET", "DELETE"):
            ruta = url(nombre)
            r = web.get(ruta) if metodo == "GET" else web.borrar(ruta)
            assert r.estado in (400, 404), "semilla %d, iteración %d, %s %r -> %d" % (SEMILLA, i, metodo, nombre, r.estado)
            assert b"contenido privado" not in r.cuerpo and SECRETO.encode() not in r.cuerpo
    assert instantanea(web.imagenes) == antes
    assert (web.datos / "configuracion.json").read_bytes() == config
    assert "Traceback" not in web.log()


# --------------------------------------------------------------------------- carpeta de imágenes (PA-3, DA-22)


def test_la_carpeta_es_el_directorio_de_la_configuracion_y_no_deja_aviso(web):
    web.crear("en-config.png")
    web.crear("en-defecto.png", carpeta=web.defecto)
    avisos = web.avisos()
    assert [e["nombre"] for e in web.get("/api/imagenes").json()] == ["en-config.png"]
    assert web.get(url("en-config.png")).estado == 200 and web.get(url("en-defecto.png")).estado == 404
    assert web.borrar(url("en-defecto.png")).estado == 404 and (web.defecto / "en-defecto.png").exists()
    assert web.avisos() == avisos, "con la configuración válida no se usa el valor por defecto ni se avisa"


def test_si_a_la_configuracion_le_faltan_otras_claves_sigue_usando_su_directorio(web):
    web.crear("en-config.png")
    (web.datos / "configuracion.json").write_text(json.dumps({"directorio": str(web.imagenes)}), encoding="utf-8")
    avisos = web.avisos()
    assert [e["nombre"] for e in web.get("/api/imagenes").json()] == ["en-config.png"]
    assert web.avisos() == avisos


ROTURAS = {
    "json roto": lambda w: (w.datos / "configuracion.json").write_text("{", encoding="utf-8"),
    "vacia": lambda w: (w.datos / "configuracion.json").write_bytes(b""),
    "binaria": lambda w: (w.datos / "configuracion.json").write_bytes(b"\xff\xfe\x00\x00\x80"),
    "lista": lambda w: (w.datos / "configuracion.json").write_text("[]", encoding="utf-8"),
    "null": lambda w: (w.datos / "configuracion.json").write_text("null", encoding="utf-8"),
    "numero": lambda w: (w.datos / "configuracion.json").write_text("5", encoding="utf-8"),
    "ausente": lambda w: (w.datos / "configuracion.json").unlink(),
}


@pytest.mark.parametrize("rotura", list(ROTURAS))
def test_con_la_configuracion_ilegible_se_usa_el_valor_por_defecto_y_cada_uso_avisa(web, rotura):
    web.crear("en-config.png")
    web.crear("en-defecto.png", carpeta=web.defecto)
    ROTURAS[rotura](web)
    for operacion in (lambda: web.get("/api/imagenes"), lambda: web.get(url("en-defecto.png")),
                      lambda: web.borrar(url("no-esta.png")), lambda: web.get("/api/imagenes")):
        avisos = web.avisos()
        r = operacion()
        assert r.estado in (200, 404), "R1: %s" % r.estado
        assert web.avisos() > avisos, "cada uso con el valor por defecto deja un WARNING en web.log"
    assert [e["nombre"] for e in web.get("/api/imagenes").json()] == ["en-defecto.png"]
    assert web.borrar(url("en-defecto.png")).estado == 200 and not (web.defecto / "en-defecto.png").exists()
    assert (web.imagenes / "en-config.png").exists()


def test_con_la_configuracion_como_carpeta_se_usa_el_valor_por_defecto(web):
    web.crear("en-defecto.png", carpeta=web.defecto)
    (web.datos / "configuracion.json").unlink()
    (web.datos / "configuracion.json").mkdir()
    avisos = web.avisos()
    assert [e["nombre"] for e in web.get("/api/imagenes").json()] == ["en-defecto.png"]
    assert web.avisos() > avisos


VALORES_DIRECTORIO = [AUSENTE, None, 5, 1.5, True, ["x"], {"a": 1}, "", "ficheros", "./ficheros", "../ficheros",
                      "img", "ficheros/"]


@pytest.mark.parametrize("valor", VALORES_DIRECTORIO, ids=[repr(v) if v is not AUSENTE else "ausente"
                                                         for v in VALORES_DIRECTORIO])
def test_un_directorio_que_falta_no_es_texto_o_es_relativo_usa_el_valor_por_defecto(web, valor, monkeypatch):
    web.crear("en-config.png")
    web.crear("en-defecto.png", carpeta=web.defecto)
    # una carpeta con ese nombre relativo existe en el directorio de trabajo: no debe usarse
    trabajo = web.entorno.codigo
    for relativa in ("ficheros", "img"):
        (trabajo / relativa).mkdir(exist_ok=True)
        (trabajo / relativa / "relativa.png").write_bytes(png_bytes())
    monkeypatch.chdir(trabajo)
    web.escribir_config(directorio=valor)
    avisos = web.avisos()
    r = web.get("/api/imagenes")
    assert r.estado == 200
    assert [e["nombre"] for e in r.json()] == ["en-defecto.png"]
    assert web.avisos() > avisos
    assert web.borrar(url("relativa.png")).estado == 404
    assert (trabajo / "ficheros" / "relativa.png").exists()


def test_arreglar_la_configuracion_vale_sin_reiniciar_la_web(web):
    web.crear("en-config.png")
    web.crear("en-defecto.png", carpeta=web.defecto)
    web.escribir_config(directorio="relativo")
    assert [e["nombre"] for e in web.get("/api/imagenes").json()] == ["en-defecto.png"]
    web.escribir_config(directorio=str(web.imagenes))
    assert [e["nombre"] for e in web.get("/api/imagenes").json()] == ["en-config.png"]
    nueva = web.entorno.base / "otra"
    nueva.mkdir()
    web.crear("en-otra.gif", carpeta=nueva)
    web.escribir_config(directorio=str(nueva))
    assert [e["nombre"] for e in web.get("/api/imagenes").json()] == ["en-otra.gif"]


OPERACIONES_503 = [("GET", "/api/imagenes"), ("GET", "/api/imagenes/a.png"), ("DELETE", "/api/imagenes/a.png")]


def lanzar(web, metodo, ruta):
    return web.get(ruta) if metodo == "GET" else web.borrar(ruta)


@pytest.mark.parametrize("metodo,ruta", OPERACIONES_503)
def test_carpeta_inexistente_da_503_con_el_motivo_sin_ruta_y_no_crea_nada(web, metodo, ruta):
    falta = web.entorno.base / "carpeta-inexistente-xyz"
    web.escribir_config(directorio=str(falta))
    hermanos = sorted(p.name for p in web.entorno.base.iterdir())
    r = lanzar(web, metodo, ruta)
    comprobar_error_limpio(web, r, (503,))
    assert r.json()["error"] == MENSAJE_NO_EXISTE
    assert "carpeta-inexistente-xyz" not in r.texto, "SEG-7: sin la ruta en el cuerpo"
    assert "carpeta-inexistente-xyz" in web.log(), "la ruta va a web.log"
    assert not falta.exists() and sorted(p.name for p in web.entorno.base.iterdir()) == hermanos, "no se crea nada"
    # R6: al crear la carpeta, la siguiente operación funciona sin reiniciar
    falta.mkdir()
    assert web.get("/api/imagenes").estado == 200 and web.get("/api/imagenes").json() == []


@pytest.mark.parametrize("metodo,ruta", OPERACIONES_503)
def test_un_archivo_en_lugar_de_la_carpeta_da_503_de_carpeta_inexistente(web, metodo, ruta):
    archivo = web.entorno.base / "no-es-carpeta-xyz"
    archivo.write_bytes(b"x")
    web.escribir_config(directorio=str(archivo))
    r = lanzar(web, metodo, ruta)
    comprobar_error_limpio(web, r, (503,))
    assert r.json()["error"] == MENSAJE_NO_EXISTE and archivo.read_bytes() == b"x"


@pytest.mark.parametrize("metodo,ruta", OPERACIONES_503)
def test_la_carpeta_por_defecto_inexistente_da_503_y_avisa(web, monkeypatch, metodo, ruta):
    falta = web.entorno.base / "defecto-inexistente-xyz"
    monkeypatch.setattr(web.acciones, "DEFAULT_IMAGE_DIR", str(falta))
    web.escribir_config(directorio="relativo")
    avisos = web.avisos()
    r = lanzar(web, metodo, ruta)
    comprobar_error_limpio(web, r, (503,))
    assert r.json()["error"] == MENSAJE_NO_EXISTE and "defecto-inexistente-xyz" not in r.texto
    assert web.avisos() > avisos and not falta.exists()


@pytest.mark.parametrize("metodo,ruta", OPERACIONES_503)
def test_un_permission_error_en_la_carpeta_da_503_de_sin_permiso(web, monkeypatch, metodo, ruta):
    web.crear("a.png")
    antes = instantanea(web.imagenes)
    with monkeypatch.context() as parcial:
        denegar_carpeta(parcial, web.imagenes)
        r = lanzar(web, metodo, ruta)
    comprobar_error_limpio(web, r, (503,))
    assert r.json()["error"] == MENSAJE_SIN_PERMISO
    assert instantanea(web.imagenes) == antes


def test_tras_un_503_el_servidor_sigue_atendiendo(web):
    web.escribir_config(directorio=str(web.entorno.base / "falta-xyz"))
    for _ in range(5):
        assert web.get("/api/imagenes").estado == 503
    web.escribir_config(directorio=str(web.imagenes))
    web.crear("a.png")
    assert web.get("/api/imagenes").estado == 200
    assert "Traceback" not in web.log()
