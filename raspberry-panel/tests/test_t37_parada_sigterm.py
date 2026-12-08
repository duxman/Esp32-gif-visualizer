# -*- coding: utf-8 -*-
# Versión: 1.1.0
# Última modificación: 2026-12-06 13:28 +01:00
# Función: pruebas unitarias de T-37 (RF-21, RN-21): al recibir SIGTERM el panel deja la tira a 0, la envía y termina con código 0 sin ERROR.
"""Pruebas de T-37 (DA-19): parada limpia con SIGTERM.

Esperado (ficha de T-37, DA-19, RN-21): existe ``PanelStop`` (deriva de BaseException, no
de Exception); main() instala un manejador de SIGTERM después de crear MainClass; el
manejador lanza ``PanelStop``; llamado durante testPanels o startAnimation, todos los LED
quedan a 0 y se envían (``show``) y main() termina sin excepción; una línea INFO de la
parada y ninguna ERROR (en simulación, solo la línea); un ``PanelStop`` lanzado durante la
carga de una imagen no se convierte en ``ImageLoadError`` (RG-25). Las capturas de
KeyboardInterrupt y SystemExit no se tocan (RS-2).

Contrato con el código (DA-19): main() instala el manejador con ``signal.signal(signal.SIGTERM,
manejador)`` (a través del módulo ``signal``). Las pruebas sustituyen ``signal.signal`` por un
registro y llaman al manejador directamente: en Windows no se envía la señal real y no se
cambia ningún manejador del proceso de pruebas.

Seguridad: ``Shutdown.schedule`` se sustituye siempre (autouse): ninguna prueba puede
programar ni ejecutar un apagado. Las fixtures son propias: conftest.py está congelado (DT-10).
"""
import logging
import re
import signal
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

RAIZ_PANEL = Path(__file__).resolve().parents[1] / "panel"
LINEA_PARADA = re.compile(r"sigterm|stop|parad|terminat", re.IGNORECASE)


@pytest.fixture(autouse=True)
def sin_apagado_real(monkeypatch):
    """Nada de apagar la Pi desde las pruebas (aviso de T-35)."""
    import Shutdown

    monkeypatch.setattr(Shutdown, "schedule", lambda *args, **kwargs: None)


@pytest.fixture
def carpeta(tmp_path_factory):
    """Carpeta de imágenes con nombre neutro: su ruta sale en el log y no debe casar con LINEA_PARADA."""
    return tmp_path_factory.mktemp("panel")


@pytest.fixture
def manejadores(monkeypatch):
    """Registra los manejadores que main() instala, sin tocar el proceso de pruebas."""
    registro = {}

    def falso(numero, manejador):
        registro[numero] = manejador
        return signal.SIG_DFL

    monkeypatch.setattr(signal, "signal", falso)
    return registro


def _config(directorio, debug=0, repeticiones=1):
    return SimpleNamespace(
        directorio=str(directorio), repeticiones=repeticiones, repeticiones_gif=1, ancho=24, alto=18,
        panel_hor=2, panel_ver=1, primer_led="LEFT", posicion_vertical="BOTTOM",
        velocidad=0.25, debug=debug,
    )


class TiraSimulada:
    def __init__(self, total):
        self.pixeles = [0] * total
        self.mostrados = []
        self.romper = False

    def fill(self, color):
        if self.romper:
            raise RuntimeError("fill roto: bus LED caído")
        assert color == (0, 0, 0)
        self.pixeles = [0] * len(self.pixeles)

    def __setitem__(self, indice, valor):
        self.pixeles[indice] = valor

    def show(self):
        self.mostrados.append(list(self.pixeles))


