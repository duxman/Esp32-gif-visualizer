# -*- coding: utf-8 -*-
# Versión: 1.2.0
# Última modificación: 2026-12-06 13:12 +01:00
# Función: carga la configuración del panel desde un JSON (incluido el plazo de apagado, T-35); una ruta relativa se resuelve en la carpeta del código (DA-10) y config_path() elige el archivo según PANEL_CONFIG (DA-17).
"""Configuración del panel LED leída de un archivo JSON.

Una ruta relativa se busca en la carpeta de este módulo, no en el directorio
de trabajo, para que el panel funcione igual en la Pi y en PC (DA-10). La
variable de entorno PANEL_CONFIG permite apuntar a otro archivo (DA-17).
"""
import json
import os

# Variable de entorno con la ruta del archivo de configuración (DA-17).
CONFIG_ENV_VAR = "PANEL_CONFIG"
# Archivo de configuración cuando PANEL_CONFIG no está definida o está vacía.
DEFAULT_CONFIG_FILE = "configuracion.json"


def config_path():
    # type: () -> str
    """
    Return the configuration file the panel must load (DA-17).

    The value of the PANEL_CONFIG environment variable is used when it is
    defined and not empty; otherwise 'configuracion.json', which Config
    resolves in the code folder.

    Returns:
        str: Path or file name to pass to Config.
    """
    # Una variable vacía cuenta como no definida (decisión de T-25, bitácora 2026-12-06).
    return os.environ.get(CONFIG_ENV_VAR) or DEFAULT_CONFIG_FILE


class Config:
    """Panel settings loaded from a JSON file, used to build the panel and its animations."""

    def __init__(self, jsonfile):
        # type: (str) -> None
        """
        Initialize the Config object with settings from a JSON file.

        Args:
            jsonfile (str): The JSON configuration file. A relative path is resolved
                in the folder of this module (DA-10); an absolute path is used as is.

        Attributes:
            data (dict): The parsed JSON data from the configuration file.
            directorio (str): Directory path from the configuration.
            repeticiones (int): Number of repetitions for static images from the configuration.
            repeticiones_gif (int): Number of repetitions for animated GIFs, defaults to repeticiones if not specified.
            ancho (int): Width value from the configuration.
            alto (int): Height value from the configuration.
            panel_hor (int): Horizontal panel value from the configuration.
            panel_ver (int): Vertical panel value from the configuration.
            primer_led (int): First LED position from the configuration.
            velocidad (int): Speed value from the configuration.
            debug (int): Debug flag from the configuration, defaults to 0 if not present.
            horas_apagado (object): Raw shutdown deadline in hours ("horas_apagado"),
                None if not present; validated later by Shutdown.deadline_hours (T-35).

        Raises:
            FileNotFoundError: If the JSON file does not exist; it names the path searched.
            json.JSONDecodeError: If the JSON file is malformed.
            KeyError: If required keys are missing from the JSON configuration.
        """
        # os.path.join descarta la carpeta del código si jsonfile es absoluta:
        # así una ruta absoluta se usa tal cual y una relativa no depende del
        # directorio de trabajo. open() ya nombra la ruta en FileNotFoundError.
        ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), jsonfile)
        with open(ruta, 'r') as f:
            self.data = json.load(f)
        self.directorio = self.data["directorio"]
        self.repeticiones = self.data["repeticiones"]
        self.repeticiones_gif = self.data.get("repeticiones_gif", self.data["repeticiones"])
        self.ancho = self.data["ancho"]
        self.alto = self.data["alto"]
        self.panel_hor = self.data["panel_hor"]
        self.panel_ver = self.data["panel_ver"]
        self.primer_led = self.data["primer_led"]
        self.posicion_vertical = self.data.get("posicion_vertical", "BOTTOM")
        self.velocidad = self.data["velocidad"]
        self.debug = self.data.get("DEBUG", 0)
        # Plazo de apagado en horas tal cual viene; None si falta. Lo valida
        # Shutdown.deadline_hours, que da 5 si falta o no es válido (T-35, RN-15).
        self.horas_apagado = self.data.get("horas_apagado")

    # También accesible como Config.config_path() (DA-17); main() usa la
    # función de módulo para que un doble de Config no tenga que imitarla.
    config_path = staticmethod(config_path)
