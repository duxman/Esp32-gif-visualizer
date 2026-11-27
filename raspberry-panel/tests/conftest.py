# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-11-27 06:17 +01:00
# Función: fixtures comunes (tira NeoPixel simulada, pausas, servidor y ventanas) de las pruebas de caracterización del panel.
"""Fixtures comunes de las pruebas de caracterización del panel (sin hardware).

Congelado junto a los test_caracterizacion_*.py (DT-10): si una tarea posterior
necesita fixtures nuevas, van en archivos propios, no aquí.

Contrato con el código del panel (DA-13): el atributo HARDWARE_AVAILABLE de
AnimationServer, el atributo LedStrip (con fill, __setitem__ y show) y el uso de
time.sleep a través del módulo time.
"""
import sys
from pathlib import Path

import pytest
from PIL import Image

RAIZ_PANEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_PANEL / "panel"))

FICHEROS = RAIZ_PANEL / "ficheros"


class TiraSimulada:
    """Doble de una tira NeoPixel: guarda el valor de cada LED y una copia por show()."""

    def __init__(self, total):
        self.pixeles = [0] * total
        self.mostrados = []

    def fill(self, color):
        assert color == (0, 0, 0), "solo se usa para apagar"
        self.pixeles = [0] * len(self.pixeles)

    def __setitem__(self, indice, valor):
        self.pixeles[indice] = valor

    def show(self):
        self.mostrados.append(list(self.pixeles))


@pytest.fixture
def pausas(monkeypatch):
    """Sustituye time.sleep del servidor y registra los segundos pedidos."""
    import AnimationServer as modulo

    registro = []
    monkeypatch.setattr(modulo.time, "sleep", registro.append)
    return registro


@pytest.fixture
def servidor_con_tira(monkeypatch, pausas):
    """Fábrica (ancho, alto, primer_led, pos_vertical, paneles_ver, paneles_hor) -> (servidor, panel, tira)."""
    import AnimationServer as modulo
    from Panel import Panel

    def crear(ancho=24, alto=18, primer_led="LEFT", pos_vertical="BOTTOM", pan_ver=1, pan_hor=2):
        monkeypatch.setattr(modulo, "HARDWARE_AVAILABLE", False)
        panel = Panel(ancho, alto, primer_led, pan_ver, pan_hor, pos_vertical)
        panel.calculateMatrix()
        servidor = modulo.AnimationServer(panel, 0.25)
        tira = TiraSimulada(panel.total_leds)
        servidor.LedStrip = tira
        monkeypatch.setattr(modulo, "HARDWARE_AVAILABLE", True)
        return servidor, panel, tira

    return crear


@pytest.fixture
def ventanas(monkeypatch):
    """Sustituye Image.show y registra (tamaño de la imagen mostrada, título) sin abrir ventanas."""
    registro = []

    def mostrar(self, *args, **kwargs):
        registro.append((self.size, kwargs.get("title", args[0] if args else None)))

    monkeypatch.setattr(Image.Image, "show", mostrar)
    return registro