@pytest.fixture
def escenario(monkeypatch, carpeta, manejadores, caplog):
    """Prepara main() con una tira simulada y una imagen; ``parar_en_pausa`` dispara SIGTERM."""
    import AnimationServer as modulo
    import LedMatrixAnimation

    caplog.set_level(logging.INFO)
    Image.new("RGB", (48, 18), (10, 20, 30)).save(carpeta / "p.png")
    datos = SimpleNamespace(tira=None, pausas=0, shows_al_parar=None)

    def fabrica(panel, velocidad):
        monkeypatch.setattr(modulo, "HARDWARE_AVAILABLE", False)
        servidor = modulo.AnimationServer(panel, velocidad)
        datos.tira = TiraSimulada(panel.total_leds)
        servidor.LedStrip = datos.tira
        monkeypatch.setattr(modulo, "HARDWARE_AVAILABLE", True)
        return servidor

    monkeypatch.setattr(LedMatrixAnimation, "AnimationServer", fabrica)
    monkeypatch.setattr(LedMatrixAnimation, "Config", lambda nombre: _config(carpeta))
    # main() lee HARDWARE_AVAILABLE del módulo del servidor para programar el apagado.
    monkeypatch.setattr(modulo, "HARDWARE_AVAILABLE", True)

    def parar_en_pausa(romper_apagado=False):
        """La primera pausa (time.sleep) del panel recibe SIGTERM; más de 50 es un bucle sin parar."""
        def dormir(segundos):
            datos.pausas += 1
            assert datos.pausas <= 50, "el panel siguió girando tras SIGTERM"
            if datos.pausas == 1:
                assert signal.SIGTERM in manejadores, "SIGTERM sin manejador instalado antes de la animación"
                datos.shows_al_parar = len(datos.tira.mostrados)
                datos.tira.romper = romper_apagado
                manejadores[signal.SIGTERM](signal.SIGTERM, None)

        monkeypatch.setattr(modulo.time, "sleep", dormir)

    datos.parar_en_pausa = parar_en_pausa
    datos.modulo = modulo
    datos.log = caplog
    return datos


def _comprobar_tira_apagada(datos):
    assert datos.shows_al_parar is not None, "no se llegó a enviar SIGTERM"
    assert all(valor == 0 for valor in datos.tira.pixeles), "quedan LED encendidos"
    assert len(datos.tira.mostrados) > datos.shows_al_parar, "no se envió (show) el apagado"
    assert all(valor == 0 for valor in datos.tira.mostrados[-1]), "el último show no es todo a 0"


def _comprobar_log_de_parada(caplog):
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == [], "la parada no debe dejar ERROR"
    lineas = [r for r in caplog.records
              if r.levelno == logging.INFO and r.name == "LedMatrixAnimation" and LINEA_PARADA.search(r.getMessage())]
    assert len(lineas) == 1, "debe haber una línea INFO de la parada: {0}".format([r.getMessage() for r in lineas])


# --- PanelStop y el manejador ------------------------------------------------------

def test_panelstop_deriva_de_baseexception_y_no_de_exception():
    import LedMatrixAnimation

    assert issubclass(LedMatrixAnimation.PanelStop, BaseException)
    assert not issubclass(LedMatrixAnimation.PanelStop, Exception)
    assert not issubclass(LedMatrixAnimation.PanelStop, (KeyboardInterrupt, SystemExit))


def test_main_instala_el_manejador_de_sigterm_despues_de_crear_mainclass(monkeypatch, carpeta, manejadores):
    import LedMatrixAnimation

    eventos = []

    class MainFalsa:
        def __init__(self, config):
            eventos.append("mainclass")

        def start(self):
            eventos.append("start")

    def falso(numero, manejador):
        manejadores[numero] = manejador
        eventos.append("signal")

    monkeypatch.setattr(signal, "signal", falso)
    monkeypatch.setattr(LedMatrixAnimation, "Config", lambda nombre: _config(carpeta, debug=1))
    monkeypatch.setattr(LedMatrixAnimation, "MainClass", MainFalsa)
    LedMatrixAnimation.main()
    assert eventos == ["mainclass", "signal", "start"]
    assert list(manejadores) == [signal.SIGTERM]
    assert callable(manejadores[signal.SIGTERM])


def test_el_manejador_lanza_panelstop(monkeypatch, carpeta, manejadores):
    import LedMatrixAnimation

    monkeypatch.setattr(LedMatrixAnimation, "Config", lambda nombre: _config(carpeta, debug=1))
    monkeypatch.setattr(LedMatrixAnimation.MainClass, "start", lambda self: None)
    LedMatrixAnimation.main()
    with pytest.raises(LedMatrixAnimation.PanelStop):
        manejadores[signal.SIGTERM](signal.SIGTERM, None)


