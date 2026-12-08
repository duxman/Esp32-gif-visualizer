# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas unitarias de T-23 (RF-9): una vuelta sin reproducir ningún archivo registra 1 ERROR y espera 10 s.
"""Pruebas de T-23 (DA-5, DA-13, RN-5, DEF-2): espera cuando una vuelta no reproduce nada.

Esperado (ficha de T-23): con directorio vacío, inexistente o con todos los archivos
rotos, cada vuelta deja 1 ERROR que nombra el directorio y si existe, y llama a
`time.sleep(10)` (doblado por el módulo `time`, DA-13); tras la espera se repite la
misma lista, sin volver a buscar; una vuelta que reproduce algo no espera; un archivo
cuyas repeticiones aplicables son <= 0 no cuenta como reproducido y el ERROR incluye
los dos valores (`repeticiones` y `repeticiones_gif`).

Contra el bucle infinito: la lista de archivos es una `ListaCorta` que corta con
KeyboardInterrupt (que `start` ya captura) al iniciar la vuelta número `vueltas + 1`,
y `time.sleep` queda doblado, así que nada espera de verdad ni gira sin fin.
"""
import logging
import re
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image


class ListaCorta(list):
    """Lista que corta el bucle infinito al empezar la vuelta `vueltas + 1`."""

    def __init__(self, elementos, vueltas):
        super().__init__(elementos)
        self.vueltas = vueltas
        self.iniciadas = 0

    def __iter__(self):
        self.iniciadas += 1
        if self.iniciadas > self.vueltas:
            raise KeyboardInterrupt()
        return super().__iter__()


class ServidorDoble:
    """Registra lo entregado a la tira y corta tras `corta_en` entregas."""

    def __init__(self, corta_en=10 ** 6):
        self.entregas = []
        self.corta_en = corta_en

    def _entregar(self, animation, panel):
        self.entregas.append(animation.imagen_file)
        if len(self.entregas) >= self.corta_en:
            raise KeyboardInterrupt()

    def startAnimationTest(self, animation, panel):
        self._entregar(animation, panel)

    def startAnimation(self, animation, panel):
        self._entregar(animation, panel)

    def testPanels(self, panel):
        pass


@pytest.fixture
def esperas(monkeypatch):
    """Dobla `time.sleep` a través del módulo `time` (contrato DA-13) y anota los segundos."""
    registro = []
    monkeypatch.setattr(time, "sleep", lambda segundos: registro.append(segundos))
    return registro


def _principal(ficheros, servidor, vueltas, directorio, repeticiones=1, repeticiones_gif=1):
    from LedMatrixAnimation import MainClass

    principal = object.__new__(MainClass)
    principal.config = SimpleNamespace(
        debug=1, repeticiones=repeticiones, repeticiones_gif=repeticiones_gif,
        velocidad=0.25, directorio=str(directorio),
    )
    principal.panel = SimpleNamespace(altura_total=18, ancho_total=48)
    principal.animation_server = servidor
    principal.ficheros = ListaCorta([str(f) for f in ficheros], vueltas)
    busquedas = []
    principal.buscarFicheros = lambda: busquedas.append(1)
    principal.busquedas = busquedas
    return principal


def _png_valido(ruta):
    Image.new("RGB", (30, 10), (10, 20, 30)).save(ruta)
    return ruta


def _gif_animado(ruta, frames=4):
    colores = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
    imagenes = []
    for i in range(frames):
        imagen = Image.new("RGB", (30, 10), colores[i % 4])
        for x in range(0, 30, 2):
            imagen.putpixel((x, i % 10), colores[(i + 1) % 4])
        imagenes.append(imagen)
    imagenes[0].save(ruta, save_all=True, append_images=imagenes[1:], duration=50, loop=0)
    return ruta


def _png_corrupto(ruta):
    ruta.write_bytes(b"\x89PNG\r\n\x1a\n" + b"esto no es un png valido" * 5)
    return ruta


