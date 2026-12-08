# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas unitarias de T-22 (RF-9): el bucle omite los archivos que no cargan y registra su causa.
"""Pruebas de T-22 (DA-5, RN-5): `MainClass.start` omite el archivo que no carga.

Esperado (ficha de T-22): solo la construcción de `Animation` va dentro de
`try ... except ImageLoadError` con `logger.exception` y paso al siguiente archivo;
con un .png corrupto y un .gif truncado entre dos válidos, una línea ERROR por cada
uno (ruta, tipo y mensaje originales) y los válidos se reproducen; un fallo de la tira
no se captura. «Se reproduce» = carga sin error, con al menos 1 frame, y se entrega a
`startAnimation` o `startAnimationTest`. Todo se sintetiza en tmp_path y la tira se
sustituye por un doble que corta el bucle infinito con KeyboardInterrupt.
"""
import ast
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

LEDMATRIX_PY = Path(__file__).resolve().parents[1] / "panel" / "LedMatrixAnimation.py"


class ServidorDoble:
    """Registra lo entregado a la tira y corta el bucle en la entrega número `corta_en`."""

    def __init__(self, corta_en, error=None):
        self.entregas = []
        self.metodos = []
        self.corta_en = corta_en
        self.error = error

    def _entregar(self, metodo, animation, panel):
        if self.error is not None:
            raise self.error
        self.metodos.append(metodo)
        self.entregas.append((animation.imagen_file, len(animation.frames)))
        if len(self.entregas) >= self.corta_en:
            raise KeyboardInterrupt()

    def startAnimationTest(self, animation, panel):
        self._entregar("startAnimationTest", animation, panel)

    def startAnimation(self, animation, panel):
        self._entregar("startAnimation", animation, panel)

    def testPanels(self, panel):
        pass


def _principal(ficheros, servidor, debug=1, repeticiones=1):
    from LedMatrixAnimation import MainClass

    principal = object.__new__(MainClass)
    principal.config = SimpleNamespace(debug=debug, repeticiones=repeticiones, repeticiones_gif=1, velocidad=0.25)
    principal.panel = SimpleNamespace(altura_total=18, ancho_total=48)
    principal.animation_server = servidor
    principal.ficheros = [str(f) for f in ficheros]
    return principal


def _png_valido(ruta):
    Image.new("RGB", (30, 10), (10, 20, 30)).save(ruta)
    return ruta


def _gif_animado(ruta, frames=4):
    colores = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
    imagenes = []
    for i in range(frames):
        imagen = Image.new("RGB", (30, 10), colores[i % 4])
        for x in range(0, 30, 2):
            imagen.putpixel((x, i % 10), colores[(i + 1) % 4])
        imagenes.append(imagen)
    imagenes[0].save(ruta, save_all=True, append_images=imagenes[1:], duration=50, loop=0)
    return ruta


def _png_corrupto(ruta):
    ruta.write_bytes(b"\x89PNG\r\n\x1a\n" + b"esto no es un png valido" * 5)
    return ruta


def _gif_truncado(ruta):
    _gif_animado(ruta)
    datos = ruta.read_bytes()
    # como en T-21: se corta dentro de los datos del último frame, no en una frontera
    ruta.write_bytes(datos[:-5])
    # precondición: el archivo cortado es de verdad ilegible para Animation (falla por el motivo esperado)
    from Animation import Animation, ImageLoadError

    with pytest.raises(ImageLoadError):
        Animation(str(ruta), 18, 48, 0.25)
    return ruta


def _errores(caplog):
    return [r for r in caplog.records if r.levelno >= logging.ERROR]


# --- Estructura (contrato DA-5) ---------------------------------------------------

def test_solo_la_construccion_de_animation_va_dentro_del_try_de_image_load_error():
    arbol = ast.parse(LEDMATRIX_PY.read_text(encoding="utf-8"))
    inicio = next(n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == "start")
    intentos = [
        n for n in ast.walk(inicio)
        if isinstance(n, ast.Try) and any(h.type is not None and ast.unparse(h.type) == "ImageLoadError" for h in n.handlers)
    ]
    assert len(intentos) == 1, "falta el try ... except ImageLoadError en start()"
    intento = intentos[0]
    assert len(intento.body) == 1 and "Animation(" in ast.unparse(intento.body[0])
    manejador = intento.handlers[0]
    assert "logger.exception" in ast.unparse(manejador)
    assert isinstance(manejador.body[-1], ast.Continue)


# --- Archivos rotos entre válidos ---------------------------------------------------

