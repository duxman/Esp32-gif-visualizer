# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-11-27 06:17 +01:00
# Función: caracterización del modo DEBUG = 1 en PC (una ventana por frame escalada x10, sin prueba de paneles).
"""Caracterización T-13 (RF-18): modo DEBUG = 1 en PC.

Con DEBUG = 1 cada frame se muestra en una ventana escalada x10 (Image.show
sustituido: no se abre ninguna ventana) y no se ejecuta la prueba de paneles.
Congelado por sha256 (DT-10): no se amplía ni se edita en tareas posteriores.
"""
from types import SimpleNamespace

import pytest
from PIL import Image


def _pancarta(ruta, ancho=108):
    Image.new("RGB", (ancho, 18), (10, 20, 30)).save(ruta)
    return str(ruta)


def test_startAnimationTest_muestra_una_ventana_por_frame_escalada_x10(servidor_con_tira, ventanas, pausas, tmp_path):
    from Animation import Animation

    servidor, panel, _ = servidor_con_tira()
    animacion = Animation(_pancarta(tmp_path / "p.png"), 18, 48, 0.25)  # 108 de ancho: 13 frames
    assert len(animacion.frames) == 13

    servidor.startAnimationTest(animacion, panel)

    assert ventanas == [((480, 180), "Frame {0}/13".format(i)) for i in range(1, 14)]
    assert pausas == [0.25] * 13


def test_con_debug_1_el_bucle_usa_startAnimationTest_y_no_prueba_los_paneles(monkeypatch, ventanas, pausas, tmp_path):
    import LedMatrixAnimation as modulo

    _pancarta(tmp_path / "p.png")
    config = SimpleNamespace(
        ancho=24, alto=18, primer_led="LEFT", panel_ver=1, panel_hor=2, posicion_vertical="BOTTOM",
        velocidad=0.25, directorio=str(tmp_path), repeticiones=2, repeticiones_gif=3, debug=1)
    principal = modulo.MainClass(config)
    llamadas = {"testPanels": 0, "startAnimation": 0}
    monkeypatch.setattr(principal.animation_server, "testPanels",
                        lambda panel: llamadas.__setitem__("testPanels", llamadas["testPanels"] + 1))
    monkeypatch.setattr(principal.animation_server, "startAnimation",
                        lambda animacion, panel: llamadas.__setitem__("startAnimation", llamadas["startAnimation"] + 1))

    class FinDelBucle(Exception):
        pass

    def mostrar_o_cortar(self, *args, **kwargs):
        if len(ventanas) == 26:  # dos repeticiones de 13 frames; el bucle vuelve a empezar
            raise FinDelBucle()
        ventanas.append((self.size, kwargs.get("title")))

    monkeypatch.setattr(Image.Image, "show", mostrar_o_cortar)

    with pytest.raises(FinDelBucle):
        principal.start()

    assert len(ventanas) == 26
    assert {tam for tam, _ in ventanas} == {(480, 180)}
    assert llamadas == {"testPanels": 0, "startAnimation": 0}