# --- Parada durante la animación ----------------------------------------------------

def test_sigterm_durante_el_test_de_paneles_apaga_la_tira_y_main_termina(escenario):
    import LedMatrixAnimation

    escenario.parar_en_pausa()
    LedMatrixAnimation.main()
    _comprobar_tira_apagada(escenario)
    assert escenario.pausas == 1, "tras SIGTERM no debe haber más pausas ni más paneles"
    _comprobar_log_de_parada(escenario.log)


def test_sigterm_durante_startanimation_apaga_la_tira_y_main_termina(monkeypatch, escenario):
    import LedMatrixAnimation

    monkeypatch.setattr(escenario.modulo.AnimationServer, "testPanels", lambda self, panel: None)
    escenario.parar_en_pausa()
    LedMatrixAnimation.main()
    # El primer fotograma ya pintó LED: el apagado los deja a 0 y los envía.
    assert any(valor != 0 for valor in escenario.tira.mostrados[escenario.shows_al_parar - 1])
    _comprobar_tira_apagada(escenario)
    assert escenario.pausas == 1
    _comprobar_log_de_parada(escenario.log)


def test_sigterm_no_vuelve_a_pintar_tras_el_apagado(monkeypatch, escenario):
    import LedMatrixAnimation

    monkeypatch.setattr(escenario.modulo.AnimationServer, "testPanels", lambda self, panel: None)
    escenario.parar_en_pausa()
    LedMatrixAnimation.main()
    mostrados = len(escenario.tira.mostrados)
    assert mostrados == escenario.shows_al_parar + 1, "tras SIGTERM solo se envía el apagado, nada más"


def test_sigterm_en_simulacion_solo_deja_la_linea_y_termina(monkeypatch, carpeta, manejadores, caplog):
    import AnimationServer as modulo
    import LedMatrixAnimation

    caplog.set_level(logging.INFO)
    monkeypatch.setattr(modulo, "HARDWARE_AVAILABLE", False)
    monkeypatch.setattr(LedMatrixAnimation, "Config", lambda nombre: _config(carpeta, debug=1))

    def start(self):
        assert self.animation_server.LedStrip is None, "en simulación no hay tira"
        manejadores[signal.SIGTERM](signal.SIGTERM, None)

    monkeypatch.setattr(LedMatrixAnimation.MainClass, "start", start)
    LedMatrixAnimation.main()
    _comprobar_log_de_parada(caplog)


# --- Decisiones P-1 y P-2 del Orquestador (reversibles) -------------------------------

def test_fallo_al_apagar_la_tira_se_propaga_con_error_y_traza(monkeypatch, escenario):
    import LedMatrixAnimation

    monkeypatch.setattr(escenario.modulo.AnimationServer, "testPanels", lambda self, panel: None)
    escenario.parar_en_pausa(romper_apagado=True)
    with pytest.raises(RuntimeError, match="fill roto"):
        LedMatrixAnimation.main()
    errores = [r for r in escenario.log.records if r.levelno >= logging.ERROR]
    assert errores and all(r.exc_info for r in errores), "el fallo debe quedar como ERROR con traza (DA-4)"


def test_el_manejador_ignora_un_segundo_sigterm(monkeypatch, carpeta, manejadores):
    import LedMatrixAnimation

    monkeypatch.setattr(LedMatrixAnimation, "Config", lambda nombre: _config(carpeta, debug=1))
    monkeypatch.setattr(LedMatrixAnimation.MainClass, "start", lambda self: None)
    LedMatrixAnimation.main()
    with pytest.raises(LedMatrixAnimation.PanelStop):
        manejadores[signal.SIGTERM](signal.SIGTERM, None)
    assert manejadores[signal.SIGTERM] == signal.SIG_IGN, "al entrar en el manejador SIGTERM pasa a SIG_IGN"


# --- La carga de una imagen no se traga la parada (RG-25) -----------------------------

