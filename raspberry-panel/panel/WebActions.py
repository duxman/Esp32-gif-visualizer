# -*- coding: utf-8 -*-
# Versión: 1.4.0
# Última modificación: 2026-12-06 20:10 +01:00
# Función: acciones de la web sin HTTP (T-39, T-40, T-41, T-42, T-43, DA-22): entregar las últimas 200 líneas de animation_panel.log y web.log leyendo solo un bloque final de 64 KiB; resolver la carpeta de imágenes (directorio de la configuración o DEFAULT_IMAGE_DIR), listar, leer, borrar y subir imágenes con nombre RN-18 (la subida validada y publicada con os.link desde un temporal .subida-*), dar el estado del panel (configuración visible, tiempo en marcha y plazo de apagado), guardar las claves editables de la configuración (RN-19) con temporal, fsync y os.replace, reiniciar el panel o apagar la Pi por sudo con las dos órdenes fijas de DA-16, con la escritura y las órdenes bajo el candado único del módulo, y purgar al arrancar los temporales que queden.
"""Acciones de la web del panel, sin nada de HTTP (C-11, DA-22).

Para qué: que ``WebServer`` solo traduzca peticiones y respuestas, y que la
lógica de las imágenes guardadas (qué carpeta, qué nombre vale, qué se lee y
qué se borra) viva aparte y se pueda probar sin red.

Reglas que aplica (T-39, RF-24, RN-18, PA-3):

* La carpeta de imágenes es el ``directorio`` de la configuración
  (``config_path()``), leída al empezar cada operación: arreglarla por SSH
  vale sin reiniciar. Si la configuración no se puede leer, o ``directorio``
  falta, no es un texto no vacío o es relativo, se usa ``DEFAULT_IMAGE_DIR``
  y cada uso deja un WARNING.
* Un nombre válido (RN-18) tiene de 1 a 100 caracteres de ``A-Z a-z 0-9 _ - .``
  y espacio, no empieza por punto y acaba en ``.png`` o ``.gif``. Solo se
  entregan y se borran archivos regulares: ni enlaces simbólicos ni carpetas.
* Los errores salen como ``ActionError`` con un estado numérico y un mensaje
  público sin rutas (SEG-7); el detalle va aparte, para el registro.
* El borrado y la subida van bajo ``_lock``, el único ``threading.Lock`` del
  módulo, que también debe usar la escritura de la configuración (T-41). Las
  lecturas no lo usan y toleran que el archivo desaparezca.

Subida (T-40, RF-23, RN-18, DA-22, RG-26, RG-28, RG-29):

* La extensión se pasa a minúsculas antes de validar el nombre y de guardar.
* Antes de tocar el disco se valida el cuerpo en memoria: 5 242 880 B como
  máximo; el contenido es del tipo de su extensión; un PNG mide como mucho
  10 000 × 1 000 px y pasa la comprobación de CRC de Pillow (``verify``); un GIF
  se recorre bloque a bloque sin decodificarlo: como mucho 500 frames,
  frames × ancho × alto de la pantalla lógica ≤ 25 000 000 y ningún frame se
  sale de la pantalla lógica (RG-29).
* Bajo el candado: carpeta (503), nombre libre (409), espacio libre de al menos
  el cuerpo + 100 MiB (507), temporal ``.subida-*`` con ``tempfile.mkstemp`` en
  la carpeta, modo 0664 con ``os.fchmod``, validación con ``Animation`` sobre el
  temporal (al menos 1 frame y sin ``ImageLoadError``) y publicación con
  ``os.link``, que nunca sobrescribe. El temporal se borra siempre.
* ``purge_uploads()`` borra al arrancar la web los ``.subida-*`` que quedaran
  de una subida cortada (RG-28) y nunca lanza.

Estado y configuración (T-41, RF-25, RN-19, RN-15, RG-28, SEG-7, SEG-8):

* ``panel_status()`` lee la configuración en cada llamada, sin candado, y da
  solo las 10 claves visibles de RN-19 (nunca ``directorio`` ni ``DEBUG``), las
  4 editables, el tiempo en marcha (``Shutdown.uptime_seconds()``, o None), el
  plazo (``Shutdown.deadline_hours``) y si ya venció (tiempo >= plazo). Si la
  configuración no se puede leer, ``configuracion`` es None y
  ``error_configuracion`` dice el tipo del error, sin rutas.
* ``parse_config_body()`` exige un objeto JSON en UTF-8 estricto, de poca
  profundidad; si no, 400 sin campo. ``update_config()`` valida, bajo el
  candado único y en el orden en que llegan, que cada clave sea editable y su
  valor cumpla RN-19 (400 con ``campo``, la primera que falla); un cuerpo sin
  claves da 400. Con la configuración ilegible da 409 y no escribe nada. Si
  todo vale, cambia solo esas claves (el resto y su orden se conservan) y
  publica con ``tempfile.mkstemp`` en la carpeta de la configuración,
  ``os.fchmod`` 0664, ``os.fsync`` y un solo ``os.replace``. Un fallo al
  escribir da 500, borra el temporal y deja el archivo anterior intacto.

Reiniciar y apagar (T-42, RF-26, DA-16, SEG-8, SEG-12):

* ``restart_panel()`` ejecuta ``sudo -n`` más ``RESTART_COMMAND`` y
  ``shutdown_pi()``, ``sudo -n`` más ``Shutdown.SHUTDOWN_COMMAND``. Las dos
  constantes se leen en cada llamada y no se modifican; la orden es una lista
  fija, sin intérprete de órdenes, sin ningún dato de la petición, con salida
  de error capturada en bytes y con tiempo límite (``RESTART_TIMEOUT_SECONDS``,
  ``SHUTDOWN_TIMEOUT_SECONDS``).
* La orden se lanza bajo ``_lock``: nunca hay dos órdenes del sistema a la vez y
  la segunda espera a la primera. ``panel_status()`` no usa el candado, así que
  el estado se puede leer mientras tanto.
* Si va bien, una línea INFO con la IP y la acción. Si falla (código distinto
  de 0, tiempo vencido, ``sudo`` ausente o sin permiso), ``ActionError`` 500
  «la orden falló» con el código, y la salida de error recortada solo en el
  detalle del registro (SEG-7, SEG-8).

Logs (T-43, RF-27, SEG-1):

* ``read_logs(web_log)`` da ``{"panel": [...], "web": [...]}`` con las últimas
  ``LOG_MAX_LINES`` líneas de ``animation_panel.log`` (junto al código) y de
  ``web.log`` (la ruta la pasa ``WebServer``). De cada uno solo lee los últimos
  ``LOG_TAIL_BYTES`` bytes; quita los NUL, parte solo por ``\\n`` (quitando un
  ``\\r`` final, CRLF) y sustituye lo
  que no es UTF-8. Un archivo que no se puede leer da lista vacía y una línea
  (DEBUG si no existe, WARNING si no) con su nombre y el tipo del error, nunca
  su ruta.
"""
import io
import json
import logging
import math
import os
import re
import shutil
import stat
import struct
# Por módulo: las pruebas sustituyen subprocess.run (T-42).
import subprocess
import tempfile
import threading
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

