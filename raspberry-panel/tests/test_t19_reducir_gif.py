# -*- coding: utf-8 -*-
# Versión: 1.0.1
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas unitarias de T-19 (RF-8): un GIF mayor que el panel se reduce hasta caber.
"""Pruebas de T-19 (DA-7, RN-3): reducir al panel los GIF mayores.

Esperado (ficha de T-19), con panel de 48x18: un GIF de 100x100 da frames de
18x18, uno de 100x40 da 45x18 y uno de 100x37 da 48x18; uno de 30x10 o de 48x18
no se toca; todos los frames de un GIF tienen el mismo tamaño final
(`s = min(ancho/w, alto/h)`, lados redondeados y limitados a `[1, ancho] x
[1, alto]`) con filtro NEAREST (no crea colores); un GIF no animado mayor se
reduce igual y da 1 frame; los PNG no se reducen (RN-1). Los archivos se
sintetizan en tmp_path.
"""
import pytest
from PIL import Image

ANCHO, ALTO = 48, 18
ROJO, VERDE = (255, 0, 0), (0, 255, 0)


def _animacion(ruta):
    from Animation import Animation

    return Animation(str(ruta), ALTO, ANCHO, 0.25)


def _tablero(tamano, a, b):
    """Imagen RGB de dos colores en damero de 2x2 px (sin colores intermedios)."""
    imagen = Image.new("RGB", tamano, a)
    for x in range(tamano[0]):
        for y in range(tamano[1]):
            if (x // 2 + y // 2) % 2:
                imagen.putpixel((x, y), b)
    return imagen


def _gif_estatico(ruta, tamano):
    _tablero(tamano, ROJO, VERDE).convert("P").save(ruta)
    with Image.open(ruta) as guardada:
        assert not getattr(guardada, "is_animated", False)


def _gif_animado(ruta, tamano, duraciones=(40, 70)):
    a = _tablero(tamano, ROJO, VERDE)
    b = _tablero(tamano, VERDE, ROJO)
    a.save(ruta, save_all=True, append_images=[b], duration=list(duraciones), loop=0)
    with Image.open(ruta) as guardada:
        assert guardada.is_animated


CASOS_REDUCCION = [
    ((100, 100), (18, 18)),
    ((100, 40), (45, 18)),
    ((100, 37), (48, 18)),
    # justo fuera del panel (1 px de más)
    ((49, 18), (48, 18)),
    ((48, 19), (45, 18)),
    # tiras extremas: el lado pequeño se limita a 1
    ((1000, 1), (48, 1)),
    ((1, 1000), (1, 18)),
]


@pytest.mark.parametrize("origen,final", CASOS_REDUCCION)
def test_gif_animado_mayor_se_reduce_con_todos_los_frames_iguales(tmp_path, origen, final):
    ruta = tmp_path / "anim.gif"
    _gif_animado(ruta, origen)

    animacion = _animacion(ruta)

    assert animacion.is_animated is True
    assert len(animacion.frames) == 2
    assert animacion.frame_durations == [40, 70]
    assert [f.size for f in animacion.frames] == [final, final]
    assert {f.mode for f in animacion.frames} == {"RGB"}


@pytest.mark.parametrize("origen,final", CASOS_REDUCCION)
def test_gif_no_animado_mayor_se_reduce_y_da_un_frame(tmp_path, origen, final):
    ruta = tmp_path / "estatico.gif"
    _gif_estatico(ruta, origen)

    animacion = _animacion(ruta)

    assert animacion.is_animated is False
    assert len(animacion.frames) == 1
    assert animacion.frames[0].size == final
    assert animacion.frame_durations == [250]


@pytest.mark.parametrize("tamano", [(30, 10), (48, 18)])
def test_gif_animado_que_cabe_no_se_toca(tmp_path, tamano):
    ruta = tmp_path / "cabe.gif"
    _gif_animado(ruta, tamano)

    animacion = _animacion(ruta)

    assert [f.size for f in animacion.frames] == [tamano, tamano]
    assert animacion.frames[0].getpixel((0, 0)) == ROJO
    assert animacion.frames[1].getpixel((0, 0)) == VERDE


def test_la_reduccion_no_crea_colores_que_no_esten_en_el_gif(tmp_path):
    ruta = tmp_path / "colores.gif"
    _gif_animado(ruta, (100, 100))

    animacion = _animacion(ruta)

    for frame in animacion.frames:
        assert frame.size == (18, 18)
        colores = {color for _, color in frame.getcolors(maxcolors=1000)}
        assert colores <= {ROJO, VERDE}
        assert len(colores) == 2


def test_no_se_guardan_frames_a_tamano_original(tmp_path):
    """Criterio 4: ninguna lista de imagenes de la animacion conserva frames grandes."""
    ruta = tmp_path / "anim.gif"
    _gif_animado(ruta, (100, 100))

    animacion = _animacion(ruta)

    guardadas = [
        imagen
        for valor in vars(animacion).values()
        if isinstance(valor, (list, tuple))
        for imagen in valor
        if isinstance(imagen, Image.Image)
    ]
    assert len(guardadas) == 2
    assert {imagen.size for imagen in guardadas} == {(18, 18)}


def test_un_png_mayor_no_se_reduce(tmp_path):
    ruta = tmp_path / "grande.png"
    _tablero((100, 100), ROJO, VERDE).save(ruta)

    animacion = _animacion(ruta)

    # RN-1: recortes de panel que avanzan 5 px; sin reducir hay 11 (x = 0, 5, ..., 50).
    assert len(animacion.frames) == 11
    assert {f.size for f in animacion.frames} == {(ANCHO, ALTO)}