def test_panelstop_durante_la_carga_no_se_convierte_en_imageloaderror(monkeypatch, tmp_path):
    import Animation
    import LedMatrixAnimation

    Image.new("RGB", (8, 8)).save(tmp_path / "x.png")

    def abrir(*args, **kwargs):
        raise LedMatrixAnimation.PanelStop()

    monkeypatch.setattr(Animation.Image, "open", abrir)
    with pytest.raises(LedMatrixAnimation.PanelStop) as salida:
        Animation.Animation(str(tmp_path / "x.png"), 18, 48)
    assert not isinstance(salida.value, Animation.ImageLoadError)


def test_panelstop_durante_la_carga_en_el_bucle_no_salta_el_archivo(monkeypatch, escenario):
    import LedMatrixAnimation

    monkeypatch.setattr(escenario.modulo.AnimationServer, "testPanels", lambda self, panel: None)

    def cargar(*args, **kwargs):
        raise LedMatrixAnimation.PanelStop()

    monkeypatch.setattr(LedMatrixAnimation, "Animation", cargar)
    LedMatrixAnimation.main()
    mensajes = [r.getMessage() for r in escenario.log.records]
    assert not any("Skipping file" in m for m in mensajes), "la parada no es un archivo roto"
    assert [r for r in escenario.log.records if r.levelno >= logging.ERROR] == []


# --- Paradas existentes intactas -------------------------------------------------------

@pytest.mark.parametrize("salida", [KeyboardInterrupt(), SystemExit(0)])
def test_keyboardinterrupt_y_systemexit_siguen_sin_linea_error(monkeypatch, carpeta, manejadores, caplog, salida):
    import LedMatrixAnimation

    caplog.set_level(logging.INFO)
    monkeypatch.setattr(LedMatrixAnimation, "Config", lambda nombre: _config(carpeta, debug=1))

    def start(self):
        raise salida

    monkeypatch.setattr(LedMatrixAnimation.MainClass, "start", start)
    with pytest.raises(type(salida)):
        LedMatrixAnimation.main()
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []


# --- Proceso real: código de salida 0, sin traza ni ERROR --------------------------------

_GUION = textwrap.dedent("""
    import logging.config, os, runpy, signal, sys
    from types import SimpleNamespace
    sys.path.insert(0, sys.argv[1])
    import AnimationServer, Config

    def fabrica(nombre):
        return SimpleNamespace(directorio=sys.argv[3], repeticiones=1, repeticiones_gif=1, ancho=24, alto=18,
                               panel_hor=2, panel_ver=1, primer_led="LEFT", posicion_vertical="BOTTOM",
                               velocidad=0.25, debug=1)

    def parar(self, animation, panel):
        # Equivale a recibir SIGTERM: se llama al manejador que instaló main().
        manejador = signal.getsignal(signal.SIGTERM)
        assert callable(manejador), "main() no instaló un manejador de SIGTERM"
        manejador(signal.SIGTERM, None)

    Config.Config = fabrica
    AnimationServer.AnimationServer.startAnimationTest = parar
    original = logging.config.dictConfig

    def redirigir(config):
        config["handlers"]["archivo"]["filename"] = sys.argv[2]
        original(config)

    logging.config.dictConfig = redirigir
    runpy.run_path(os.path.join(sys.argv[1], "LedMatrixAnimation.py"), run_name="__main__")
""")


def test_proceso_con_sigterm_sale_con_codigo_0_sin_error_ni_traza(carpeta, tmp_path_factory):
    Image.new("RGB", (48, 18), (10, 20, 30)).save(carpeta / "p.png")
    destino = tmp_path_factory.mktemp("salida") / "proceso.log"
    proceso = subprocess.run(
        [sys.executable, "-I", "-c", _GUION, str(RAIZ_PANEL), str(destino), str(carpeta)],
        capture_output=True, text=True, timeout=60,
    )
    assert proceso.returncode == 0, proceso.stderr
    assert "Traceback" not in proceso.stderr
    texto = destino.read_text(encoding="utf-8")
    assert " - ERROR - " not in texto
    # Sin las rutas del log, que pueden contener cualquier palabra.
    sin_rutas = texto.replace(str(carpeta), "").replace(str(RAIZ_PANEL), "")
    assert LINEA_PARADA.search(sin_rutas), "falta la línea INFO de la parada"
