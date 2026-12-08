# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas unitarias de T-17 (RF-10): toda imagen sale de Animation en RGB, con la transparencia sobre negro.
"""Pruebas de T-17 (DA-6, RN-4): normalización a RGB sobre negro.

Esperado (ficha de T-17, DA-6, RN-4 y DE-4): todos los frames de Animation son
RGB; lo transparente (RGBA, LA o `transparency`) se compone sobre (0,0,0) y el
LED queda apagado; una imagen sin transparencia conserva sus colores. Las
imágenes se sintetizan en tmp_path. Solo se usa la interfaz pública de Animation
(la función privada de normalización no tiene nombre fijado).
"""
import pytest
from PIL import Image

ANCHO, ALTO = 48, 18
NEGRO, ROJO, VERDE, AZUL = (0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255)
LED_ROJO = 0xFF0000


def _animacion(ruta):
    from Animation import Animation

    return Animation(str(ruta), ALTO, ANCHO, 0.25)


def _paleta(tamano, colores, fondo=0):
    """Imagen en modo P con los colores dados en los primeros índices."""
    imagen = Image.new("P", tamano, fondo)
    imagen.putpalette([canal for color in colores for canal in color])
    return imagen


def _led(tira, panel, x, y, frame=0):
    return tira.mostrados[frame][panel.matriz[y * panel.ancho_total + x]]


def _assert_todos_rgb(animacion):
    assert animacion.frames, "no se generó ningún frame"
    assert {frame.mode for frame in animacion.frames} == {"RGB"}


# --- Criterio 1: PNG de paleta ---------------------------------------------


def test_png_paleta_408x18_da_73_frames_rgb_y_se_pinta(tmp_path, servidor_con_tira, pausas):
    ruta = tmp_path / "paleta.png"
    imagen = _paleta((408, ALTO), [NEGRO, ROJO])
    imagen.putpixel((0, 0), 1)
    imagen.save(ruta)
    with Image.open(ruta) as guardada:
        assert guardada.mode == "P"

    animacion = _animacion(ruta)

    assert len(animacion.frames) == 73
    _assert_todos_rgb(animacion)
    assert {frame.size for frame in animacion.frames} == {(ANCHO, ALTO)}
    assert animacion.frame_durations == [250] * 73

    servidor, panel, tira = servidor_con_tira()
    servidor.startAnimation(animacion, panel)

    assert len(tira.mostrados) == 73
    assert _led(tira, panel, 0, 0) == LED_ROJO
    assert _led(tira, panel, 1, 0) == 0


# --- Criterio 2: transparencia en PNG --------------------------------------


def test_png_rgba_pixel_rojo_totalmente_transparente_deja_el_led_apagado(
    tmp_path, servidor_con_tira, pausas
):
    ruta = tmp_path / "rgba.png"
    imagen = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 255))
    imagen.putpixel((0, 0), (255, 0, 0, 0))
    imagen.putpixel((1, 0), (255, 0, 0, 255))
    imagen.save(ruta)

    animacion = _animacion(ruta)
    servidor, panel, tira = servidor_con_tira()
    servidor.startAnimation(animacion, panel)

    _assert_todos_rgb(animacion)
    assert _led(tira, panel, 0, 0) == 0
    assert _led(tira, panel, 1, 0) == LED_ROJO


def test_png_rgba_alfa_parcial_se_mezcla_con_negro(tmp_path):
    ruta = tmp_path / "semi.png"
    Image.new("RGBA", (ANCHO, ALTO), (255, 100, 0, 128)).save(ruta)

    animacion = _animacion(ruta)

    _assert_todos_rgb(animacion)
    obtenido = animacion.frames[0].getpixel((0, 0))
    assert obtenido == pytest.approx((128, 50, 0), abs=1)


def test_png_ancho_transparente_se_compone_en_todos_los_frames(tmp_path):
    """La transparencia no puede perderse en los recortes posteriores al primero."""
    ruta = tmp_path / "ancha.png"
    Image.new("RGBA", (ANCHO + 10, ALTO), (255, 0, 0, 0)).save(ruta)

    animacion = _animacion(ruta)

    assert len(animacion.frames) == 3
    _assert_todos_rgb(animacion)
    for frame in animacion.frames:
        assert frame.getextrema() == ((0, 0), (0, 0), (0, 0))


def test_png_la_transparente_queda_negro_y_opaco_conserva_gris(tmp_path):
    ruta = tmp_path / "la.png"
    imagen = Image.new("LA", (ANCHO, ALTO), (200, 255))
    imagen.putpixel((0, 0), (200, 0))
    imagen.save(ruta)

    animacion = _animacion(ruta)

    _assert_todos_rgb(animacion)
    assert animacion.frames[0].getpixel((0, 0)) == NEGRO
    assert animacion.frames[0].getpixel((1, 0)) == (200, 200, 200)


def test_png_paleta_con_indice_transparente_queda_apagado(tmp_path):
    ruta = tmp_path / "p_trns.png"
    imagen = _paleta((ANCHO, ALTO), [VERDE, ROJO])
    imagen.putpixel((1, 0), 1)
    imagen.save(ruta, transparency=0)

    animacion = _animacion(ruta)

    _assert_todos_rgb(animacion)
    assert animacion.frames[0].getpixel((0, 0)) == NEGRO
    assert animacion.frames[0].getpixel((1, 0)) == ROJO


def test_png_paleta_con_alfa_por_indice_se_compone_sobre_negro(tmp_path):
    ruta = tmp_path / "p_alfas.png"
    imagen = _paleta((ANCHO, ALTO), [VERDE, ROJO, AZUL])
    imagen.putpixel((1, 0), 1)
    imagen.putpixel((2, 0), 2)
    imagen.save(ruta, transparency=bytes([0, 128, 255]))

    animacion = _animacion(ruta)

    _assert_todos_rgb(animacion)
    frame = animacion.frames[0]
    assert frame.getpixel((0, 0)) == NEGRO
    assert frame.getpixel((1, 0)) == pytest.approx((128, 0, 0), abs=1)
    assert frame.getpixel((2, 0)) == AZUL


def test_png_rgb_con_color_transparente_trns_queda_apagado(tmp_path):
    ruta = tmp_path / "rgb_trns.png"
    imagen = Image.new("RGB", (ANCHO, ALTO), VERDE)
    imagen.putpixel((1, 0), ROJO)
    imagen.save(ruta, transparency=VERDE)

    animacion = _animacion(ruta)

    _assert_todos_rgb(animacion)
    assert animacion.frames[0].getpixel((0, 0)) == NEGRO
    assert animacion.frames[0].getpixel((1, 0)) == ROJO


@pytest.mark.parametrize(
    "modo, color, esperado",
    [
        ("1", 1, (255, 255, 255)),
        ("L", 77, (77, 77, 77)),
        ("RGB", (1, 2, 3), (1, 2, 3)),
    ],
)
def test_png_sin_transparencia_sale_rgb_con_su_color(tmp_path, modo, color, esperado):
    ruta = tmp_path / "opaca.png"
    Image.new(modo, (ANCHO, ALTO), color).save(ruta)

    animacion = _animacion(ruta)

    _assert_todos_rgb(animacion)
    assert animacion.frames[0].getpixel((0, 0)) == esperado


def test_png_paleta_de_1x1_transparente_da_un_frame_rgb_negro(tmp_path):
    ruta = tmp_path / "punto.png"
    _paleta((1, 1), [VERDE]).save(ruta, transparency=0)

    animacion = _animacion(ruta)

    _assert_todos_rgb(animacion)
    assert len(animacion.frames) == 1
    assert animacion.frames[0].size == (1, 1)
    assert animacion.frames[0].getpixel((0, 0)) == NEGRO


# --- Criterio 3: GIF -------------------------------------------------------


def test_gif_de_un_frame_en_paleta_genera_frames_rgb(tmp_path):
    """Se llama a generateFrames: que el constructor lo haga solo es de T-18."""
    ruta = tmp_path / "uno.gif"
    imagen = _paleta((ANCHO, ALTO), [VERDE, ROJO])
    imagen.putpixel((1, 0), 1)
    imagen.save(ruta, transparency=0, optimize=False)
    with Image.open(ruta) as guardada:
        assert guardada.mode == "P" and not guardada.is_animated

    animacion = _animacion(ruta)
    animacion.generateFrames()

    _assert_todos_rgb(animacion)
    assert len(animacion.frames) == 1
    assert animacion.frames[0].getpixel((0, 0)) == NEGRO
    assert animacion.frames[0].getpixel((1, 0)) == ROJO


def _gif_animado_transparente(ruta, disposal):
    """Dos frames; el índice 0 (verde en la paleta) es el transparente."""
    primero = _paleta((ANCHO, ALTO), [VERDE, ROJO, AZUL])
    primero.putpixel((0, 0), 1)
    segundo = _paleta((ANCHO, ALTO), [VERDE, ROJO, AZUL])
    segundo.putpixel((1, 0), 2)
    primero.save(
        ruta,
        save_all=True,
        append_images=[segundo],
        transparency=0,
        disposal=disposal,
        duration=[40, 70],
        loop=0,
        optimize=False,
    )


@pytest.mark.parametrize(
    "disposal, segundo_00",
    [
        (2, NEGRO),  # se borra el frame anterior antes de pintar el siguiente
        (1, ROJO),  # se conserva: lo transparente deja ver el frame anterior
    ],
)
def test_gif_animado_con_transparencia_compone_sus_frames_sobre_negro(
    tmp_path, disposal, segundo_00
):
    ruta = tmp_path / "anim.gif"
    _gif_animado_transparente(ruta, disposal)

    animacion = _animacion(ruta)

    assert animacion.is_animated is True
    assert len(animacion.frames) == 2
    _assert_todos_rgb(animacion)
    assert animacion.frame_durations == [40, 70]
    uno, dos = animacion.frames
    assert uno.getpixel((0, 0)) == ROJO
    assert uno.getpixel((1, 0)) == NEGRO
    assert uno.getpixel((5, 5)) == NEGRO
    assert dos.getpixel((0, 0)) == segundo_00
    assert dos.getpixel((1, 0)) == AZUL
    assert dos.getpixel((5, 5)) == NEGRO
