# -*- coding: utf-8 -*-
# Versión: 1.5.0
# Última modificación: 2026-12-06 20:10 +01:00
# Función: web local del panel (T-38, DA-20): servidor HTTP de la biblioteca estándar en 0.0.0.0:8080 que filtra cada petición (IP, Host, Origin, testigo, tamaño) antes de enrutarla, pone las cabeceras de seguridad en toda respuesta, sirve los estáticos de web/, enruta /api/imagenes a WebActions (listar, leer y borrar en T-39; subir en T-40), GET /api/estado y PUT /api/configuracion (T-41), POST /api/reiniciar y POST /api/apagar (T-42), GET /api/log con las últimas líneas de los dos logs (T-43), purga al arrancar los temporales de subida y escribe web.log.
"""Web local del panel LED con su borde de seguridad (T-38, DA-20, RN-20, SEG-1 a SEG-11).

Para qué: dar a quien está en la red local una página para ver y gestionar el
panel sin dependencias nuevas (AC-3). ``python3 WebServer.py`` escucha en
``WEB_HOST:WEB_PORT`` (solo IPv4) con ``ThreadingHTTPServer``.

Cada petición pasa por este borde, en este orden, antes de llegar a una ruta:

1. IP del cliente en loopback, 10/8, 172.16/12, 192.168/16 o 169.254/16; si no, 403.
2. ``Host`` igual, sin distinguir mayúsculas y con o sin ``:8080``, a la IP
   local de la conexión, al nombre del equipo o a ``<nombre>.local``; si no, 403
   (defensa contra el «DNS rebinding»). ``localhost`` no está en la lista.
3. En todo método distinto de GET: ``Origin``, si viene, igual a
   ``http://<Host>``, y ``X-CSRF-Token`` igual al testigo del proceso; si no, 403.
4. Cuerpo solo con ``Content-Length`` (POST y PUT sin él: 411; DELETE sin él:
   cuerpo vacío; con ``Transfer-Encoding``: 411) y de 6 MB como máximo (si
   pasa, 413 sin leerlo).
5. Solo las rutas conocidas, comparadas con el destino crudo de la petición
   sin la cadena de consulta y sin decodificar; si no, 404.

Rutas de la API (T-39): ``GET /api/imagenes``, ``GET /api/imagenes/<nombre>`` y
``DELETE /api/imagenes/<nombre>``; la lógica está en ``WebActions``. El nombre es
todo lo que sigue al prefijo, decodificado una vez. El 404 de una imagen que no
existe se registra a INFO (no es un rechazo del borde); el 400, el 409 y el
507, a WARNING, y el 503 de la carpeta, a ERROR con su ruta.

Subida (T-40): ``POST /api/imagenes?nombre=<nombre>`` con el cuerpo
``application/octet-stream``. La consulta debe tener exactamente un parámetro,
``nombre``, no vacío, decodificado una vez con ``unquote`` (``+`` no es un
espacio); si no, 400. El cuerpo se lee entero (el borde ya lo limita a 6 MB)
antes de responder, también si se rechaza: así el cierre no provoca un RST que
borre la respuesta. Un cuerpo más corto que su ``Content-Length`` da 400.
Responde 201 con ``{"nombre", "bytes"}``. ``main()`` llama a
``WebActions.purge_uploads()`` tras ``setup_logging()`` y antes de
``make_server``.

Estado y configuración (T-41): ``GET /api/estado`` responde 200 con ``token``
(el testigo del proceso) y lo que da ``WebActions.panel_status()``.
``PUT /api/configuracion`` lee el cuerpo entero (un objeto JSON) y lo pasa a
``WebActions.update_config``; responde 200 con ``vencido`` y el resto del
estado, o ``{"error", "campo"}`` (``campo`` solo si una clave o un valor
incumplen RN-19). 400 y 409 van a WARNING; el 500 de un fallo al escribir, a
ERROR.

Reiniciar y apagar (T-42): ``POST /api/reiniciar`` y ``POST /api/apagar``, con
el testigo y cuerpo vacío. El cuerpo, si llega, se lee y se descarta: nada de
la petición entra en la orden. ``WebActions.restart_panel`` y
``WebActions.shutdown_pi`` ejecutan la orden y la respuesta sale después de su
resultado: 200 con ``{"accion", "resultado"}`` o 500 con «la orden falló» y el
código, a ERROR con la salida de error en ``web.log``.

Logs (T-43): ``GET /api/log``, sin testigo y sin parámetros (la consulta se
ignora y cualquier sufijo da 404), responde 200 con ``{"panel": [...], "web":
[...]}``: las últimas 200 líneas de ``animation_panel.log`` y de ``web.log``,
leídas por ``WebActions.read_logs``. Otro método sobre esa ruta da 404.

Toda respuesta, también las 400, 414, 431 y 501 que ``http.server`` da por su
cuenta, lleva CSP, ``nosniff`` y ``no-store`` (se añaden en ``end_headers``).
Un error interno da 500 genérico y deja la traza en ``web.log``. HEAD, PATCH,
TRACE y OPTIONS no tienen manejador: 501 de ``http.server``, sin efecto.

Contrato con las pruebas (anotado en la ficha de T-38): ``WEB_HOST``,
``WEB_PORT``, ``make_server(direccion)``, el atributo ``csrf_token`` del
servidor, ``build_logging_config()``, ``setup_logging()``, ``web_log_path()``,
``main()``, la IP del cliente desde ``client_address[0]`` y
``hmac.compare_digest`` a través del módulo ``hmac``.
"""
import hmac
import ipaddress
import json
import logging
import logging.config
import os
import re
import secrets
import socket
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote

# Por módulo: DEFAULT_IMAGE_DIR y el candado se leen de WebActions al llamar (T-39).
import WebActions
from Config import config_path

# Dirección de escucha: todas las interfaces IPv4, puerto 8080 (DA-20).
WEB_HOST = "0.0.0.0"
WEB_PORT = 8080

# Tamaño máximo del cuerpo de una petición: 6 MB (RN-20, SEG-11).
MAX_BODY_BYTES = 6 * 1024 * 1024
# Segundos que una conexión puede estar sin enviar nada antes de cerrarse.
# Libre por la arquitectura (ampliación); 10 s basta en la red local.
CONNECTION_TIMEOUT_SECONDS = 10
# Cierre diferido: tras responder, se descarta lo que el cliente aún mande,
# con estos topes, para que el cierre no provoque un RST que le borre la
# respuesta (las 413, 414 y 431 se dan sin leer toda la petición).
DRAIN_MAX_BYTES = 256 * 1024
DRAIN_SECONDS = 1.0
# Cola de conexiones pendientes: con la de 5 por defecto, Windows rechaza
# las conexiones que llegan a la vez cuando se llena.
LISTEN_BACKLOG = 64

# Redes desde las que se atiende (DA-20, paso 1). Lista explícita: no se usa
# is_private, que incluye 0.0.0.0/8 y otras que no son de la red local.
ALLOWED_NETWORKS = tuple(
    ipaddress.IPv4Network(red)
    for red in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")
)

# Cabeceras de seguridad de toda respuesta (DA-20, paso 6; SEG-1, SEG-5).
SECURITY_HEADERS = (
    ("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'"),
    ("X-Content-Type-Options", "nosniff"),
    ("Cache-Control", "no-store"),
)

# Carpeta de los estáticos, junto a este módulo (los archivos los crea T-44).
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
# Diccionario fijo ruta -> (archivo de web/, tipo): nunca se sirve la ruta pedida.
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/estilo.css": ("estilo.css", "text/css; charset=utf-8"),
}

# Rutas de las imágenes guardadas (T-39, DA-22): la lista, y cada imagen como
# «/api/imagenes/<nombre>», con el nombre codificado en la URL.
IMAGES_ROUTE = "/api/imagenes"
IMAGE_ROUTE_PREFIX = IMAGES_ROUTE + "/"
# Rutas del estado del panel y de la edición de la configuración (T-41).
STATUS_ROUTE = "/api/estado"
CONFIG_ROUTE = "/api/configuracion"
# Rutas de las órdenes del sistema (T-42, DA-16).
RESTART_ROUTE = "/api/reiniciar"
SHUTDOWN_ROUTE = "/api/apagar"
# Ruta de los logs (T-43): solo GET, sin parámetros; la consulta se ignora.
LOG_ROUTE = "/api/log"

# Content-Length válido: solo dígitos ASCII (int() aceptaría «+5» o « 5»).
_CONTENT_LENGTH_RE = re.compile(r"[0-9]+", re.ASCII)
# Un Content-Length con más dígitos que estos pasa seguro de 6 MB: se da 413
# sin convertirlo (int() rechaza las cadenas de miles de dígitos).
_MAX_CONTENT_LENGTH_DIGITS = 20

