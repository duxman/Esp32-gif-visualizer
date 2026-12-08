# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 19:30 +01:00
# Función: pruebas unitarias de T-43 (RF-27, SEG-1): GET /api/log entrega las últimas 200 líneas de animation_panel.log y de web.log (WebActions.py y WebServer.py).
"""Pruebas de T-43 (DA-22): entregar los logs desde la API.

Esperado (ficha de T-43, RF-27, SEG-1, UAT-27 del análisis; DA-20, DA-22 y la tabla de la API de la
arquitectura, «Interfaces y contratos»):

* ``GET /api/log`` responde 200 con ``{"panel": [...], "web": [...]}``: como mucho 200 líneas de
  cada log, las **últimas**, como texto (JSON en UTF-8).
* Bytes nulos o no UTF-8 se sustituyen sin error; una línea con ``<script>`` llega literal.
* Un log que no existe, está vacío o rota a la vez da una lista vacía o lo que haya, nunca 500.
* Solo lee un bloque acotado desde el final del archivo (nunca el archivo entero).
* ``animation_panel.log`` está junto al código (la carpeta de ``WebActions.py``); ``web.log``, en la
  carpeta de ``Config.config_path()`` (DA-17).
* Es un GET: no lleva testigo (T-38) y sigue sujeto al filtro de ``Host`` y de IP del borde.

CONTRATO QUE ESTAS PRUEBAS FIJAN (criterio mínimo por defecto; no está en la arquitectura: anótalo
en la ficha de T-43, «Notas», antes de implementar):

* La ruta es exactamente ``GET /api/log``. La API no recibe parámetros: ninguna consulta ni sufijo
  elige un archivo, y nada de lo que se lea sale de los dos logs (SEG-1, R5).
* Los dos valores son listas de ``str``, una por línea de texto, sin el salto de línea (se tolera un
  ``\\r`` final). La separación de líneas es solo ``\\n``. Un archivo que acaba en ``\\n`` no da una
  línea vacía de más.
* El bloque leído desde el final es de **al menos 16 KiB**: con líneas de ~40 bytes salen siempre
  las 200 últimas. Con líneas muy largas pueden salir menos de 200, pero siempre las últimas, y la
  primera devuelta puede ser el final de una línea cortada por el bloque.
* El NUL no sale en ninguna línea (se sustituye o se quita); un byte no UTF-8 sale como carácter de
  sustitución y el resto de la línea se conserva. Ninguna línea tiene sustitutos sueltos
  (``surrogateescape``): el cuerpo es UTF-8 estricto.
* Un archivo ausente, vacío o que es una carpeta da lista vacía y 200; la respuesta no nombra rutas.
* Cualquier otro método (POST, PUT, DELETE) sobre ``/api/log`` da un 4xx del borde y no entrega datos.

Preguntas abiertas que NO se prueban (la especificación no dice qué es correcto): el tamaño exacto
del bloque, el tamaño máximo de una línea devuelta, qué línea de ``web.log`` deja la propia
petición, el tratamiento de ``\\r`` suelto o de ``\\x0b``/``\\x0c``/``U+2028`` como separadores, si
HEAD está permitido, el orden de las claves, y si un archivo ilegible por permisos (que en Linux
como root no se puede forzar y en Windows no existe como tal) da lista vacía.

Seguridad de las pruebas: solo se escucha en 127.0.0.1 con puerto efímero; todo se crea y se borra en
carpetas temporales (``mktemp``); ``PANEL_CONFIG`` apunta siempre a una copia temporal; ``subprocess``
y ``os.system`` son trampas: no se ejecuta nada real. Los archivos grandes son de 20 MiB, por debajo
de los 25 MiB de rotación de ``web.log``.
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
import tracemalloc
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ_PANEL = Path(__file__).resolve().parents[1]
CODIGO = RAIZ_PANEL / "panel"

CSP = "default-src 'self'; frame-ancestors 'none'"
SEMILLA = 20261209
IP = "127.0.0.1"
RUTA = "/api/log"
MAXIMO = 200
SECRETO = "SECRETO-AJENO-9c41"
CUAL = ["panel", "web"]
GRANDE = 20 * 1024 * 1024
MEMORIA_MAXIMA = 12 * 1024 * 1024
EN_MARCHA_MAX = 20.0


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


def peticion(metodo, ruta, token=None, cuerpo=b"", host=IP, cab=None):
    lineas = ["%s %s HTTP/1.1" % (metodo, ruta)]
    if host is not None:
        lineas.append("Host: " + host)
    if token:
        lineas.append("X-CSRF-Token: " + token)
    lineas.append("Content-Length: %d" % len(cuerpo))
    for clave, valor in (cab or {}).items():
        lineas.append("%s: %s" % (clave, valor))
    lineas.append("Connection: close")
    return ("\r\n".join(lineas) + "\r\n\r\n").encode("latin-1") + cuerpo


def arbol(base):
    """Todo el entorno de la prueba (ruta relativa -> tamaño, mtime y contenido), salvo ``web.log*``."""
    resultado = {}
    for raiz, carpetas, archivos in os.walk(str(base)):
        for nombre in carpetas + archivos:
            if nombre.startswith("web.log"):
                continue
            p = Path(raiz) / nombre
            if p.is_dir() and not p.is_symlink():
                resultado[str(p.relative_to(base))] = None
            else:
                st = p.lstat()
                resultado[str(p.relative_to(base))] = (st.st_size, st.st_mtime_ns, p.read_bytes())
    return resultado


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
    (base / "secreto.txt").write_text(SECRETO + "\n", encoding="utf-8")
    (datos / "secreto.txt").write_text(SECRETO + "\n", encoding="utf-8")
    (codigo / "secreto.txt").write_text(SECRETO + "\n", encoding="utf-8")
    monkeypatch.setenv("PANEL_CONFIG", str(ruta))
    return SimpleNamespace(base=base, codigo=codigo, datos=datos, imagenes=imagenes, config=config, ruta=ruta)


@pytest.fixture
def modulos(entorno, monkeypatch):
    """Importa WebServer, WebActions y Config desde la copia, sin dejar rastro en sys.modules."""
    nombres = [f.stem for f in entorno.codigo.glob("*.py")]
    guardados = {n: sys.modules.pop(n) for n in nombres if n in sys.modules}
    monkeypatch.syspath_prepend(str(entorno.codigo))
    import WebServer  # noqa: E402
    import WebActions  # noqa: E402
    import Config  # noqa: E402

    assert Path(WebActions.__file__).resolve().parent == entorno.codigo.resolve()
    yield SimpleNamespace(web=WebServer, acciones=WebActions, config=Config)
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
    """Servidor real en 127.0.0.1 (puerto efímero), con trampas para toda orden del sistema."""
    prohibidas = []

    def trampa(nombre):
        def _trampa(*args, **kwargs):
            prohibidas.append((nombre, args, kwargs))
            raise AssertionError("las pruebas de T-43 no pueden ejecutar nada (%s)" % nombre)
        return _trampa

    for nombre in ("run", "Popen", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, nombre, trampa("subprocess." + nombre))
    for nombre in ("system", "popen"):
        monkeypatch.setattr(os, nombre, trampa("os." + nombre))

    modulos.web.setup_logging()
    servidor = modulos.web.make_server((IP, 0))
    hilo = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    hilo.start()
    ctx = SimpleNamespace(modulos=modulos, servidor=servidor, entorno=entorno, datos=entorno.datos,
                          puerto=servidor.server_address[1], token=servidor.csrf_token)
    ctx.pedir = lambda crudo, espera=15.0: pedir(ctx.puerto, crudo, espera)
    ctx.get = lambda ruta=RUTA, **k: ctx.pedir(peticion("GET", ruta, **k))
    ctx.rutas = {"panel": entorno.codigo / "animation_panel.log", "web": entorno.datos / "web.log"}
    ctx.log = lambda: ctx.rutas["web"].read_text(encoding="utf-8", errors="replace") \
        if ctx.rutas["web"].exists() else ""
    yield ctx
    servidor.shutdown()
    servidor.server_close()
    hilo.join(5)
    assert prohibidas == [], "se intentó ejecutar algo real: %r" % (prohibidas,)


# --------------------------------------------------------------------------- ayudas de las pruebas


def poner(ctx, cual, contenido):
    """Deja el log con exactamente ``contenido`` (bytes). Trunca el archivo, no lo sustituye."""
    with open(str(ctx.rutas[cual]), "wb") as f:
        f.write(contenido)


def marca(i, relleno=40):
    return ("MARCA-%05d " % i).ljust(relleno, "x")


def lineas_marcadas(n, relleno=40):
    return [marca(i, relleno) for i in range(n)]


def con_saltos(lineas, final=True, fin=b"\n"):
    cuerpo = fin.join(l.encode("utf-8") for l in lineas)
    return cuerpo + (fin if final and lineas else b"")


def entregado(ctx, r=None):
    """Valida la forma general (R1, R3, R5) y devuelve el diccionario."""
    r = r or ctx.get()
    assert r.estado == 200, "estado %s: %r" % (r.estado, r.texto[:300])
    assert r.cab.get("content-type", "").lower().startswith("application/json"), r.cab
    assert r.cab.get("content-security-policy") == CSP, r.cab
    assert r.cab.get("x-content-type-options") == "nosniff", r.cab
    assert r.cab.get("cache-control") == "no-store", r.cab
    cuerpo = r.json()
    assert isinstance(cuerpo, dict) and set(cuerpo) == {"panel", "web"}, cuerpo.keys() if isinstance(cuerpo, dict) else cuerpo
    for clave in ("panel", "web"):
        valor = cuerpo[clave]
        assert isinstance(valor, list) and len(valor) <= MAXIMO, (clave, type(valor), len(valor))
        for linea in valor:
            assert isinstance(linea, str), (clave, linea)
            assert "\n" not in linea and "\x00" not in linea, (clave, linea[:80])
            linea.encode("utf-8")  # sin sustitutos sueltos
    for prohibido in ("Traceback", 'File "', str(ctx.entorno.base), repr(str(ctx.entorno.base))[1:-1]):
        assert prohibido not in r.texto, "R5: la respuesta filtra %r" % prohibido
    return cuerpo


def sin_traza_en_el_registro(ctx):
    assert "Traceback" not in ctx.log(), "R1: una excepción quedó en web.log"


def marcadas(lineas):
    return [l.rstrip("\r") for l in lineas if l.startswith("MARCA-")]


def es_cola(devueltas, esperadas):
    """``devueltas`` son las últimas líneas de ``esperadas``; la primera puede venir cortada."""
    assert 1 <= len(devueltas) <= MAXIMO or not esperadas, len(devueltas)
    n = len(devueltas)
    assert n <= len(esperadas)
    assert [l.rstrip("\r") for l in devueltas[1:]] == esperadas[len(esperadas) - n + 1:]
    assert esperadas[len(esperadas) - n].endswith(devueltas[0].rstrip("\r"))


def contigua(devueltas, archivo):
    """Una porción seguida de las líneas del archivo (``web.log`` recibe líneas del propio servidor)."""
    n = len(devueltas)
    return n == 0 or any(archivo[i:i + n] == devueltas for i in range(len(archivo) - n + 1))


def leer_lineas(ruta):
    return [l.rstrip("\r") for l in Path(ruta).read_bytes().decode("utf-8", "replace").split("\n") if l]


# --------------------------------------------------------------------------- forma y camino feliz


def test_get_log_sin_testigo_responde_200_con_las_dos_claves(web):
    r = web.get()  # sin X-CSRF-Token: es un GET (T-38)
    cuerpo = entregado(web, r)
    assert isinstance(cuerpo["panel"], list) and isinstance(cuerpo["web"], list)


@pytest.mark.parametrize("cual", CUAL)
def test_un_log_corto_sale_entero_y_en_orden(web, cual):
    esperado = lineas_marcadas(7)
    poner(web, cual, con_saltos(esperado))
    cuerpo = entregado(web)
    assert marcadas(cuerpo[cual]) == esperado


def test_los_dos_logs_van_cada_uno_en_su_clave(web):
    poner(web, "panel", con_saltos(["PANEL-A", "PANEL-B"]))
    poner(web, "web", con_saltos(["WEB-A", "WEB-B"]))
    cuerpo = entregado(web)
    assert cuerpo["panel"] == ["PANEL-A", "PANEL-B"]
    assert [l for l in cuerpo["web"] if l.startswith("WEB-")] == ["WEB-A", "WEB-B"]
    assert not [l for l in cuerpo["web"] if "PANEL-" in l]
    assert not [l for l in cuerpo["panel"] if "WEB-" in l]


def test_la_lectura_no_modifica_ningun_archivo(web):
    poner(web, "panel", con_saltos(lineas_marcadas(30)))
    antes = arbol(web.entorno.base)
    entregado(web)
    entregado(web)
    assert arbol(web.entorno.base) == antes, "R2: leer el log no crea ni cambia archivos"


# --------------------------------------------------------------------------- las últimas 200 líneas


@pytest.mark.parametrize("final", [True, False])
@pytest.mark.parametrize("n", [0, 1, 2, 199, 200, 201, 250, 1000])
@pytest.mark.parametrize("cual", CUAL)
def test_solo_salen_las_ultimas_200_lineas(web, cual, n, final):
    esperado = lineas_marcadas(n)
    poner(web, cual, con_saltos(esperado, final=final))
    cuerpo = entregado(web)
    assert marcadas(cuerpo[cual]) == esperado[-MAXIMO:]


@pytest.mark.parametrize("cual", CUAL)
def test_el_limite_exacto_son_200_y_la_201_desplaza_la_primera(web, cual):
    poner(web, cual, con_saltos(lineas_marcadas(200)))
    m = marcadas(entregado(web)[cual])
    assert len(m) == 200 and m[0].startswith("MARCA-00000")
    poner(web, cual, con_saltos(lineas_marcadas(201)))
    m = marcadas(entregado(web)[cual])
    assert len(m) == 200 and m[0].startswith("MARCA-00001") and m[-1].startswith("MARCA-00200")


@pytest.mark.parametrize("cual", CUAL)
def test_un_archivo_sin_salto_final_conserva_la_ultima_linea(web, cual):
    poner(web, cual, b"MARCA-00000 primera\nMARCA-00001 ultima-sin-salto")
    assert marcadas(entregado(web)[cual]) == ["MARCA-00000 primera", "MARCA-00001 ultima-sin-salto"]


@pytest.mark.parametrize("cual", CUAL)
def test_fin_de_linea_crlf_no_deja_lineas_vacias_de_mas(web, cual):
    esperado = lineas_marcadas(12)
    poner(web, cual, con_saltos(esperado, fin=b"\r\n"))
    cuerpo = entregado(web)
    assert marcadas(cuerpo[cual]) == esperado


def test_el_web_log_real_entrega_las_lineas_que_el_servidor_escribio(web):
    web.get("/ruta/que/no/existe")  # el borde registra un rechazo en web.log
    cuerpo = entregado(web)
    archivo = leer_lineas(web.rutas["web"])
    assert cuerpo["web"] and contigua(cuerpo["web"], archivo), "web.log debe salir tal como está en el archivo"


# --------------------------------------------------------------------------- bytes y texto hostiles


@pytest.mark.parametrize("cual", CUAL)
def test_bytes_nulos_no_rompen_ni_salen_en_la_respuesta(web, cual):
    poner(web, cual, b"MARCA-00000 antes\x00despues\nMARCA-00001 \x00\x00\x00\nMARCA-00002 fin\n")
    cuerpo = entregado(web)
    m = marcadas(cuerpo[cual])
    assert len(m) == 3, m
    assert "antes" in m[0] and "despues" in m[0]
    assert m[2] == "MARCA-00002 fin"


NO_UTF8 = [
    ("ff-fe", b"\xff\xfe"),
    ("continuacion-suelta", b"\x80\xbf"),
    ("secuencia-truncada", b"\xe2\x82"),
    ("sobrelarga", b"\xc0\xaf"),
    ("sustituto-utf16", b"\xed\xa0\x80"),
    ("fuera-de-rango", b"\xf4\x90\x80\x80"),
    ("latin1", "ñandú á é í".encode("latin-1")),
    ("utf16-con-bom", "ab".encode("utf-16")),
]


@pytest.mark.parametrize("cual", CUAL)
@pytest.mark.parametrize("etiqueta,malos", NO_UTF8, ids=[e for e, _ in NO_UTF8])
def test_bytes_no_utf8_se_sustituyen_y_la_linea_se_conserva(web, cual, etiqueta, malos):
    poner(web, cual, b"MARCA-00000 antes " + malos + b" despues\nMARCA-00001 intacta\n")
    cuerpo = entregado(web)  # cuerpo UTF-8 estricto y sin sustitutos sueltos
    m = marcadas(cuerpo[cual])
    assert len(m) == 2, m
    assert m[0].startswith("MARCA-00000 antes ") and m[0].endswith(" despues"), m[0]
    assert m[1] == "MARCA-00001 intacta"


@pytest.mark.parametrize("cual", CUAL)
def test_el_utf8_valido_llega_tal_cual(web, cual):
    linea = "MARCA-00000 ñandú 日本語 😀 e\u0301 \u202e fin"
    poner(web, cual, (linea + "\n").encode("utf-8"))
    assert marcadas(entregado(web)[cual]) == [linea]


HOSTILES = [
    "<script>alert(1)</script>",
    "</script><script>alert(2)</script>",
    "<img src=x onerror=alert(3)>",
    "<!-- --> <style>*{}</style>",
    '"cierra", \\ barra \\\\ y \\u003cscript\\u003e',
    "{{7*7}} ${7*7} #{7*7} %s%s%n {0}",
    "'; DROP TABLE logs; --",
    "$(reboot) `reboot` ; reboot | reboot && reboot",
    "../../etc/passwd ..\\..\\windows\\win.ini /etc/shadow",
    "CON NUL COM1 a|b|c a,b;c \t tab",
    "x" * 20000,
]


@pytest.mark.parametrize("cual", CUAL)
@pytest.mark.parametrize("texto", HOSTILES, ids=[str(i) for i in range(len(HOSTILES))])
def test_el_texto_hostil_llega_literal_como_datos(web, cual, texto):
    linea = "MARCA-00000 " + texto
    poner(web, cual, (linea + "\n").encode("utf-8"))
    r = web.get()
    cuerpo = entregado(web, r)
    assert marcadas(cuerpo[cual]) == [linea]
    assert r.cab.get("content-type", "").lower().startswith("application/json")  # no se interpreta como HTML


@pytest.mark.parametrize("cual", CUAL)
def test_una_linea_con_script_en_un_nombre_de_archivo_sale_literal_uat_27(web, cual):
    linea = "MARCA-00000 ERROR No se pudo cargar '<script>alert(1)</script>.png'"
    poner(web, cual, (linea + "\n").encode("utf-8"))
    assert marcadas(entregado(web)[cual]) == [linea]


# --------------------------------------------------------------------------- archivos ausentes, vacíos y rotos


def test_los_dos_logs_ausentes_dan_listas_vacias_y_200(web):
    assert not web.rutas["panel"].exists()
    try:
        web.rutas["web"].unlink()
    except PermissionError:
        pytest.skip("Windows no deja borrar web.log mientras la web lo tiene abierto: se prueba en la Pi")
    cuerpo = entregado(web)
    assert cuerpo == {"panel": [], "web": []}
    sin_traza_en_el_registro(web)


def test_el_log_del_panel_ausente_da_lista_vacia(web):
    assert not web.rutas["panel"].exists()
    cuerpo = entregado(web)
    assert cuerpo["panel"] == []
    sin_traza_en_el_registro(web)


@pytest.mark.parametrize("cual", CUAL)
def test_un_log_vacio_da_lista_vacia(web, cual):
    poner(web, cual, b"")
    cuerpo = entregado(web)
    assert marcadas(cuerpo[cual]) == []
    if cual == "panel":
        assert cuerpo["panel"] == []


@pytest.mark.parametrize("cual", CUAL)
def test_un_log_de_solo_saltos_no_da_error(web, cual):
    poner(web, cual, b"\n\n\n\r\n\n")
    entregado(web)


def test_si_el_log_del_panel_es_una_carpeta_da_lista_vacia_y_se_recupera(web):
    ruta = web.rutas["panel"]
    ruta.mkdir()
    (ruta / "dentro.txt").write_text(SECRETO, encoding="utf-8")
    r = web.get()
    cuerpo = entregado(web, r)
    assert cuerpo["panel"] == []
    assert SECRETO not in r.texto
    sin_traza_en_el_registro(web)
    shutil.rmtree(str(ruta))
    poner(web, "panel", con_saltos(lineas_marcadas(3)))  # R6: la siguiente lectura buena funciona
    assert marcadas(entregado(web)["panel"]) == lineas_marcadas(3)


def test_si_el_log_del_panel_aparece_despues_se_entrega(web):
    assert entregado(web)["panel"] == []
    poner(web, "panel", con_saltos(lineas_marcadas(2)))
    assert marcadas(entregado(web)["panel"]) == lineas_marcadas(2)


def test_la_rotacion_a_la_vez_nunca_da_500(web):
    ruta = web.rutas["panel"]
    parar = threading.Event()
    anotado = []

    def rotar():
        i = 0
        while not parar.is_set():
            i += 1
            nuevo = ruta.with_name(ruta.name + ".nuevo")
            try:
                nuevo.write_bytes(b"".join(b"ROT-%d-%d\n" % (i, j) for j in range(300)))
                os.replace(str(nuevo), str(ruta))  # el archivo cambia de contenido bajo el lector
                if i % 3 == 0:
                    os.unlink(str(ruta))  # y desaparece un instante
            except OSError:
                pass  # Windows: el lector lo tiene abierto en ese instante
            except Exception as error:  # pragma: no cover
                anotado.append(error)
                return

    hilo = threading.Thread(target=rotar, daemon=True)
    hilo.start()
    try:
        for _ in range(60):
            entregado(web)  # 200, forma correcta y sin rutas, cualquiera que sea el contenido del instante
    finally:
        parar.set()
        hilo.join(5)
    assert anotado == []
    sin_traza_en_el_registro(web)


def test_lecturas_simultaneas_dan_todas_lo_mismo(web):
    esperado = lineas_marcadas(400)
    poner(web, "panel", con_saltos(esperado))
    resultados, fallos = [], []

    def leer():
        try:
            resultados.append(entregado(web)["panel"])
        except BaseException as error:  # noqa: BLE001
            fallos.append(error)

    hilos = [threading.Thread(target=leer) for _ in range(16)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(30)
    assert fallos == [], fallos[:1]
    assert len(resultados) == 16
    assert all(marcadas(r) == esperado[-MAXIMO:] for r in resultados)


# --------------------------------------------------------------------------- bloque acotado y líneas enormes


@pytest.mark.parametrize("cual", CUAL)
def test_con_lineas_largas_salen_como_mucho_200_y_son_las_ultimas(web, cual):
    esperado = [("MARCA-%05d " % i) + "y" * 4980 for i in range(300)]
    poner(web, cual, con_saltos(esperado))
    cuerpo = entregado(web)
    devueltas = cuerpo[cual] if cual == "panel" else [l for l in cuerpo[cual] if l.startswith("MARCA-") or l.startswith("y")]
    es_cola(devueltas, esperado)


def escribir_grande(ruta, filas_finales):
    """20 MiB de relleno en líneas cortas y, al final, las líneas marcadas."""
    relleno = b"relleno de log antiguo sin interes para nadie, linea ordinaria\n"
    trozo = relleno * (1024 * 1024 // len(relleno))
    with open(str(ruta), "wb") as f:
        escrito = 0
        while escrito < GRANDE:
            f.write(trozo)
            escrito += len(trozo)
        f.write(con_saltos(filas_finales))


@pytest.mark.parametrize("cual", CUAL)
def test_un_log_de_20_mib_solo_lee_un_bloque_del_final(web, cual):
    esperado = lineas_marcadas(250)
    escribir_grande(web.rutas[cual], esperado)
    tracemalloc.start()
    try:
        inicio = time.monotonic()
        r = web.pedir(peticion("GET", RUTA), EN_MARCHA_MAX)
        duracion = time.monotonic() - inicio
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    cuerpo = entregado(web, r)
    assert marcadas(cuerpo[cual]) == esperado[-MAXIMO:]
    assert not [l for l in cuerpo[cual] if l.startswith("relleno")], "no debe llegar nada anterior a las 200 últimas"
    assert pico < MEMORIA_MAXIMA, "RNF: leyó %.1f MiB para dar 200 líneas" % (pico / 1048576.0)
    assert duracion < EN_MARCHA_MAX, "R4: tardó %.1f s" % duracion


@pytest.mark.parametrize("cual", CUAL)
def test_un_log_de_20_mib_sin_ningun_salto_de_linea_no_se_carga_entero(web, cual):
    with open(str(web.rutas[cual]), "wb") as f:
        for _ in range(GRANDE // (1024 * 1024)):
            f.write(b"a" * (1024 * 1024))
    tracemalloc.start()
    try:
        r = web.pedir(peticion("GET", RUTA), EN_MARCHA_MAX)
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    cuerpo = entregado(web, r)
    assert len(cuerpo[cual]) <= 1
    assert len(r.cuerpo) < MEMORIA_MAXIMA, "R4: la respuesta es desmesurada (%d B)" % len(r.cuerpo)
    assert pico < MEMORIA_MAXIMA, "RNF: leyó %.1f MiB" % (pico / 1048576.0)


@pytest.mark.parametrize("cual", CUAL)
def test_un_bloque_de_nulos_enorme_no_hincha_la_respuesta(web, cual):
    poner(web, cual, b"MARCA-00000 antes\n" + b"\x00" * (8 * 1024 * 1024) + b"\nMARCA-00001 despues\n")
    r = web.pedir(peticion("GET", RUTA), EN_MARCHA_MAX)
    cuerpo = entregado(web, r)
    assert marcadas(cuerpo[cual])[-1] == "MARCA-00001 despues"
    assert len(r.cuerpo) < MEMORIA_MAXIMA


# --------------------------------------------------------------------------- fuzzing con semilla


def linea_aleatoria(azar):
    """Líneas de hasta 60 bytes: ASCII sin separadores raros o bytes no UTF-8 sueltos (nunca una secuencia válida)."""
    sin_separadores = [b for b in range(0x00, 0x80) if b not in (0x0A, 0x0D, 0x0B, 0x0C, 0x1C, 0x1D, 0x1E)]
    sueltos = list(range(0x80, 0xC0)) + list(range(0xF8, 0x100))
    alfabeto = sin_separadores + sueltos
    return bytes(azar.choice(alfabeto) for _ in range(azar.randint(0, 60)))


@pytest.mark.parametrize("cual", CUAL)
def test_fuzz_con_semilla_nunca_rompe_y_conserva_las_ultimas_lineas(web, cual):
    azar = random.Random(SEMILLA)
    for _ in range(25):
        n = azar.randint(0, 450)
        lineas = [b"MARCA-%05d " % i + linea_aleatoria(azar) for i in range(n)]
        poner(web, cual, b"\n".join(lineas) + (b"\n" if azar.random() < 0.5 and lineas else b""))
        cuerpo = entregado(web)
        devueltas = [l for l in cuerpo[cual] if l.startswith("MARCA-")]
        assert [l[:11] for l in devueltas] == [l[:11].decode("ascii") for l in lineas[-MAXIMO:]], \
            "semilla %d: no salen las últimas %d líneas" % (SEMILLA, min(n, MAXIMO))
    sin_traza_en_el_registro(web)


# --------------------------------------------------------------------------- ruta, métodos y borde


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE"])
@pytest.mark.parametrize("con_testigo", [True, False])
def test_otros_metodos_no_entregan_datos(web, metodo, con_testigo):
    poner(web, "panel", ("MARCA-00000 " + SECRETO + "\n").encode("utf-8"))
    r = web.pedir(peticion(metodo, RUTA, web.token if con_testigo else None))
    assert 400 <= r.estado < 500, (metodo, r.estado, r.texto[:200])
    assert SECRETO not in r.texto and "MARCA-" not in r.texto
    assert "Traceback" not in r.texto


@pytest.mark.parametrize("ruta", [
    "/api/log?archivo=../secreto.txt",
    "/api/log?panel=secreto.txt&web=../secreto.txt",
    "/api/log?archivo=%2e%2e%2fsecreto.txt",
    "/api/log?archivo=/etc/passwd",
    "/api/log?archivo=C:\\Windows\\win.ini",
    "/api/log/../secreto.txt",
    "/api/log/..%2fsecreto.txt",
    "/api/log/panel",
    "/api/log/web",
    "/api/log/secreto.txt",
    "/api/log//secreto.txt",
    "/api/log?lineas=999999",
    "/api/log?lineas=-1",
    "/api/log?x=%00",
])
def test_ninguna_consulta_ni_sufijo_elige_otro_archivo(web, ruta):
    poner(web, "panel", con_saltos(lineas_marcadas(300)))
    r = web.get(ruta)
    assert r.estado < 500, (ruta, r.estado, r.texto[:200])
    assert SECRETO not in r.texto, "SEG-1: la ruta %r entregó un archivo ajeno" % ruta
    assert "root:" not in r.texto and "[fonts]" not in r.texto.lower()
    if r.estado == 200:  # si la consulta se ignora, la respuesta sigue siendo la del contrato y nada más
        assert len(marcadas(entregado(web, r)["panel"])) <= MAXIMO
    sin_traza_en_el_registro(web)


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1.evil.example", "169.254.169.254"])
def test_con_host_ajeno_no_entrega_nada(web, host):
    poner(web, "panel", ("MARCA-00000 " + SECRETO + "\n").encode("utf-8"))
    r = web.pedir(peticion("GET", RUTA, host=host))
    assert r.estado == 403, r.estado
    assert SECRETO not in r.texto and "MARCA-" not in r.texto


def test_sin_host_no_entrega_nada(web):
    poner(web, "panel", ("MARCA-00000 " + SECRETO + "\n").encode("utf-8"))
    r = web.pedir(peticion("GET", RUTA, host=None))
    assert r.estado in (400, 403), r.estado
    assert SECRETO not in r.texto


def test_pedir_el_log_no_cambia_la_configuracion_ni_las_imagenes(web):
    poner(web, "panel", con_saltos(lineas_marcadas(10)))
    posterior = arbol(web.entorno.base)
    for _ in range(5):
        entregado(web)
    assert arbol(web.entorno.base) == posterior
