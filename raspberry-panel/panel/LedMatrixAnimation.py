# -*- coding: utf-8 -*-
# Versión: 1.0.20
# Última modificación: 2026-12-08 22:09 +01:00
# Función: punto de entrada del panel LED; configura el log único (DA-3), lee la configuración, programa el apagado por plazo (T-35), lanza las animaciones de las pancartas (o el modo DEBUG), deja la tira apagada al recibir SIGTERM (T-37) y registra toda excepción no capturada antes de salir (DA-4).
# This is a sample Python script.

# Press Mayús+F10 to execute it or replace it with your code.
# Press Double Shift to search everywhere for classes, files, tool windows, actions, and settings.
"""Punto de entrada del panel de LEDs de la Raspberry Pi.

Lee la configuración, prepara el panel y la tira y reproduce sin fin las
imágenes PNG y GIF de la carpeta configurada. Además programa el apagado de
la Pi al vencer el plazo (T-35), deja la tira apagada cuando systemd pide
parar el servicio (T-37) y registra en el log único toda excepción no
capturada antes de terminar (DA-3, DA-4). Con DEBUG = 1 enseña los frames en
ventanas del PC en lugar de usar la tira.
"""
import sys
import logging
import logging.config
import os
# Por módulo, no por función: signal.signal se resuelve al llamar (T-37).
import signal
import time
from types import FrameType
from typing import Optional

from Animation import Animation, ImageLoadError
from AnimationServer import AnimationServer
# Módulo del servidor: HARDWARE_AVAILABLE se lee en el momento de arrancar
# (el nombre AnimationServer ya es la clase) para activar el apagado (T-35).
import AnimationServer as animation_server_module
from Config import Config, config_path
from Panel import Panel
# Por módulo, no por función: Shutdown.schedule se resuelve al llamar (T-35).
import Shutdown
import glob

# Versión y fecha del producto (SemVer 2.0.0 e ISO 8601), DA-14. Sirven
# para identificar la entrega del panel; las sincroniza tools/version.py
# con la línea de versión de raspberry-panel/README.md.
__version__ = "1.12.1"
__date__ = "2026-12-08"

# Segundos de espera tras una vuelta que no reproduce ningún archivo (T-23,
# RN-5): igualan RestartSec de systemd y evitan girar al 100 % de CPU.
EMPTY_ROUND_WAIT_SECONDS = 10

