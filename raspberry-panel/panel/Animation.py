# -*- coding: utf-8 -*-
# Versión: 1.0.4
# Última modificación: 2026-12-07 19:09 +01:00
# Función: carga una imagen PNG o GIF y genera los frames de la animación del panel; registra en el log único (DA-3).
"""Carga de imágenes y generación de los frames que reproduce el panel.

Abre un archivo PNG o GIF y lo convierte en la lista de frames, con la
duración de cada uno, que AnimationServer pinta en la tira de LEDs. Un GIF
animado conserva sus frames y sus duraciones; una imagen estática (PNG o GIF
de un solo frame) se recorre en horizontal, para que una pancarta más ancha
que el panel se vea entera. Todo frame sale en RGB con la transparencia
sobre negro (DA-6) y un GIF mayor que el panel se reduce hasta caber (DA-7).
Un archivo que no se puede cargar lanza ImageLoadError (DA-5).
"""
from PIL import Image  # Use apt-get install python-imaging to install this pip install Pillow
from PIL.Image import Image as ImageType
import logging
from typing import Optional

# Logger del módulo: el gestor único lo configura LedMatrixAnimation (DA-3).
logger = logging.getLogger(__name__)


def _toRgbOnBlack(imagen):
    # type: (ImageType) -> ImageType
    """Devuelve la imagen en modo RGB con su transparencia compuesta sobre negro.

    Sirve para que todo frame que sale de Animation sea RGB (DA-6, RN-4): lo
    transparente (canal alfa, índice o color `transparency`) queda como LED
    apagado y lo opaco conserva su color.

    Args:
        imagen: imagen o frame de PIL en cualquier modo.

    Returns:
        Una imagen nueva en modo RGB del mismo tamaño; la original no cambia.
    """
    # Pasar por RGBA recoge cualquier forma de transparencia del archivo.
    rgba = imagen.convert('RGBA')
    fondo = Image.new('RGBA', rgba.size, (0, 0, 0, 255))
    return Image.alpha_composite(fondo, rgba).convert('RGB')


def _fitSize(ancho_gif, alto_gif, ancho_total, altura_total):
    # type: (int, int, int, int) -> Optional[tuple[int, int]]
    """Calcula el tamaño al que se reduce un GIF mayor que el panel (DA-7, RN-3).

    Sirve para que un GIF quepa entero en el panel conservando su proporción;
    se calcula una vez por GIF para que todos sus frames midan lo mismo.

    Args:
        ancho_gif: ancho del GIF en píxeles.
        alto_gif: alto del GIF en píxeles.
        ancho_total: ancho del panel en píxeles.
        altura_total: alto del panel en píxeles.

    Returns:
        El tamaño final (ancho, alto), o None si el GIF ya cabe: nunca se agranda.
    """
    if ancho_gif <= ancho_total and alto_gif <= altura_total:
        return None
    escala = min(ancho_total / ancho_gif, altura_total / alto_gif)
    # Lados redondeados y limitados a [1, panel] para no dar 0 px ni salirse
    ancho = min(max(int(round(ancho_gif * escala)), 1), ancho_total)
    alto = min(max(int(round(alto_gif * escala)), 1), altura_total)
    return (ancho, alto)


class ImageLoadError(Exception):
    """Error al cargar un archivo de imagen del panel (DA-5, RF-9).

    Sirve para que quien recorre las imágenes distinga un archivo que no carga
    de un fallo del programa o de la tira. El mensaje es
    «<ruta>: <TipoOriginal>: <mensaje>» y `__cause__` guarda la excepción original.
    """


