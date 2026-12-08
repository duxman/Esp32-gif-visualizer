# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas T-20, startAnimation no escribe ningún LED con un píxel fuera del panel.
"""Pruebas T-20 (RF-8, DA-8, RN-8): el pintado se limita a los límites del panel.

Esperado: «Hecho cuando» de T-20. Panel real de 48x18 (2 paneles de 24x18).
Los píxeles de fuera se pintan de rojo y los de dentro de negro (no se pinta):
si algún píxel de fuera llega a un LED, la tira lo delata.
"""
from types import SimpleNamespace

from PIL import Image

ROJO = (200, 0, 0)
VERDE = (0, 200, 0)


def _frame(ancho, alto, dentro_ancho, dentro_alto):
    """Frame rojo, con negro la zona que cabe en el panel (dentro_ancho x dentro_alto)."""
    frame = Image.new("RGB", (ancho, alto), ROJO)
    for y in range(min(alto, dentro_alto)):
        for x in range(min(ancho, dentro_ancho)):
            frame.putpixel((x, y), (0, 0, 0))
    return frame


def _reproducir(servidor, panel, frame):
    servidor.startAnimation(SimpleNamespace(frames=[frame], frame_durations=[250]), panel)


def test_frame_100x100_en_panel_48x18_solo_llega_el_pixel_47_0(servidor_con_tira):
    servidor, panel, tira = servidor_con_tira()
    frame = _frame(100, 100, 48, 18)
    frame.putpixel((47, 0), VERDE)

    _reproducir(servidor, panel, frame)

    esperado = [0] * 864
    esperado[panel.matriz[47]] = 0x00C800
    assert tira.mostrados == [esperado]


def test_frame_ancho_100x10_no_desborda_a_las_filas_de_abajo(servidor_con_tira):
    servidor, panel, tira = servidor_con_tira()

    _reproducir(servidor, panel, _frame(100, 10, 48, 18))

    assert tira.mostrados == [[0] * 864]


def test_el_limite_sale_del_ancho_del_panel_y_no_de_un_numero_fijo(servidor_con_tira):
    servidor, panel, tira = servidor_con_tira(pan_hor=1)  # panel de 24x18
    assert (panel.ancho_total, panel.altura_total) == (24, 18)

    _reproducir(servidor, panel, _frame(48, 18, 24, 18))

    assert tira.mostrados == [[0] * 432]


def test_frame_solo_mas_alto_que_el_panel_pinta_las_18_filas(servidor_con_tira):
    servidor, panel, tira = servidor_con_tira()
    frame = Image.new("RGB", (48, 100), ROJO)

    _reproducir(servidor, panel, frame)

    assert tira.mostrados == [[0xC80000] * 864]


def test_frame_menor_que_el_panel_pinta_en_su_sitio(servidor_con_tira):
    servidor, panel, tira = servidor_con_tira()
    frame = Image.new("RGB", (30, 10), (0, 0, 0))
    frame.putpixel((29, 9), VERDE)

    _reproducir(servidor, panel, frame)

    esperado = [0] * 864
    esperado[panel.matriz[9 * 48 + 29]] = 0x00C800
    assert tira.mostrados == [esperado]
