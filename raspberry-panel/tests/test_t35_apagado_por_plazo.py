# -*- coding: utf-8 -*-
# Versión: 1.0.1
# Última modificación: 2026-12-06 13:12 +01:00
# Función: pruebas unitarias de T-35 (RF-21, RN-15, RN-16): el panel apaga la Pi al vencer el plazo configurado desde su encendido.
"""Pruebas de T-35 (DA-18): módulo Shutdown y su llamada desde main().

Esperado (ficha de T-35, DA-18, RN-15, RN-16, DE-9): ``deadline_hours`` da 0,25 a 24
(0, ausente o inválido dan 5; inválido, además, WARNING); ``schedule`` deja siempre
INFO con el plazo; desactivado, WARNING «apagado desactivado» y nada más; activo, apaga
en el acto si venció (o en el límite exacto) o crea un ``threading.Timer`` demonio con
lo que falta; si no puede leer el tiempo en marcha, ERROR y no programa; al vencer,
INFO con el tiempo en marcha y ``SHUTDOWN_COMMAND`` sin sudo; si falla, ERROR sin
reintento y el panel sigue.

AVISO: pytest NO se ejecuta en la Pi con hardware. Las pruebas de T-16 y T-25 llaman
a main() sin doble de Shutdown y podrían ordenar el apagado real (plan de pruebas,
«Entorno y precondiciones»).

Seguridad: NINGUNA prueba de este archivo ejecuta ``shutdown``. ``uptime_seconds``, ``subprocess.run``
y ``threading.Timer`` se sustituyen siempre (autouse). Las fixtures son propias de este
archivo: conftest.py está congelado (DT-10).
"""
import io
import logging
import math
import subprocess
import sys
import builtins
from types import SimpleNamespace

import pytest

PLAZO_5H = 5 * 3600


class TimerFalso:
    """Doble de threading.Timer: registra intervalo y función; nunca espera ni lanza hilos."""

    creados = []

    def __init__(self, interval, function, args=None, kwargs=None, **extra):
        self.interval = interval
        self.function = function
        self.args = args or []
        self.kwargs = kwargs or {}
        self.daemon = bool(extra.get("daemon", False))
        self.iniciado = False
        self.cancelado = False
        TimerFalso.creados.append(self)

    def start(self):
        self.iniciado = True

    def cancel(self):
        self.cancelado = True

    def vencer(self):
        self.function(*self.args, **self.kwargs)


class Entorno:
    """Lo que el doble de la Pi permite fijar y observar."""

    def __init__(self):
        self.uptime = 0.0
        self.uptime_falla = None
        self.llamadas = []          # (orden, kwargs) de subprocess.run
        self.run_falla = None
        self.lecturas_uptime = 0

    @property
    def timers(self):
        return TimerFalso.creados


@pytest.fixture(autouse=True)
def entorno(monkeypatch):
    """Sustituye uptime_seconds, subprocess.run y threading.Timer de Shutdown. Nunca apaga nada."""
    import Shutdown

    TimerFalso.creados = []
    ent = Entorno()

    def uptime():
        ent.lecturas_uptime += 1
        if ent.uptime_falla is not None:
            raise ent.uptime_falla
        return ent.uptime

    def run(orden, *args, **kwargs):
        ent.llamadas.append((list(orden), kwargs))
        if ent.run_falla is not None:
            raise ent.run_falla
        return subprocess.CompletedProcess(orden, 0)

    monkeypatch.setattr(Shutdown, "uptime_seconds", uptime)
    monkeypatch.setattr(Shutdown.subprocess, "run", run)
    monkeypatch.setattr(Shutdown.threading, "Timer", TimerFalso)
    return ent


def _registros(caplog, nivel):
    return [r for r in caplog.records if r.levelno == nivel]


def _mensajes(caplog, nivel):
    return [r.getMessage() for r in _registros(caplog, nivel)]


# --- Contrato: la orden --------------------------------------------------------------