def _sin_ruta(aviso, directorio):
    """Mensaje del aviso sin la ruta del directorio: tmp_path lleva el nombre de la prueba
    (y con él dígitos como 0, 3 o -1), así que sin quitarla el valor buscado aparecería siempre."""
    return aviso.getMessage().replace(str(directorio), "")


def _contiene_numero(mensaje, valor):
    """El número aparece como número propio: `0` no vale dentro de `10`, ni `3` dentro de `30`."""
    return re.search(r"(?<![\w.-])" + re.escape(str(valor)) + r"(?![\w.])", mensaje) is not None


def _avisos(caplog):
    """Líneas ERROR de la vuelta vacía: las que no son la traza de un archivo roto."""
    return [r for r in caplog.records if r.levelno >= logging.ERROR and r.exc_info is None]


# --- Directorio vacío, inexistente o con todo roto -------------------------------

def test_directorio_vacio_deja_un_error_por_vuelta_con_el_directorio_y_espera_10_s(tmp_path, caplog, esperas):
    principal = _principal([], ServidorDoble(), vueltas=3, directorio=tmp_path)

    with caplog.at_level(logging.INFO):
        principal.start()

    # 3 vueltas completas = 3 ERROR y 3 esperas de 10 s
    assert esperas == [10, 10, 10]
    avisos = _avisos(caplog)
    assert len(avisos) == 3
    assert all(str(tmp_path) in a.getMessage() for a in avisos)


def test_directorio_inexistente_dice_que_no_existe_y_se_distingue_del_vacio(tmp_path, caplog, esperas):
    inexistente = tmp_path / "no_existe"
    vacio = tmp_path / "vacio"
    vacio.mkdir()

    with caplog.at_level(logging.INFO):
        _principal([], ServidorDoble(), vueltas=2, directorio=inexistente).start()
        mensajes_inexistente = [a.getMessage() for a in _avisos(caplog)]
        caplog.clear()
        _principal([], ServidorDoble(), vueltas=2, directorio=vacio).start()
        mensajes_vacio = [a.getMessage() for a in _avisos(caplog)]

    assert esperas == [10, 10, 10, 10]
    assert len(mensajes_inexistente) == 2 and len(mensajes_vacio) == 2
    assert all(str(inexistente) in m for m in mensajes_inexistente)
    assert all(str(vacio) in m for m in mensajes_vacio)
    # «si existe»: el mensaje dice cosas distintas según el directorio exista o no
    assert mensajes_inexistente[0].replace(str(inexistente), "") != mensajes_vacio[0].replace(str(vacio), "")


def test_todos_los_archivos_rotos_cuenta_como_vuelta_sin_reproducir(tmp_path, caplog, esperas):
    rotos = [_png_corrupto(tmp_path / "a.png"), _png_corrupto(tmp_path / "b.png")]
    principal = _principal(rotos, ServidorDoble(), vueltas=2, directorio=tmp_path)

    with caplog.at_level(logging.INFO):
        principal.start()

    assert esperas == [10, 10]
    avisos = _avisos(caplog)
    assert len(avisos) == 2 and all(str(tmp_path) in a.getMessage() for a in avisos)
    # además, la traza de cada roto en cada vuelta (T-22): 2 rotos x 2 vueltas
    assert len([r for r in caplog.records if r.levelno >= logging.ERROR and r.exc_info]) == 4


def test_tras_la_espera_se_repite_la_misma_lista_sin_volver_a_buscar(tmp_path, caplog, esperas):
    roto = _png_corrupto(tmp_path / "roto.png")
    principal = _principal([roto], ServidorDoble(), vueltas=3, directorio=tmp_path)

    with caplog.at_level(logging.INFO):
        principal.start()

    assert esperas == [10, 10, 10]
    assert principal.busquedas == []
    assert principal.ficheros == [str(roto)]
    assert len([r for r in caplog.records if r.exc_info]) == 3  # el mismo archivo se reintenta cada vuelta