# Por módulo: las pruebas sustituyen Animation.Animation (T-40).
import Animation
# Por módulo: UPTIME_FILE y deadline_hours se leen al llamar (T-41).
import Shutdown
from Config import config_path

# Carpeta de imágenes cuando la configuración no sirve (PA-3, DA-22). Igual
# al "directorio" de configuracion.json del repositorio (RG-30; lo comprueba
# una prueba). Se lee como global del módulo en cada operación.
DEFAULT_IMAGE_DIR = "/home/pi/ficheros"

# Tipo de contenido de cada extensión admitida (en minúsculas).
IMAGE_TYPES = {".png": "image/png", ".gif": "image/gif"}

# RN-18: caracteres y longitud del nombre. Solo ASCII; se usa con fullmatch.
_NAME_RE = re.compile(r"[A-Za-z0-9_ .\-]{1,100}", re.ASCII)

# Mensajes públicos de los errores (sin rutas ni valores, SEG-7).
MESSAGE_NO_DIR = "la carpeta de imágenes no existe"
MESSAGE_NO_PERMISSION = "sin permiso en la carpeta de imágenes"
MESSAGE_BAD_NAME = "nombre de imagen no válido"
MESSAGE_NOT_FOUND = "no encontrado"
MESSAGE_TOO_BIG = "la imagen pasa de 5 MB"
MESSAGE_BAD_CONTENT = "el contenido no es una imagen válida del tipo de su extensión"
MESSAGE_TOO_LARGE = "la imagen pasa de los límites de tamaño o de frames"
MESSAGE_OUTSIDE_SCREEN = "un frame del GIF se sale de su pantalla lógica"
MESSAGE_NO_FRAMES = "el panel no puede mostrar la imagen"
MESSAGE_EXISTS = "ya existe una imagen con ese nombre"
MESSAGE_NO_SPACE = "no queda espacio suficiente en la tarjeta"
MESSAGE_BAD_BODY = "el cuerpo no es un objeto JSON válido"
MESSAGE_NO_CHANGES = "no se ha enviado ninguna clave"
MESSAGE_NOT_EDITABLE = "esa clave no se puede editar"
MESSAGE_BAD_VALUE = "valor no válido para esa clave"
MESSAGE_CONFIG_UNREADABLE = "la configuración no se puede leer"
MESSAGE_CONFIG_NOT_SAVED = "no se pudo guardar la configuración"

# Claves de la configuración que la web enseña y las que deja cambiar (RN-19,
# PQ-11): «directorio» y «DEBUG» ni se ven ni se editan.
EDITABLE_KEYS = ("repeticiones", "repeticiones_gif", "velocidad", "horas_apagado")
VISIBLE_KEYS = EDITABLE_KEYS + ("ancho", "alto", "panel_hor", "panel_ver", "primer_led", "posicion_vertical")
# Límites de RN-19, ambos incluidos. horas_apagado admite además 0 (= 5 h).
MIN_REPETITIONS = 1
MAX_REPETITIONS = 100
MIN_SPEED = 0.01
MAX_SPEED = 10
# Modo del archivo de configuración publicado: el mismo que el de una subida.
CONFIG_MODE = 0o664
# Prefijo del temporal de la configuración, en su misma carpeta (os.replace atómico).
CONFIG_TMP_PREFIX = ".configuracion-"
# Profundidad máxima de anidado del cuerpo de un PUT. Un cuerpo válido tiene 1;
# el tope evita que json llegue a su límite de recursión con 100 000 niveles.
MAX_BODY_DEPTH = 32
# Caracteres de una clave o un valor que se copian al registro (SEG-8).
_MAX_LOGGED_CHARS = 60
# Cadenas JSON completas (con sus escapes) y corchetes o llaves: para medir
# la profundidad del cuerpo sin contar lo que va dentro de una cadena.
_JSON_STRING_RE = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"', re.DOTALL)
_JSON_BRACKET_RE = re.compile(r"[\[\]{}]")

# Límites de la subida (RN-18, RF-23).
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 242 880 B; el límite exacto se admite
MAX_PNG_WIDTH = 10000
MAX_PNG_HEIGHT = 1000
MAX_GIF_FRAMES = 500
MAX_GIF_PIXELS = 25000000  # frames × ancho × alto de la pantalla lógica
# Espacio que debe quedar libre tras guardar: 100 MiB (decisión de T-40; la
# frontera exacta entre 100 000 000 y 104 857 600 no la fija el análisis).
MIN_FREE_BYTES = 100 * 1024 * 1024
# Modo del archivo publicado (RG-26): lectura para todos, escritura para el grupo.
UPLOAD_MODE = 0o664
# Prefijo de los temporales de subida; purge_uploads() borra los que queden.
UPLOAD_PREFIX = ".subida-"
# Tamaño de panel con el que Animation valida una subida (decisión del
# Orquestador en T-40): fijo, para no depender de la configuración (que puede
# estar rota) y porque solo se exige que salga al menos un frame, lo que no
# depende del tamaño. Es el de un panel de configuracion.json.
VALIDATION_PANEL_HEIGHT = 18
VALIDATION_PANEL_WIDTH = 24

# Firmas de cada tipo admitido.
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_GIF_SIGNATURES = (b"GIF87a", b"GIF89a")
# Bytes mínimos para leer la cabecera: GIF, firma (6) + descriptor de pantalla
# lógica (7); PNG, firma (8) + longitud y tipo del IHDR (8) + ancho y alto (8).
_GIF_HEADER_BYTES = 13
_PNG_HEADER_BYTES = 24

# Orden fija para reiniciar el panel (DA-16). La regla de sudoers de install.sh
# debe permitir exactamente esta lista (contrato con T-46, RG-24).
RESTART_COMMAND = ["/usr/bin/systemctl", "restart", "panel.service"]
# Prefijo de las dos órdenes: sudo sin pedir contraseña (falla si no hay regla).
SUDO_PREFIX = ["sudo", "-n"]
# Tiempo límite de cada orden. El reinicio espera a que panel.service vuelva
# a arrancar, y la unidad duerme 4 s antes (ExecStartPre): 60 s con margen.
RESTART_TIMEOUT_SECONDS = 60
SHUTDOWN_TIMEOUT_SECONDS = 30
# Mensaje público de una orden que no terminó bien (RF-26).
MESSAGE_COMMAND_FAILED = "la orden falló"
# Caracteres de la salida de error que se copian al registro.
_MAX_LOGGED_STDERR = 300

