# -*- coding: utf-8 -*-
# Versión: 1.2.0
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas unitarias de T-16 (RF-19): toda excepción no capturada deja su traza en el log y se relanza.
"""Pruebas de T-16 (DA-4): registrar toda excepción no capturada.

Esperado (ficha de T-16 y DA-4): todo el cuerpo de main() va en try / except
Exception con logger.exception(...) y raise; la excepción se relanza (salida con
código 1, traza por stderr); KeyboardInterrupt y SystemExit no generan la línea
ERROR. Las fixtures son propias de este archivo: conftest.py está congelado (DT-10).
"""
import ast
import copy
import logging
import logging.config
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

RAIZ_PANEL = Path(__file__).resolve().parents[1] / "panel"


@pytest.fixture
def log_aplicado(tmp_path):
    """Aplica LOGGING_CONFIG real con el archivo en tmp_path y lo deshace al acabar."""
    import LedMatrixAnimation

    raiz = logging.getLogger()
    antes = (list(raiz.handlers), raiz.level)
    config = copy.deepcopy(LedMatrixAnimation.LOGGING_CONFIG)
    destino = tmp_path / "animation_panel.log"
    config["handlers"]["archivo"]["filename"] = str(destino)
    logging.config.dictConfig(config)
    yield destino
    for gestor in list(raiz.handlers):
        if gestor not in antes[0]:
            raiz.removeHandler(gestor)
            gestor.close()
    raiz.setLevel(antes[1])


def _texto(destino):
    for gestor in logging.getLogger().handlers:
        gestor.flush()
    return destino.read_text(encoding="utf-8")


def _config_falla(excepcion):
    class ConfigRota:
        def __init__(self, jsonfile):
            raise excepcion

    return ConfigRota


def _config_valida(directorio, debug=0):
    return SimpleNamespace(
        directorio=str(directorio), repeticiones=1, repeticiones_gif=1, ancho=24, alto=18,
        panel_hor=2, panel_ver=1, primer_led="LEFT", posicion_vertical="BOTTOM",
        velocidad=0.25, debug=debug,
    )


# --- Estructura de main() (contrato DA-4) -------------------------------------

def _main_ast():
    arbol = ast.parse((RAIZ_PANEL / "LedMatrixAnimation.py").read_text(encoding="utf-8"))
    return next(n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name == "main")


