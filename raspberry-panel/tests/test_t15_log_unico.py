# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-11-27 13:25 +01:00
# Función: pruebas unitarias de T-15 (RF-6, RF-13): un solo log con rotación configurado con LOGGING_CONFIG y trazas de los 5 módulos.
"""Pruebas de T-15 (DA-3): registro único del log.

Esperado (ficha de T-15 y DA-3): LedMatrixAnimation define LOGGING_CONFIG con un
RotatingFileHandler de clave "archivo" en el logger raíz; los módulos solo usan
logging.getLogger(__name__); con la configuración aplicada (filename en tmp_path)
las trazas de LedMatrixAnimation, Animation, AnimationServer y Panel llegan a un
único archivo. Fixtures propias en este archivo: conftest.py está congelado (DT-10).
"""
import ast
import copy
import logging
import logging.config
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest

RAIZ_PANEL = Path(__file__).resolve().parents[1] / "panel"
MODULOS = ["LedMatrixAnimation", "Animation", "AnimationServer", "Panel"]
FORMATO = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


def _config():
    import LedMatrixAnimation

    return LedMatrixAnimation.LOGGING_CONFIG


def _arbol(modulo):
    return ast.parse((RAIZ_PANEL / (modulo + ".py")).read_text(encoding="utf-8"))


@pytest.fixture
def log_aplicado(tmp_path):
    """Aplica la constante real LOGGING_CONFIG con el archivo en tmp_path y lo deshace al acabar."""
    raiz = logging.getLogger()
    antes = (list(raiz.handlers), raiz.level)
    config = copy.deepcopy(_config())
    destino = tmp_path / "animation_panel.log"
    config["handlers"]["archivo"]["filename"] = str(destino)
    logging.config.dictConfig(config)
    yield destino
    for gestor in list(raiz.handlers):
        if gestor not in antes[0]:
            raiz.removeHandler(gestor)
            gestor.close()
    raiz.setLevel(antes[1])


# --- Contrato de LOGGING_CONFIG ---------------------------------------------

def test_logging_config_es_dictconfig_v1_sin_desactivar_loggers_existentes():
    config = _config()
    assert config["version"] == 1
    assert config["disable_existing_loggers"] is False


def test_logging_config_define_un_unico_gestor_archivo_con_rotacion_por_tamano():
    config = _config()
    assert list(config["handlers"]) == ["archivo"]
    archivo = config["handlers"]["archivo"]
    assert archivo["class"] in ("logging.handlers.RotatingFileHandler", RotatingFileHandler)
    assert archivo["maxBytes"] == 26214400
    assert archivo["backupCount"] == 5
    assert archivo["encoding"] == "utf-8"
    assert archivo["level"] == "INFO"


def test_logging_config_escribe_animation_panel_log_junto_al_codigo():
    filename = Path(_config()["handlers"]["archivo"]["filename"])
    assert filename.name == "animation_panel.log"
    assert filename.resolve().parent == RAIZ_PANEL.resolve()


def test_logging_config_formato_y_raiz_en_info_con_solo_el_gestor_archivo():
    config = _config()
    formato = config["handlers"]["archivo"]["formatter"]
    assert config["formatters"][formato]["format"] == FORMATO
    assert config["root"]["handlers"] == ["archivo"]
    assert config["root"]["level"] == "INFO"


def test_logging_config_no_declara_loggers_propios_que_dupliquen_gestores():
    config = _config()
    for nombre, definicion in config.get("loggers", {}).items():
        assert not definicion.get("handlers"), nombre


# --- Los módulos solo piden su logger ---------------------------------------

def test_bloque_main_aplica_dictconfig_con_la_constante_y_llama_a_main():
    fuente = (RAIZ_PANEL / "LedMatrixAnimation.py").read_text(encoding="utf-8")
    cuerpo = [n for n in _arbol("LedMatrixAnimation").body if isinstance(n, ast.If)][-1]
    codigo = [ast.unparse(s) for s in cuerpo.body]
    assert codigo == ["logging.config.dictConfig(LOGGING_CONFIG)", "main()"]
    assert "import logging.config" in fuente