# Carpeta de este módulo: una configuración relativa se busca aquí (como Config).
_CODE_DIR = os.path.dirname(os.path.abspath(__file__))

# Logs que entrega la web (T-43, RF-27): animation_panel.log, junto al código.
PANEL_LOG_NAME = "animation_panel.log"
# Líneas que se entregan de cada log, como mucho: las últimas.
LOG_MAX_LINES = 200
# Bytes que se leen desde el final de cada log (decisión de T-43): de sobra
# para 200 líneas normales y para una línea de 20 KB; nunca el archivo entero.
LOG_TAIL_BYTES = 64 * 1024

# Candado único del módulo (DA-22): serializa lo que escribe o borra en disco
# y las órdenes del sistema (T-42).
_lock = threading.Lock()

logger = logging.getLogger(__name__)


class ActionError(Exception):
    """Error de una acción, con el estado que debe ver el cliente.

    Para qué: que ``WebServer`` responda el estado y el mensaje público sin
    conocer la lógica, y registre el detalle (que puede llevar rutas) solo en
    ``web.log``.

    Attributes:
        status: Estado numérico (400, 404, 409, 500, 503 o 507).
        message: Mensaje público, sin rutas ni valores.
        detail: Valor o ruta que explica el error, solo para el registro.
        field: Clave de la configuración que incumple (T-41), o None; la
            respuesta la devuelve como ``campo``.
    """

    def __init__(self, status: int, message: str, detail: Any, field: Optional[str] = None) -> None:
        """Guarda el estado, el mensaje público, el detalle y, si lo hay, el campo.

        Args:
            status: Estado numérico.
            message: Mensaje público.
            detail: Detalle para el registro.
            field: Clave que incumple, o None.
        """
        super().__init__(message)
        self.status = status
        self.message = message
        self.detail = detail
        self.field = field


def valid_image_name(name: str) -> bool:
    """Dice si un nombre ya decodificado cumple RN-18.

    Para qué: rechazar antes de tocar el disco cualquier nombre con rutas,
    caracteres de fuera, punto inicial o extensión que no sea de imagen.

    Args:
        name: Nombre de archivo, ya decodificado de la URL.

    Returns:
        True si tiene de 1 a 100 caracteres permitidos, no empieza por punto y
        acaba en ``.png`` o ``.gif``.
    """
    return (_NAME_RE.fullmatch(name) is not None and not name.startswith(".")
            and name.endswith(tuple(IMAGE_TYPES)))


