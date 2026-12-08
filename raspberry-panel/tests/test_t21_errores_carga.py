# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas unitarias de T-21 (RF-9): errores de carga de imagen traducidos a ImageLoadError.
"""Pruebas de T-21 (DA-5, RF-9): un archivo que no carga lanza `ImageLoadError`.

Esperado (ficha de T-21): el mensaje es `<ruta>: <TipoOriginal>: <mensaje>` y
`__cause__` es la excepción original; un GIF roto se descarta entero (el
constructor lanza, no hay objeto con frames parciales); un archivo vacío lanza;
las imágenes válidas no lanzan; no queda `except:` sin tipo en Animation.py y un
`KeyboardInterrupt` durante la carga sube tal cual, sin línea ERROR. Los archivos
se sintetizan en tmp_path.
"""
import ast
import logging
from pathlib import Path

import pytest
from PIL import Image

ANCHO, ALTO = 48, 18
ANIMATION_PY = Path(__file__).resolve().parents[1] / "panel" / "Animation.py"


def _animacion(ruta):
    from Animation import Animation

    return Animation(str(ruta), ALTO, ANCHO, 0.25)


def _gif_animado(ruta, tamano=(30, 10), frames=4):
    colores = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
    imagenes = []
    for i in range(frames):
        imagen = Image.new("RGB", tamano, colores[i % 4])
        # ruido determinista para que cada frame ocupe bytes y el recorte caiga dentro
        for x in range(0, tamano[0], 2):
            imagen.putpixel((x, i % tamano[1]), colores[(i + 1) % 4])
        imagenes.append(imagen)
    imagenes[0].save(ruta, save_all=True, append_images=imagenes[1:], duration=50, loop=0)


def _comprobar_traduccion(excinfo, ruta):
    from Animation import ImageLoadError

    err = excinfo.value
    assert isinstance(err, ImageLoadError)
    assert isinstance(err, Exception)
    causa = err.__cause__
    assert causa is not None
    assert str(err) == "{0}: {1}: {2}".format(ruta, type(causa).__name__, causa)


def test_png_con_contenido_corrupto_lanza_image_load_error_con_ruta_y_causa(tmp_path):
    from Animation import ImageLoadError

    ruta = tmp_path / "roto.png"
    ruta.write_bytes(b"\x89PNG\r\n\x1a\n" + b"esto no es un png valido" * 5)

    with pytest.raises(ImageLoadError) as excinfo:
        _animacion(ruta)

    _comprobar_traduccion(excinfo, str(ruta))