def test_main_envuelve_todo_su_cuerpo_en_un_try_except_exception_con_log_y_raise():
    cuerpo = [n for n in _main_ast().body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
    assert len(cuerpo) == 1 and isinstance(cuerpo[0], ast.Try), "el cuerpo de main() debe ser un único try"
    intento = cuerpo[0]
    assert intento.orelse == [] and intento.finalbody == []
    assert len(intento.handlers) == 1
    manejador = intento.handlers[0]
    assert ast.unparse(manejador.type) == "Exception"
    assert ast.unparse(manejador.body[0].value.func) == "logger.exception"
    assert isinstance(manejador.body[-1], ast.Raise) and manejador.body[-1].exc is None


def test_main_conserva_dentro_del_try_la_carga_de_config_y_el_arranque():
    intentos = [n for n in _main_ast().body if isinstance(n, ast.Try)]
    assert intentos, "main() no tiene try"
    intento = intentos[0]
    codigo = "\n".join(ast.unparse(s) for s in intento.body)
    # ast.unparse escribe las cadenas con comillas simples.
    # T-25 (DA-17): la ruta la da config_path(), con o sin el prefijo de la clase.
    assert "Config(config_path())" in codigo or "Config(Config.config_path())" in codigo
    for pieza in ("MainClass(", ".start()"):
        assert pieza in codigo


# --- Configuración que falla ----------------------------------------------------

@pytest.mark.parametrize("excepcion", [
    FileNotFoundError(2, "No such file or directory", "/home/pi/panel/configuracion.json"),
    KeyError("velocidad"),
    ValueError("JSON roto: ñandú ✓ \U0001F600"),
    PermissionError("sin permiso"),
    RuntimeError("línea uno\nlínea dos"),
])
def test_config_que_falla_deja_error_con_traza_y_relanza_la_misma_excepcion(monkeypatch, log_aplicado, excepcion):
    import LedMatrixAnimation

    monkeypatch.setattr(LedMatrixAnimation, "Config", _config_falla(excepcion))
    with pytest.raises(type(excepcion)) as relanzada:
        LedMatrixAnimation.main()
    assert relanzada.value is excepcion

    texto = _texto(log_aplicado)
    assert " - LedMatrixAnimation - ERROR - " in texto
    assert "Traceback (most recent call last)" in texto
    assert type(excepcion).__name__ in texto


def test_una_excepcion_deja_una_sola_linea_error(monkeypatch, log_aplicado):
    import LedMatrixAnimation

    monkeypatch.setattr(LedMatrixAnimation, "Config", _config_falla(KeyError("alto")))
    with pytest.raises(KeyError):
        LedMatrixAnimation.main()
    assert _texto(log_aplicado).count(" - ERROR - ") == 1


# --- Config real con archivo ausente, roto o sin clave --------------------------

_SIN_VELOCIDAD = (
    '{"directorio": "x", "repeticiones": 1, "ancho": 24, "alto": 18,'
    ' "panel_hor": 2, "panel_ver": 1, "primer_led": "LEFT"}'
)


@pytest.mark.parametrize("contenido, excepcion", [
    (None, FileNotFoundError),
    ("", ValueError),
    ('{"directorio": ', ValueError),
    ("[]", TypeError),
    ("{}", KeyError),
    (_SIN_VELOCIDAD, KeyError),
], ids=["falta", "vacio", "truncado", "lista", "sin-claves", "sin-velocidad"])
def test_config_real_defectuosa_deja_error_con_traza_y_relanza(monkeypatch, log_aplicado, tmp_path, contenido, excepcion):
    import Config as modulo_config
    import LedMatrixAnimation

    archivo = tmp_path / "configuracion.json"
    if contenido is not None:
        archivo.write_text(contenido, encoding="utf-8")
    # Config abre una ruta fija de la Pi: se redirige su open al archivo de la prueba.
    monkeypatch.setattr(modulo_config, "open", lambda ruta, modo="r": open(archivo, modo, encoding="utf-8"), raising=False)

    with pytest.raises(excepcion):
        LedMatrixAnimation.main()

    texto = _texto(log_aplicado)
    assert texto.count(" - LedMatrixAnimation - ERROR - ") == 1
    assert "Traceback (most recent call last)" in texto
    assert excepcion.__name__ in texto or "JSONDecodeError" in texto


# --- Fallo al pintar --------------------------------------------------------------

class TiraQueFalla:
    def fill(self, color):
        pass

    def __setitem__(self, indice, valor):
        pass

    def show(self):
        raise RuntimeError("show roto: bus LED caído")


@pytest.mark.parametrize("donde", ["test-de-paneles", "animacion"])
def test_tira_que_lanza_al_pintar_deja_error_con_traza_y_la_excepcion_se_propaga(monkeypatch, log_aplicado, tmp_path, pausas, donde):
    import AnimationServer as modulo
    import LedMatrixAnimation

    if donde == "animacion":
        # Sin test de paneles, el primer show() lo hace startAnimation.
        monkeypatch.setattr(modulo.AnimationServer, "testPanels", lambda self, panel: None)

    Image.new("RGB", (48, 18), (10, 20, 30)).save(tmp_path / "p.png")
    monkeypatch.setattr(LedMatrixAnimation, "Config", lambda nombre: _config_valida(tmp_path))

    def fabrica(panel, velocidad):
        monkeypatch.setattr(modulo, "HARDWARE_AVAILABLE", False)
        servidor = modulo.AnimationServer(panel, velocidad)
        servidor.LedStrip = TiraQueFalla()
        monkeypatch.setattr(modulo, "HARDWARE_AVAILABLE", True)
        return servidor

    monkeypatch.setattr(LedMatrixAnimation, "AnimationServer", fabrica)
    with pytest.raises(RuntimeError, match="show roto"):
        LedMatrixAnimation.main()

    texto = _texto(log_aplicado)
    assert " - LedMatrixAnimation - ERROR - " in texto
    assert "Traceback (most recent call last)" in texto
    assert "RuntimeError: show roto: bus LED caído" in texto


# --- Paradas normales: sin línea ERROR ------------------------------------------------

@pytest.mark.parametrize("salida", [KeyboardInterrupt(), SystemExit(0), SystemExit(3)])
def test_keyboardinterrupt_y_systemexit_se_propagan_sin_linea_error(monkeypatch, log_aplicado, salida):
    import LedMatrixAnimation

    monkeypatch.setattr(LedMatrixAnimation, "Config", _config_falla(salida))
    with pytest.raises(type(salida)):
        LedMatrixAnimation.main()
    assert " - ERROR - " not in _texto(log_aplicado)


def test_arranque_correcto_no_deja_error(monkeypatch, log_aplicado, tmp_path):
    import LedMatrixAnimation

    monkeypatch.setattr(LedMatrixAnimation, "Config", lambda nombre: _config_valida(tmp_path, debug=1))
    monkeypatch.setattr(LedMatrixAnimation.MainClass, "start", lambda self: None)
    LedMatrixAnimation.main()
    texto = _texto(log_aplicado)
    assert "main initialized" in texto
    assert " - ERROR - " not in texto


# --- Proceso real: código de salida y stderr ------------------------------------------

_GUION = textwrap.dedent("""
    import logging.config, os, runpy, sys
    sys.path.insert(0, sys.argv[1])
    import Config

    class Rota:
        def __init__(self, nombre):
            if sys.argv[3] == "salida":
                raise SystemExit(0)
            raise FileNotFoundError(2, "No such file or directory", "configuracion.json")

    Config.Config = Rota
    original = logging.config.dictConfig

    def redirigir(config):
        config["handlers"]["archivo"]["filename"] = sys.argv[2]
        original(config)

    logging.config.dictConfig = redirigir
    runpy.run_path(os.path.join(sys.argv[1], "LedMatrixAnimation.py"), run_name="__main__")
""")


def _lanzar(tmp_path, modo):
    destino = tmp_path / "proceso.log"
    return destino, subprocess.run(
        [sys.executable, "-I", "-c", _GUION, str(RAIZ_PANEL), str(destino), modo],
        capture_output=True, text=True, timeout=60,
    )


def test_proceso_con_excepcion_sale_con_codigo_1_traza_por_stderr_y_error_en_el_log(tmp_path):
    destino, proceso = _lanzar(tmp_path, "falla")
    assert proceso.returncode == 1
    assert "FileNotFoundError" in proceso.stderr
    assert destino.exists(), "el log debe existir con la traza"
    texto = destino.read_text(encoding="utf-8")
    # Ejecutado como script, getLogger(__name__) es el logger "__main__".
    assert " - __main__ - ERROR - " in texto
    assert "Traceback (most recent call last)" in texto


def test_proceso_con_systemexit_0_sale_con_codigo_0_sin_error_en_el_log(tmp_path):
    destino, proceso = _lanzar(tmp_path, "salida")
    assert proceso.returncode == 0
    assert " - ERROR - " not in (destino.read_text(encoding="utf-8") if destino.exists() else "")