# --- Una vuelta que reproduce algo no espera ---------------------------------------

def test_vuelta_que_reproduce_un_archivo_no_espera_ni_deja_error_de_vuelta_vacia(tmp_path, caplog, esperas):
    roto = _png_corrupto(tmp_path / "roto.png")
    ok = _png_valido(tmp_path / "ok.png")
    servidor = ServidorDoble(corta_en=3)

    with caplog.at_level(logging.INFO):
        _principal([roto, ok], servidor, vueltas=10, directorio=tmp_path).start()

    assert len(servidor.entregas) == 3
    assert esperas == []
    assert _avisos(caplog) == []


# --- Repeticiones aplicables <= 0 (criterio 4, DEF-2) -------------------------------

@pytest.mark.parametrize("repeticiones", [0, -1])
def test_validos_con_repeticiones_a_cero_o_negativas_no_cuentan_y_el_error_incluye_los_valores(tmp_path, caplog, esperas, repeticiones):
    ficheros = [_png_valido(tmp_path / "a.png"), _gif_animado(tmp_path / "b.gif")]
    servidor = ServidorDoble()
    principal = _principal(ficheros, servidor, vueltas=2, directorio=tmp_path,
                           repeticiones=repeticiones, repeticiones_gif=repeticiones)

    with caplog.at_level(logging.INFO):
        principal.start()

    assert servidor.entregas == []
    assert esperas == [10, 10]
    avisos = _avisos(caplog)
    assert len(avisos) == 2
    assert all(_contiene_numero(_sin_ruta(a, tmp_path), repeticiones) for a in avisos)


def test_solo_png_con_repeticiones_0_y_repeticiones_gif_3_espera_y_cita_ambos_valores(tmp_path, caplog, esperas):
    ficheros = [_png_valido(tmp_path / "a.png"), _png_valido(tmp_path / "b.png")]
    servidor = ServidorDoble()
    principal = _principal(ficheros, servidor, vueltas=2, directorio=tmp_path, repeticiones=0, repeticiones_gif=3)

    with caplog.at_level(logging.INFO):
        principal.start()

    assert servidor.entregas == []
    assert esperas == [10, 10]
    avisos = _avisos(caplog)
    assert len(avisos) == 2
    for aviso in avisos:
        mensaje = _sin_ruta(aviso, tmp_path)
        assert _contiene_numero(mensaje, 0) and _contiene_numero(mensaje, 3)


def test_con_repeticiones_0_y_gif_3_un_gif_animado_valido_reproduce_y_no_espera(tmp_path, caplog, esperas):
    png = _png_valido(tmp_path / "a.png")
    gif = _gif_animado(tmp_path / "b.gif")
    servidor = ServidorDoble(corta_en=3)
    principal = _principal([png, gif], servidor, vueltas=5, directorio=tmp_path, repeticiones=0, repeticiones_gif=3)

    with caplog.at_level(logging.INFO):
        principal.start()

    # el PNG (0 repeticiones) no se entrega; el GIF, 3 veces en una sola vuelta
    assert servidor.entregas == [str(gif)] * 3
    assert esperas == []
    assert _avisos(caplog) == []


# --- Estructura (contrato DA-13) -----------------------------------------------------

def test_los_10_segundos_son_una_constante_con_nombre_y_sleep_va_por_el_modulo_time():
    import ast

    ruta = Path(__file__).resolve().parents[1] / "panel" / "LedMatrixAnimation.py"
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    llamadas = [
        n for n in ast.walk(arbol)
        if isinstance(n, ast.Call) and ast.unparse(n.func) == "time.sleep"
    ]
    assert len(llamadas) == 1
    argumento = llamadas[0].args[0]
    # constante con nombre, no el literal 10 suelto en la llamada
    assert isinstance(argumento, (ast.Name, ast.Attribute)), "time.sleep debe recibir una constante con nombre"
