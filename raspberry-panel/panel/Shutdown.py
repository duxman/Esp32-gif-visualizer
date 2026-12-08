# -*- coding: utf-8 -*-
# Versión: 1.0.1
# Última modificación: 2026-12-06 13:12 +01:00
# Función: programa el apagado de la Pi al vencer el plazo configurado, contado desde su encendido (T-35, DA-18, RF-21, RN-15, RN-16).
"""Apagado de la Raspberry Pi al vencer el plazo configurado (DA-18).

El panel llama a ``schedule`` al arrancar, justo después de leer la
configuración. El plazo se cuenta desde el encendido de la Pi (primer campo
de ``/proc/uptime``), de modo que reiniciar el panel no lo alarga. Si ya
venció, la orden se pide en el acto; si no, un ``threading.Timer`` demonio
la pide cuando falta 0. Sustituye al antiguo script de apagado, retirado en T-36.

La orden es fija (``SHUTDOWN_COMMAND``), sin ``sudo`` ni shell: el panel
corre como ``root`` (DA-16). Un fallo de la orden se registra como ERROR,
sin reintento, y el panel sigue mostrando animaciones.
"""
import logging
import math
import subprocess
import threading
from typing import Optional

logger = logging.getLogger(__name__)

# Orden de apagado, fija y sin sudo (DA-16, DA-18). Se pasa como lista a
# subprocess.run, sin shell, para que nada de fuera pueda alterarla.
SHUTDOWN_COMMAND = ["/usr/sbin/shutdown", "-h", "now"]

# Plazo por defecto en horas: cuando falta, vale 0 o no es válido (RN-15).
DEFAULT_DEADLINE_HOURS = 5
# Límites del plazo admitido en horas, ambos incluidos (RN-15, DE-9).
MIN_DEADLINE_HOURS = 0.25
MAX_DEADLINE_HOURS = 24

# Segundos máximos que se espera a la orden de apagado antes de darla por fallida.
SHUTDOWN_TIMEOUT_SECONDS = 30

# Archivo del núcleo con el tiempo en marcha desde el encendido.
UPTIME_FILE = "/proc/uptime"

# Longitud máxima del valor inválido que se copia al log: evita volcar
# cadenas enormes o con contenido arbitrario.
_MAX_LOGGED_VALUE_CHARS = 40


def uptime_seconds() -> float:
    """
    Return the seconds the Pi has been running since boot.

    Reads the first field of /proc/uptime. It is the reference of the
    shutdown deadline, so a restart of the panel does not extend it.

    Returns:
        float: Seconds since boot.

    Raises:
        OSError: If /proc/uptime cannot be read (for example, on a PC).
        ValueError: If its first field is missing or is not a number.
    """
    with open(UPTIME_FILE, "r", encoding="ascii") as archivo:
        campos = archivo.read().split()
    if not campos:
        raise ValueError("{0} is empty".format(UPTIME_FILE))
    return float(campos[0])


def deadline_hours(valor: object) -> float:
    """
    Validate the configured shutdown deadline (RN-15, DE-9).

    A number from 0.25 to 24, both included, is returned as is. A missing
    value (None) or 0 means "default" and gives 5 without warning. Anything
    else (out of range, negative, NaN, infinite, a boolean, text or any other
    type) gives 5 and one WARNING line.

    Args:
        valor (object): The value of "horas_apagado" in the configuration, or None.

    Returns:
        float: Deadline in hours, always finite and within 0.25 to 24.
    """
    # Ausente o 0: el plazo por defecto, sin aviso (RN-15).
    if valor is None:
        return DEFAULT_DEADLINE_HOURS
    # bool es subclase de int en Python: se descarta antes que los números,
    # para que True no cuente como 1 hora.
    es_numero = isinstance(valor, (int, float)) and not isinstance(valor, bool)
    if es_numero and valor == 0:
        return DEFAULT_DEADLINE_HOURS
    if es_numero and math.isfinite(valor) and MIN_DEADLINE_HOURS <= valor <= MAX_DEADLINE_HOURS:
        return valor
    # Inválido: una línea WARNING con el tipo y un extracto del valor.
    logger.warning(
        "Invalid horas_apagado %s (%s): must be a number from %s to %s; using %s h",
        repr(valor)[:_MAX_LOGGED_VALUE_CHARS], type(valor).__name__,
        MIN_DEADLINE_HOURS, MAX_DEADLINE_HOURS, DEFAULT_DEADLINE_HOURS)
    return DEFAULT_DEADLINE_HOURS


def _power_off(uptime: Optional[float] = None) -> None:
    """
    Ask the system to power off the Pi now.

    Logs one INFO line with the time running, then runs SHUTDOWN_COMMAND
    once. Any failure is logged as ERROR with its cause, without retry and
    without raising, so the panel keeps running (and a timer thread does
    not die silently).

    Args:
        uptime (Optional[float]): Seconds since boot already read; None to read it now.
    """
    if uptime is None:
        try:
            uptime = uptime_seconds()
        except (OSError, ValueError) as error:
            # Sin tiempo en marcha se apaga igual: el plazo ya se cumplió.
            logger.warning("Cannot read uptime before shutdown: %s: %s", type(error).__name__, error)
    tiempo = "{0:.0f}".format(uptime) if uptime is not None else "unknown"
    logger.info("Shutdown deadline reached after %s s running; powering off: %s",
                tiempo, " ".join(SHUTDOWN_COMMAND))
    try:
        # Copia de la lista: la orden fija no se modifica nunca.
        subprocess.run(list(SHUTDOWN_COMMAND), check=True, timeout=SHUTDOWN_TIMEOUT_SECONDS)
    except (OSError, subprocess.SubprocessError) as error:
        logger.error("Shutdown command failed, the panel keeps running: %s: %s",
                     type(error).__name__, error)


def schedule(horas: float, activo: bool) -> None:
    """
    Schedule the power-off of the Pi when the deadline since boot expires (DA-18).

    Always logs one INFO line with the deadline and, when uptime can be read,
    the time left. When not active (simulation, or DEBUG = 1) it adds a
    WARNING "apagado desactivado" and orders nothing. When active: if the
    deadline has expired (or is exactly reached) it powers off now; otherwise
    it starts a daemon threading.Timer with the time left; if uptime cannot be
    read, it logs an ERROR and schedules nothing. It never raises.

    Args:
        horas (float): Deadline in hours, already validated with deadline_hours.
        activo (bool): True only with hardware available and DEBUG = 0.
    """
    plazo_segundos = horas * 3600
    uptime = None  # type: Optional[float]
    causa = None  # type: Optional[BaseException]
    try:
        uptime = uptime_seconds()
    except (OSError, ValueError) as error:
        causa = error

    if uptime is None:
        logger.info("Shutdown deadline: %s h since boot", horas)
    else:
        logger.info("Shutdown deadline: %s h since boot; %.0f s left",
                    horas, max(plazo_segundos - uptime, 0.0))

    if not activo:
        # Simulación o DEBUG = 1: nunca se apaga el equipo de desarrollo.
        logger.warning("apagado desactivado (no hardware or DEBUG = 1)")
        return

    if uptime is None:
        logger.error("Shutdown not scheduled: cannot read uptime from %s: %s: %s",
                     UPTIME_FILE, type(causa).__name__, causa)
        return

    restante = plazo_segundos - uptime
    if restante <= 0:
        # Vencido o en el límite exacto: se pide la orden en el acto.
        _power_off(uptime)
        return

    # Demonio: el temporizador no impide que el proceso del panel termine.
    temporizador = threading.Timer(restante, _power_off)
    temporizador.daemon = True
    temporizador.start()