# Logger de la web; escribe a través del gestor del logger raíz (web.log).
logger = logging.getLogger(__name__)

# Nivel de registro de cada ActionError por su estado; los demás (503), ERROR.
_ACTION_LOG_LEVELS = {
    404: logging.INFO,
    400: logging.WARNING,
    409: logging.WARNING,
    507: logging.WARNING,
}

# Parámetro de la consulta que lleva el nombre de la imagen subida (T-40).
UPLOAD_NAME_PARAM = "nombre"


def _upload_name(consulta: Optional[str]) -> str:
    """Saca el nombre de la imagen de la consulta de una subida (T-40).

    Para qué: aceptar solo ``nombre=<valor>`` como único parámetro, decodificado
    una sola vez con ``unquote`` (``+`` sigue siendo ``+``, no un espacio).

    Args:
        consulta: Cadena de consulta cruda, o None si la ruta no tenía ``?``.

    Returns:
        El nombre decodificado, sin validar todavía (lo valida ``WebActions``).

    Raises:
        WebActions.ActionError: 400 si falta, está vacío, se repite o hay
            otros parámetros.
    """
    pares = consulta.split("&") if consulta else []
    if len(pares) != 1:
        raise WebActions.ActionError(400, WebActions.MESSAGE_BAD_NAME, consulta)
    clave, igual, valor = pares[0].partition("=")
    if clave != UPLOAD_NAME_PARAM or not igual or not valor:
        raise WebActions.ActionError(400, WebActions.MESSAGE_BAD_NAME, consulta)
    return unquote(valor)


def web_log_path() -> str:
    """Devuelve la ruta de ``web.log``: la carpeta de ``config_path()`` (DA-17).

    Para qué: que el registro de la web viva junto a la configuración
    instalada. Una ruta relativa (sin ``PANEL_CONFIG``) se resuelve en la
    carpeta de este módulo, igual que hace ``Config``, sea cual sea el
    directorio de trabajo.

    Returns:
        Ruta absoluta de ``web.log``.
    """
    codigo = os.path.dirname(os.path.abspath(__file__))
    # os.path.join descarta la carpeta del código si la ruta es absoluta.
    configuracion = os.path.join(codigo, config_path())
    return os.path.join(os.path.dirname(os.path.abspath(configuracion)), "web.log")


def build_logging_config() -> Dict[str, Any]:
    """Construye el diccionario de ``dictConfig`` de la web (DA-20, RN-7, RG-23).

    Para qué: que ``web.log`` tenga el mismo formato, nivel y rotación que
    ``animation_panel.log`` (``LedMatrixAnimation.LOGGING_CONFIG``) en un
    diccionario propio; una prueba compara los dos.

    Returns:
        Configuración con un único gestor de archivo rotativo en el logger raíz.
    """
    return {
        "version": 1,
        # El logger de este módulo ya existe al configurar: no se desactiva (RG-1).
        "disable_existing_loggers": False,
        "formatters": {
            "estandar": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            },
        },
        "handlers": {
            "archivo": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "estandar",
                "filename": web_log_path(),
                "maxBytes": 26214400,
                "backupCount": 5,
                "encoding": "utf-8",
            },
        },
        "root": {
            "level": "INFO",
            "handlers": ["archivo"],
        },
    }


def setup_logging() -> None:
    """Aplica la configuración de log de la web: todo va a ``web.log``.

    Para qué: que rechazos y trazas queden en ``web.log`` y nada vaya a
    ``animation_panel.log``, a stderr ni al journal. No lee la configuración
    del panel, así que funciona aunque esté rota.
    """
    logging.config.dictConfig(build_logging_config())


def _client_allowed(ip: str) -> bool:
    """Dice si la IP del cliente está en una red permitida (DA-20, paso 1).

    Args:
        ip: IP del cliente, tal como la da ``client_address[0]``.

    Returns:
        True si es IPv4 y está en ``ALLOWED_NETWORKS``.
    """
    try:
        direccion = ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    return any(direccion in red for red in ALLOWED_NETWORKS)