def test_png_corrupto_y_gif_truncado_entre_validos_dejan_un_error_cada_uno_y_los_validos_se_reproducen(tmp_path, caplog):
    ok1 = _png_valido(tmp_path / "a.png")
    png = _png_corrupto(tmp_path / "b.png")
    gif = _gif_truncado(tmp_path / "c.gif")
    ok2 = _gif_animado(tmp_path / "d.gif")
    servidor = ServidorDoble(corta_en=3)

    with caplog.at_level(logging.INFO):
        _principal([ok1, png, gif, ok2], servidor).start()

    # tercera entrega = primer archivo de la segunda vuelta: la primera vuelta es [ok1, ok2]
    assert [r[0] for r in servidor.entregas[:2]] == [str(ok1), str(ok2)]
    assert all(frames >= 1 for _, frames in servidor.entregas)
    errores = _errores(caplog)
    assert len(errores) == 2
    for registro, ruta, tipo in ((errores[0], png, "UnidentifiedImageError"), (errores[1], gif, None)):
        causa = registro.exc_info[1]
        assert str(ruta) in str(causa)
        assert causa.__cause__ is not None
        assert type(causa.__cause__).__name__ in str(causa)
        if tipo:
            assert tipo in str(causa)
        assert str(causa) in caplog.text


@pytest.mark.parametrize("nombre", ["vacio.png", "vacio.gif", "ñandú ✓ \U0001F600.png"])
def test_archivo_vacio_o_de_nombre_hostil_que_no_carga_se_omite_sin_caer(tmp_path, caplog, nombre):
    roto = tmp_path / nombre
    roto.write_bytes(b"")
    ok = _png_valido(tmp_path / "ok.png")
    servidor = ServidorDoble(corta_en=1)

    with caplog.at_level(logging.INFO):
        _principal([roto, ok], servidor).start()

    # corta en la primera entrega: una sola vuelta, un solo intento del roto (RG-8)
    assert [r[0] for r in servidor.entregas] == [str(ok)]
    assert len(_errores(caplog)) == 1
    assert str(roto) in caplog.text


def test_un_archivo_roto_deja_una_traza_en_cada_vuelta(tmp_path, caplog):
    roto = _png_corrupto(tmp_path / "roto.png")
    ok = _png_valido(tmp_path / "ok.png")
    servidor = ServidorDoble(corta_en=3)

    with caplog.at_level(logging.INFO):
        _principal([roto, ok], servidor).start()

    # 3 entregas del válido = 3 vueltas; el roto se intenta en cada una (RG-8)
    assert len(servidor.entregas) == 3
    assert len(_errores(caplog)) == 3


def test_el_archivo_valido_usa_startanimation_cuando_no_es_debug(tmp_path, caplog):
    roto = _png_corrupto(tmp_path / "roto.png")
    ok = _png_valido(tmp_path / "ok.png")
    servidor = ServidorDoble(corta_en=1)
    llamadas = []
    servidor.testPanels = lambda panel: llamadas.append("test")

    with caplog.at_level(logging.INFO):
        _principal([roto, ok], servidor, debug=0).start()

    assert llamadas == ["test"]
    assert [r[0] for r in servidor.entregas] == [str(ok)]
    assert servidor.metodos == ["startAnimation"]
    assert len(_errores(caplog)) == 1


def test_el_archivo_valido_usa_startanimationtest_en_debug(tmp_path, caplog):
    roto = _png_corrupto(tmp_path / "roto.png")
    ok = _png_valido(tmp_path / "ok.png")
    servidor = ServidorDoble(corta_en=1)

    with caplog.at_level(logging.INFO):
        _principal([roto, ok], servidor, debug=1).start()

    assert [r[0] for r in servidor.entregas] == [str(ok)]
    assert servidor.metodos == ["startAnimationTest"]
    assert len(_errores(caplog)) == 1


# --- Lo que NO se captura ---------------------------------------------------------------

@pytest.mark.parametrize("debug", [0, 1])
def test_un_fallo_de_la_tira_no_se_captura_y_llega_al_llamador(tmp_path, caplog, debug):
    ok = _png_valido(tmp_path / "ok.png")
    servidor = ServidorDoble(corta_en=99, error=RuntimeError("show roto: bus LED caído"))

    with caplog.at_level(logging.INFO):
        with pytest.raises(RuntimeError, match="show roto"):
            _principal([ok], servidor, debug=debug).start()

    assert _errores(caplog) == []


def test_un_fallo_de_programacion_al_construir_animation_no_se_omite(monkeypatch, tmp_path):
    import LedMatrixAnimation

    def animation_que_falla(*args, **kwargs):
        raise ValueError("fallo de programación, no de archivo")

    monkeypatch.setattr(LedMatrixAnimation, "Animation", animation_que_falla)
    ok = _png_valido(tmp_path / "ok.png")

    with pytest.raises(ValueError, match="fallo de programación"):
        _principal([ok], ServidorDoble(corta_en=1)).start()


def test_keyboardinterrupt_durante_la_carga_para_el_bucle_sin_linea_error(monkeypatch, tmp_path, caplog):
    import LedMatrixAnimation

    def animation_interrumpida(*args, **kwargs):
        raise KeyboardInterrupt()

    monkeypatch.setattr(LedMatrixAnimation, "Animation", animation_interrumpida)
    ok = _png_valido(tmp_path / "ok.png")

    with caplog.at_level(logging.INFO):
        _principal([ok], ServidorDoble(corta_en=1)).start()

    assert _errores(caplog) == []