class Animation():
    """
    A class for handling image animations on LED panels.
    This class supports two types of animations:
    1. Loading and displaying animated GIF files with their original frames and durations
    2. Generating animation frames by horizontally scrolling static images
    Attributes:
        PIXEL_SHIFT (int): Horizontal pixel shift per frame for scroll animations (default: 5)
        FRAME_DURATION (int): Duration of each generated frame in milliseconds (default: 1000)
        imagen_file (str): Path to the image file
        imagen (Optional[ImageType]): The loaded PIL Image object
        imagen_final (Optional[ImageType]): Final processed image (reserved for future use)
        width (int): Width of the display panel in pixels
        height (int): Height of the display panel in pixels
        frames (list[ImageType]): List of animation frames
        is_animated (bool): Flag indicating if the source is an animated GIF
        frame_durations (list[int]): Duration in milliseconds for each frame
    Methods:
        __init__(fichero, alto, ancho): Initialize the Animation object with file path and panel dimensions
        loadFile(): Load the image file and determine if it's animated or static
        loadAnimatedGif(): Extract all frames and durations from an animated GIF
        generateFrames(): Generate animation frames by scrolling through a static image
    Raises:
        ImageLoadError: If the image file cannot be loaded (bad, truncated or empty file)
    Example:
        >>> anim = Animation("image.png", height=32, width=64)
        >>> # Access frames via anim.frames
        >>> # Access frame durations via anim.frame_durations
    """

    PIXEL_SHIFT = 5  # Desplazamiento horizontal en píxeles por frame

    def __init__(self, fichero, alto, ancho, velocidad=0.025):
        # type: (str, int, int, float) -> None
        self.imagen_file = fichero
        self.imagen = None
        self.imagen_final = None
        self.width = ancho
        self.height = alto
        self.frames = []
        self.is_animated = False
        self.frame_durations = []
        # Convertir velocidad de segundos a milisegundos para frame_duration
        self.frame_duration = int(velocidad * 1000)
        logger.info("Imagen : {0} wp = {1} hp = {2} velocidad = {3}s".format(
            fichero, self.width, self.height, velocidad))
        self.loadFile()

    def loadFile(self):
        """Abre el archivo de imagen y prepara sus frames según su tipo.

        Sirve para que el constructor deje la animación lista para reproducir:
        un GIF animado se carga frame a frame (loadAnimatedGif) y cualquier
        otra imagen se recorre en horizontal (generateFrames). Un GIF de un
        solo frame mayor que el panel se reduce antes hasta caber (DA-7, RN-3,
        RN-9).

        Efectos: rellena self.imagen, self.is_animated, self.frames y
        self.frame_durations, y registra en el log el tamaño de la imagen.

        Raises:
            ImageLoadError: si el archivo no se puede abrir o leer (no existe,
                está corrupto, truncado o vacío); el mensaje lleva la ruta, el
                tipo y el texto del error original, que queda en __cause__
                (DA-5). KeyboardInterrupt y SystemExit no se traducen.
        """
        try:
            self.imagen = Image.open(self.imagen_file)  # type: ignore
            logger.info("Imagen : {0} w = {1} h = {2}".format(self.imagen_file, self.imagen.size[0], self.imagen.size[1]))
            
            if(self.imagen_file.lower().endswith('.gif')):
                # Detectar si es un GIF animado
                if hasattr(self.imagen, 'is_animated') and self.imagen.is_animated:  # type: ignore
                    self.is_animated = True
                    self.loadAnimatedGif()
                else:
                    # GIF de un solo frame: se trata como imagen estática (DA-7, RN-9);
                    # si es mayor que el panel, antes se reduce hasta caber (RN-3)
                    tamano = _fitSize(self.imagen.size[0], self.imagen.size[1], self.width, self.height)
                    if tamano is not None:
                        self.imagen = _toRgbOnBlack(self.imagen).resize(tamano, Image.Resampling.NEAREST)
                    self.generateFrames()
            else:
                self.generateFrames()
        except Exception as err:
            # Traductor razonado (PQ-7): solo Exception, para que KeyboardInterrupt y
            # SystemExit suban tal cual; conserva la ruta, el tipo y la causa (DA-5).
            raise ImageLoadError("{0}: {1}: {2}".format(self.imagen_file, type(err).__name__, err)) from err

    def loadAnimatedGif(self):
        """
        Load all frames from an animated GIF image.
        This method extracts each frame from an animated GIF and stores them along with
        their respective durations. The frames are converted to RGB format to ensure
        compatibility across different display systems.
        The method populates two instance attributes:
            - self.frames: List containing PIL Image objects for each frame
            - self.frame_durations: List containing the duration (in milliseconds) for each frame
        If the image is not loaded (self.imagen is None), the method returns early without
        processing. Errors are not caught here: they reach loadFile, which turns them into
        ImageLoadError, so a broken GIF is discarded whole (DA-5).
        Raises:
            Exception: Any error while reading a frame propagates to loadFile.
        Notes:
            - Default frame duration is 100ms if not specified in the GIF
            - All frames are converted to RGB mode regardless of original format
            - Requires self.imagen to be a valid PIL Image object with n_frames attribute
        """
        """Carga todos los frames de un GIF animado"""
        # Sin captura: un frame ilegible sube a loadFile y el GIF se descarta entero (DA-5)
        if self.imagen is None:
            return
        frame_count = self.imagen.n_frames  # type: ignore
        logger.info("GIF animado detectado con {0} frames".format(frame_count))
        # Tamaño final calculado una vez: todos los frames miden lo mismo (RN-3)
        tamano = _fitSize(self.imagen.size[0], self.imagen.size[1], self.width, self.height)

        for frame_num in range(frame_count):
            self.imagen.seek(frame_num)  # type: ignore
            # Convertir a RGB con la transparencia sobre negro (DA-6)
            frame = _toRgbOnBlack(self.imagen)
            # Reducir frame a frame si el GIF es mayor que el panel (NEAREST no crea colores)
            if tamano is not None:
                frame = frame.resize(tamano, Image.Resampling.NEAREST)
            self.frames.append(frame)

            # Obtener duración del frame (en milisegundos)
            duration = self.imagen.info.get('duration', 100)  # type: ignore
            self.frame_durations.append(duration)

        logger.info("Cargados {0} frames del GIF".format(len(self.frames)))

    def generateFrames(self):
        """
        Generates animation frames by horizontally shifting the image.
        This method creates a sequence of frames by cropping sections of the loaded image,
        moving horizontally from left to right. Each frame is the size of the panel (width x height)
        and is shifted by PIXEL_SHIFT pixels from the previous frame.
        The method performs the following steps:
        1. Validates that an image is loaded
        2. Verifies the image is large enough (at least panel width x panel height)
        3. Clears any previously generated frames
        4. Iterates through the image horizontally, cropping frames of panel size
        5. Stores each frame and its duration in respective lists
        Raises:
            Exception: If the loaded image is smaller than the panel dimensions
                (width x height pixels).
        Side Effects:
            - Clears and repopulates self.frames list with PIL Image objects
            - Clears and repopulates self.frame_durations list with duration values
            - Logs the number of generated frames and pixel shift value
        Notes:
            - Requires self.imagen to be a valid PIL Image object
            - Frame cropping starts at x=0 and continues until x + width exceeds image width
            - Each frame duration is set to self.FRAME_DURATION
            - The number of frames depends on image width, panel width, and PIXEL_SHIFT value
        """
        """Genera frames de animación desplazando la imagen horizontalmente"""
        
        if self.imagen is None:
            return

        # Normalizar a RGB sobre negro antes de recortar (DA-6)
        imagen = _toRgbOnBlack(self.imagen)

        # Verificar que la imagen tenga al menos el tamaño del panel
        #if self.imagen.size[0] < self.width or self.imagen.size[1] < self.height:
        #    raise Exception("Image is too small. Must be at least {0}x{1} pixels".format(self.width, self.height))

        # Limpiar frames previos
        self.frames = []
        self.frame_durations = []
        
        # Si el ancho o alto de la imagen es menor que el del panel, usar el de la imagen
        crop_width = min(imagen.size[0], self.width)
        crop_height = min(imagen.size[1], self.height)

        # Generar frames desplazando la imagen horizontalmente usando crop
        x = 0
        while x + crop_width <= imagen.size[0]:
            # Recortar frame del tamaño del panel de la imagen normalizada
            frame = imagen.crop((x, 0, x + crop_width, crop_height))
            self.frames.append(frame)
            self.frame_durations.append(self.frame_duration)
            x += self.PIXEL_SHIFT
        
        logger.info("Generados {0} frames con desplazamiento de {1} pixeles".format(len(self.frames), self.PIXEL_SHIFT))
        