def test_png_truncado_lanza_image_load_error(tmp_path):
    from Animation import ImageLoadError

    ruta = tmp_path / "truncado.png"
    Image.effect_noise((64, 64), 80).convert("RGB").save(ruta)
    datos = ruta.read_bytes()
    ruta.write_bytes(datos[: len(datos) // 2])

    with pytest.raises(ImageLoadError) as excinfo:
        _animacion(ruta)

    _comprobar_traduccion(excinfo, str(ruta))


def test_gif_animado_truncado_lanza_y_no_entrega_frames_parciales(tmp_path):
    from Animation import ImageLoadError

    ruta = tmp_path / "truncado.gif"
    _gif_animado(ruta)
    datos = ruta.read_bytes()
    # se corta dentro de los datos del ultimo frame (no en una frontera, donde Pillow
    # lo tomaria como fin de archivo): la cabecera y los primeros frames siguen validos
    ruta.write_bytes(datos[:-5])
    # precondicion: el archivo cortado es de verdad ilegible para Pillow (falla por el motivo esperado)
    with pytest.raises(Exception):
        with Image.open(ruta) as gif:
            for n in range(getattr(gif, "n_frames", 1)):
                gif.seek(n)
                gif.load()

    with pytest.raises(ImageLoadError) as excinfo:
        _animacion(ruta)

    _comprobar_traduccion(excinfo, str(ruta))


def test_gif_con_cuerpo_corrupto_lanza_image_load_error(tmp_path):
    from Animation import ImageLoadError

    ruta = tmp_path / "corrupto.gif"
    ruta.write_bytes(b"GIF89a" + b"\x00" * 3 + b"basura sin estructura de gif" * 4)

    with pytest.raises(ImageLoadError) as excinfo:
        _animacion(ruta)

    _comprobar_traduccion(excinfo, str(ruta))


@pytest.mark.parametrize("nombre", ["vacio.png", "vacio.gif", "vacio.jpg"])
def test_archivo_de_longitud_cero_lanza_image_load_error(tmp_path, nombre):
    from Animation import ImageLoadError

    ruta = tmp_path / nombre
    ruta.write_bytes(b"")

    with pytest.raises(ImageLoadError) as excinfo:
        _animacion(ruta)

    _comprobar_traduccion(excinfo, str(ruta))


def _imagen_valida(modo, tamano):
    if modo == "1":
        return Image.new("L", tamano, 255).convert("1")
    if modo == "LA":
        return Image.new("LA", tamano, (200, 100))
    if modo in ("P", "Ptransp"):
        return Image.new("RGB", tamano, (10, 200, 30)).convert("P")
    return Image.new(modo, tamano, (10, 200, 30, 128)[: len(modo)] if modo != "L" else 90)


@pytest.mark.parametrize("modo", ["1", "L", "LA", "P", "Ptransp", "RGB", "RGBA"])
@pytest.mark.parametrize("tamano", [(30, 10), (48, 18), (100, 40)])
def test_png_valido_no_lanza(tmp_path, modo, tamano):
    ruta = tmp_path / "valida.png"
    kwargs = {"transparency": 0} if modo == "Ptransp" else {}
    _imagen_valida(modo, tamano).save(ruta, **kwargs)

    animacion = _animacion(ruta)

    assert len(animacion.frames) >= 1


@pytest.mark.parametrize("tamano", [(30, 10), (48, 18), (100, 40)])
def test_gif_valido_estatico_y_animado_no_lanza(tmp_path, tamano):
    estatico = tmp_path / "estatico.gif"
    Image.new("RGB", tamano, (10, 200, 30)).convert("P").save(estatico)
    animado = tmp_path / "animado.gif"
    _gif_animado(animado, tamano, frames=3)

    assert len(_animacion(estatico).frames) == 1
    assert len(_animacion(animado).frames) == 3


def test_no_queda_except_sin_tipo_en_animation_py():
    arbol = ast.parse(ANIMATION_PY.read_text(encoding="utf-8"))
    sin_tipo = [n.lineno for n in ast.walk(arbol) if isinstance(n, ast.ExceptHandler) and n.type is None]

    assert sin_tipo == []


def test_keyboard_interrupt_al_abrir_sube_tal_cual_sin_error_en_el_log(tmp_path, monkeypatch, caplog):
    import Animation as modulo
    from Animation import ImageLoadError

    ruta = tmp_path / "valida.png"
    Image.new("RGB", (30, 10), (1, 2, 3)).save(ruta)

    def interrumpir(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(modulo.Image, "open", interrumpir)

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(KeyboardInterrupt) as excinfo:
            _animacion(ruta)

    assert not isinstance(excinfo.value, ImageLoadError)
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []


def test_keyboard_interrupt_entre_frames_de_un_gif_sube_tal_cual(tmp_path, monkeypatch, caplog):
    import Animation as modulo

    ruta = tmp_path / "animado.gif"
    _gif_animado(ruta, (30, 10), frames=3)
    llamadas = []
    original = modulo._toRgbOnBlack

    def interrumpir_en_el_segundo(imagen):
        llamadas.append(1)
        if len(llamadas) == 2:
            raise KeyboardInterrupt
        return original(imagen)

    monkeypatch.setattr(modulo, "_toRgbOnBlack", interrumpir_en_el_segundo)

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(KeyboardInterrupt):
            _animacion(ruta)

    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []
