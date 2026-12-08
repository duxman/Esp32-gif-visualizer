# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas unitarias de T-18 (RF-7): un GIF de un solo frame se trata como imagen estática.
"""Pruebas de T-18 (DA-7, RN-9): GIF no animado como imagen estática.

Esperado (ficha de T-18): un `.gif` de 1 frame que cabe en el panel (48x18 o
menor) genera 1 frame RGB, con `is_animated` = False y duración velocidad x 1000
(250 ms); se pinta arriba a la izquierda; un GIF animado sigue como antes. Como
`is_animated` False es lo que hace que se usen `repeticiones` y no
`repeticiones_gif`, se comprueba ese atributo. Los GIF se sintetizan en tmp_path.
"""
import pytest
from PIL import Image

ANCHO, ALTO = 48, 18
NEGRO, ROJO, VERDE = (0, 0, 0), (255, 0, 0), (0, 255, 0)
LED_ROJO = 0xFF0000


def _animacion(ruta):
    from Animation import Animation

    return Animation(str(ruta), ALTO, ANCHO, 0.25)


def _gif_un_frame(ruta, tamano=(ANCHO, ALTO), transparente=False):
    imagen = Image.new("P", tamano, 0)
    imagen.putpalette(list(VERDE) + list(ROJO))
    imagen.putpixel((0, 0), 1)
    if transparente:
        imagen.save(ruta, transparency=0, optimize=False)
    else:
        imagen.save(ruta, optimize=False)
    with Image.open(ruta) as guardada:
        assert not getattr(guardada, "is_animated", False)


def _led(tira, panel, x, y, frame=0):
    return tira.mostrados[frame][panel.matriz[y * panel.ancho_total + x]]


@pytest.mark.parametrize("tamano", [(ANCHO, ALTO), (10, 5), (1, 1)])
def test_gif_de_un_frame_que_cabe_genera_un_frame_estatico_rgb(tmp_path, tamano):
    ruta = tmp_path / "uno.gif"
    _gif_un_frame(ruta, tamano)

    animacion = _animacion(ruta)

    assert animacion.is_animated is False
    assert len(animacion.frames) == 1
    assert animacion.frames[0].mode == "RGB"
    assert animacion.frames[0].size == tamano
    assert animacion.frame_durations == [250]
    assert animacion.frames[0].getpixel((0, 0)) == ROJO


def test_gif_de_un_frame_con_transparencia_deja_el_led_apagado(tmp_path):
    ruta = tmp_path / "trans.gif"
    _gif_un_frame(ruta, transparente=True)

    animacion = _animacion(ruta)

    assert len(animacion.frames) == 1
    assert animacion.frames[0].getpixel((0, 0)) == ROJO
    assert animacion.frames[0].getpixel((1, 0)) == NEGRO


def test_generar_frames_dos_veces_da_el_mismo_resultado(tmp_path):
    """El constructor ya genera los frames; llamarlo otra vez no los duplica."""
    ruta = tmp_path / "dos.gif"
    _gif_un_frame(ruta)

    animacion = _animacion(ruta)
    antes = [f.tobytes() for f in animacion.frames]
    animacion.generateFrames()

    assert [f.tobytes() for f in animacion.frames] == antes
    assert animacion.frame_durations == [250]


def test_gif_de_un_frame_se_pinta_arriba_a_la_izquierda(tmp_path, servidor_con_tira, pausas):
    ruta = tmp_path / "pequeno.gif"
    # Fondo transparente: el índice 0 (verde) es un color real si no lo es.
    _gif_un_frame(ruta, (10, 5), transparente=True)

    animacion = _animacion(ruta)
    servidor, panel, tira = servidor_con_tira()
    servidor.startAnimation(animacion, panel)

    assert len(tira.mostrados) == 1
    assert _led(tira, panel, 0, 0) == LED_ROJO
    assert _led(tira, panel, 1, 0) == 0
    assert _led(tira, panel, 20, 10) == 0


def test_gif_animado_sigue_como_antes(tmp_path):
    ruta = tmp_path / "anim.gif"
    a = Image.new("RGB", (ANCHO, ALTO), ROJO)
    b = Image.new("RGB", (ANCHO, ALTO), VERDE)
    a.save(ruta, save_all=True, append_images=[b], duration=[40, 70], loop=0)

    animacion = _animacion(ruta)

    assert animacion.is_animated is True
    assert len(animacion.frames) == 2
    assert animacion.frame_durations == [40, 70]
    assert {f.mode for f in animacion.frames} == {"RGB"}