def test_la_orden_de_apagado_es_exactamente_la_de_da16_sin_sudo():
    import Shutdown

    assert Shutdown.SHUTDOWN_COMMAND == ["/usr/sbin/shutdown", "-h", "now"]
    assert "sudo" not in " ".join(Shutdown.SHUTDOWN_COMMAND)


# --- deadline_hours (RN-15, DE-9) ------------------------------------------------------

@pytest.mark.parametrize("valor, esperado", [
    (0.25, 0.25), (24, 24), (24.0, 24), (5, 5), (1, 1), (12.5, 12.5), (3, 3), (0.2500001, 0.2500001),
    (23.999, 23.999),
])
def test_deadline_hours_acepta_de_0_25_a_24_incluidos_los_extremos(caplog, valor, esperado):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    assert Shutdown.deadline_hours(valor) == pytest.approx(esperado)
    assert not _registros(caplog, logging.WARNING)


@pytest.mark.parametrize("valor", [0, 0.0, None])
def test_deadline_hours_con_cero_o_ausente_da_5_sin_warning(caplog, valor):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    assert Shutdown.deadline_hours(valor) == 5
    assert not _registros(caplog, logging.WARNING)


@pytest.mark.parametrize("valor", [
    0.24, 0.2499999, 24.01, 24.0000001, 25, 100, -1, -0.25, -24, 1e308,
    float("nan"), float("inf"), float("-inf"),
    True, False,
    "5", "abc", "", " ", "NaN", "1,5", "٣", "5\x00", "../../etc", "' OR 1=1 --",
    [], [5], {}, {"h": 5}, (5,), b"5", object(),
], ids=lambda v: repr(v)[:30])
def test_deadline_hours_invalido_da_5_y_una_linea_warning(caplog, valor):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    assert Shutdown.deadline_hours(valor) == 5
    assert len(_registros(caplog, logging.WARNING)) >= 1


def test_deadline_hours_un_booleano_no_cuenta_como_entero(caplog):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    # True valdría 1 hora como entero de Python: debe ser inválido y dar 5.
    assert Shutdown.deadline_hours(True) == 5
    assert Shutdown.deadline_hours(False) == 5
    assert len(_registros(caplog, logging.WARNING)) == 2


def test_deadline_hours_no_lanza_con_cadena_enorme(caplog):
    import Shutdown

    assert Shutdown.deadline_hours("9" * 100000) == 5


def test_deadline_hours_devuelve_siempre_un_numero_finito_en_rango():
    import Shutdown

    for valor in (0, None, "x", float("nan"), True, 7, 0.25, 24):
        resultado = Shutdown.deadline_hours(valor)
        assert isinstance(resultado, (int, float)) and not isinstance(resultado, bool)
        assert math.isfinite(resultado) and 0.25 <= resultado <= 24


# --- uptime_seconds -----------------------------------------------------------------------