def image_dir() -> str:
    """Resuelve la carpeta de imágenes de esta operación (PA-3, DA-22).

    Para qué: leer el ``directorio`` vigente cada vez, de modo que una
    configuración arreglada valga sin reiniciar, y caer en
    ``DEFAULT_IMAGE_DIR`` con un WARNING cuando no sirve.

    Returns:
        El ``directorio`` de la configuración, o ``DEFAULT_IMAGE_DIR``.
    """
    # os.path.join descarta la carpeta del código si la ruta es absoluta.
    ruta = os.path.join(_CODE_DIR, config_path())
    try:
        with open(ruta, "r", encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except (OSError, ValueError) as error:
        # Ausente, ilegible, carpeta, binaria o JSON roto: valor por defecto.
        logger.warning("Image folder: configuration %r unreadable (%s), using %r",
                       ruta, type(error).__name__, DEFAULT_IMAGE_DIR)
        return DEFAULT_IMAGE_DIR
    directorio = datos.get("directorio") if isinstance(datos, dict) else None
    if not isinstance(directorio, str) or not directorio or not os.path.isabs(directorio):
        # Falta, no es texto, está vacío o es relativo (no depende del directorio de trabajo).
        logger.warning("Image folder: 'directorio' %r is not an absolute path, using %r",
                       directorio, DEFAULT_IMAGE_DIR)
        return DEFAULT_IMAGE_DIR
    return directorio


def _checked_dir() -> str:
    """Resuelve la carpeta de imágenes y comprueba que existe y es una carpeta.

    Returns:
        Ruta de la carpeta.

    Raises:
        ActionError: 503 si no existe, no es carpeta o no hay permiso.
    """
    carpeta = image_dir()
    try:
        info = os.stat(carpeta)
    except PermissionError:
        raise ActionError(503, MESSAGE_NO_PERMISSION, carpeta)
    except OSError:
        raise ActionError(503, MESSAGE_NO_DIR, carpeta)
    if not stat.S_ISDIR(info.st_mode):
        raise ActionError(503, MESSAGE_NO_DIR, carpeta)
    return carpeta


def _regular_file(name: str) -> str:
    """Valida el nombre, resuelve la carpeta y comprueba que el archivo es regular.

    Para qué: el paso común de entregar y borrar; un enlace simbólico o una
    carpeta con nombre de imagen se tratan como inexistentes.

    Args:
        name: Nombre ya decodificado.

    Returns:
        Ruta del archivo.

    Raises:
        ActionError: 400 por nombre no válido, 503 por la carpeta, 404 si no
            existe o no es un archivo regular.
    """
    # Primero el nombre: un 400 no toca el disco ni resuelve la carpeta.
    if not valid_image_name(name):
        raise ActionError(400, MESSAGE_BAD_NAME, name)
    ruta = os.path.join(_checked_dir(), name)
    # lstat no sigue enlaces: un enlace simbólico no es un archivo regular.
    try:
        info = os.lstat(ruta)
    except PermissionError:
        raise ActionError(503, MESSAGE_NO_PERMISSION, ruta)
    except OSError:
        raise ActionError(404, MESSAGE_NOT_FOUND, name)
    if not stat.S_ISREG(info.st_mode):
        raise ActionError(404, MESSAGE_NOT_FOUND, name)
    return ruta


def list_images() -> List[Dict[str, Any]]:
    """Lista los ``.png`` y ``.gif`` de la carpeta, sin los que empiezan por punto.

    Para qué: la lista de la página (RF-24). Solo archivos regulares; uno que
    desaparece mientras se lista se omite.

    Returns:
        Lista de ``{"nombre": str, "bytes": int}`` ordenada por nombre.

    Raises:
        ActionError: 503 si la carpeta no existe o no hay permiso.
    """
    carpeta = _checked_dir()
    # Se lee la carpeta de una vez; cada entrada se filtra después.
    try:
        with os.scandir(carpeta) as entradas:
            lista = list(entradas)
    except PermissionError:
        raise ActionError(503, MESSAGE_NO_PERMISSION, carpeta)
    except OSError:
        raise ActionError(503, MESSAGE_NO_DIR, carpeta)
    resultado = []  # type: List[Dict[str, Any]]
    for entrada in lista:
        nombre = entrada.name
        # Fuera los ocultos (punto inicial) y lo que no es .png ni .gif.
        if nombre.startswith(".") or not nombre.endswith(tuple(IMAGE_TYPES)):
            continue
        try:
            if not entrada.is_file(follow_symlinks=False):
                continue
            tamano = entrada.stat(follow_symlinks=False).st_size
        except PermissionError:
            raise ActionError(503, MESSAGE_NO_PERMISSION, carpeta)
        except OSError:
            continue  # desapareció mientras se listaba
        resultado.append({"nombre": nombre, "bytes": tamano})
    # Orden por nombre: la lista sale igual en cada llamada.
    resultado.sort(key=lambda e: e["nombre"])
    return resultado


def read_image(name: str) -> Tuple[bytes, str]:
    """Lee una imagen guardada y su tipo de contenido.

    Para qué: la vista previa de la página (RF-24). Sin candado: si el archivo
    desaparece a la vez, da 404. Donde existe ``O_NOFOLLOW`` se abre sin
    seguir enlaces, por si el archivo cambia entre la comprobación y la lectura.

    Args:
        name: Nombre ya decodificado.

    Returns:
        (contenido, tipo), con tipo ``image/png`` o ``image/gif``.

    Raises:
        ActionError: 400, 404 o 503.
    """
    ruta = _regular_file(name)
    banderas = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        descriptor = os.open(ruta, banderas)
    except PermissionError:
        raise ActionError(503, MESSAGE_NO_PERMISSION, ruta)
    except OSError:
        raise ActionError(404, MESSAGE_NOT_FOUND, name)
    with os.fdopen(descriptor, "rb") as archivo:
        # Se vuelve a comprobar sobre lo abierto: solo un archivo regular.
        if not stat.S_ISREG(os.fstat(archivo.fileno()).st_mode):
            raise ActionError(404, MESSAGE_NOT_FOUND, name)
        contenido = archivo.read()
    return contenido, IMAGE_TYPES[os.path.splitext(name)[1]]


def delete_image(name: str, client_ip: str) -> None:
    """Borra una imagen guardada, bajo el candado único, y lo registra.

    Para qué: el borrado de la página (RF-24). Deja una línea INFO con la IP y
    el nombre en ``%r`` (SEG-8). Dos borrados a la vez del mismo archivo dan
    uno correcto y un 404.

    Args:
        name: Nombre ya decodificado.
        client_ip: IP del cliente, para el registro.

    Raises:
        ActionError: 400, 404 o 503.
    """
    if not valid_image_name(name):
        raise ActionError(400, MESSAGE_BAD_NAME, name)
    with _lock:
        ruta = _regular_file(name)
        try:
            os.remove(ruta)
        except PermissionError:
            raise ActionError(503, MESSAGE_NO_PERMISSION, ruta)
        except FileNotFoundError:
            raise ActionError(404, MESSAGE_NOT_FOUND, name)
    logger.info("%s deleted image %r", client_ip, name)


# ---------------------------------------------------------------- subida (T-40)


def normalize_upload_name(name: str) -> str:
    """Pasa a minúsculas la extensión de imagen de un nombre subido.

    Para qué: que ``Foto.PNG`` se valide y se guarde como ``Foto.png`` (el
    panel y la lista solo reconocen la extensión en minúsculas). Un nombre sin
    extensión de imagen se devuelve igual, para que lo rechace RN-18.

    Args:
        name: Nombre ya decodificado.

    Returns:
        El nombre con la extensión ``.png`` o ``.gif`` en minúsculas.
    """
    extension = name[-4:]
    if extension.lower() in IMAGE_TYPES:
        return name[:-4] + extension.lower()
    return name


def _skip_sub_blocks(data: bytes, pos: int) -> int:
    """Salta una secuencia de subbloques de GIF (tamaño, datos… hasta un 0).

    Args:
        data: Contenido del GIF.
        pos: Posición del primer byte de tamaño.

    Returns:
        Posición siguiente al terminador.

    Raises:
        ValueError: Si el GIF se corta antes del terminador.
    """
    while True:
        if pos >= len(data):
            raise ValueError("truncated sub-blocks")
        tamano = data[pos]
        pos += 1
        if tamano == 0:
            return pos
        pos += tamano
        if pos > len(data):
            raise ValueError("truncated sub-block")


def _check_gif(name: str, data: bytes) -> None:
    """Valida un GIF recorriendo sus bloques, sin decodificar ningún frame.

    Para qué: aplicar los límites de RN-18 y RG-29 antes de que Pillow
    reserve memoria para un frame: Pillow agranda la imagen en silencio si un
    frame declara más que la pantalla lógica.

    Args:
        name: Nombre de la subida, para el registro.
        data: Contenido.

    Raises:
        ActionError: 400 si no es un GIF entero, si un frame se sale de la
            pantalla lógica o si pasa de 500 frames o de 25 000 000 de píxeles.
    """
    if len(data) < _GIF_HEADER_BYTES or data[:6] not in _GIF_SIGNATURES:
        raise ActionError(400, MESSAGE_BAD_CONTENT, name)
    ancho, alto = struct.unpack_from("<HH", data, 6)
    indicadores = data[10]
    pos = 13
    # Tabla de color global: 3 × 2^(n+1) bytes.
    if indicadores & 0x80:
        pos += 3 * (2 << (indicadores & 7))
    frames = 0
    try:
        while True:
            if pos >= len(data):
                # Sin terminador: se admite solo si ya hay frames enteros.
                if frames == 0:
                    raise ValueError("no frames")
                break
            bloque = data[pos]
            pos += 1
            if bloque == 0x3B:  # terminador
                break
            if bloque == 0x21:  # extensión: etiqueta y subbloques
                pos = _skip_sub_blocks(data, pos + 1)
                continue
            if bloque != 0x2C:  # ni extensión ni frame: no es un GIF válido
                raise ValueError("unknown block")
            if pos + 9 > len(data):
                raise ValueError("truncated image descriptor")
            x, y, ancho_frame, alto_frame = struct.unpack_from("<HHHH", data, pos)
            indicadores_frame = data[pos + 8]
            pos += 9
            # RG-29: un frame fuera de la pantalla lógica se rechaza sin decodificarlo.
            if x + ancho_frame > ancho or y + alto_frame > alto:
                raise ActionError(400, MESSAGE_OUTSIDE_SCREEN, name)
            if indicadores_frame & 0x80:
                pos += 3 * (2 << (indicadores_frame & 7))
            # Tamaño mínimo del código LZW y los datos del frame.
            pos = _skip_sub_blocks(data, pos + 1)
            frames += 1
            if frames > MAX_GIF_FRAMES:
                raise ActionError(400, MESSAGE_TOO_LARGE, name)
    except ValueError:
        raise ActionError(400, MESSAGE_BAD_CONTENT, name)
    if ancho == 0 or alto == 0 or frames * ancho * alto > MAX_GIF_PIXELS:
        raise ActionError(400, MESSAGE_TOO_LARGE, name)


def _check_png(name: str, data: bytes) -> None:
    """Valida un PNG: firma, dimensiones de la cabecera y CRC de cada trozo.

    Para qué: rechazar una bomba de descompresión por su cabecera, antes de
    que Pillow la abra, y un PNG roto aunque sus datos se pudieran decodificar
    (``verify`` comprueba el CRC de todos los trozos).

    Args:
        name: Nombre de la subida, para el registro.
        data: Contenido.

    Raises:
        ActionError: 400 si no es un PNG entero o pasa de 10 000 × 1 000 px.
    """
    if len(data) < _PNG_HEADER_BYTES or not data.startswith(_PNG_SIGNATURE) or data[12:16] != b"IHDR":
        raise ActionError(400, MESSAGE_BAD_CONTENT, name)
    ancho, alto = struct.unpack_from(">II", data, 16)
    if ancho == 0 or alto == 0 or ancho > MAX_PNG_WIDTH or alto > MAX_PNG_HEIGHT:
        raise ActionError(400, MESSAGE_TOO_LARGE, name)
    try:
        with Image.open(io.BytesIO(data)) as imagen:
            if imagen.format != "PNG":
                raise ValueError("not a PNG")
            imagen.verify()
    except Exception:
        # Pillow da varios tipos según el daño (SyntaxError, OSError, struct.error…).
        raise ActionError(400, MESSAGE_BAD_CONTENT, name)


def _check_content(name: str, data: bytes) -> None:
    """Valida en memoria el tamaño y el contenido de una subida (RN-18).

    Para qué: que todo rechazo por el contenido ocurra antes de crear el
    temporal, sin tocar el disco.

    Args:
        name: Nombre ya normalizado y válido.
        data: Contenido.

    Raises:
        ActionError: 400 con el motivo.
    """
    if len(data) > MAX_UPLOAD_BYTES:
        raise ActionError(400, MESSAGE_TOO_BIG, name)
    if name.endswith(".gif"):
        _check_gif(name, data)
    else:
        _check_png(name, data)


def _validate_with_panel_loader(name: str, temporal: str) -> None:
    """Carga el temporal con el cargador del panel y exige al menos un frame.

    Para qué: publicar solo lo que el panel puede mostrar (RF-23). El archivo
    de Pillow se cierra antes de salir para poder borrar el temporal en
    cualquier sistema.

    Args:
        name: Nombre de la subida, para el registro.
        temporal: Ruta del temporal completo, con su extensión.

    Raises:
        ActionError: 400 con ``ImageLoadError`` o sin frames.
    """
    fallo = None
    try:
        animacion = Animation.Animation(temporal, VALIDATION_PANEL_HEIGHT, VALIDATION_PANEL_WIDTH)
    except Animation.ImageLoadError as error:
        # Se guarda el motivo y se sale del except: así se libera la traza, que
        # retiene el archivo abierto por Pillow.
        fallo = type(error.__cause__ or error).__name__
    if fallo is not None:
        raise ActionError(400, MESSAGE_BAD_CONTENT, "%s (%s)" % (name, fallo))
    frames = getattr(animacion, "frames", None)
    imagen = getattr(animacion, "imagen", None)
    if imagen is not None and hasattr(imagen, "close"):
        imagen.close()  # un GIF deja el archivo abierto tras cargarlo
    if not frames:
        raise ActionError(400, MESSAGE_NO_FRAMES, name)


def _remove_temporary(temporal: str) -> None:
    """Borra el temporal de una subida; si no puede, lo anota sin lanzar.

    Args:
        temporal: Ruta del temporal.
    """
    try:
        os.remove(temporal)
    except FileNotFoundError:
        pass
    except OSError as error:
        logger.warning("Upload: cannot remove temporary %r (%s)", temporal, type(error).__name__)


def upload_image(name: str, data: bytes, client_ip: str) -> str:
    """Valida y publica una imagen subida, sin dejar nunca un archivo a medias (DA-22).

    Para qué: la subida de la página (RF-23). El contenido se valida en
    memoria; después, bajo el candado único, se escribe un temporal
    ``.subida-*`` en la carpeta, se le pone el modo 0664, se carga con
    ``Animation`` y se publica con ``os.link``, que falla si el nombre ya
    existe. El temporal se borra siempre. Deja una línea INFO con la IP y el
    nombre en ``%r`` (SEG-8).

    Args:
        name: Nombre ya decodificado, tal como llegó.
        data: Contenido de la imagen.
        client_ip: IP del cliente, para el registro.

    Returns:
        El nombre con el que se guardó (extensión en minúsculas).

    Raises:
        ActionError: 400 (nombre, tamaño o contenido), 409 (ya existe),
            503 (carpeta) o 507 (sin espacio).
        OSError: Un fallo del sistema al escribir o publicar (500 genérico).
    """
    name = normalize_upload_name(name)
    if not valid_image_name(name):
        raise ActionError(400, MESSAGE_BAD_NAME, name)
    _check_content(name, data)
    with _lock:
        carpeta = _checked_dir()
        final = os.path.join(carpeta, name)
        # lexists: un enlace roto o una carpeta con ese nombre también ocupan el nombre.
        if os.path.lexists(final):
            raise ActionError(409, MESSAGE_EXISTS, name)
        try:
            libre = shutil.disk_usage(carpeta).free
        except PermissionError:
            raise ActionError(503, MESSAGE_NO_PERMISSION, carpeta)
        except OSError:
            raise ActionError(503, MESSAGE_NO_DIR, carpeta)
        if libre < len(data) + MIN_FREE_BYTES:
            raise ActionError(507, MESSAGE_NO_SPACE, "%s (free %d)" % (name, libre))
        try:
            descriptor, temporal = tempfile.mkstemp(
                prefix=UPLOAD_PREFIX, suffix=os.path.splitext(name)[1], dir=carpeta)
        except PermissionError:
            raise ActionError(503, MESSAGE_NO_PERMISSION, carpeta)
        except OSError:
            raise ActionError(503, MESSAGE_NO_DIR, carpeta)
        try:
            with os.fdopen(descriptor, "wb") as archivo:
                archivo.write(data)
                archivo.flush()
                # Modo del temporal antes de publicarlo: el enlace lo comparte.
                os.fchmod(archivo.fileno(), UPLOAD_MODE)
            _validate_with_panel_loader(name, temporal)
            try:
                os.link(temporal, final)
            except FileExistsError:
                raise ActionError(409, MESSAGE_EXISTS, name)
        finally:
            _remove_temporary(temporal)
    logger.info("%s uploaded image %r (%d bytes)", client_ip, name, len(data))
    return name


def purge_uploads() -> None:
    """Borra los temporales ``.subida-*`` de la carpeta de imágenes (RG-28).

    Para qué: que una subida cortada (corte de luz, proceso parado) no deje
    basura; se llama al arrancar la web. Nunca lanza: un problema de carpeta o
    de permisos queda en ``web.log`` (WARNING, con la ruta en ``%r``).
    """
    try:
        with _lock:
            carpeta = image_dir()
            try:
                nombres = os.listdir(carpeta)
            except OSError as error:
                logger.warning("Upload purge: cannot list %r (%s)", carpeta, type(error).__name__)
                return
            for nombre in nombres:
                if nombre.startswith(UPLOAD_PREFIX):
                    ruta = os.path.join(carpeta, nombre)
                    try:
                        os.remove(ruta)
                    except OSError as error:
                        logger.warning("Upload purge: cannot remove %r (%s)", ruta, type(error).__name__)
                    else:
                        logger.info("Upload purge: removed %r", ruta)
    except Exception:
        # Arrancar la web importa más que la purga: se anota y se sigue.
        logger.exception("Upload purge failed")


# ---------------------------------------------------------------- estado y configuración (T-41)


class _ConfigUnreadable(Exception):
    """La configuración no se puede leer o no es un objeto JSON.

    Para qué: separar «no hay configuración utilizable» de los demás errores,
    con un texto que dice el tipo del fallo y nunca la ruta (SEG-7).

    Attributes:
        kind: Tipo del fallo, apto para la respuesta.
    """

    def __init__(self, kind: str) -> None:
        """Guarda el tipo del fallo.

        Args:
            kind: Tipo del fallo, sin rutas.
        """
        super().__init__(kind)
        self.kind = kind


def _config_file() -> str:
    """Devuelve la ruta absoluta de la configuración vigente (DA-17).

    Returns:
        ``config_path()`` resuelta en la carpeta del código si es relativa.
    """
    # os.path.join descarta la carpeta del código si la ruta es absoluta.
    return os.path.abspath(os.path.join(_CODE_DIR, config_path()))


def _load_config(ruta: str) -> Dict[str, Any]:
    """Lee la configuración como objeto JSON, sin tolerar nada más.

    Args:
        ruta: Ruta absoluta del archivo.

    Returns:
        El objeto leído, con sus claves en el orden del archivo.

    Raises:
        _ConfigUnreadable: Si falta, no se puede abrir, no es UTF-8, no es
            JSON o no es un objeto.
    """
    try:
        with open(ruta, "r", encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except (OSError, ValueError, RecursionError) as error:
        # Ausente, carpeta, sin permiso, binaria, JSON roto o anidado sin fin.
        raise _ConfigUnreadable(type(error).__name__)
    if not isinstance(datos, dict):
        raise _ConfigUnreadable("no es un objeto JSON")
    return datos


def _finite(valor: Any) -> Any:
    """Cambia por None un float no finito, que JSON no puede representar.

    Para qué: que el navegador pueda leer el estado aunque el archivo tenga
    un ``NaN`` escrito a mano.

    Args:
        valor: Valor de primer nivel de la configuración.

    Returns:
        El mismo valor, o None si es NaN o infinito.
    """
    if isinstance(valor, float) and not math.isfinite(valor):
        return None
    return valor


def _visible(datos: Dict[str, Any]) -> Dict[str, Any]:
    """Saca de la configuración solo las claves visibles de RN-19 que tenga.

    Args:
        datos: Configuración leída.

    Returns:
        Las claves de ``VISIBLE_KEYS`` presentes, en ese orden.
    """
    return {clave: _finite(datos[clave]) for clave in VISIBLE_KEYS if clave in datos}


def _uptime() -> Optional[float]:
    """Lee el tiempo en marcha de la Pi, o None si no se puede (fuera de Linux).

    Returns:
        Segundos desde el encendido, finitos, o None.
    """
    try:
        segundos = Shutdown.uptime_seconds()
    except (OSError, ValueError):
        return None
    return segundos if math.isfinite(segundos) else None


def _deadline(horas: Any) -> Dict[str, Any]:
    """Calcula el plazo de apagado y si ya venció (RN-15).

    Args:
        horas: Valor crudo de ``horas_apagado``, o None si falta.

    Returns:
        ``tiempo_en_marcha_s`` (o None), ``plazo_h`` y ``vencido``, que es True
        cuando el tiempo en marcha alcanza el plazo (el límite exacto cuenta) y
        False si no se conoce el tiempo en marcha.
    """
    plazo = Shutdown.deadline_hours(horas)
    tiempo = _uptime()
    return {
        "tiempo_en_marcha_s": tiempo,
        "plazo_h": plazo,
        "vencido": tiempo is not None and tiempo >= plazo * 3600,
    }


def panel_status() -> Dict[str, Any]:
    """Da el estado del panel para ``GET /api/estado`` (RF-25), sin el testigo.

    Para qué: que la página enseñe la configuración visible y el plazo. Lee el
    archivo en cada llamada, sin candado y sin escribir nada.

    Returns:
        ``configuracion`` (las claves visibles, o None si no se puede leer),
        ``editables``, ``tiempo_en_marcha_s``, ``plazo_h``, ``vencido`` y, solo
        si la configuración no se puede leer, ``error_configuracion``.
    """
    estado = {"configuracion": None, "editables": list(EDITABLE_KEYS)}  # type: Dict[str, Any]
    horas = None
    try:
        datos = _load_config(_config_file())
    except _ConfigUnreadable as error:
        estado["error_configuracion"] = "configuración ilegible (%s)" % error.kind
    else:
        estado["configuracion"] = _visible(datos)
        horas = datos.get("horas_apagado")
    estado.update(_deadline(horas))
    return estado


def _excerpt(valor: Any) -> str:
    """Devuelve un extracto de la repr de un valor externo para el registro (SEG-8).

    Args:
        valor: Clave o valor recibido.

    Returns:
        Su repr, recortada (sin saltos de línea sin escapar).
    """
    try:
        texto = repr(valor)
    except ValueError:
        # Un entero de miles de dígitos no se convierte a texto (Python 3.11+).
        texto = "<%s>" % type(valor).__name__
    return texto[:_MAX_LOGGED_CHARS]


def _too_deep(texto: str) -> bool:
    """Dice si el JSON anida corchetes o llaves más de ``MAX_BODY_DEPTH`` niveles.

    Args:
        texto: Cuerpo ya decodificado.

    Returns:
        True si pasa del tope (sin contar lo que va dentro de las cadenas).
    """
    profundidad = 0
    for marca in _JSON_BRACKET_RE.finditer(_JSON_STRING_RE.sub("", texto)):
        if marca.group() in "[{":
            profundidad += 1
            if profundidad > MAX_BODY_DEPTH:
                return True
        else:
            profundidad -= 1
    return False


def parse_config_body(cuerpo: bytes) -> Dict[str, Any]:
    """Convierte el cuerpo de ``PUT /api/configuracion`` en un objeto.

    Para qué: rechazar sin tocar nada lo que no es un objeto JSON en UTF-8.
    Se decodifica a mano porque ``json.loads`` sobre bytes aceptaría UTF-16.
    ``NaN`` e infinitos se dejan pasar como float para rechazarlos con su campo.

    Args:
        cuerpo: Bytes recibidos.

    Returns:
        El objeto, con las claves en el orden en que llegaron.

    Raises:
        ActionError: 400 sin campo si no es un objeto JSON válido.
    """
    try:
        texto = cuerpo.decode("utf-8")
        if _too_deep(texto):
            raise ValueError("nested too deep")
        datos = json.loads(texto)
    except (ValueError, RecursionError) as error:
        # UTF-8 roto, JSON mal formado, entero de miles de dígitos o anidado.
        raise ActionError(400, MESSAGE_BAD_BODY, type(error).__name__)
    if not isinstance(datos, dict):
        raise ActionError(400, MESSAGE_BAD_BODY, type(datos).__name__)
    return datos


def _valid_value(clave: str, valor: Any) -> bool:
    """Dice si un valor cumple RN-19 para una clave editable.

    Args:
        clave: Una de ``EDITABLE_KEYS``.
        valor: Valor recibido.

    Returns:
        True si es un número finito (no booleano) dentro de su rango.
    """
    # bool es subclase de int: se descarta antes que los números.
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return False
    if isinstance(valor, float) and not math.isfinite(valor):
        return False
    if clave in ("repeticiones", "repeticiones_gif"):
        return isinstance(valor, int) and MIN_REPETITIONS <= valor <= MAX_REPETITIONS
    if clave == "velocidad":
        return MIN_SPEED <= valor <= MAX_SPEED
    # horas_apagado: 0 (= 5 h) o de 0,25 a 24 (RN-15).
    return valor == 0 or Shutdown.MIN_DEADLINE_HOURS <= valor <= Shutdown.MAX_DEADLINE_HOURS


def _check_changes(cambios: Dict[str, Any]) -> None:
    """Valida un envío completo; la primera clave que falla da el error.

    Args:
        cambios: Objeto recibido.

    Raises:
        ActionError: 400; con ``field`` si una clave no es editable o su valor
            no cumple RN-19, y sin él si el objeto viene vacío.
    """
    if not cambios:
        raise ActionError(400, MESSAGE_NO_CHANGES, "{}")
    for clave, valor in cambios.items():
        detalle = "%s=%s" % (_excerpt(clave), _excerpt(valor))
        if clave not in EDITABLE_KEYS:
            raise ActionError(400, MESSAGE_NOT_EDITABLE, detalle, field=clave)
        if not _valid_value(clave, valor):
            raise ActionError(400, MESSAGE_BAD_VALUE, detalle, field=clave)


def _write_config(ruta: str, datos: Dict[str, Any]) -> None:
    """Publica la configuración sin dejar nunca un archivo a medias (RF-25, RG-28).

    Orden: temporal en la misma carpeta, modo 0664, ``fsync``, cierre y un
    solo ``os.replace``. El temporal se cierra antes de reemplazar o borrar
    (Windows no deja hacerlo con él abierto) y se borra si algo falla.

    Args:
        ruta: Ruta absoluta de la configuración.
        datos: Configuración completa que se escribe.

    Raises:
        OSError: Si falla cualquier paso; el archivo anterior queda intacto.
    """
    # ensure_ascii: Config abre el archivo con la codificación local.
    texto = json.dumps(datos, indent=4) + "\n"
    descriptor, temporal = tempfile.mkstemp(prefix=CONFIG_TMP_PREFIX, suffix=".tmp", dir=os.path.dirname(ruta))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as archivo:
            archivo.write(texto)
            archivo.flush()
            os.fchmod(archivo.fileno(), CONFIG_MODE)
            os.fsync(archivo.fileno())
        os.replace(temporal, ruta)
    except BaseException:
        _remove_temporary(temporal)
        raise


def update_config(cambios: Dict[str, Any], client_ip: str) -> Dict[str, Any]:
    """Guarda las claves editables enviadas y conserva todo lo demás (RF-25, DA-22).

    Para qué: el guardado de la página. Bajo el candado único se validan los
    cambios, se lee la configuración, se aplican solo esas claves (las demás,
    también ``directorio`` y ``DEBUG``, y su orden se conservan) y se publica.
    Deja una línea INFO con la IP y los cambios en ``%r`` (SEG-8).

    Args:
        cambios: Objeto ya leído con ``parse_config_body``.
        client_ip: IP del cliente, para el registro.

    Returns:
        ``configuracion`` (las claves visibles guardadas), ``tiempo_en_marcha_s``,
        ``plazo_h`` y ``vencido``, calculados con las horas ya guardadas.

    Raises:
        ActionError: 400 (clave o valor), 409 (configuración ilegible) o 500
            (fallo al escribir; el archivo anterior queda intacto).
    """
    ruta = _config_file()
    # Leer, validar y escribir son una sola sección crítica (RG-28): dos
    # envíos a la vez no pierden ninguna actualización.
    with _lock:
        _check_changes(cambios)
        try:
            datos = _load_config(ruta)
        except _ConfigUnreadable as error:
            # Sin configuración legible no se escribe nada: ni temporal ni archivo.
            raise ActionError(409, MESSAGE_CONFIG_UNREADABLE, error.kind)
        # update conserva el orden de las claves que ya existían.
        datos.update(cambios)
        try:
            _write_config(ruta, datos)
        except OSError as error:
            raise ActionError(500, MESSAGE_CONFIG_NOT_SAVED, "%s %r" % (type(error).__name__, error))
    logger.info("%s updated configuration %r", client_ip, cambios)
    resultado = {"configuracion": _visible(datos)}  # type: Dict[str, Any]
    resultado.update(_deadline(datos.get("horas_apagado")))
    return resultado


def _stderr_excerpt(salida: Any) -> str:
    """Recorta la repr de la salida de error de una orden para el registro (SEG-8).

    Para qué: que el registro diga por qué falló la orden sin que una salida
    enorme o con saltos de línea lo llene o falsifique líneas (la repr los
    escapa).

    Args:
        salida: Bytes, texto o None.

    Returns:
        La repr recortada a ``_MAX_LOGGED_STDERR`` caracteres.
    """
    return repr(salida)[:_MAX_LOGGED_STDERR]


def _run_system_command(accion: str, orden: List[str], tiempo: float, client_ip: str) -> Dict[str, Any]:
    """Ejecuta una de las dos órdenes del sistema por sudo y traduce su resultado.

    Para qué: un solo sitio con las reglas comunes de reiniciar y apagar
    (DA-16, DA-22): lista fija sin intérprete de órdenes, tiempo límite, salida
    de error capturada en bytes, una orden a la vez bajo ``_lock`` y una línea
    en el registro con la IP y la acción antes de responder.

    Args:
        accion: ``"reiniciar"`` o ``"apagar"``, para el registro y la respuesta.
        orden: Orden sin ``sudo`` (una de las dos constantes de DA-16).
        tiempo: Segundos máximos de espera.
        client_ip: IP del cliente, para el registro.

    Returns:
        ``{"accion": accion, "resultado": "ok"}``.

    Raises:
        ActionError: 500 «la orden falló» con el código de salida, o con el
            motivo si no hay código (tiempo vencido, ``sudo`` ausente o sin
            permiso); el detalle lleva la acción y la salida de error.
    """
    # Lista nueva en cada llamada: la constante nunca se modifica.
    completa = SUDO_PREFIX + list(orden)
    with _lock:
        try:
            # Sin check: el código se mira aquí; la salida se queda en bytes.
            resultado = subprocess.run(completa, capture_output=True, timeout=tiempo)
            codigo = resultado.returncode
            salida = resultado.stderr
        except subprocess.TimeoutExpired as error:
            raise ActionError(500, "%s (tiempo vencido)" % MESSAGE_COMMAND_FAILED,
                              "%s stderr=%s" % (accion, _stderr_excerpt(error.stderr)))
        except subprocess.CalledProcessError as error:
            codigo = error.returncode
            salida = error.stderr
        except OSError as error:
            # sudo ausente (FileNotFoundError), sin permiso u otro fallo al lanzar.
            raise ActionError(500, "%s (%s)" % (MESSAGE_COMMAND_FAILED, type(error).__name__),
                              "%s %s" % (accion, _stderr_excerpt(error)))
        except subprocess.SubprocessError as error:
            raise ActionError(500, MESSAGE_COMMAND_FAILED, "%s %s" % (accion, _stderr_excerpt(error)))
    if codigo != 0:
        raise ActionError(500, "%s (código %d)" % (MESSAGE_COMMAND_FAILED, codigo),
                          "%s stderr=%s" % (accion, _stderr_excerpt(salida)))
    logger.info("%s %s: ok", client_ip, accion)
    return {"accion": accion, "resultado": "ok"}


def restart_panel(client_ip: str) -> Dict[str, Any]:
    """Reinicia el servicio del panel: ``sudo -n`` más ``RESTART_COMMAND`` (RF-26).

    Args:
        client_ip: IP del cliente, para el registro.

    Returns:
        ``{"accion": "reiniciar", "resultado": "ok"}``.

    Raises:
        ActionError: 500 si la orden falla.
    """
    # Se lee la constante al llamar (una sola fuente, contrato con T-46).
    return _run_system_command("reiniciar", RESTART_COMMAND, RESTART_TIMEOUT_SECONDS, client_ip)


def shutdown_pi(client_ip: str) -> Dict[str, Any]:
    """Apaga la Pi: ``sudo -n`` más ``Shutdown.SHUTDOWN_COMMAND`` (RF-26).

    Args:
        client_ip: IP del cliente, para el registro.

    Returns:
        ``{"accion": "apagar", "resultado": "ok"}``.

    Raises:
        ActionError: 500 si la orden falla.
    """
    # La orden vive en Shutdown (DA-16): se lee al llamar, sin copiarla aquí.
    return _run_system_command("apagar", Shutdown.SHUTDOWN_COMMAND, SHUTDOWN_TIMEOUT_SECONDS, client_ip)


def _log_tail(ruta: str) -> List[str]:
    """Devuelve las últimas ``LOG_MAX_LINES`` líneas de un log, leyendo solo su final.

    Para qué: entregar el log a la web sin cargar un archivo de decenas de MB
    (RF-27) y sin que un archivo ausente, vacío, que es una carpeta o que rota a
    la vez rompa la respuesta.

    Args:
        ruta: Ruta del log; no viene de la petición, la fija el código.

    Returns:
        Líneas de texto sin el salto ``\\n`` ni un ``\\r`` final, sin
        bytes nulos y con los bytes no UTF-8 sustituidos por U+FFFD. Lista vacía
        si el archivo no se puede leer. La primera línea puede venir cortada por
        el inicio del bloque.
    """
    try:
        with open(ruta, "rb") as archivo:
            # Tamaño tomado de la manija abierta: si el archivo rota a la vez,
            # se lee el que se abrió, no el nuevo de la misma ruta.
            tamano = archivo.seek(0, os.SEEK_END)
            archivo.seek(max(0, tamano - LOG_TAIL_BYTES))
            bloque = archivo.read(LOG_TAIL_BYTES)
    except OSError as error:
        # Ausente, carpeta o rotando: lista vacía. Solo el nombre y el tipo del
        # error: la ruta acabaría en web.log y de ahí en la respuesta (SEG-7).
        # Que falte es normal (el panel aún no ha escrito): DEBUG, para no
        # llenar web.log en cada consulta; lo demás, WARNING.
        nivel = logging.DEBUG if isinstance(error, FileNotFoundError) else logging.WARNING
        logger.log(nivel, "log %r not readable: %s", os.path.basename(ruta), type(error).__name__)
        return []
    # El NUL se quita antes de partir; solo «\n» separa líneas (no splitlines).
    trozos = bloque.replace(b"\x00", b"").split(b"\n")
    if trozos and trozos[-1] == b"":
        # Un archivo que acaba en «\n» no da una línea vacía de más.
        trozos.pop()
    # Un «\r» final (CRLF: web.log en Windows) se quita: la línea es la misma.
    return [_strip_cr(trozo).decode("utf-8", errors="replace") for trozo in trozos[-LOG_MAX_LINES:]]


def _strip_cr(trozo: bytes) -> bytes:
    """Quita un único ``\\r`` final de una línea, si lo tiene (fin de línea CRLF).

    Args:
        trozo: Línea en bytes, ya sin el ``\\n``.

    Returns:
        La línea sin ese ``\\r``; un ``\\r`` en medio se conserva.
    """
    return trozo[:-1] if trozo.endswith(b"\r") else trozo


def read_logs(web_log: str) -> Dict[str, List[str]]:
    """Da las últimas líneas de ``animation_panel.log`` y de ``web.log`` (RF-27, DA-22).

    Para qué: que la web enseñe los dos logs como texto sin abrir otra ruta que
    estas dos (SEG-1): nada de la petición elige el archivo.

    Args:
        web_log: Ruta de ``web.log`` (``WebServer.web_log_path()``); se recibe
            porque este módulo no puede importar ``WebServer``.

    Returns:
        ``{"panel": [...], "web": [...]}``, como mucho ``LOG_MAX_LINES`` líneas
        cada una, las últimas.
    """
    return {
        "panel": _log_tail(os.path.join(_CODE_DIR, PANEL_LOG_NAME)),
        "web": _log_tail(web_log),
    }
