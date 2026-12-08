# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas T-24, testPanels y el contador de LEDs de startAnimation admiten cualquier número de paneles.
"""Pruebas T-24 (RF-11, DA-9, RN-6): sin IndexError con más de 4 paneles.

Esperado: «Hecho cuando» de T-24. Paneles de 24x18 (432 LEDs cada uno).
Seis paneles = 3 horizontales x 2 verticales; el caso de 2 paneles es el de hoy.
"""
import logging
from types import SimpleNamespace

from PIL import Image

LEDS_PANEL = 432
ROJO, VERDE, AZUL, AMARILLO = 0xFF0000, 0x00FF00, 0x0000FF, 0xFFFF00
NOMBRES = ["Rojo", "Verde", "Azul", "Amarillo"]


def _seis(servidor_con_tira):
    return servidor_con_tira(pan_ver=2, pan_hor=3)


def test_seis_paneles_cada_uno_se_enciende_2_s_con_su_color_ciclico(servidor_con_tira, pausas):
    servidor, panel, tira = _seis(servidor_con_tira)

    servidor.testPanels(panel)

    colores = [ROJO, VERDE, AZUL, AMARILLO, ROJO, VERDE]
    assert pausas == [2] * 6
    assert len(tira.mostrados) == 7  # 6 paneles + el apagado final
    for n, mostrado in enumerate(tira.mostrados[:6]):
        esperado = [0] * (6 * LEDS_PANEL)
        esperado[n * LEDS_PANEL:(n + 1) * LEDS_PANEL] = [colores[n]] * LEDS_PANEL
        assert mostrado == esperado, "panel {0}".format(n)
    assert tira.mostrados[6] == [0] * (6 * LEDS_PANEL)


def test_seis_paneles_el_nombre_en_el_log_usa_el_mismo_indice_que_el_color(servidor_con_tira, caplog):
    servidor, panel, _ = _seis(servidor_con_tira)

    with caplog.at_level(logging.INFO):
        servidor.testPanels(panel)

    mensajes = [r.getMessage() for r in caplog.records]
    for n in range(6):
        esperado = "Encendiendo Panel {0} ({1} color)".format(n, NOMBRES[n % 4])
        assert any(esperado in m for m in mensajes), esperado


def test_seis_paneles_el_log_de_startanimation_da_los_leds_de_los_seis(servidor_con_tira, caplog):
    servidor, panel, tira = _seis(servidor_con_tira)
    frame = Image.new("RGB", (panel.ancho_total, panel.altura_total), (200, 0, 0))
    animacion = SimpleNamespace(frames=[frame], frame_durations=[250])

    with caplog.at_level(logging.INFO):
        servidor.startAnimation(animacion, panel)

    linea = [r.getMessage() for r in caplog.records if "LEDs encendidos por panel" in r.getMessage()]
    assert len(linea) == 1
    for n in range(6):
        assert "P{0}={1}".format(n, LEDS_PANEL) in linea[0]
    assert "P6=" not in linea[0]
    assert tira.mostrados == [[0xC80000] * (6 * LEDS_PANEL)]


def test_dos_paneles_el_0_es_rojo_y_el_1_verde(servidor_con_tira, pausas):
    servidor, panel, tira = servidor_con_tira()  # 1 vertical x 2 horizontales

    servidor.testPanels(panel)

    assert pausas == [2, 2]
    assert tira.mostrados[0] == [ROJO] * LEDS_PANEL + [0] * LEDS_PANEL
    assert tira.mostrados[1] == [0] * LEDS_PANEL + [VERDE] * LEDS_PANEL


def test_dos_paneles_el_log_del_frame_0_lista_solo_p0_y_p1(servidor_con_tira, caplog):
    servidor, panel, _ = servidor_con_tira()
    frame = Image.new("RGB", (panel.ancho_total, panel.altura_total), (200, 0, 0))
    animacion = SimpleNamespace(frames=[frame], frame_durations=[250])

    with caplog.at_level(logging.INFO):
        servidor.startAnimation(animacion, panel)

    linea = [r.getMessage() for r in caplog.records if "LEDs encendidos por panel" in r.getMessage()]
    assert len(linea) == 1
    assert "P0={0}".format(LEDS_PANEL) in linea[0]
    assert "P1={0}".format(LEDS_PANEL) in linea[0]
    assert "P2=" not in linea[0]