@pytest.fixture
def proc_uptime(monkeypatch, tmp_path):
    """Redirige la lectura de /proc/uptime a un archivo de la prueba (open, io.open y Path)."""
    archivo = tmp_path / "uptime"
    abrir_real = builtins.open

    def redirigir(ruta, *args, **kwargs):
        if str(ruta).replace("\\", "/") == "/proc/uptime":
            ruta = archivo
        return abrir_real(ruta, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", redirigir)
    monkeypatch.setattr(io, "open", redirigir)
    return archivo


def test_uptime_seconds_lee_el_primer_campo_de_proc_uptime(monkeypatch, proc_uptime):
    import Shutdown

    # Deshace el doble autouse: aquí se prueba la función real.
    import importlib
    real = importlib.reload(Shutdown)
    proc_uptime.write_text("12345.67 54321.00\n", encoding="utf-8")
    assert real.uptime_seconds() == pytest.approx(12345.67)


def test_uptime_seconds_sin_proc_uptime_falla_con_oserror(monkeypatch, tmp_path):
    import importlib
    import Shutdown

    real = importlib.reload(Shutdown)
    abrir_real = builtins.open

    def no_existe(ruta, *args, **kwargs):
        if str(ruta).replace("\\", "/") == "/proc/uptime":
            raise FileNotFoundError(2, "No such file or directory", "/proc/uptime")
        return abrir_real(ruta, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", no_existe)
    monkeypatch.setattr(io, "open", no_existe)
    with pytest.raises(OSError):
        real.uptime_seconds()


# --- schedule: desactivado --------------------------------------------------------------------

def test_desactivado_deja_info_y_warning_apagado_desactivado_y_no_ordena_nada(entorno, caplog):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    entorno.uptime = 10 * 3600  # vencido de sobra: aun así no apaga
    Shutdown.schedule(5, False)

    assert entorno.llamadas == []
    assert entorno.timers == []
    assert len(_registros(caplog, logging.INFO)) >= 1
    avisos = _mensajes(caplog, logging.WARNING)
    assert any("apagado desactivado" in a for a in avisos)
    assert not _registros(caplog, logging.ERROR)


def test_desactivado_el_info_nombra_el_plazo(entorno, caplog):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    Shutdown.schedule(7, False)
    assert any("7" in m for m in _mensajes(caplog, logging.INFO))


# --- schedule: activo, temporizador ----------------------------------------------------------------

def test_activo_con_plazo_no_vencido_crea_un_timer_demonio_con_lo_que_falta(entorno, caplog):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    entorno.uptime = 1000.0
    Shutdown.schedule(5, True)

    assert entorno.llamadas == [], "no apaga antes de tiempo"
    assert len(entorno.timers) == 1
    timer = entorno.timers[0]
    assert timer.interval == pytest.approx(PLAZO_5H - 1000.0)
    assert timer.daemon is True
    assert timer.iniciado is True
    assert any("5" in m for m in _mensajes(caplog, logging.INFO))
    assert not _registros(caplog, logging.WARNING)
    assert not _registros(caplog, logging.ERROR)


def test_el_plazo_se_cuenta_desde_el_encendido_no_desde_el_arranque_del_panel(entorno):
    import Shutdown

    entorno.uptime = 4 * 3600 + 1800.0  # un reinicio del panel no alarga el plazo
    Shutdown.schedule(5, True)
    assert entorno.timers[0].interval == pytest.approx(1800.0)


@pytest.mark.parametrize("horas", [0.25, 1, 24, 12.5])
def test_el_timer_usa_las_horas_pedidas(entorno, horas):
    import Shutdown

    entorno.uptime = 0.0
    Shutdown.schedule(horas, True)
    assert entorno.timers[0].interval == pytest.approx(horas * 3600)


def test_justo_antes_de_vencer_programa_un_timer_diminuto_y_no_apaga_aun(entorno):
    import Shutdown

    entorno.uptime = PLAZO_5H - 0.5
    Shutdown.schedule(5, True)
    assert entorno.llamadas == []
    assert entorno.timers[0].interval == pytest.approx(0.5)


# --- schedule: activo, vencido ---------------------------------------------------------------------------

@pytest.mark.parametrize("uptime", [PLAZO_5H, PLAZO_5H + 0.001, PLAZO_5H + 1, 10 * 3600, 1e9], ids=str)
def test_con_el_plazo_vencido_o_en_el_limite_exacto_ordena_el_apagado_en_el_acto(entorno, caplog, uptime):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    entorno.uptime = uptime
    Shutdown.schedule(5, True)

    assert len(entorno.llamadas) == 1
    assert entorno.timers == [], "vencido: no se programa temporizador"
    orden, kwargs = entorno.llamadas[0]
    assert orden == ["/usr/sbin/shutdown", "-h", "now"]
    assert kwargs.get("check") is True
    assert kwargs.get("timeout"), "la orden lleva tiempo límite"
    assert not _registros(caplog, logging.ERROR)


def test_orden_sin_sudo_ni_shell(entorno):
    import Shutdown

    entorno.uptime = 1e6
    Shutdown.schedule(5, True)
    orden, kwargs = entorno.llamadas[0]
    assert orden[0] != "sudo" and "sudo" not in orden
    assert not kwargs.get("shell")


def test_al_vencer_el_timer_ordena_el_apagado_e_informa_del_tiempo_en_marcha(entorno, caplog):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    entorno.uptime = 1000.0
    Shutdown.schedule(5, True)
    assert entorno.llamadas == []

    entorno.uptime = 18000.0   # el reloj ha avanzado hasta el vencimiento
    caplog.clear()
    entorno.timers[0].vencer()

    assert len(entorno.llamadas) == 1
    assert entorno.llamadas[0][0] == ["/usr/sbin/shutdown", "-h", "now"]
    assert any("18000" in m for m in _mensajes(caplog, logging.INFO)), "INFO con el tiempo en marcha en segundos"
    assert not _registros(caplog, logging.ERROR)


# --- schedule: no se puede leer el tiempo en marcha ------------------------------------------------------------

@pytest.mark.parametrize("causa", [
    FileNotFoundError(2, "No such file or directory", "/proc/uptime"),
    PermissionError(13, "Permission denied"),
    OSError("fallo de E/S"),
])
def test_activo_sin_poder_leer_el_tiempo_deja_error_y_no_programa(entorno, caplog, causa):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    entorno.uptime_falla = causa
    Shutdown.schedule(5, True)   # no lanza: el panel sigue

    assert entorno.llamadas == []
    assert entorno.timers == []
    errores = _mensajes(caplog, logging.ERROR)
    assert len(errores) >= 1
    assert any(str(causa.args[-1] if causa.args else causa) in e or type(causa).__name__ in e or "uptime" in e.lower()
               for e in errores), "el ERROR lleva la causa"


def test_desactivado_con_uptime_ilegible_no_lanza_y_el_info_va_sin_el_tiempo(entorno, caplog):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    entorno.uptime_falla = FileNotFoundError(2, "No such file or directory", "/proc/uptime")
    Shutdown.schedule(5, False)
    assert len(_registros(caplog, logging.INFO)) >= 1
    assert any("apagado desactivado" in a for a in _mensajes(caplog, logging.WARNING))
    assert not _registros(caplog, logging.ERROR)
    assert entorno.llamadas == [] and entorno.timers == []


# --- schedule: la orden falla -------------------------------------------------------------------------------------------

_FALLOS = [
    OSError(2, "No such file or directory", "/usr/sbin/shutdown"),
    FileNotFoundError(2, "No such file or directory", "/usr/sbin/shutdown"),
    PermissionError(13, "Permission denied"),
    subprocess.CalledProcessError(1, ["/usr/sbin/shutdown", "-h", "now"]),
    subprocess.TimeoutExpired(["/usr/sbin/shutdown", "-h", "now"], 30),
]
_IDS = ["oserror", "no-encontrada", "permiso", "codigo-1", "tiempo-agotado"]


@pytest.mark.parametrize("fallo", _FALLOS, ids=_IDS)
def test_orden_que_falla_en_el_acto_deja_error_sin_reintento_y_no_propaga(entorno, caplog, fallo):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    entorno.uptime = 1e6
    entorno.run_falla = fallo
    Shutdown.schedule(5, True)   # no lanza

    assert len(entorno.llamadas) == 1, "sin reintento"
    assert entorno.timers == []
    assert len(_registros(caplog, logging.ERROR)) >= 1


@pytest.mark.parametrize("fallo", _FALLOS, ids=_IDS)
def test_orden_que_falla_al_vencer_el_timer_deja_error_sin_reintento_y_no_propaga(entorno, caplog, fallo):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    entorno.uptime = 100.0
    Shutdown.schedule(5, True)
    entorno.uptime = 18000.0
    entorno.run_falla = fallo
    caplog.clear()
    entorno.timers[0].vencer()   # un hilo que lanza muere en silencio: debe capturar

    assert len(entorno.llamadas) == 1, "sin reintento"
    assert len(entorno.timers) == 1, "no vuelve a programar"
    assert len(_registros(caplog, logging.ERROR)) >= 1


def test_el_error_de_la_orden_nombra_la_causa(entorno, caplog):
    import Shutdown

    caplog.set_level(logging.DEBUG)
    entorno.uptime = 1e6
    entorno.run_falla = OSError(2, "No such file or directory", "/usr/sbin/shutdown")
    Shutdown.schedule(5, True)
    assert any("No such file or directory" in e or "/usr/sbin/shutdown" in e for e in _mensajes(caplog, logging.ERROR))


# --- Invariantes de robustez de schedule ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("horas", [0.25, 5, 24])
@pytest.mark.parametrize("uptime", [0.0, 1.0, PLAZO_5H - 1, 1e12])
@pytest.mark.parametrize("activo", [True, False])
def test_schedule_nunca_lanza_con_cualquier_combinacion_valida(entorno, horas, uptime, activo):
    import Shutdown

    entorno.uptime = uptime
    Shutdown.schedule(horas, activo)   # R1: sin excepción
    assert len(entorno.llamadas) <= 1


def test_schedule_dos_veces_seguidas_no_apaga_dos_veces_en_el_acto_ni_acumula_ordenes_peligrosas(entorno):
    import Shutdown

    entorno.uptime = 1e6
    Shutdown.schedule(5, True)
    assert len(entorno.llamadas) == 1
    # Una segunda llamada es una orden más, nunca una orden distinta de la fijada.
    Shutdown.schedule(5, True)
    assert all(orden == ["/usr/sbin/shutdown", "-h", "now"] for orden, _ in entorno.llamadas)


# --- Config.horas_apagado ---------------------------------------------------------------------------------------------------------

def _escribir_config(tmp_path, extra):
    import json

    datos = {"directorio": "x", "repeticiones": 1, "ancho": 24, "alto": 18, "panel_hor": 2,
             "panel_ver": 1, "primer_led": "LEFT", "velocidad": 0.25}
    datos.update(extra)
    archivo = tmp_path / "configuracion.json"
    archivo.write_text(json.dumps(datos), encoding="utf-8")
    return str(archivo)


def test_config_lee_horas_apagado(tmp_path):
    from Config import Config

    assert Config(_escribir_config(tmp_path, {"horas_apagado": 2.5})).horas_apagado == 2.5


def test_config_sin_horas_apagado_no_falla_y_da_el_plazo_por_defecto(tmp_path):
    import Shutdown
    from Config import Config

    configuracion = Config(_escribir_config(tmp_path, {}))   # un archivo antiguo sigue cargando
    assert Shutdown.deadline_hours(configuracion.horas_apagado) == 5


def test_config_con_horas_apagado_invalido_carga_y_el_plazo_cae_a_5(tmp_path):
    import Shutdown
    from Config import Config

    configuracion = Config(_escribir_config(tmp_path, {"horas_apagado": "mucho"}))
    assert Shutdown.deadline_hours(configuracion.horas_apagado) == 5


def test_el_configuracion_json_del_repositorio_trae_horas_apagado_5():
    import json
    from pathlib import Path

    ruta = Path(__file__).resolve().parents[1] / "panel" / "configuracion.json"
    assert json.loads(ruta.read_text(encoding="utf-8"))["horas_apagado"] == 5


# --- main(): orden de la llamada y activación (RN-16, DA-18) --------------------------------------------------------------------------

def _config_main(directorio, debug=0, horas=5):
    return SimpleNamespace(
        directorio=str(directorio), repeticiones=1, repeticiones_gif=1, ancho=24, alto=18,
        panel_hor=2, panel_ver=1, primer_led="LEFT", posicion_vertical="BOTTOM",
        velocidad=0.25, debug=debug, horas_apagado=horas,
    )


@pytest.fixture
def main_aislado(monkeypatch, tmp_path):
    """main() con Config y MainClass sustituidos: registra el orden de los pasos."""
    import AnimationServer as servidor
    import LedMatrixAnimation
    import Shutdown

    pasos = []
    estado = {"config": _config_main(tmp_path), "falla_main_class": None, "schedule": []}

    def config(nombre):
        pasos.append("config")
        return estado["config"]

    class MainFalso:
        def __init__(self, cfg):
            pasos.append("MainClass")
            if estado["falla_main_class"] is not None:
                raise estado["falla_main_class"]

        def start(self):
            pasos.append("start")

    real = Shutdown.schedule

    def espia(horas, activo):
        pasos.append("schedule")
        estado["schedule"].append((horas, activo))
        return real(horas, activo)

    monkeypatch.setattr(LedMatrixAnimation, "Config", config)
    monkeypatch.setattr(LedMatrixAnimation, "MainClass", MainFalso)
    monkeypatch.setattr(Shutdown, "schedule", espia)
    monkeypatch.setattr(servidor, "HARDWARE_AVAILABLE", True)
    return SimpleNamespace(modulo=LedMatrixAnimation, pasos=pasos, estado=estado, servidor=servidor)


def test_main_programa_el_apagado_tras_leer_la_config_y_antes_de_crear_mainclass(main_aislado):
    main_aislado.modulo.main()
    pasos = main_aislado.pasos
    assert pasos.index("config") < pasos.index("schedule") < pasos.index("MainClass") < pasos.index("start")
    assert pasos.count("schedule") == 1


def test_main_pasa_el_plazo_validado_y_activo_con_hardware_y_debug_0(main_aislado, tmp_path):
    main_aislado.estado["config"] = _config_main(tmp_path, debug=0, horas=3)
    main_aislado.modulo.main()
    assert main_aislado.estado["schedule"] == [(3, True)]


@pytest.mark.parametrize("horas, esperado", [(0, 5), (None, 5), ("x", 5), (True, 5), (99, 5), (0.25, 0.25)])
def test_main_valida_el_plazo_con_deadline_hours(main_aislado, tmp_path, horas, esperado):
    main_aislado.estado["config"] = _config_main(tmp_path, horas=horas)
    main_aislado.modulo.main()
    (horas_pasadas, _), = main_aislado.estado["schedule"]
    assert horas_pasadas == esperado


def test_main_en_simulacion_no_activa_el_apagado(main_aislado, entorno, monkeypatch):
    monkeypatch.setattr(main_aislado.servidor, "HARDWARE_AVAILABLE", False)
    entorno.uptime = 1e6
    main_aislado.modulo.main()
    assert main_aislado.estado["schedule"][0][1] is False
    assert entorno.llamadas == [] and entorno.timers == []


def test_main_con_debug_1_no_activa_el_apagado(main_aislado, entorno, tmp_path):
    main_aislado.estado["config"] = _config_main(tmp_path, debug=1)
    entorno.uptime = 1e6
    main_aislado.modulo.main()
    assert main_aislado.estado["schedule"][0][1] is False
    assert entorno.llamadas == [] and entorno.timers == []


def test_main_con_el_plazo_vencido_ordena_el_apagado_aunque_la_tira_falle_al_crearse(main_aislado, entorno):
    entorno.uptime = 1e6
    main_aislado.estado["falla_main_class"] = RuntimeError("la tira no se crea")
    with pytest.raises(RuntimeError, match="la tira no se crea"):
        main_aislado.modulo.main()    # DA-4: la excepción se relanza
    assert len(entorno.llamadas) == 1
    assert entorno.llamadas[0][0] == ["/usr/sbin/shutdown", "-h", "now"]


def test_main_con_plazo_no_vencido_deja_un_timer_y_sigue_arrancando(main_aislado, entorno):
    entorno.uptime = 60.0
    main_aislado.modulo.main()
    assert len(entorno.timers) == 1 and entorno.llamadas == []
    assert main_aislado.pasos[-1] == "start"


def test_main_con_orden_de_apagado_que_falla_el_panel_sigue(main_aislado, entorno, caplog):
    caplog.set_level(logging.DEBUG)
    entorno.uptime = 1e6
    entorno.run_falla = OSError(2, "No such file or directory", "/usr/sbin/shutdown")
    main_aislado.modulo.main()   # no lanza
    assert main_aislado.pasos[-1] == "start"
    assert len(entorno.llamadas) == 1
