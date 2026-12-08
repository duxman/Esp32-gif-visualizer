# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas unitarias de T-25 (RF-12, RF-18): Config lee configuracion.json de la carpeta del código, config_path() y 2 vueltas con DEBUG = 0.
"""Pruebas de T-25 (DA-10, DA-17): la configuración se lee de la carpeta del código.

Esperado: «Hecho cuando» de T-25 y DA-17. Las fixtures son propias de este archivo
(conftest.py está congelado, DT-10). Ninguna prueba toca el configuracion.json del
repositorio: se trabaja sobre copias en tmp_path.
"""
import importlib.util
import inspect
import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

RAIZ_PANEL = Path(__file__).resolve().parents[1] / "panel"

_VALIDA = {
    "directorio": "/x", "repeticiones": 2, "ancho": 24, "alto": 18,
    "panel_hor": 2, "panel_ver": 1, "primer_led": "LEFT", "velocidad": 0.25,
}


def _copia_de_config(carpeta):
    """Carga una copia de Config.py desde `carpeta`: su __file__ queda en esa carpeta."""
    carpeta.mkdir(parents=True, exist_ok=True)
    shutil.copy(RAIZ_PANEL / "Config.py", carpeta / "Config.py")
    spec = importlib.util.spec_from_file_location("ConfigCopiaT25", carpeta / "Config.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


# --- Config: ruta relativa, de la carpeta del código --------------------------------

@pytest.mark.parametrize("nombre_carpeta", ["codigo", "códigó ñandú ✓ con espacios"])
def test_ruta_relativa_se_lee_de_la_carpeta_del_codigo_y_no_del_directorio_actual(
        monkeypatch, tmp_path, nombre_carpeta):
    carpeta = tmp_path / nombre_carpeta
    modulo = _copia_de_config(carpeta)
    (carpeta / "configuracion.json").write_text(json.dumps(dict(_VALIDA, directorio="/de/la/carpeta")), encoding="utf-8")
    otra = tmp_path / "otra"
    otra.mkdir()
    (otra / "configuracion.json").write_text(json.dumps(dict(_VALIDA, directorio="/del/cwd")), encoding="utf-8")
    monkeypatch.chdir(otra)

    assert modulo.Config("configuracion.json").directorio == "/de/la/carpeta"


def test_ruta_absoluta_se_usa_tal_cual(monkeypatch, tmp_path):
    modulo = _copia_de_config(tmp_path / "codigo")
    (tmp_path / "codigo" / "configuracion.json").write_text(json.dumps(dict(_VALIDA, directorio="/relativa")), encoding="utf-8")
    ajena = tmp_path / "ajena"
    ajena.mkdir()
    absoluta = ajena / "mi.json"
    absoluta.write_text(json.dumps(dict(_VALIDA, directorio="/absoluta")), encoding="utf-8")

    assert modulo.Config(str(absoluta)).directorio == "/absoluta"


def test_firma_y_claves_no_cambian(tmp_path):
    modulo = _copia_de_config(tmp_path / "codigo")
    assert list(inspect.signature(modulo.Config.__init__).parameters) == ["self", "jsonfile"]
    (tmp_path / "codigo" / "c.json").write_text(json.dumps(dict(_VALIDA, DEBUG=1, repeticiones_gif=5, posicion_vertical="TOP")), encoding="utf-8")
    pleno = modulo.Config("c.json")
    assert (pleno.directorio, pleno.repeticiones, pleno.repeticiones_gif, pleno.ancho, pleno.alto) == ("/x", 2, 5, 24, 18)
    assert (pleno.panel_hor, pleno.panel_ver, pleno.primer_led, pleno.posicion_vertical) == (2, 1, "LEFT", "TOP")
    assert (pleno.velocidad, pleno.debug) == (0.25, 1)

    (tmp_path / "codigo" / "d.json").write_text(json.dumps(_VALIDA), encoding="utf-8")
    por_defecto = modulo.Config("d.json")
    assert (por_defecto.repeticiones_gif, por_defecto.posicion_vertical, por_defecto.debug) == (2, "BOTTOM", 0)


def test_clave_obligatoria_ausente_sigue_dando_keyerror(tmp_path):
    modulo = _copia_de_config(tmp_path / "codigo")
    (tmp_path / "codigo" / "c.json").write_text(json.dumps({k: v for k, v in _VALIDA.items() if k != "velocidad"}), encoding="utf-8")
    with pytest.raises(KeyError):
        modulo.Config("c.json")


# --- Config: archivo ausente -----------------------------------------------------------

def test_relativa_ausente_da_filenotfound_con_la_ruta_de_la_carpeta_del_codigo(tmp_path):
    carpeta = tmp_path / "codigo"
    modulo = _copia_de_config(carpeta)
    with pytest.raises(FileNotFoundError) as error:
        modulo.Config("no_existe.json")
    assert os.path.normcase(os.path.abspath(error.value.filename)) == os.path.normcase(str(carpeta / "no_existe.json"))
    assert "no_existe.json" in str(error.value)


def test_absoluta_ausente_da_filenotfound_con_esa_ruta(tmp_path):
    modulo = _copia_de_config(tmp_path / "codigo")
    falta = tmp_path / "nada" / "falta.json"
    with pytest.raises(FileNotFoundError) as error:
        modulo.Config(str(falta))
    assert os.path.normcase(os.path.abspath(error.value.filename)) == os.path.normcase(str(falta))


# --- config_path() (DA-17) --------------------------------------------------------------

def test_config_path_sin_variable_es_configuracion_json(monkeypatch):
    import Config as modulo

    monkeypatch.delenv("PANEL_CONFIG", raising=False)
    assert modulo.Config.config_path() == "configuracion.json"


def test_config_path_con_variable_vacia_cuenta_como_no_definida(monkeypatch):
    import Config as modulo

    monkeypatch.setenv("PANEL_CONFIG", "")
    assert modulo.Config.config_path() == "configuracion.json"


@pytest.mark.parametrize("valor", ["/home/pi/panel-datos/configuracion.json", "ñandú ✓ \"x\" con espacios.json"])
def test_config_path_con_variable_devuelve_su_valor(monkeypatch, valor):
    import Config as modulo

    monkeypatch.setenv("PANEL_CONFIG", valor)
    assert modulo.Config.config_path() == valor


def test_panel_config_que_apunta_a_un_archivo_inexistente_da_filenotfound_con_esa_ruta(monkeypatch, tmp_path):
    import Config as modulo

    falta = tmp_path / "falta.json"
    monkeypatch.setenv("PANEL_CONFIG", str(falta))
    with pytest.raises(FileNotFoundError) as error:
        modulo.Config(modulo.Config.config_path())
    assert os.path.normcase(os.path.abspath(error.value.filename)) == os.path.normcase(str(falta))


# --- main() usa Config(config_path()) -----------------------------------------------------

def _config_valida(directorio):
    return SimpleNamespace(
        directorio=str(directorio), repeticiones=1, repeticiones_gif=1, ancho=24, alto=18,
        panel_hor=2, panel_ver=1, primer_led="LEFT", posicion_vertical="BOTTOM",
        velocidad=0.25, debug=1,
    )


def test_config_path_tambien_es_funcion_de_modulo_y_coincide_con_la_de_la_clase(monkeypatch):
    import Config as modulo

    monkeypatch.setenv("PANEL_CONFIG", "otra.json")
    assert modulo.config_path() == modulo.Config.config_path() == "otra.json"
    monkeypatch.delenv("PANEL_CONFIG")
    assert modulo.config_path() == modulo.Config.config_path() == "configuracion.json"


def test_main_crea_config_con_lo_que_devuelve_config_path(monkeypatch, tmp_path):
    import LedMatrixAnimation

    recibidos = []

    # Sin config_path: como los dobles de T-16. main() usa la función de módulo.
    class ConfigFalsa(SimpleNamespace):
        def __init__(self, jsonfile):
            recibidos.append(jsonfile)
            super().__init__(**vars(_config_valida(tmp_path)))

    monkeypatch.setenv("PANEL_CONFIG", "CENTINELA.json")
    monkeypatch.setattr(LedMatrixAnimation, "Config", ConfigFalsa)
    monkeypatch.setattr(LedMatrixAnimation.MainClass, "start", lambda self: None)
    LedMatrixAnimation.main()
    assert recibidos == ["CENTINELA.json"]


def test_main_lee_el_archivo_de_panel_config(monkeypatch, tmp_path):
    import LedMatrixAnimation

    archivo = tmp_path / "datos" / "mi.json"
    archivo.parent.mkdir()
    archivo.write_text(json.dumps(dict(_VALIDA, directorio=str(tmp_path / "imgs"))), encoding="utf-8")
    monkeypatch.setenv("PANEL_CONFIG", str(archivo))
    vistos = []
    monkeypatch.setattr(LedMatrixAnimation.MainClass, "start", lambda self: vistos.append(self.config.directorio))
    LedMatrixAnimation.main()
    assert vistos == [str(tmp_path / "imgs")]


# --- Proceso real: 2 vueltas con DEBUG = 0 sin hardware (RF-18) -----------------------------

_GUION = textwrap.dedent("""
    import os, platform, runpy, sys
    platform.system = lambda: "Windows"
    sys.path.insert(0, sys.argv[1])
    import AnimationServer as servidor

    paso = {"n": 0}
    original = servidor.AnimationServer.startAnimation

    def contada(self, animation, panel):
        original(self, animation, panel)
        paso["n"] += 1
        if paso["n"] == int(sys.argv[2]):
            raise KeyboardInterrupt()

    servidor.AnimationServer.startAnimation = contada
    print("HARDWARE", servidor.HARDWARE_AVAILABLE)
    runpy.run_path(os.path.join(sys.argv[1], "LedMatrixAnimation.py"), run_name="__main__")
    print("LLAMADAS", paso["n"])
""")


def test_sin_hardware_y_debug_0_completa_2_vueltas_leyendo_la_configuracion_de_la_carpeta(tmp_path):
    codigo = tmp_path / "panel"
    codigo.mkdir()
    for fuente in RAIZ_PANEL.glob("*.py"):
        shutil.copy(fuente, codigo / fuente.name)
    imagenes = tmp_path / "imagenes"
    imagenes.mkdir()
    for nombre in ("a.png", "b.png"):
        Image.new("RGB", (48, 18), (10, 20, 30)).save(imagenes / nombre)
    (codigo / "configuracion.json").write_text(json.dumps({
        "directorio": str(imagenes), "repeticiones": 1, "repeticiones_gif": 1, "ancho": 24, "alto": 18,
        "panel_hor": 2, "panel_ver": 1, "primer_led": "LEFT", "posicion_vertical": "BOTTOM",
        "velocidad": 0.25, "DEBUG": 0,
    }), encoding="utf-8")
    otro = tmp_path / "otro_cwd"
    otro.mkdir()
    entorno = {k: v for k, v in os.environ.items() if k != "PANEL_CONFIG"}

    # 2 ficheros x 2 vueltas = 4 entregas; la 4.ª para el bucle como lo haría Ctrl+C.
    proceso = subprocess.run(
        [sys.executable, "-I", "-c", _GUION, str(codigo), "4"],
        capture_output=True, text=True, timeout=60, cwd=str(otro), env=entorno,
    )
    assert proceso.returncode == 0, proceso.stderr
    assert "HARDWARE False" in proceso.stdout
    assert "LLAMADAS 4" in proceso.stdout

    log = (codigo / "animation_panel.log").read_text(encoding="utf-8")
    for nombre in ("a.png", "b.png"):
        lineas = [l for l in log.splitlines() if "preparamos imagen" in l and nombre in l]
        assert len(lineas) == 2, "{0} debe aparecer 2 veces, aparece {1}".format(nombre, len(lineas))
    assert " - ERROR - " not in log
    assert "Traceback" not in log
