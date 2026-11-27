# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-11-27 06:17 +01:00
# Función: caracterización C-2 (generación de frames de una pancarta PNG).
"""Caracterización C-2 (T-10): generación de frames de una pancarta PNG.

Congelado por sha256 (DT-10): no se amplía ni se edita en tareas posteriores.
"""
import pytest
from PIL import Image


def _png(ruta, ancho, alto=18):
    Image.new("RGB", (ancho, alto), (10, 20, 30)).save(ruta)
    return str(ruta)


def test_C2_pancarta_408x18_con_panel_de_48_da_73_frames_de_48x18_y_250_ms(tmp_path):
    from Animation import Animation

    animacion = Animation(_png(tmp_path / "p.png", 408), 18, 48, 0.25)

    assert len(animacion.frames) == 73
    assert {f.size for f in animacion.frames} == {(48, 18)}
    assert animacion.frame_durations == [250] * 73
    assert animacion.is_animated is False


@pytest.mark.parametrize("ancho_imagen, frames, tamano", [
    (48, 1, (48, 18)),    # justo el ancho del panel
    (52, 1, (48, 18)),    # el siguiente frame (x=5) se saldría: 53 > 52
    (53, 2, (48, 18)),    # justo el segundo frame
    (30, 1, (30, 18)),    # imagen menor que el panel: se usa el ancho de la imagen
])
def test_C2_numero_de_frames_en_los_limites(tmp_path, ancho_imagen, frames, tamano):
    from Animation import Animation

    animacion = Animation(_png(tmp_path / "p.png", ancho_imagen), 18, 48, 0.25)

    assert len(animacion.frames) == frames
    assert {f.size for f in animacion.frames} == {tamano}
