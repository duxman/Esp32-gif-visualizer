# -*- coding: utf-8 -*-
# Versión: 1.0.1
# Última modificación: 2026-12-06 13:12 +01:00
# Función: huellas de las doce pancartas (modo, frames, duración y LED por frame) como referencia de no regresión.
"""Caracterización T-12: huellas de las doce pancartas (banner1.png a banner12.png).

Referencia «antes» de RF-10 (T-17). Para cada pancarta, con el panel real de
24x18 x 2 (LEFT, BOTTOM) y velocidad 0,25, se reproduce en la tira simulada y se
huella lo que llega a cada uno de los 864 LED en cada frame (valor de colourTuple,
o 0 si no se pinta): sha256 de la concatenación de los frames como 864 enteros
de 32 bits little-endian.

Frames y duración (250 ms = 0,25 s x 1000) coinciden con las líneas «Generados N
frames» del log archivado archivo/raspberry-panel/animation_panel.log, sesiones
con ancho total 48 (un solo valor por pancarta). Si una huella cambia, se para y
se pregunta al usuario (RN-4). Congelado por sha256 (DT-10).
"""
import hashlib
import struct

import pytest
from PIL import Image

from conftest import FICHEROS

# n -> (modo PIL del archivo, frames, sha256 de la reproducción)
PANCARTAS = {
    1: ("RGB", 73, "2568620e04d1288a93f5c5560d0e06eb288c71092cc7bc9b84ed0dd2de0f35a9"),
    2: ("RGB", 45, "19889a72134cc2fa28ec1fbde3b136f710cac4d727df870cc6d7498755ec98a2"),
    3: ("RGB", 56, "e9e3abbfc3512cb113f0d9865bd0aee4d456c30b098dcfc1af38570783afceb9"),
    4: ("RGB", 67, "83a697532799355891616d469719eea19ab1b14db1aa3e031526e934dac1fe57"),
    5: ("RGB", 52, "a0ffb14546c21677832539f5c813eb93fc331c384f34210ee24592122774e7f3"),
    6: ("RGBA", 113, "4d563afb87705efcdcc44f99220a917b0c0e3df461c623ce5f84ae909bc40d09"),
    7: ("RGB", 73, "1e75e1aa64e6cf50f5a9aa02a38e1fbb8bd85146454af6b4750074f51fce68f8"),
    8: ("RGB", 113, "9a82dc34020d965af91f81c05f192494ca7e692d20873face1121138099a08ec"),
    9: ("RGB", 113, "40bee8d360c3fb4ab46cee03431df592d6950d7d2c013897fa26b12d43e5bfc5"),
    10: ("RGB", 113, "aebd944f953f5280bd5e37bf7cb00838ac613f609489844a91ead73155851aa3"),
    11: ("RGB", 73, "5ceda35c79d9323621820b914f372c893143e0f505df06f0c971f0ee7034eb5e"),
    12: ("RGB", 151, "ba8021960f6c6a319c80356135fd686c809f96aba34abc406d76cf0ee814bd05"),
}


@pytest.mark.parametrize("n", sorted(PANCARTAS))
def test_pancarta_banner_n_mantiene_modo_frames_duracion_y_huella(n, servidor_con_tira, pausas):
    from Animation import Animation

    modo, frames, huella = PANCARTAS[n]
    ruta = str(FICHEROS / "BANNERS" / "banner{0}.png".format(n))
    with Image.open(ruta) as original:
        assert original.mode == modo

    servidor, panel, tira = servidor_con_tira()
    animacion = Animation(ruta, panel.altura_total, panel.ancho_total, 0.25)
    assert len(animacion.frames) == frames
    assert set(animacion.frame_durations) == {250}

    servidor.startAnimation(animacion, panel)

    assert len(tira.mostrados) == frames
    assert pausas == [0.25] * frames
    sha = hashlib.sha256()
    for leds in tira.mostrados:
        sha.update(struct.pack("<864I", *leds))
    assert sha.hexdigest() == huella