# Configuración única del log del panel (DA-3, RF-6, RF-13). Un solo gestor
# con rotación por tamaño en el logger raíz recoge las trazas de todos los
# módulos, que solo piden su logger con logging.getLogger(__name__).
# Se aplica en el bloque __main__, así que importar un módulo no crea el log.
# Excepción aceptada a python-logging (PQ-5, 2026-11-22): rotación solo por
# tamaño (25 MB, 5 copias) y valores fijos en el código.
# Contrato con las pruebas: la constante, la clave "archivo" y su "filename".
LOGGING_CONFIG = {
    "version": 1,
    # Los loggers de los módulos ya existen al configurar: no se desactivan (RG-1).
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
            # animation_panel.log junto al código, sea cual sea el directorio de trabajo.
            "filename": os.path.join(os.path.dirname(os.path.abspath(__file__)), "animation_panel.log"),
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

# Logger del módulo: escribe a través del gestor del logger raíz.
logger = logging.getLogger(__name__)


class PanelStop(BaseException):
    """Parada pedida al panel con SIGTERM (T-37, DA-19, RN-21).

    Deriva de BaseException, no de Exception, para que la atraviesen las
    capturas de Exception (la carga de una imagen, DA-4) y no se confunda con
    un fallo: main() la recoge, apaga la tira y termina con código 0. No
    deriva de KeyboardInterrupt ni de SystemExit, cuyas capturas no cambian.
    """


def _handle_sigterm(signum: int, frame: Optional[FrameType]) -> None:
    """Manejador de SIGTERM: convierte la señal en PanelStop (T-37, DA-19).

    Para qué: systemd manda SIGTERM al parar, reiniciar o apagar; lanzar
    PanelStop interrumpe la animación donde esté para que main() apague la
    tira. Al entrar pasa SIGTERM a SIG_IGN (P-2), para que una segunda señal
    no interrumpa el apagado de la tira.

    Args:
        signum: número de la señal recibida.
        frame: marco en ejecución al recibirla (no se usa).

    Raises:
        PanelStop: siempre.
    """
    # Una segunda SIGTERM durante el apagado se ignora (P-2).
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    raise PanelStop()


def _turn_off_strip(main: "MainClass") -> None:
    """Pone todos los LED a 0 y los envía (show), si hay tira (T-37, RN-21).

    En simulación no hay tira (LedStrip es None) y no hace nada. Un fallo de
    la tira no se captura: llega a main() como cualquier otro error (P-1, DA-4).

    Args:
        main: instancia en marcha, cuya animation_server tiene la tira.
    """
    strip = main.animation_server.LedStrip
    if strip is not None:
        strip.fill((0, 0, 0))
        strip.show()



class MainClass():
    """Reproductor del panel: une la configuración, el panel y la tira.

    Sirve para poner el panel en marcha una vez leída la configuración: crea
    el Panel y el AnimationServer, calcula el mapa de LED, busca las imágenes
    de la carpeta configurada y, con start(), las reproduce en bucle hasta
    que se le pida parar. No lee la configuración ni configura el log: eso lo
    hace main().
    """

    def __init__(self, config):
        # type: (Config) -> None
        """
        Initialize the LedMatrixAnimation with the provided configuration.

        Args:
            config (Config): Configuration object containing the following attributes:
                - ancho: Width of the LED matrix panel
                - alto: Height of the LED matrix panel
                - primer_led: Position of the first LED
                - panel_ver: Vertical panel configuration
                - panel_hor: Horizontal panel configuration
                - velocidad: Animation speed/velocity

        Attributes:
            config (Config): Stored configuration object
            panel (Panel): Panel instance created with configuration parameters
            animation_server (AnimationServer): Server for managing animations
            panel_matriz: Calculated matrix representation of the panel

        Note:
            This method also calls buscarFicheros() to search for animation files
            during initialization.
        """
        self.config = config
        self.panel = Panel(config.ancho, config.alto, config.primer_led, config.panel_ver, config.panel_hor, config.posicion_vertical)
        logger.info("Panel initialized")
        self.animation_server = AnimationServer(self.panel, self.config.velocidad)
        logger.info("Animation server initialized")
        self.panel_matriz = self.panel.calculateMatrix()
        logger.info("Panel matrix calculated")        
        self.ficheros = []
        logger.info("Searching for files...")
        self.buscarFicheros()
        logger.info("File search completed.")
    

    def buscarFicheros(self):
        """
        Search for image files in the configured directory.

        This method scans the directory specified in self.config.directorio for PNG and GIF files,
        storing the full paths of all matching files in the self.ficheros attribute.

        The method performs two searches:
        1. Searches for all PNG files (*.png)
        2. Searches for all GIF files (*.gif) and extends the existing list

        Returns:
            None: The results are stored in self.ficheros instance attribute.

        Side Effects:
            Modifies self.ficheros by replacing it with a new list containing all found PNG files,
            then extending it with all found GIF files.
        """
        self.ficheros = glob.glob(self.config.directorio + "/*.png")
        logger.info("Found PNG files: {0}".format(self.ficheros))
        self.ficheros.extend(glob.glob(self.config.directorio + "/*.gif"))
        logger.info("Found GIF files: {0}".format(self.ficheros))

    def start(self):
        """
        Starts the LED matrix animation loop.

        This method continuously cycles through all image files in the configured directory,
        creating animations from each image and displaying them on the LED matrix panel.
        For each image, the animation is repeated based on the configured number of repetitions.

        The method runs indefinitely until interrupted by KeyboardInterrupt or SystemExit,
        or until PanelStop (SIGTERM, T-37), which is not caught here and reaches main().

        Behavior:
            - Iterates through all files in self.ficheros
            - Creates an Animation object for each file with dimensions based on panel configuration
            - A file that raises ImageLoadError is logged with its traceback and skipped (DA-5, RN-5)
            - Repeats each animation according to self.config.repeticiones
            - A round that plays no file (empty or missing directory, all files broken,
              or repetitions <= 0) logs 1 ERROR and waits EMPTY_ROUND_WAIT_SECONDS
              before repeating the same list (T-23, RN-5)
            - Uses test mode (startAnimationTest) if debug mode is enabled, otherwise uses normal mode
            - Logs each step of the process

        Raises:
            KeyboardInterrupt: Caught and logged when user interrupts execution
            SystemExit: Caught and logged when system exit is requested

        Notes:
            - This method blocks execution and runs in an infinite loop
            - Animation dimensions are calculated as: height = alto * panel_ver, width = ancho * panel_hor
            - Debug mode (config.debug == 1) uses startAnimationTest instead of startAnimation
        """
        try:
            logger.info("Starting animation loop...")
            
            # Test de paneles individuales (solo en modo no-DEBUG)
            if self.config.debug == 0:
                logger.info("Ejecutando test de paneles...")
                self.animation_server.testPanels(self.panel)
            
            while(1):
                # Pasa a True cuando un archivo se entrega al menos una vez a la tira.
                reproducida = False
                for imagen in self.ficheros:
                    logger.info("preparamos imagen {0}".format(imagen))
                    # Solo la carga va protegida: un archivo que no carga deja
                    # su causa en el log y se pasa al siguiente (DA-5, RN-5).
                    # Un fallo de la tira o de programación no se captura.
                    try:
                        animation = Animation(imagen, self.panel.altura_total,self.panel.ancho_total,self.config.velocidad)
                    except ImageLoadError:
                        logger.exception("Skipping file that cannot be loaded: {0}".format(imagen))
                        continue
                    logger.info("Animation created for image {0}".format(imagen))
                    # Usar repeticiones_gif para GIFs, repeticiones para imagenes estaticas
                    repeticiones = self.config.repeticiones_gif if animation.is_animated else self.config.repeticiones
                    logger.info("Repetitions for this animation: {0}".format(repeticiones))
                    # Con repeticiones <= 0, range() no entrega nada: no cuenta como reproducido.
                    if repeticiones > 0:
                        reproducida = True
                    for i in range(repeticiones):
                        logger.info("Animation created for image {0}".format(imagen))
                        if self.config.debug == 1:
                            logger.info("Modo DEBUG activado - usando startAnimationTest")
                            self.animation_server.startAnimationTest(animation, self.panel)
                        else:
                            logger.info("Iniciando animación {0}, repetición {1}/{2}".format(imagen, i+1, repeticiones))
                            self.animation_server.startAnimation(animation, self.panel)
                if not reproducida:
                    # Vuelta vacía (directorio vacío o inexistente, todo roto o
                    # repeticiones <= 0): 1 ERROR con la causa y espera antes de
                    # repetir la misma lista, sin volver a buscar (T-23, RN-5).
                    directorio = self.config.directorio
                    estado = "exists" if os.path.isdir(directorio) else "does not exist"
                    mensaje = "No file was played in this round; directory {0} ({1})".format(directorio, estado)
                    if self.config.repeticiones <= 0 or self.config.repeticiones_gif <= 0:
                        mensaje += "; repeticiones={0}, repeticiones_gif={1}".format(
                            self.config.repeticiones, self.config.repeticiones_gif)
                    logger.error("{0}; waiting {1} s".format(mensaje, EMPTY_ROUND_WAIT_SECONDS))
                    time.sleep(EMPTY_ROUND_WAIT_SECONDS)
        except (KeyboardInterrupt, SystemExit):
            logger.info("Stopped")

def main():
    """
    Entry point for the LED Matrix Animation application.

    This function initializes the application by:
    1. Loading configuration from config_path(): PANEL_CONFIG, or
       'configuracion.json' in the code folder (DA-10, DA-17)
    2. Scheduling the power-off of the Pi when the deadline since boot
       expires (Shutdown.schedule, T-35, DA-18); active only with hardware
       available and DEBUG = 0, and before the LED strip is created
    3. Creating a MainClass instance with the loaded configuration
    4. Installing the SIGTERM handler (T-37, DA-19), after MainClass exists
    5. Starting the main application loop

    On SIGTERM (stop, restart or power-off) the handler raises PanelStop:
    the loop stops, one INFO line is logged, every LED is set to 0 and sent
    (show), and main() returns normally, so the process ends with exit code
    0 and no ERROR line (RN-21). In simulation there is no strip: only the
    line. A failure while turning the strip off is not swallowed: it is
    logged with its traceback and re-raised like any other error (P-1, DA-4).

    The function serves as the primary entry point and orchestrates the startup
    sequence of the LED Matrix Animation system.

    Any unexpected exception is written to the log with its full traceback
    and re-raised, so the process ends with exit code 1 and the error also
    reaches stderr (DA-4, RF-19). KeyboardInterrupt and SystemExit are not
    Exception subclasses: they pass through without an ERROR line.

    Raises:
        FileNotFoundError: If the configuration file is not found (names the path)
        JSONDecodeError: If the configuration file is not valid JSON
        Exception: Any exceptions raised during MainClass initialization or startup
    """
    try:
        # Archivo de PANEL_CONFIG o configuracion.json de la carpeta del código (DA-17).
        config = Config(config_path())
        logger.info("config loaded")
        # Apagado de la Pi al vencer el plazo (T-35, DA-18, RN-16): se programa
        # antes de crear la tira, para que una tira que falla no lo impida.
        # Solo activo con hardware y DEBUG = 0; getattr admite configuraciones
        # sin las claves, que dan el plazo por defecto y DEBUG = 0.
        horas = Shutdown.deadline_hours(getattr(config, "horas_apagado", None))
        activo = bool(animation_server_module.HARDWARE_AVAILABLE) and getattr(config, "debug", 0) == 0
        Shutdown.schedule(horas, activo)
        main = MainClass(config)
        logger.info("main initialized")
        # SIGTERM (parar, reiniciar o apagar) se instala tras crear MainClass,
        # cuando ya hay tira que apagar (T-37, DA-19).
        signal.signal(signal.SIGTERM, _handle_sigterm)
        # Try interior: la parada se trata aquí, con la tira a mano; un fallo
        # al apagarla sale al except exterior con su traza (P-1, DA-4).
        try:
            main.start()
        except PanelStop:
            logger.info("SIGTERM received: turning off the LED strip and stopping")
            _turn_off_strip(main)
    except Exception:
        # Deja la traza en animation_panel.log antes de terminar y relanza
        # la misma excepción para que el proceso salga con código 1 (DA-4).
        logger.exception("Unhandled exception, the panel stops")
        raise

if __name__ == '__main__':
    # Primero el log único (DA-3); después, el programa.
    logging.config.dictConfig(LOGGING_CONFIG)
    main()