class PanelRequestHandler(BaseHTTPRequestHandler):
    """Manejador de cada petición: aplica el borde de DA-20 y enruta.

    Para qué: que ninguna petición llegue a una ruta sin pasar las cinco
    comprobaciones, y que toda respuesta lleve las cabeceras de seguridad.
    """

    # Tiempo límite por conexión (StreamRequestHandler lo aplica al socket).
    timeout = CONNECTION_TIMEOUT_SECONDS
    # Sin esto, una línea de petición mal formada se responde «en HTTP/0.9»,
    # sin línea de estado ni cabeceras de seguridad.
    default_request_version = "HTTP/1.0"
    # HTTP/1.0: una petición por conexión, que se cierra al responder.
    protocol_version = "HTTP/1.0"
    # No se anuncia la versión de Python.
    server_version = "PanelWeb"
    sys_version = ""

    # ------------------------------------------------------------ cabeceras y registro

    def end_headers(self) -> None:
        """Añade las cabeceras de seguridad y cierra la cabecera (DA-20, paso 6).

        Para qué: ``send_error`` también pasa por aquí, así que las 400, 414,
        431 y 501 de ``http.server`` las llevan igual que las respuestas propias.
        """
        for nombre, valor in SECURITY_HEADERS:
            self.send_header(nombre, valor)
        super().end_headers()

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 (firma de la base)
        """Lleva cada petición atendida al log de la web a nivel DEBUG.

        Para qué: que las peticiones correctas no llenen ``web.log`` a INFO ni
        lleguen a stderr o al journal; el texto va con ``%r`` (SEG-8).

        Args:
            format: Plantilla de ``http.server``.
            *args: Valores de la plantilla.
        """
        logger.debug("%s %r", self.client_address[0], format % args)

    def log_error(self, format: str, *args: Any) -> None:  # noqa: A002 (firma de la base)
        """Registra a WARNING, con la IP y ``%r``, los errores de ``http.server``.

        Para qué: que las 400, 414, 431, 501 y los tiempos vencidos que
        ``http.server`` resuelve por su cuenta queden en ``web.log`` (SEG-8).

        Args:
            format: Plantilla de ``http.server``.
            *args: Valores de la plantilla.
        """
        logger.warning("%s http.server: %r", self.client_address[0], format % args)

    # ------------------------------------------------------------ métodos

    def do_GET(self) -> None:
        """Atiende GET a través del borde."""
        self._handle()

    def do_POST(self) -> None:
        """Atiende POST a través del borde."""
        self._handle()

    def do_PUT(self) -> None:
        """Atiende PUT a través del borde."""
        self._handle()

    def do_DELETE(self) -> None:
        """Atiende DELETE a través del borde."""
        self._handle()

    # ------------------------------------------------------------ borde

    def _handle(self) -> None:
        """Pasa la petición por el borde y la ruta; un fallo interno da 500.

        Para qué: que un error inesperado responda 500 genérico, sin traza ni
        rutas, y deje la traza en ``web.log`` (DA-20, paso 7; SEG-7).
        """
        self._responded = False
        try:
            self._serve()
        except ConnectionError as error:
            # El cliente cortó la conexión: no es un fallo del servidor.
            logger.warning("%s connection closed by the client: %r", self.client_address[0], error)
        except Exception:
            logger.exception("%s internal error handling %r", self.client_address[0], self.requestline)
            if not self._responded:
                self._send_json(500, {"error": "error interno"})

    def _serve(self) -> None:
        """Aplica las comprobaciones de DA-20 en su orden y enruta."""
        ip = self.client_address[0]
        # (1) IP del cliente.
        if not _client_allowed(ip):
            self._reject(403, "client address not allowed", ip)
            return
        # (2) Host.
        host = self._allowed_host()
        if host is None:
            return
        longitud = 0
        if self.command != "GET":
            # (3) Origin y testigo.
            if not self._origin_and_token_ok(host):
                return
            # (4) Cuerpo.
            validada = self._body_length()
            if validada is None:
                return
            longitud = validada
        # (5) Rutas.
        ruta = self._raw_path()
        if self.command == "POST" and ruta == IMAGES_ROUTE:
            self._upload_image(longitud)
            return
        if self.command == "GET" and ruta in STATIC_FILES:
            self._send_static(ruta)
            return
        if self.command == "GET" and ruta == IMAGES_ROUTE:
            self._run_action(lambda: self._send_json(200, WebActions.list_images()))
            return
        if self.command == "GET" and ruta == STATUS_ROUTE:
            self._send_status()
            return
        if self.command == "GET" and ruta == LOG_ROUTE:
            # Los dos archivos los fija el código; nada de la petición los elige (SEG-1).
            self._run_action(lambda: self._send_json(200, WebActions.read_logs(web_log_path())))
            return
        if self.command == "PUT" and ruta == CONFIG_ROUTE:
            self._update_config(longitud)
            return
        if self.command == "POST" and ruta in (RESTART_ROUTE, SHUTDOWN_ROUTE):
            self._system_action(ruta, longitud)
            return
        if self.command in ("GET", "DELETE") and ruta.startswith(IMAGE_ROUTE_PREFIX):
            # Todo lo que sigue al prefijo es el nombre (no se parte por «/»),
            # decodificado una sola vez; WebActions lo valida con RN-18.
            nombre = unquote(ruta[len(IMAGE_ROUTE_PREFIX):])
            if self.command == "GET":
                self._run_action(lambda: self._send(200, *WebActions.read_image(nombre)))
            else:
                self._run_action(lambda: self._delete_image(nombre))
            return
        self._reject(404, "unknown route", ruta)

    # ------------------------------------------------------------ imágenes (T-39)

    def _delete_image(self, nombre: str) -> None:
        """Borra la imagen con la IP del cliente para el registro y responde 200.

        Args:
            nombre: Nombre ya decodificado.
        """
        WebActions.delete_image(nombre, self.client_address[0])
        self._send_json(200, {"nombre": nombre})

    def _upload_image(self, longitud: int) -> None:
        """Lee el cuerpo entero y pasa la subida a ``WebActions`` (T-40).

        Para qué: leer siempre el cuerpo antes de responder (también en un
        rechazo), para que el cierre de la conexión no borre la respuesta.

        Args:
            longitud: Bytes del cuerpo según ``Content-Length`` (ya validados).
        """
        try:
            cuerpo = self.rfile.read(longitud)
        except OSError as error:
            # Tiempo vencido o conexión cortada mientras llegaba el cuerpo.
            self._reject(400, "body not received", type(error).__name__)
            return
        if len(cuerpo) != longitud:
            self._reject(400, "body shorter than Content-Length", len(cuerpo))
            return
        self._run_action(lambda: self._store_upload(cuerpo))

    def _store_upload(self, cuerpo: bytes) -> None:
        """Toma el nombre de la consulta, sube la imagen y responde 201.

        Args:
            cuerpo: Contenido de la imagen.

        Raises:
            WebActions.ActionError: 400 si la consulta no trae un único
                ``nombre`` no vacío, y los de ``WebActions.upload_image``.
        """
        nombre = _upload_name(self._raw_query())
        guardado = WebActions.upload_image(nombre, cuerpo, self.client_address[0])
        self._send_json(201, {"nombre": guardado, "bytes": len(cuerpo)})

    # ------------------------------------------------------------ estado y configuración (T-41)

    def _send_status(self) -> None:
        """Responde ``GET /api/estado``: el testigo del proceso y el estado del panel."""
        estado = {"token": self.server.csrf_token}  # type: ignore[attr-defined]
        estado.update(WebActions.panel_status())
        self._send_json(200, estado)

    def _update_config(self, longitud: int) -> None:
        """Lee el cuerpo entero de ``PUT /api/configuracion`` y lo guarda.

        Para qué: leer siempre el cuerpo antes de responder, también en un
        rechazo, para que el cierre de la conexión no borre la respuesta.

        Args:
            longitud: Bytes del cuerpo según ``Content-Length`` (ya validados).
        """
        try:
            cuerpo = self.rfile.read(longitud)
        except OSError as error:
            # Tiempo vencido o conexión cortada mientras llegaba el cuerpo.
            self._reject(400, "body not received", type(error).__name__)
            return
        if len(cuerpo) != longitud:
            self._reject(400, "body shorter than Content-Length", len(cuerpo))
            return

        def guardar() -> None:
            """Valida el cuerpo, guarda los cambios y responde 200 con el estado nuevo."""
            cambios = WebActions.parse_config_body(cuerpo)
            self._send_json(200, WebActions.update_config(cambios, self.client_address[0]))

        self._run_action(guardar)

    # ------------------------------------------------------------ reiniciar y apagar (T-42)

    def _system_action(self, ruta: str, longitud: int) -> None:
        """Lee y descarta el cuerpo, y reinicia el panel o apaga la Pi.

        Para qué: leer el cuerpo antes de responder evita que el cierre de la
        conexión borre la respuesta; su contenido no se usa (SEG-12).

        Args:
            ruta: ``RESTART_ROUTE`` o ``SHUTDOWN_ROUTE``.
            longitud: Bytes del cuerpo según ``Content-Length`` (ya validados).
        """
        try:
            self.rfile.read(longitud)
        except OSError as error:
            # Tiempo vencido o conexión cortada mientras llegaba el cuerpo.
            self._reject(400, "body not received", type(error).__name__)
            return
        accion = WebActions.restart_panel if ruta == RESTART_ROUTE else WebActions.shutdown_pi
        ip = self.client_address[0]
        self._run_action(lambda: self._send_json(200, accion(ip)))

    def _raw_query(self) -> Optional[str]:
        """Devuelve la cadena de consulta cruda de la línea de petición.

        Returns:
            Lo que sigue al primer ``?``, sin decodificar, o None si no hay ``?``.
        """
        partes = self.requestline.split()
        destino = partes[1] if len(partes) > 1 else self.path
        if "?" not in destino:
            return None
        return destino.split("?", 1)[1]

    def _run_action(self, accion: Any) -> None:
        """Ejecuta una acción de ``WebActions`` y traduce su ``ActionError``.

        Para qué: responder el estado y el mensaje público del error, y dejar
        en ``web.log`` el detalle con la IP y ``%r`` (SEG-7, SEG-8). Una imagen
        que no existe no es un rechazo del borde: el 404 va a INFO. Un nombre
        o un contenido no válidos (400), un nombre que ya existe o una
        configuración ilegible (409) y la falta de espacio (507) van a WARNING;
        una carpeta inexistente o sin permiso (503) y un fallo al guardar la
        configuración (500), a ERROR. Si el error nombra un campo (T-41), la
        respuesta lo lleva como ``campo``.

        Args:
            accion: Función sin argumentos que hace la acción y responde.
        """
        try:
            accion()
        except WebActions.ActionError as error:
            nivel = _ACTION_LOG_LEVELS.get(error.status, logging.ERROR)
            logger.log(nivel, "%s %r action %d: %s %r", self.client_address[0], self.command,
                       error.status, error.message, error.detail)
            cuerpo = {"error": error.message}  # type: Dict[str, Any]
            if error.field is not None:
                cuerpo["campo"] = error.field
            self._send_json(error.status, cuerpo)

    def _header_values(self, nombre: str) -> List[str]:
        """Devuelve todos los valores de una cabecera (lista vacía si no viene).

        Para qué: una petición «HTTP/0.9» (``GET /ruta`` sin versión) no trae
        cabeceras y ``http.server`` deja ``self.headers`` como un dict vacío,
        sin ``get_all``.

        Args:
            nombre: Nombre de la cabecera.

        Returns:
            Sus valores, en el orden en que llegaron.
        """
        obtener_todas = getattr(self.headers, "get_all", None)
        if obtener_todas is None:
            return []
        return list(obtener_todas(nombre) or [])

    def _allowed_host(self) -> Optional[str]:
        """Comprueba ``Host`` (DA-20, paso 2) y lo devuelve, o responde 403.

        Returns:
            El ``Host`` tal como llegó, o None si se rechazó la petición.
        """
        valores = self._header_values("Host")
        if len(valores) != 1:
            self._reject(403, "missing or repeated Host", valores)
            return None
        host = valores[0]
        nombre = host.lower()
        # Con o sin el puerto de la web; cualquier otro puerto no coincide.
        sufijo = ":%d" % WEB_PORT
        if nombre.endswith(sufijo):
            nombre = nombre[: -len(sufijo)]
        equipo = socket.gethostname().lower()
        permitidos = {self.connection.getsockname()[0], equipo, equipo + ".local"}
        if nombre not in permitidos:
            self._reject(403, "Host not allowed", host)
            return None
        return host

    def _origin_and_token_ok(self, host: str) -> bool:
        """Comprueba ``Origin`` y ``X-CSRF-Token`` (DA-20, paso 3; SEG-4).

        Args:
            host: ``Host`` ya aceptado de la petición.

        Returns:
            True si pasan; si no, responde 403 y devuelve False.
        """
        origen = self.headers.get("Origin")
        # «Si viene»: un Origin vacío también se compara (y no coincide).
        if origen is not None and origen.lower() != "http://" + host.lower():
            self._reject(403, "Origin not allowed", origen)
            return False
        testigo = self.headers.get("X-CSRF-Token")
        esperado = self.server.csrf_token.encode("ascii")  # type: ignore[attr-defined]
        # Se compara en bytes: compare_digest no admite str con caracteres no ASCII.
        if testigo is None or not hmac.compare_digest(testigo.encode("utf-8", "surrogateescape"), esperado):
            self._reject(403, "missing or wrong CSRF token", None)
            return False
        return True

    def _body_length(self) -> Optional[int]:
        """Valida la longitud del cuerpo sin leerlo (DA-20, paso 4; SEG-11).

        Returns:
            Bytes del cuerpo (0 en un DELETE sin ``Content-Length``), o None si
            la petición se rechazó (411, 400 o 413).
        """
        if self.headers.get("Transfer-Encoding") is not None:
            self._reject(411, "Transfer-Encoding without Content-Length", self.headers.get("Transfer-Encoding"))
            return None
        valores = self._header_values("Content-Length")
        if not valores:
            # El navegador no manda Content-Length en un DELETE sin cuerpo.
            if self.command == "DELETE":
                return 0
            self._reject(411, "Content-Length required", None)
            return None
        if len(valores) != 1 or not _CONTENT_LENGTH_RE.fullmatch(valores[0]):
            self._reject(400, "invalid Content-Length", valores)
            return None
        # Con muchos dígitos ya pasa del límite: no se convierte.
        if len(valores[0]) > _MAX_CONTENT_LENGTH_DIGITS or int(valores[0]) > MAX_BODY_BYTES:
            self._reject(413, "body larger than 6 MB", valores[0])
            return None
        return int(valores[0])

    def _raw_path(self) -> str:
        """Devuelve la ruta tal como llegó, sin la cadena de consulta.

        Para qué: ``http.server`` reduce ``//x`` a ``/x`` en ``self.path``;
        se enruta con el destino crudo de la línea de petición, sin
        decodificar ``%``, para que solo coincidan las rutas exactas.

        Returns:
            El destino de la línea de petición hasta el primer ``?``.
        """
        partes = self.requestline.split()
        # La línea es «MÉTODO destino [versión]»: el destino es la segunda palabra.
        destino = partes[1] if len(partes) > 1 else self.path
        return destino.split("?", 1)[0]

    # ------------------------------------------------------------ respuestas

    def _send_static(self, ruta: str) -> None:
        """Sirve un estático del diccionario fijo, leído del disco en cada petición.

        Args:
            ruta: Clave de ``STATIC_FILES``.
        """
        nombre, tipo = STATIC_FILES[ruta]
        try:
            with open(os.path.join(WEB_DIR, nombre), "rb") as archivo:
                contenido = archivo.read()
        except OSError as error:
            # Un estático que falta en disco da 404; los demás siguen.
            self._reject(404, "static file not available", "%s (%s)" % (nombre, type(error).__name__))
            return
        self._send(200, contenido, tipo)

    def _reject(self, codigo: int, motivo: str, valor: Any) -> None:
        """Deja una línea WARNING con la IP y responde el rechazo.

        Para qué: que cada rechazo quede en ``web.log`` antes de responder,
        con el valor externo en ``%r`` para que no inyecte líneas (SEG-8).

        Args:
            codigo: Estado HTTP del rechazo.
            motivo: Texto fijo del motivo.
            valor: Valor de fuera que provocó el rechazo, o None.
        """
        logger.warning("%s %r rejected %d: %s %r", self.client_address[0], self.command, codigo, motivo, valor)
        self._send_json(codigo, {"error": _PUBLIC_MESSAGES.get(codigo, "petición rechazada")})

    def _send_json(self, codigo: int, cuerpo: Any) -> None:
        """Responde un cuerpo JSON en UTF-8 (respuestas y errores de la API).

        Args:
            codigo: Estado HTTP.
            cuerpo: Objeto o lista que se serializa como JSON.
        """
        self._send(codigo, json.dumps(cuerpo, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _send(self, codigo: int, cuerpo: bytes, tipo: str) -> None:
        """Envía estado, cabeceras y cuerpo, y marca la petición como respondida.

        Args:
            codigo: Estado HTTP.
            cuerpo: Bytes del cuerpo.
            tipo: Valor de ``Content-Type``.
        """
        self._responded = True
        # Una respuesta por conexión: el cuerpo no leído no se toma por otra petición.
        self.close_connection = True
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)


# Mensajes públicos de cada rechazo: genéricos, sin rutas ni valores.
_PUBLIC_MESSAGES = {
    400: "petición mal formada",
    403: "acceso denegado",
    404: "no encontrado",
    411: "falta Content-Length",
    413: "el cuerpo pasa de 6 MB",
}


class PanelHTTPServer(ThreadingHTTPServer):
    """Servidor HTTP de la web: un hilo demonio por conexión y el testigo del proceso.

    Para qué: que una conexión lenta no bloquee a las demás, que parar el
    servicio no espere a los hilos y que el testigo CSRF cambie en cada
    arranque (RG-21).
    """

    daemon_threads = True
    request_queue_size = LISTEN_BACKLOG

    def __init__(self, direccion: Tuple[str, int]) -> None:
        """Abre el socket en ``direccion`` y genera el testigo CSRF.

        Args:
            direccion: (host, puerto) donde escuchar.
        """
        super().__init__(direccion, PanelRequestHandler)
        # Testigo del proceso para X-CSRF-Token (SEG-4).
        self.csrf_token = secrets.token_urlsafe(32)

    def handle_error(self, request: Any, client_address: Any) -> None:
        """Registra en ``web.log`` un fallo de conexión, en vez de imprimirlo en stderr.

        Para qué: ``socketserver`` imprime la traza en stderr por defecto; aquí
        un corte de red queda como WARNING y cualquier otro fallo, con su traza.

        Args:
            request: Socket de la conexión.
            client_address: (IP, puerto) del cliente.
        """
        error = sys.exc_info()[1]
        if isinstance(error, OSError):
            logger.warning("%s connection error: %r", client_address[0], error)
        else:
            logger.exception("%s unexpected error in the connection", client_address[0])

    def shutdown_request(self, request: Any) -> None:
        """Cierra la conexión tras vaciar lo que el cliente aún envía (cierre diferido).

        Para qué: si se cierra con datos sin leer, el sistema manda RST y el
        cliente puede perder la respuesta (413, 414, 431). Se lee con topes de
        tiempo y de bytes y se descarta.

        Args:
            request: Socket de la conexión.
        """
        try:
            # Primero el FIN: el cliente ve el final de la respuesta y cierra.
            request.shutdown(socket.SHUT_WR)
            # Después se descarta lo pendiente, con tope de tiempo y de bytes.
            limite = time.monotonic() + DRAIN_SECONDS
            leidos = 0
            while leidos < DRAIN_MAX_BYTES:
                restante = limite - time.monotonic()
                if restante <= 0:
                    break
                request.settimeout(restante)
                datos = request.recv(65536)
                if not datos:
                    break
                leidos += len(datos)
        except OSError:
            pass  # el cliente ya cerró o venció el tope: se cierra igual
        self.close_request(request)


def make_server(direccion: Tuple[str, int] = (WEB_HOST, WEB_PORT)) -> ThreadingHTTPServer:
    """Crea el servidor de la web sin arrancarlo (DA-20).

    Args:
        direccion: (host, puerto); por defecto ``(WEB_HOST, WEB_PORT)``.

    Returns:
        El ``ThreadingHTTPServer`` listo, con su atributo ``csrf_token``.
    """
    return PanelHTTPServer(direccion)


def main() -> None:
    """Punto de entrada de la web: configura ``web.log``, crea el servidor y atiende.

    Una excepción no prevista queda en ``web.log`` con su traza y se relanza,
    para que el proceso salga con error y systemd lo reinicie (DA-4).
    """
    setup_logging()
    try:
        # RG-28: los temporales de una subida cortada se borran antes de atender.
        WebActions.purge_uploads()
        servidor = make_server((WEB_HOST, WEB_PORT))
        logger.info("Web server listening on %s:%d", WEB_HOST, WEB_PORT)
        try:
            servidor.serve_forever()
        finally:
            servidor.server_close()
    except Exception:
        logger.exception("Unhandled exception, the web server stops")
        raise


if __name__ == "__main__":
    main()