@pytest.mark.parametrize("modulo", MODULOS)
def test_modulo_no_crea_gestores_ni_fija_niveles(modulo):
    fuente = (RAIZ_PANEL / (modulo + ".py")).read_text(encoding="utf-8")
    for prohibido in ("addHandler", "setLevel", "basicConfig", "from venv import", "logging.Formatter"):
        assert prohibido not in fuente, "{0} contiene {1}".format(modulo, prohibido)


@pytest.mark.parametrize("modulo", ["Animation", "AnimationServer", "Panel"])
def test_modulo_usa_solo_getlogger_con_su_nombre(modulo):
    asignaciones = [
        ast.unparse(n.value)
        for n in ast.walk(_arbol(modulo))
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "logger" for t in n.targets)
    ]
    assert asignaciones == ["logging.getLogger(__name__)"]


def test_importar_los_modulos_no_deja_gestores_en_sus_loggers():
    import Animation, AnimationServer, LedMatrixAnimation, Panel  # noqa: E401

    for modulo in (Animation, AnimationServer, LedMatrixAnimation, Panel):
        assert modulo.logger.name == modulo.__name__
        assert modulo.logger.handlers == [], modulo.__name__


# --- Efecto: un solo archivo recibe las trazas de los 5 módulos --------------

def test_con_la_configuracion_aplicada_panel_deja_su_linea_info(log_aplicado):
    from Panel import Panel

    Panel(24, 18, "LEFT", 1, 2, "BOTTOM")
    for gestor in logging.getLogger().handlers:
        gestor.flush()
    lineas = log_aplicado.read_text(encoding="utf-8").splitlines()
    assert any(l.endswith(" - Panel - INFO - Total LEDs in panel: 864") for l in lineas), lineas


def test_hay_un_solo_gestor_de_archivo_y_es_el_de_animation_panel_log(log_aplicado):
    import Animation, AnimationServer, LedMatrixAnimation, Panel  # noqa: E401

    gestores = set()
    nombre = None
    logger = logging.getLogger()
    for modulo in ("", "LedMatrixAnimation", "Animation", "AnimationServer", "Panel", "venv"):
        actual = logging.getLogger(modulo) if modulo else logger
        while actual is not None:
            gestores.update(h for h in actual.handlers if isinstance(h, logging.FileHandler))
            actual = actual.parent if actual.propagate else None
    assert len(gestores) == 1, [h.baseFilename for h in gestores]
    (unico,) = gestores
    assert isinstance(unico, RotatingFileHandler)
    assert Path(unico.baseFilename) == log_aplicado
    assert unico.maxBytes == 26214400 and unico.backupCount == 5


def test_trazas_de_los_cuatro_modulos_llegan_al_mismo_archivo_aunque_su_logger_existiera_antes(log_aplicado):
    for modulo in MODULOS:
        logging.getLogger(modulo).info("traza T-15 de %s", modulo)
    for gestor in logging.getLogger().handlers:
        gestor.flush()
    texto = log_aplicado.read_text(encoding="utf-8")
    for modulo in MODULOS:
        assert " - {0} - INFO - traza T-15 de {0}".format(modulo) in texto


def test_nivel_debug_no_se_escribe_y_error_si(log_aplicado):
    logging.getLogger("Animation").debug("detalle que no debe salir")
    logging.getLogger("Animation").error("fallo que debe salir")
    for gestor in logging.getLogger().handlers:
        gestor.flush()
    texto = log_aplicado.read_text(encoding="utf-8")
    assert "detalle que no debe salir" not in texto
    assert "Animation - ERROR - fallo que debe salir" in texto


def test_texto_hostil_con_acentos_emoji_y_saltos_se_escribe_en_utf8_sin_romper(log_aplicado):
    logging.getLogger("Panel").info("Pancarta ñandú ✓ \U0001F600 con\nsalto")
    for gestor in logging.getLogger().handlers:
        gestor.flush()
    texto = log_aplicado.read_text(encoding="utf-8")
    assert "Pancarta ñandú ✓ \U0001F600 con" in texto


def test_aplicar_la_configuracion_dos_veces_no_duplica_lineas(log_aplicado, tmp_path):
    config = copy.deepcopy(_config())
    config["handlers"]["archivo"]["filename"] = str(log_aplicado)
    logging.config.dictConfig(config)
    logging.getLogger("Panel").info("una sola vez T-15")
    for gestor in logging.getLogger().handlers:
        gestor.flush()
    assert log_aplicado.read_text(encoding="utf-8").count("una sola vez T-15") == 1
