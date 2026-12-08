#!/usr/bin/env python3
"""Pruebas funcionales: Panel Raspberry Pi, reorganización y arreglos.

Versión: 1.3.0
Última modificación: 2026-12-08 22:04 +01:00
Función: ejecuta los casos PF-n del plan de pruebas funcionales del panel de la Raspberry (F1 a F4 programadas).

Plan: doc/pruebas/2026-11-23-panel-raspberry-arreglos/plan.md
Programados: PF-01 a PF-27 y PF-37 (F1 a F4). Los de F5 y F6 se programan al abrir su fase.

    py -3 pruebas/funcionales/panel-raspberry-arreglos/run.py --hasta-fase F1 --nivel fase --no-interactivo

Desde F3 se lanza con el intérprete del venv (`raspberry-panel/.venv/Scripts/python.exe`), que trae
Pillow: los casos de F4 sintetizan imágenes y el panel real las procesa en un subproceso. Los casos
de F1 solo leen el repositorio (índice de git). PF-07 trabaja en una copia temporal y PF-08 compila
con PlatformIO en esp32/.pio (ignorado). Sin secretos.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "tools"))
from arnes_pruebas import Bloqueo, Suite  # noqa: E402

PLAN = RAIZ / "doc" / "pruebas" / "2026-11-23-panel-raspberry-arreglos" / "plan.md"
s = Suite("Panel Raspberry Pi: reorganización y arreglos", plan=str(PLAN), salida=str(PLAN.parent))

# Recuentos de la nota F0-bis de doc/decisiones-arquitectura.md, sobre la línea base f25ee46,
# ajustados a la disposición vigente: el log archivado se retiró (commit del usuario 60b27f2)
# y apagado.sh se eliminó (T-36), así que salen de su grupo y van a «retirados».
BASE_POR_DEFECTO = "f25ee46"
ELIMINADOS, ARCHIVADOS, CONSERVADOS, PYC, RETIRADOS, TOTAL = 133, 103, 51, 12, 2, 301
PY_PANEL = ["Animation.py", "AnimationServer.py", "Config.py", "LedMatrixAnimation.py", "Panel.py"]
# T-26 y T-36: el panel corre como root (panel.service), la web tiene su propia
# unidad (panel-web.service) y apagado.sh se retiró (RF-15 sustituido).
OTROS_PANEL = ["configuracion.json", "panel.service", "panel-web.service"]
RUTA_BANNERS = "raspberry-panel/ficheros/BANNERS"
CARPETAS_BASE = ("ficheros/", "navidad/", "panel/")
BANNERS_ANTIGUOS = {f"ficheros/iconos/banners/old/banner{n}.png" for n in (1, 7, 8, 9)}
BANNERS_BASE = {f"ficheros/banner{n}.png" for n in range(1, 13)}
# Archivos que la reorganización movió y una fase posterior retiró: el log (commit del
# usuario 60b27f2) y apagado.sh (T-36, RF-15 sustituido). No son «eliminados» de T-04.
RETIRADOS_TRAS_REORG = {"panel/animation_panel.log", "panel/apagado.sh"}
COMPILAR = "import sys\nfor f in sys.argv[1:]:\n    compile(open(f, encoding='utf-8').read(), f, 'exec')\n"
_SHA: dict[str, str] = {}


# --- git, en bruto y sin shell -------------------------------------------------------------
def _git(*args, entrada: bytes | None = None, codigos=(0,)) -> subprocess.CompletedProcess:
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=RAIZ, input=entrada, capture_output=True)
    except FileNotFoundError as e:
        raise Bloqueo("no se encuentra git") from e
    if r.returncode not in codigos:
        raise Bloqueo(f"git {' '.join(args[:3])} falló ({r.returncode}): {r.stderr.decode('utf-8', 'replace')[:200]}")
    return r


def _base(ctx) -> str:
    base = ctx.config.get("base", BASE_POR_DEFECTO)
    _git("cat-file", "-e", f"{base}^{{commit}}")
    return base


def arbol_base(base: str) -> dict[str, str]:
    out = {}
    for e in _git("ls-tree", "-r", "-z", base).stdout.decode("utf-8").split("\0"):
        if e:
            meta, ruta = e.split("\t", 1)
            out[ruta] = meta.split()[2]
    return out


def arbol_actual() -> dict[str, str]:
    out = {}
    for e in _git("ls-files", "-s", "-z").stdout.decode("utf-8").split("\0"):
        if e:
            meta, ruta = e.split("\t", 1)
            out[ruta] = meta.split()[1]
    return out


def sha256_de(ids) -> dict[str, str]:
    """sha256 del contenido de cada blob (por su id de git)."""
    faltan = sorted({i for i in ids if i not in _SHA})
    if faltan:
        datos = _git("cat-file", "--batch", entrada=("\n".join(faltan) + "\n").encode()).stdout
        pos = 0
        for i in faltan:
            fin = datos.index(b"\n", pos)
            cab = datos[pos:fin].split()
            if len(cab) < 3 or cab[1] != b"blob":
                raise Bloqueo(f"git no devolvió el blob {i}")
            tam = int(cab[2])
            _SHA[i] = hashlib.sha256(datos[fin + 1:fin + 1 + tam]).hexdigest()
            pos = fin + 1 + tam + 1
    return {i: _SHA[i] for i in ids}


def destino(p: str) -> str:
    """Dónde debe quedar un archivo de la línea base tras la reorganización (T-04 a T-07).

    Las 12 pancartas pasaron a `raspberry-panel/ficheros/BANNERS/` (decisión del usuario
    2026-12-06); el log y `apagado.sh` se movieron en T-06/T-07 y se retiraron después
    (T-36 y el commit del usuario 60b27f2), así que no llegan a su destino.
    """
    if p in BANNERS_BASE:
        return RUTA_BANNERS + "/" + p.rsplit("/", 1)[1]
    if p == "panel/animation_panel.log":
        return "archivo/raspberry-panel/animation_panel.log"
    if p in BANNERS_ANTIGUOS:
        return "archivo/banners-antiguos/" + p.rsplit("/", 1)[1]
    if p.startswith(("ficheros/", "panel/")):
        return "raspberry-panel/" + p
    return "archivo/" + p


def clasificar(base: dict[str, str], actual: dict[str, str]) -> dict[str, list[str]]:
    g = {"eliminados": [], "archivados": [], "conservados": [], "pyc": [], "retirados": []}
    for p in base:
        if not p.startswith(CARPETAS_BASE):
            continue
        if p.endswith(".pyc"):
            g["pyc"].append(p)
        elif p in RETIRADOS_TRAS_REORG:
            g["retirados"].append(p)
        elif destino(p) in actual:
            g["archivados" if destino(p).startswith("archivo/") else "conservados"].append(p)
        else:
            g["eliminados"].append(p)
    return g


def _shas_destino(actual: dict[str, str]) -> set[str]:
    ids = [b for p, b in actual.items() if p.startswith(("raspberry-panel/", "archivo/")) and not p.endswith(".pyc")]
    return set(sha256_de(ids).values())


# --- comprobaciones compartidas (PF-07, PF-09 y PF-10) -----------------------------------
def _compila_e_importa(ctx) -> None:
    panel = RAIZ / "raspberry-panel" / "panel"
    fuentes = sorted(panel.glob("*.py"))
    nombres = {f.name for f in fuentes}
    ctx.comprobar(set(PY_PANEL) <= nombres, "los 5 .py del panel están en raspberry-panel/panel",
                  sorted(set(PY_PANEL) - nombres))
    r = ctx.ejecutar([ctx.config.get("python", sys.executable), "-B", "-c", COMPILAR, *map(str, fuentes)], cwd=RAIZ)
    ctx.comprobar(r.returncode == 0, "los 5 .py compilan", (r.stderr or r.stdout)[-300:])
    with tempfile.TemporaryDirectory(prefix="panel copia ñ ", ignore_cleanup_errors=True) as tmp:
        copia = Path(tmp) / "panel"
        shutil.copytree(panel, copia, ignore=shutil.ignore_patterns("__pycache__", "*.log", "*.pyc"))
        r = ctx.ejecutar([ctx.config.get("python", sys.executable), "-B", "-c", "import Config, Panel"], cwd=copia)
    ctx.comprobar(r.returncode == 0, "import Config, Panel funciona desde la carpeta del código", r.stderr[-300:])


def _identidad(ctx) -> int:
    base, actual = arbol_base(_base(ctx)), arbol_actual()
    pares = {}
    for p in base:
        if p == "platformio.ini" or p.startswith(("src/", "data/")):
            pares[p] = "esp32/" + p
    for n in range(1, 13):
        pares[f"ficheros/banner{n}.png"] = f"{RUTA_BANNERS}/banner{n}.png"
    ctx.comprobar(len([p for p in pares if p.startswith("ficheros/")]) == 12, "los 12 banners están en la línea base")
    ausentes = [d for d in pares.values() if d not in actual]
    ctx.comprobar(not ausentes, "todos están en su sitio nuevo", ausentes[:10])
    shas = sha256_de([base[p] for p in pares] + [actual[d] for d in pares.values() if d in actual])
    distintos = [p for p, d in pares.items() if shas[base[p]] != shas[actual[d]]]
    ctx.comprobar(not distintos, f"{len(pares)} archivos con el mismo sha256 que en la línea base", distintos[:10])
    return len(pares)


# --- F1 ---------------------------------------------------------------------------------------
@s.caso("PF-01", "Estructura nueva sin restos", requisitos=["RF-1"])
def pf01(ctx):
    actual = arbol_actual()
    for nombre in PY_PANEL + OTROS_PANEL:
        ctx.comprobar(f"raspberry-panel/panel/{nombre}" in actual, f"rastreado raspberry-panel/panel/{nombre}")
    ctx.comprobar("raspberry-panel/panel/apagado.sh" not in actual, "apagado.sh ya no se rastrea (RF-15 sustituido, T-36)")
    faltan = [n for n in range(1, 13) if f"{RUTA_BANNERS}/banner{n}.png" not in actual]
    ctx.comprobar(not faltan, "banner1.png a banner12.png en raspberry-panel/ficheros/BANNERS/", faltan)
    viejos = [p for p in actual if p.startswith(("panel/", "ficheros/"))]
    ctx.comprobar(not viejos, "nada rastreado bajo panel/ ni ficheros/ de la raíz", viejos[:5])
    for carpeta in ("panel", "ficheros"):
        ctx.comprobar(not (RAIZ / carpeta).exists(), f"no existe {carpeta}/ en la raíz del disco")
    ctx.comprobar("raspberry-panel/panel/animation_panel.log" not in actual, "el log no está rastreado en raspberry-panel/panel/")
    ctx.comprobar(not [p for p in actual if p.endswith("animation_panel.log")],
                  "el animation_panel.log ya no se rastrea en ningún sitio (retirado por el usuario, 60b27f2)",
                  [p for p in actual if p.endswith("animation_panel.log")])
    pyc = [p for p in actual if p.endswith(".pyc")]
    ctx.comprobar(not pyc, "git ls-files '*.pyc' no devuelve ninguno", pyc[:5])


@s.caso("PF-02", "El .gitignore con rutas difíciles", requisitos=["RF-1"])
def pf02(ctx):
    se_ignoran = [
        "raspberry-panel/panel/__pycache__/Panel.cpython-313.pyc",
        "archivo/navidad/ficheros navidad/panel/__pycache__/Config.cpython-37.pyc",
        "archivo/navidad/ñandú ç/__pycache__/a.cpython-37.pyc", "x/modulo.pyo", "x/modulo.pyd",
        "raspberry-panel/panel/animation_panel.log", "raspberry-panel/panel/animation_panel.log.1",
        ".idea/a", "desktop.ini", "Thumbs.db",
    ]
    no_se_ignoran = ["archivo/navidad/ficheros navidad/imagen.pdn", "raspberry-panel/ficheros/BANNERS/banner1.png",
                     "raspberry-panel/panel/Panel.py"]
    for ruta in se_ignoran:
        r = _git("check-ignore", "-q", "--no-index", "--", ruta, codigos=(0, 1))
        ctx.comprobar(r.returncode == 0, f"se ignora «{ruta}»")
    for ruta in no_se_ignoran:
        r = _git("check-ignore", "-q", "--no-index", "--", ruta, codigos=(0, 1))
        ctx.comprobar(r.returncode == 1, f"NO se ignora «{ruta}»")
    antiguas = _git("show", f"{_base(ctx)}:.gitignore").stdout.decode("utf-8", "replace").splitlines()
    actuales = (RAIZ / ".gitignore").read_text(encoding="utf-8-sig").splitlines()
    perdidas = [l for l in antiguas if l.strip() and l not in actuales]
    ctx.comprobar(not perdidas, "el .gitignore conserva las líneas de la línea base", perdidas)


@s.caso("PF-03", "Cada eliminado tiene un par idéntico", requisitos=["RF-2"])
def pf03(ctx):
    base, actual = arbol_base(_base(ctx)), arbol_actual()
    elim = clasificar(base, actual)["eliminados"]
    ctx.igual(len(elim), ELIMINADOS, "archivos eliminados (sin .pyc)")
    shas = sha256_de([base[p] for p in elim])
    destinos = _shas_destino(actual)
    sin_par = [p for p in elim if shas[base[p]] not in destinos]
    ctx.comprobar(not sin_par, f"los {len(elim)} eliminados tienen un par con el mismo sha256", sin_par[:10])


@s.caso("PF-04", "Cada archivo único está archivado", requisitos=["RF-3"])
def pf04(ctx):
    base, actual = arbol_base(_base(ctx)), arbol_actual()
    arch = clasificar(base, actual)["archivados"]
    ctx.igual(len(arch), ARCHIVADOS, "archivos archivados")
    shas = sha256_de([base[p] for p in arch] + [actual[destino(p)] for p in arch])
    distintos = [p for p in arch if shas[base[p]] != shas[actual[destino(p)]]]
    ctx.comprobar(not distintos, "mismo sha256 que en la línea base", distintos[:10])


@s.caso("PF-05", "Partición exacta, con nombres difíciles", requisitos=["RF-2", "RF-3"])
def pf05(ctx):
    base, actual = arbol_base(_base(ctx)), arbol_actual()
    g = clasificar(base, actual)
    en_carpetas = [p for p in base if p.startswith(CARPETAS_BASE)]
    ctx.igual(len(en_carpetas), TOTAL, "archivos de la línea base en ficheros/, navidad/ y panel/")
    cuenta = {k: len(v) for k, v in g.items()}
    ctx.igual(cuenta, {"eliminados": ELIMINADOS, "archivados": ARCHIVADOS, "conservados": CONSERVADOS,
                       "pyc": PYC, "retirados": RETIRADOS}, "recuento por grupo")
    ctx.comprobar(sum(cuenta.values()) == TOTAL, "133 + 103 + 51 + 12 + 2 = 301")
    ctx.comprobar(any(" " in p for p in en_carpetas), "el conjunto incluye nombres con espacios")
    ctx.comprobar(any(not p.isascii() for p in en_carpetas), "el conjunto incluye nombres con caracteres no ASCII")


@s.caso("PF-06", "La comprobación de pares no es vacía", requisitos=["RF-2", "RF-3"])
def pf06(ctx):
    base, actual = arbol_base(_base(ctx)), arbol_actual()
    g = clasificar(base, actual)
    ctx.comprobar(len(g["archivados"]) == ARCHIVADOS, "punto de partida correcto")
    # (a) un archivado con el contenido sustituido por otro: debe detectarse como distinto
    victima = g["archivados"][0]
    otro = next(b for p, b in actual.items() if p.startswith("archivo/") and b != actual[destino(victima)])
    ctx.comprobar(sha256_de([otro])[otro] != sha256_de([base[victima]])[base[victima]],
                  "un archivado con otro contenido se detecta como distinto")
    # (b) un destino quitado: el archivo pasa a «eliminado» y deja de contar como archivado
    sin = {p: b for p, b in actual.items() if p != destino(victima)}
    g2 = clasificar(base, sin)
    ctx.comprobar(victima in g2["eliminados"] and len(g2["archivados"]) == ARCHIVADOS - 1,
                  "un destino quitado cambia el recuento y lo hace fallar")
    # (c) un eliminado cuyo único par se quita: se queda sin par
    elim = g["eliminados"][0]
    par = sha256_de([base[elim]])[base[elim]]
    resto = {p: b for p, b in actual.items() if sha256_de([b])[b] != par}
    ctx.comprobar(par not in _shas_destino(resto), "un eliminado sin su par se detecta")


@s.caso("PF-07", "Compila e importa", requisitos=["RF-4"])
def pf07(ctx):
    _compila_e_importa(ctx)


@s.caso("PF-08", "El firmware compila igual", requisitos=["RF-4"])
def pf08(ctx):
    pio = shutil.which(ctx.config.get("pio", "pio"))
    if not pio:
        ctx.bloquear("PlatformIO (pio) no está instalado o no está en el PATH; PF-09 comprueba por contenido")
    ini = (RAIZ / "esp32" / "platformio.ini").read_text(encoding="utf-8", errors="replace")
    plataformas = list((Path.home() / ".platformio" / "platforms").glob("espressif32*"))
    if not plataformas or ("lib_deps" in ini and not (RAIZ / "esp32" / ".pio" / "libdeps" / "esp32dev").is_dir()):
        ctx.bloquear("faltan la plataforma o las librerías en caché: compilar exigiría red; se pregunta al usuario")
    r = ctx.ejecutar([pio, "run", "-d", "esp32", "-e", "esp32dev"], timeout=1200, cwd=RAIZ)
    salida = r.stdout + r.stderr
    if re.search(r"Downloading|Installing|Resolving|ConnectionError|HTTPClientError", salida):
        ctx.bloquear("PlatformIO usó la red durante la compilación; se avisa al usuario")
    ctx.contiene(salida, "SUCCESS", "la compilación termina bien")
    ram = re.search(r"RAM:.*?used (\d+) bytes", salida)
    flash = re.search(r"Flash:.*?used (\d+) bytes", salida)
    ctx.comprobar(bool(ram and flash), "la salida da RAM y flash", salida[-300:])
    ctx.igual(int(ram.group(1)), int(ctx.config.get("esp32_ram", 48728)), "RAM usada en bytes")
    ctx.igual(int(flash.group(1)), int(ctx.config.get("esp32_flash", 890553)), "flash usada en bytes")


@s.caso("PF-09", "Contenido intacto de firmware y banners", requisitos=["RF-4"])
def pf09(ctx):
    _identidad(ctx)


@s.caso("PF-10", "Disco intacto y sin efectos", requisitos=["RF-4"])
def pf10(ctx):
    rutas = ["raspberry-panel", "esp32", "archivo", ".gitignore"]
    estado = _git("status", "--porcelain=v1", "-z", "--", *rutas).stdout.decode("utf-8", "replace")
    entradas = [e for e in estado.split("\0") if e]
    # Restos = archivos sin rastrear (o ignorados) que la reorganización pudo dejar, como
    # «restos de OneDrive». Las modificaciones de archivos rastreados son el cambio de fase
    # normal (F5 toca el producto): se dejan como aviso, no como fallo (E-8, ajuste 2026-12-08).
    sin_rastrear = [e[3:] for e in entradas if e.startswith("??")]
    modificados = [e[3:] for e in entradas if e[:2].strip() == "M"]
    ctx.comprobar(not sin_rastrear, "no hay archivos sin rastrear en las rutas del producto (restos)", sin_rastrear[:6])
    if modificados:
        ctx.evidencia("Archivos del producto modificados sin confirmar (pendientes de commit, no restos): "
                      + ", ".join(modificados))
    base, actual = arbol_base(_base(ctx)), arbol_actual()
    faltan = [destino(p) for p in clasificar(base, actual)["pyc"] if not (RAIZ / destino(p)).is_file()]
    ctx.comprobar(not faltan, f"los {PYC} .pyc siguen en el disco, sin borrar, en su destino", faltan[:6])

    def ignorados() -> str:
        return _git("status", "--porcelain=v1", "-z", "--ignored=matching", "--", *rutas).stdout.decode("utf-8", "replace")
    antes = ignorados()
    _compila_e_importa(ctx)
    ctx.igual(ignorados(), antes, "compilar e importar no deja archivos nuevos (ni ignorados) en el repositorio")


def _commit(ctx, tarea: str) -> str:
    r = _git("log", "--format=%H", "-E", f"--grep=^{tarea}:")
    hashes = r.stdout.decode().split()
    if not hashes:
        ctx.bloquear(f"no hay un commit cuyo mensaje empiece por «{tarea}:»")
    return hashes[-1]


def _cambios(c: str) -> list[tuple[str, list[str]]]:
    toks = _git("diff", "--name-status", "-M100%", "-z", f"{c}^", c).stdout.decode("utf-8").split("\0")
    out, i = [], 0
    while i < len(toks) and toks[i]:
        n = 2 if toks[i][0] in "RC" else 1
        out.append((toks[i], toks[i + 1:i + 1 + n]))
        i += 1 + n
    return out


@s.caso("PF-37", "Cada commit de movimiento solo hace lo autorizado", requisitos=["RF-4", "RF-2"])
def pf37(ctx):
    base, actual = arbol_base(_base(ctx)), arbol_actual()
    g = clasificar(base, actual)
    c3 = _cambios(_commit(ctx, "T-03"))
    ctx.igual(sorted((e, r[0]) for e, r in c3 if e == "M"), [("M", ".gitignore")], "T-03 solo modifica .gitignore")
    ctx.igual(sorted(r[0] for e, r in c3 if e == "D"), sorted(g["pyc"]), "T-03 solo saca del índice los 12 .pyc de la lista")
    ctx.comprobar(all(e in ("M", "D") for e, _ in c3), "T-03 no hace nada más", [e for e, _ in c3 if e not in ("M", "D")])
    c4 = _cambios(_commit(ctx, "T-04"))
    ctx.comprobar(all(e == "D" for e, _ in c4), "T-04 solo elimina", sorted({e for e, _ in c4}))
    ctx.igual(sorted(r[0] for _, r in c4), sorted(g["eliminados"]), "T-04 elimina exactamente la lista autorizada (133)")
    for t in ("T-05", "T-06", "T-07"):
        c = _cambios(_commit(ctx, t))
        extra = [(e, r) for e, r in c if e != "R100" and not (t == "T-05" and e == "A" and r == ["esp32/.gitignore"])]
        ctx.comprobar(not extra, f"{t} solo tiene renombrados al 100 %", extra[:5])


@s.caso("PF-11", "pytest de raspberry-panel/tests pasa entero sin librerías de hardware", requisitos=["RF-5", "RF-17"])
def pf11(ctx):
    py = RAIZ / "raspberry-panel" / ".venv" / "Scripts" / "python.exe"
    if not py.is_file():
        py = RAIZ / "raspberry-panel" / ".venv" / "bin" / "python"
    if not py.is_file():
        ctx.bloquear("falta raspberry-panel/.venv (requirements-dev.txt); no se instala nada sin autorización")
    r = ctx.ejecutar([str(py), "-m", "pytest", "raspberry-panel/tests", "-q", "-p", "no:cacheprovider"], timeout=300, cwd=RAIZ)
    salida = r.stdout + r.stderr
    ctx.comprobar(r.returncode == 0, "pytest sale con 0", salida[-400:])
    ctx.comprobar(bool(re.search(r"\d+ passed", salida)) and "failed" not in salida and "error" not in salida.lower(),
                  "todas pasan, ninguna falla ni da error", salida[-300:])
    ctx.comprobar("rpi_ws281x" not in salida and "adafruit" not in salida.lower(), "sin depender de librerías de hardware", salida[-300:])


# --- F3: el panel como proceso real, con la tira simulada ----------------------------------
# El guion arranca LedMatrixAnimation.py como __main__ desde una copia temporal. Solo sustituye
# lo que no existe en Windows: las librerías neopixel y board, la ruta fija /home/pi/panel/ de la
# configuración (hasta T-25) y la espera de time.sleep (valida el argumento como el real, sin
# esperar). Tras 20 show() sale con 42: el panel está vivo y avanzando.
VIVO, SHOWS_VIVO, LIMITE, ESPERANDO = 42, 20, 30, 43
GUION = r'''
import builtins, io, json, logging, logging.handlers, math, os, platform, runpy, sys, time, types
panel, modo = sys.argv[1], sys.argv[2]
sys.path.insert(0, panel)
platform.system = lambda: "Linux"
abrir = builtins.open

def redirigido(ruta, *a, **k):
    if ruta == "/proc/uptime":
        # Simula el tiempo en marcha de una Pi: sin esto, Shutdown (T-35) no
        # puede leerlo en Windows y deja un ERROR que no existe en Linux.
        return io.StringIO("2.50 1.00\n")
    if isinstance(ruta, str) and ruta.startswith("/home/pi/panel/"):
        ruta = os.path.join(panel, ruta[len("/home/pi/panel/"):])
    return abrir(ruta, *a, **k)

builtins.open = redirigido

esperas = [0]

def dormir(segundos):
    # T-23: tras 3 esperas de 10 s (vuelta sin reproducir nada) el panel se da por esperando (código 43)
    if segundos == 10:
        esperas[0] += 1
        if esperas[0] >= 3:
            logging.shutdown()
            os._exit(43)
    if not segundos >= 0:
        raise ValueError("sleep length must be non-negative")
    if math.isinf(segundos) or segundos > 9e9:
        raise OverflowError("sleep length is too large")

time.sleep = dormir
shows = [0]

def volcar():
    loggers = [logging.getLogger()] + [logging.getLogger(n) for n in list(logging.root.manager.loggerDict)]
    gestores = {id(h): h for l in loggers for h in l.handlers if isinstance(h, logging.FileHandler)}
    with abrir(os.path.join(panel, "gestores.json"), "w", encoding="utf-8") as f:
        json.dump([{"clase": type(h).__name__, "archivo": h.baseFilename, "max": getattr(h, "maxBytes", None),
                    "copias": getattr(h, "backupCount", None)} for h in gestores.values()], f)

class Tira:
    def __init__(self, pin, total, **k):
        if modo == "ctrl-c":
            raise KeyboardInterrupt()
        if modo == "salida":
            raise SystemExit(0)
        self.p = [0] * total
    def fill(self, color):
        pass
    def __setitem__(self, i, v):
        self.p[i] = v
    def show(self):
        if modo == "tira-rota":
            raise RuntimeError("show roto: bus LED")
        shows[0] += 1
        if shows[0] >= 20:
            volcar()
            logging.shutdown()
            os._exit(42)

neopixel = types.ModuleType("neopixel")
neopixel.NeoPixel, neopixel.GRB = Tira, "GRB"
board = types.ModuleType("board")
board.D18 = 18
sys.modules["neopixel"], sys.modules["board"] = neopixel, board
runpy.run_path(os.path.join(panel, "LedMatrixAnimation.py"), run_name="__main__")
'''


def _config_base() -> dict:
    return json.loads((RAIZ / "raspberry-panel" / "panel" / "configuracion.json").read_text(encoding="utf-8-sig"))


def _lanzar(ctx, cambios=None, quitar=(), texto=None, sin_config=False, modo="normal", log_previo=0):
    """Arranca el panel en una copia temporal. Devuelve código (None si no termina), stderr, log, gestores y archivos."""
    with tempfile.TemporaryDirectory(prefix="panel f3 ñ ", ignore_cleanup_errors=True) as tmp:
        panel = Path(tmp) / "panel"
        shutil.copytree(RAIZ / "raspberry-panel" / "panel", panel,
                        ignore=shutil.ignore_patterns("__pycache__", "*.log*", "*.pyc", "configuracion.json"))
        ficheros = Path(tmp) / "ficheros"
        ficheros.mkdir()
        shutil.copy(RAIZ / "raspberry-panel" / "ficheros" / "BANNERS" / "banner1.png", ficheros)
        if not sin_config:
            if texto is None:
                datos = _config_base()
                datos["directorio"] = ficheros.as_posix()
                datos.update(cambios or {})
                for clave in quitar:
                    del datos[clave]
                texto = json.dumps(datos)
            (panel / "configuracion.json").write_text(texto, encoding="utf-8")
        log = panel / "animation_panel.log"
        if log_previo:
            log.write_bytes(b"x" * log_previo)
        guion = Path(tmp) / "guion.py"
        guion.write_text(GUION, encoding="utf-8")
        try:
            r = subprocess.run([ctx.config.get("python", sys.executable), "-I", "-B", "-X", "utf8", str(guion), str(panel), modo],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=LIMITE, cwd=tmp)
            codigo, err = r.returncode, r.stderr
        except subprocess.TimeoutExpired:
            codigo, err = None, ""
        if "ModuleNotFoundError" in err:
            raise Bloqueo("el intérprete no tiene las dependencias del panel (usar el de raspberry-panel/.venv): "
                          + err.strip().splitlines()[-1])
        contenido = ""
        if log.is_file():
            with log.open("rb") as f:
                f.seek(max(log.stat().st_size - 200_000, 0))
                contenido = f.read().decode("utf-8", "replace")
        gestores = panel / "gestores.json"
        return {"codigo": codigo, "stderr": err, "log": contenido,
                "gestores": json.loads(gestores.read_text(encoding="utf-8")) if gestores.is_file() else [],
                "ruta_log": str(log), "archivos": sorted(p.name for p in panel.glob("animation_panel.log*"))}


def _caida_registrada(ctx, r, excepcion=None):
    ctx.comprobar(r["codigo"] is not None, f"termina en menos de {LIMITE} s")
    ctx.comprobar(r["codigo"] == 1, "código de salida 1" + (" (42 = sigue en marcha)" if r["codigo"] == VIVO else ""), r["codigo"])
    ctx.comprobar(" - ERROR - " in r["log"] and "Traceback (most recent call last)" in r["log"],
                  "el log tiene ERROR con la traza", r["log"][-300:])
    ctx.contiene(r["stderr"], "Traceback (most recent call last)", "el error sale por stderr")
    if excepcion:
        ctx.contiene(r["log"].split(" - ERROR - ", 1)[1], excepcion, "la traza del log es la de la causa")


@s.caso("PF-12", "Las pruebas de caracterización siguen congeladas", requisitos=["RF-5", "RF-17"])
def pf12(ctx):
    rutas = ["raspberry-panel/tests/test_caracterizacion_*.py", "raspberry-panel/tests/conftest.py"]
    log = _git("log", "--format=%h %s", "--", *rutas).stdout.decode("utf-8", "replace").splitlines()
    # DT-10: solo el commit de F2 (T-09) debe tocarlas; la excepción del 2026-12-06 (el usuario
    # movió las pancartas a BANNERS/ y autorizó cambiar la ruta y la cabecera) las tocó de nuevo.
    asuntos = [l.split(" ", 1)[1] for l in log]
    ctx.comprobar(log and all(a.startswith("T-09") or a.startswith("T-17 a T-46") for a in asuntos),
                  "solo el commit de F2 y el autorizado del 2026-12-06 tocan esas pruebas", log)
    sucio = _git("status", "--porcelain=v1", "--", *rutas).stdout.decode("utf-8", "replace")
    ctx.comprobar(not sucio, "git status de esas rutas vacío", sucio)


@s.caso("PF-13", "El arranque deja la traza de Panel en el log", requisitos=["RF-6"])
def pf13(ctx):
    r = _lanzar(ctx)
    ctx.igual(r["codigo"], VIVO, "el panel arranca y pinta")
    ctx.contiene(r["log"], " - Panel - INFO - Total LEDs in panel: 864", "línea INFO del logger Panel")


@s.caso("PF-14", "Un único gestor de archivo con rotación y su excepción escrita", requisitos=["RF-13"])
def pf14(ctx):
    r = _lanzar(ctx, log_previo=26214400)
    ctx.igual(r["codigo"], VIVO, "el panel arranca con un log ya en el máximo")
    ctx.igual(len(r["gestores"]), 1, "gestores de archivo en todo el proceso")
    g = r["gestores"][0]
    ctx.igual((g["clase"], g["max"], g["copias"]), ("RotatingFileHandler", 26214400, 5), "clase, tamaño y copias")
    ctx.igual(Path(g["archivo"]).resolve(), Path(r["ruta_log"]).resolve(), "animation_panel.log junto al código")
    ctx.igual(r["archivos"], ["animation_panel.log", "animation_panel.log.1"], "el log lleno rota a .1")
    analisis = (RAIZ / "doc" / "analisis" / "2026-11-22-panel-raspberry-arreglos.md").read_text(encoding="utf-8")
    fila = next((l for l in analisis.splitlines() if l.startswith("| RN-7 ")), "")
    ctx.comprobar("excepción" in fila.lower() and "rotación" in fila.lower(), "RN-7 declara la excepción de rotación", fila)
    ctx.comprobar("PA-6" in fila and bool(re.search(r"PA-6, 20\d\d-\d\d-\d\d", analisis)),
                  "el análisis fecha la decisión de la excepción (PA-6)")
    fecha, hallada = "", ""
    for linea in (RAIZ / "doc" / "decisiones-arquitectura.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"## (20\d\d-\d\d-\d\d)", linea)
        if linea.startswith("## "):
            fecha = m.group(1) if m else ""
        if "rotación diaria" in linea and "RN-7" in linea and fecha:
            hallada = fecha
    ctx.comprobar(bool(hallada), "la memoria de decisiones registra la excepción en una entrada con fecha")


@s.caso("PF-15", "Toda caída queda registrada; las paradas normales no", requisitos=["RF-19"])
def pf15(ctx):
    _caida_registrada(ctx, _lanzar(ctx, sin_config=True), "FileNotFoundError")
    _caida_registrada(ctx, _lanzar(ctx, modo="tira-rota"), "show roto")
    for modo in ("ctrl-c", "salida"):
        r = _lanzar(ctx, modo=modo)
        ctx.comprobar(r["codigo"] is not None and " - Panel" not in r["stderr"], f"{modo}: termina")
        ctx.comprobar(" - ERROR - " not in r["log"], f"{modo}: sin línea ERROR en el log", r["log"][-300:])


_CLAVES = ["directorio", "repeticiones", "ancho", "alto", "panel_hor", "panel_ver", "primer_led", "velocidad"]
def _config_mala(ctx, v):
    r = _lanzar(ctx, **v)
    if not any(v.get("cambios", {}).get(c) == 0 for c in ("panel_hor", "panel_ver")):
        _caida_registrada(ctx, r)
        return
    # Limitación conocida (DEF-1, aceptada por el usuario el 2026-12-05): sin error y sin pintar.
    ctx.igual(r["codigo"], VIVO, "sigue en marcha")
    ctx.comprobar(bool(re.search(r"Total LEDs in panel: 0\b", r["log"])), "el panel no tiene ningún LED que pintar")
    ctx.comprobar(" - ERROR - " not in r["log"], "sin línea ERROR en el log", r["log"][-300:])
    ctx.comprobar("Traceback" not in r["log"] + r["stderr"], "sin traza", r["stderr"][-300:])


s.variantes("PF-16", "Configuración mal formada, incompleta o con paneles a 0",
            [("mal formado", {"texto": '{"directorio": '}), ("vacío", {"texto": ""}),
             *[(f"sin {c}", {"quitar": (c,)}) for c in _CLAVES],
             ("panel_hor = 0", {"cambios": {"panel_hor": 0}}), ("panel_ver = 0", {"cambios": {"panel_ver": 0}})],
            requisitos=["RF-19"])(_config_mala)

_LARGO = "A" * 100_000
_HOSTILES = {
    "velocidad": [("NaN", float("nan")), ("negativa", -1), ("1,5", "1,5"), ("enorme", 1e308), ("100000 caracteres", _LARGO), ("NUL", "\0")],
    "ancho": [("NaN", float("nan")), ("negativo", -24), ("1,5", "1,5"), ("enorme", 10**12), ("100000 caracteres", _LARGO), ("NUL", "\0")],
    "directorio": [("número NaN", float("nan")), ("../ inexistente", "../no-existe"), ("100000 caracteres", _LARGO), ("NUL", "a\0b")],
    "repeticiones": [("NaN", float("nan")), ("cero", 0), ("negativas", -1), ("1,5", "1,5"), ("enormes", 10**30), ("100000 caracteres", _LARGO), ("NUL", "\0")],
}


def _numero_suelto(texto, valor):
    return re.search(r"(?<![\w.-])" + re.escape(str(valor)) + r"(?![\w.])", texto) is not None


def _sin_rutas(texto):
    """Quita las rutas del texto: un directorio temporal puede llevar dígitos que confundan."""
    return re.sub(r"\S*[/\\]\S*", " ", texto)


def _hostil(ctx, v):
    r = _lanzar(ctx, cambios=v)
    ctx.comprobar(r["codigo"] is not None, f"no se cuelga: en {LIMITE} s o cae, o sigue pintando, o espera")
    rep = v.get("repeticiones")
    if r["codigo"] == ESPERANDO:
        # T-23 (RF-9, RN-5, DEF-2): una vuelta que no reproduce nada —directorio inexistente
        # o repeticiones aplicables <= 0— deja 1 ERROR que nombra el directorio y espera 10 s;
        # no es una caída (sin traza). Con repeticiones <= 0 el ERROR incluye los dos valores.
        ctx.comprobar("Traceback" not in r["log"] + r["stderr"], "sin traza: no es una caída", r["stderr"][-300:])
        errores = [l.split(" - ERROR - ", 1)[1] for l in r["log"].splitlines() if " - ERROR - " in l]
        ctx.comprobar(bool(errores), "1 ERROR por vuelta sin reproducir", r["log"][-300:])
        if isinstance(v.get("directorio"), str):
            ctx.comprobar(all(v["directorio"] in e for e in errores), "el ERROR nombra el directorio", errores[:1])
        if isinstance(rep, int) and not isinstance(rep, bool) and rep <= 0:
            ctx.comprobar(all(_numero_suelto(_sin_rutas(e), rep) and _numero_suelto(_sin_rutas(e), _config_base()["repeticiones_gif"])
                              for e in errores), "el ERROR incluye repeticiones y repeticiones_gif", errores[:1])
    elif r["codigo"] != VIVO:
        _caida_registrada(ctx, r)


s.variantes("PF-17", "Valores absurdos en la configuración",
            [(f"{clave}: {nombre}", {clave: valor}) for clave, lista in _HOSTILES.items() for nombre, valor in lista],
            requisitos=["RF-19"])(_hostil)


# --- F4: imágenes, tamaños, archivos rotos y paneles --------------------------------------
# El panel real (LedMatrixAnimation.py) corre como __main__ en una copia temporal, con una tira
# simulada que graba lo que se pinta, time.sleep simulado y un /proc/uptime falso (Shutdown, T-35).
# El guion envuelve Animation para registrar, por archivo, frames, tamaño, modo y duración. Códigos
# de salida: 42 (seguía en marcha), 43 (esperando sin reproducir nada, T-23) o el real si cae.
GUION_F4 = r'''
import builtins, hashlib, io, json, logging, os, platform, runpy, sys, time, types

panel, salida, modo, limite = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
sys.path.insert(0, panel)
platform.system = lambda: "Linux"
abrir = builtins.open


def redirigido(ruta, *a, **k):
    if ruta == "/proc/uptime":
        # Una Pi tarda en arrancar y luego aguanta horas: T-35 no se apaga durante la prueba.
        return io.StringIO("2.50 1.00\n")
    if isinstance(ruta, str) and ruta.startswith("/home/pi/panel/"):
        ruta = os.path.join(panel, ruta[len("/home/pi/panel/"):])
    return abrir(ruta, *a, **k)


builtins.open = redirigido

esperas, esperas_test, cargas, pintados, leds_iniciales = [], [], [], [], []
shows = [0]
en_test = [False]


def volcar():
    with abrir(salida, "w", encoding="utf-8") as f:
        json.dump({"esperas": esperas, "esperas_test": esperas_test, "cargas": cargas, "shows": shows[0],
                   "pintados": pintados, "leds_iniciales": leds_iniciales}, f)


def parar(codigo):
    volcar()
    logging.shutdown()
    os._exit(codigo)


def dormir(segundos):
    # Las pausas de testPanels (2 s por panel) van aparte; la espera de 10 s de una
    # vuelta sin reproducir nada (T-23) es la que cuenta para el código 43.
    (esperas_test if en_test[0] else esperas).append(segundos)
    if segundos == 10 and esperas.count(10) >= 3:
        parar(43)
    if not segundos >= 0:
        raise ValueError("sleep length must be non-negative")
    if len(esperas) >= 20000:
        parar(45)


time.sleep = dormir


class Tira:
    def __init__(self, pin, total, **k):
        if modo == "ctrl-c":
            raise KeyboardInterrupt()
        if modo == "salida":
            raise SystemExit(0)
        self.total = total
        self.p = [0] * total

    def fill(self, color):
        self.p = [0] * self.total

    def __setitem__(self, i, v):
        self.p[i] = v

    def show(self):
        if modo == "tira-rota":
            raise RuntimeError("show roto: bus LED")
        # Los show() de testPanels (arranque) no cuentan como vuelta del bucle.
        if en_test[0]:
            return
        shows[0] += 1
        pintados.append(sum(1 for v in self.p if v))
        if shows[0] <= 6:
            leds_iniciales.append([[i, v] for i, v in enumerate(self.p) if v])
        if shows[0] >= limite:
            parar(42)


neopixel = types.ModuleType("neopixel")
neopixel.NeoPixel, neopixel.GRB = Tira, "GRB"
board = types.ModuleType("board")
board.D18 = 18
sys.modules["neopixel"], sys.modules["board"] = neopixel, board

import Animation as mod_animation
import AnimationServer as mod_server

# Marca los show() de testPanels para no confundirlos con la reproducción del bucle.
_orig_test = mod_server.AnimationServer.testPanels


def _test_registrado(self, panel):
    en_test[0] = True
    try:
        return _orig_test(self, panel)
    finally:
        en_test[0] = False


mod_server.AnimationServer.testPanels = _test_registrado

_Original = mod_animation.Animation


class Espia(_Original):
    """Animation con registro: anota frames, tamaño, modos y duración de cada archivo que carga."""

    def __init__(self, *a, **k):
        # Parada a mitad del bucle: KeyboardInterrupt en la carga la recoge start() (RS-2).
        if modo == "ctrl-c-mitad" and len(cargas) >= 2:
            raise KeyboardInterrupt()
        super().__init__(*a, **k)
        h = hashlib.sha256()
        for cuadro in self.frames:
            h.update(cuadro.tobytes())
        cargas.append({
            "fichero": os.path.basename(self.imagen_file),
            "ruta": self.imagen_file,
            "animado": bool(self.is_animated),
            "frames": len(self.frames),
            "tam": list(self.frames[0].size) if self.frames else None,
            "modos": sorted({c.mode for c in self.frames}),
            "sha": h.hexdigest(),
            "duraciones": sorted(set(self.frame_durations)),
        })


mod_animation.Animation = Espia

runpy.run_path(os.path.join(panel, "LedMatrixAnimation.py"), run_name="__main__")
'''


def _pil():
    from PIL import Image
    return Image


def _png(ruta, modo, size, color, pixeles=None):
    """Guarda un PNG del modo y tamaño dados; pixeles es {(x, y): color}."""
    Image = _pil()
    imagen = Image.new(modo, size, color)
    for xy, tono in (pixeles or {}).items():
        imagen.putpixel(xy, tono)
    imagen.save(ruta)
    return ruta


def _gif_estatico(ruta, size, color):
    Image = _pil()
    Image.new("RGB", size, color).save(ruta)
    return ruta


def _gif_animado(ruta, size, colores, duration=100):
    Image = _pil()
    cuadros = [Image.new("RGB", size, c) for c in colores]
    cuadros[0].save(ruta, save_all=True, append_images=cuadros[1:], duration=duration, loop=0)
    return ruta


def _gif_paleta(ruta, size, color=(255, 0, 0)):
    Image = _pil()
    Image.new("RGB", size, color).convert("P").save(ruta)
    return ruta


def _gif_animado_transparente(ruta, size, cuadros=3, duration=100):
    """GIF animado en modo P con el índice 0 (rojo) por transparencia y el resto verde."""
    Image = _pil()
    paleta = [0, 0, 0] * 256
    paleta[0:3], paleta[3:6] = [255, 0, 0], [0, 255, 0]
    fotogramas = []
    for _ in range(cuadros):
        imagen = Image.new("P", size, 1)
        imagen.putpalette(paleta)
        imagen.putpixel((0, 0), 0)
        fotogramas.append(imagen)
    fotogramas[0].save(ruta, save_all=True, append_images=fotogramas[1:], duration=duration,
                       loop=0, transparency=0)
    return ruta


def _lanzar_f4(ctx, escribir, cambios=None, modo="normal", limite=60):
    """Arranca el panel real en una copia temporal; escribir(dir) crea las imágenes de la carpeta."""
    with tempfile.TemporaryDirectory(prefix="panel f4 ñ ", ignore_cleanup_errors=True) as tmp:
        tmpdir = Path(tmp)
        panel = tmpdir / "panel"
        shutil.copytree(RAIZ / "raspberry-panel" / "panel", panel,
                        ignore=shutil.ignore_patterns("__pycache__", "*.log*", "*.pyc", "configuracion.json", "web"))
        ficheros = tmpdir / "ficheros"
        ficheros.mkdir()
        escribir(ficheros)
        datos = _config_base()
        datos["directorio"] = ficheros.as_posix()
        datos.update(cambios or {})
        (panel / "configuracion.json").write_text(json.dumps(datos), encoding="utf-8")
        salida = tmpdir / "registro.json"
        guion = tmpdir / "guion_f4.py"
        guion.write_text(GUION_F4, encoding="utf-8")
        try:
            r = subprocess.run([ctx.config.get("python", sys.executable), "-I", "-B", "-X", "utf8",
                                str(guion), str(panel), str(salida), modo, str(limite)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=LIMITE, cwd=tmpdir)
            codigo, err = r.returncode, r.stderr
        except subprocess.TimeoutExpired:
            codigo, err = None, ""
        if "ModuleNotFoundError" in err:
            raise Bloqueo("el intérprete no tiene las dependencias del panel (usar el de raspberry-panel/.venv): "
                          + err.strip().splitlines()[-1])
        registro = json.loads(salida.read_text(encoding="utf-8")) if salida.is_file() else {}
        log = ""
        lp = panel / "animation_panel.log"
        if lp.is_file():
            with lp.open("rb") as f:
                f.seek(max(lp.stat().st_size - 400_000, 0))
                log = f.read().decode("utf-8", "replace")
        return {"codigo": codigo, "stderr": err, "log": log, "dir_ficheros": ficheros.as_posix(), **registro}


def _carga(r, nombre):
    for c in r.get("cargas", []):
        if c["fichero"] == nombre:
            return c
    return None


def _matriz(ancho=24, alto=18, hor=2, ver=1, primer_led="LEFT", pos="BOTTOM"):
    """Mapa píxel->LED del panel (código real), para comprobar en qué LED cae un píxel."""
    panel_dir = str(RAIZ / "raspberry-panel" / "panel")
    if panel_dir not in sys.path:
        sys.path.insert(0, panel_dir)
    import Panel as panel_mod
    return panel_mod.Panel(ancho, alto, primer_led, ver, hor, pos).calculateMatrix()


@s.caso("PF-18", "Un GIF de un frame se muestra como imagen estática", requisitos=["RF-7"])
def pf18(ctx):
    def escribir(d):
        _gif_estatico(d / "a_48x18.gif", (48, 18), (255, 0, 0))
        _gif_estatico(d / "b_30x10.gif", (30, 10), (0, 255, 0))
        _gif_estatico(d / "c_1x1.gif", (1, 1), (0, 0, 255))
        _gif_estatico(d / "d_48x17.gif", (48, 17), (255, 255, 0))
        _gif_animado(d / "e_animado.gif", (30, 10), [(255, 0, 0), (0, 255, 0), (0, 0, 255)])

    r = _lanzar_f4(ctx, escribir, limite=40)
    ctx.igual(r["codigo"], VIVO, "el panel sigue en marcha (42)")
    for nombre, tam in (("a_48x18.gif", (48, 18)), ("b_30x10.gif", (30, 10)),
                        ("c_1x1.gif", (1, 1)), ("d_48x17.gif", (48, 17))):
        c = _carga(r, nombre)
        ctx.comprobar(c is not None, f"{nombre}: se carga")
        ctx.comprobar(c["animado"] is False, f"{nombre}: se trata como imagen estática")
        ctx.igual(c["frames"], 1, f"{nombre}: genera 1 frame")
        ctx.igual(c["tam"], list(tam), f"{nombre}: el frame mide lo mismo que la imagen")
        ctx.igual(c["modos"], ["RGB"], f"{nombre}: el frame sale en RGB")
        ctx.igual(c["duraciones"], [250], f"{nombre}: duración velocidad × 1000 = 250 ms")
    anim = _carga(r, "e_animado.gif")
    ctx.comprobar(anim is not None and anim["animado"] is True, "el GIF animado se reconoce animado")
    ctx.igual(anim["frames"], 3, "el animado conserva sus 3 frames")
    ctx.comprobar("Repetitions for this animation: 3" in r["log"], "el animado se repite repeticiones_gif = 3")
    ctx.comprobar("Repetitions for this animation: 1" in r["log"], "los estáticos se repiten repeticiones = 1")
    # Arriba a la izquierda: un solo píxel rojo en (0, 0) cae en matriz[0].
    m = _matriz()
    r2 = _lanzar_f4(ctx, lambda d: _png(d / "p.png", "RGB", (48, 18), (0, 0, 0), {(0, 0): (255, 0, 0)}), limite=3)
    ctx.igual(r2["codigo"], VIVO, "colocación: el panel sigue en marcha")
    ctx.igual(r2["pintados"][0], 1, "colocación: solo se enciende un LED")
    ctx.igual(r2["leds_iniciales"][0], [[m[0], 0xFF0000]], "colocación: el píxel (0, 0) cae en matriz[0]")


@s.caso("PF-19", "Un GIF mayor que el panel se reduce hasta caber", requisitos=["RF-8"])
def pf19(ctx):
    tamanos = {"100x100": (100, 100), "100x40": (100, 40), "100x37": (100, 37), "49x18": (49, 18),
               "48x19": (48, 19), "48x18": (48, 18), "100x1": (100, 1)}
    esperado = {"100x100": (18, 18), "100x40": (45, 18), "100x37": (48, 18), "49x18": (48, 18),
                "48x19": (45, 18), "48x18": (48, 18), "100x1": (48, 1)}

    def escribir(d):
        for nombre, size in tamanos.items():
            _gif_animado(d / f"a_{nombre}.gif", size, [(255, 0, 0), (0, 255, 0)], duration=100)
            _gif_estatico(d / f"e_{nombre}.gif", size, (0, 0, 255))

    r = _lanzar_f4(ctx, escribir, limite=200)
    ctx.igual(r["codigo"], VIVO, "el panel sigue en marcha (42)")
    ctx.comprobar("Traceback" not in r["log"] + r["stderr"], "sin IndexError ni traza")
    for nombre in tamanos:
        anim = _carga(r, f"a_{nombre}.gif")
        est = _carga(r, f"e_{nombre}.gif")
        ctx.comprobar(anim is not None and est is not None, f"{nombre}: animado y estático se cargan")
        ctx.igual(anim["tam"], list(esperado[nombre]), f"animado {nombre}: se reduce a {esperado[nombre]}")
        ctx.igual(est["tam"], list(esperado[nombre]), f"estático {nombre}: se reduce a {esperado[nombre]}")
        ctx.igual(anim["modos"], ["RGB"], f"animado {nombre}: RGB")
        ctx.igual(est["frames"], 1, f"estático {nombre}: 1 frame")
    ctx.comprobar(max(r["pintados"]) <= 48 * 18, "nunca se pinta más de la superficie del panel", max(r["pintados"]))


@s.caso("PF-20", "Un archivo roto entre válidos se omite con su causa", requisitos=["RF-9"])
def pf20(ctx):
    def escribir(d):
        _png(d / "a_ok.png", "RGB", (48, 18), (10, 20, 30))
        (d / "b_roto.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"esto no es un png valido" * 10)
        _gif_animado(d / "c_truncado.gif", (30, 10), [(255, 0, 0), (0, 255, 0), (0, 0, 255)], duration=50)
        datos = (d / "c_truncado.gif").read_bytes()
        (d / "c_truncado.gif").write_bytes(datos[:len(datos) // 2])
        _gif_animado(d / "d_ok.gif", (30, 10), [(255, 0, 0), (0, 255, 0)], duration=50)

    r = _lanzar_f4(ctx, escribir, limite=30)
    ctx.igual(r["codigo"], VIVO, "el bucle sigue con el archivo siguiente (42)")
    nombres = {c["fichero"] for c in r["cargas"]}
    ctx.comprobar("a_ok.png" in nombres and "d_ok.gif" in nombres, "los válidos se reproducen", sorted(nombres))
    ctx.comprobar("b_roto.png" not in nombres and "c_truncado.gif" not in nombres, "los rotos no se reproducen")
    ctx.comprobar("b_roto.png" in r["log"] and "ImageLoadError" in r["log"], "el .png roto deja la ruta y la causa")
    ctx.comprobar("c_truncado.gif" in r["log"], "el .gif truncado deja su ruta")
    ctx.comprobar("Traceback (most recent call last)" in r["log"], "la causa se registra con su traza")


@s.caso("PF-21", "Los archivos ilegibles se omiten enteros", requisitos=["RF-9"])
def pf21(ctx):
    def escribir(d):
        (d / "vacio.png").write_bytes(b"")
        (d / "vacio.gif").write_bytes(b"")
        _png(d / "cuerpo.png", "RGB", (48, 18), (10, 20, 30))
        datos = (d / "cuerpo.png").read_bytes()
        (d / "cuerpo.png").write_bytes(datos[:len(datos) // 2])  # cabecera válida, cuerpo cortado
        _gif_animado(d / "mitad.gif", (30, 10), [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)], duration=50)
        datos = (d / "mitad.gif").read_bytes()
        (d / "mitad.gif").write_bytes(datos[:len(datos) * 2 // 3])
        _png(d / "ok.png", "RGB", (30, 10), (5, 5, 5))

    r = _lanzar_f4(ctx, escribir, limite=10)
    ctx.igual(r["codigo"], VIVO, "el bucle sigue")
    nombres = {c["fichero"] for c in r["cargas"]}
    for roto in ("vacio.png", "vacio.gif", "cuerpo.png", "mitad.gif"):
        ctx.comprobar(roto in r["log"], f"{roto}: deja su causa en el log")
        ctx.comprobar(roto not in nombres, f"{roto}: no entrega frames (sin frames parciales)")
    ctx.comprobar("ok.png" in nombres, "el válido se reproduce")


@s.caso("PF-22", "Una vuelta sin reproducir nada espera 10 s", requisitos=["RF-9"])
def pf22(ctx):
    def vacio(d):
        pass

    def uno_roto(d):
        (d / "roto.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"malo" * 20)

    def todos_rotos(d):
        (d / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"malo" * 20)
        (d / "b.gif").write_bytes(b"GIF89a" + b"\x00" * 30)

    for etiqueta, escribir in (("vacío", vacio), ("un roto", uno_roto), ("todos rotos", todos_rotos)):
        r = _lanzar_f4(ctx, escribir, limite=5)
        ctx.igual(r["codigo"], ESPERANDO, f"{etiqueta}: espera 10 s entre vueltas (43 = esperando)")
        ctx.igual(r["esperas"], [10, 10, 10], f"{etiqueta}: 3 vueltas = 3 esperas de 10 s")
        ctx.comprobar(r["dir_ficheros"] in r["log"], f"{etiqueta}: el ERROR nombra el directorio")
        ctx.comprobar(r["log"].count("waiting 10 s") >= 1, f"{etiqueta}: el ERROR dice que espera 10 s")


@s.caso("PF-23", "Toda imagen se reproduce en RGB con la transparencia sobre negro", requisitos=["RF-10", "RF-17"])
def pf23(ctx):
    # (a) PNG de paleta de 408×18: 73 frames en RGB.
    r = _lanzar_f4(ctx, lambda d: _png(d / "paleta.png", "P", (408, 18), 3), limite=73)
    c = _carga(r, "paleta.png")
    ctx.igual(r["codigo"], VIVO, "paleta: el panel sigue en marcha")
    ctx.comprobar(c is not None, "paleta: se carga")
    ctx.igual(c["frames"], 73, "paleta 408×18: 73 frames (RN-1)")
    ctx.igual(c["modos"], ["RGB"], "paleta: los frames salen en RGB")
    # (b) PNG RGBA rojo con un píxel rojo transparente: ese LED queda apagado (control: los 864).
    m = _matriz()
    r = _lanzar_f4(ctx, lambda d: _png(d / "transp.png", "RGBA", (48, 18), (255, 0, 0, 255), {(0, 0): (255, 0, 0, 0)}), limite=3)
    ctx.igual(r["pintados"][0], 48 * 18 - 1, "RGBA transparente: el píxel transparente no enciende su LED")
    ctx.comprobar(m[0] not in [i for i, _ in r["leds_iniciales"][0]], "el LED del píxel transparente queda apagado")
    r = _lanzar_f4(ctx, lambda d: _png(d / "opaco.png", "RGBA", (48, 18), (255, 0, 0, 255)), limite=3)
    ctx.igual(r["pintados"][0], 48 * 18, "RGBA todo opaco (control): los 864 LED encendidos")
    ctx.comprobar(m[0] in [i for i, _ in r["leds_iniciales"][0]], "el píxel (0, 0) cae en matriz[0]")
    # (c) GIF de 1 frame en modo paleta: frames en RGB.
    r = _lanzar_f4(ctx, lambda d: _gif_paleta(d / "uno.gif", (30, 10)), limite=3)
    c = _carga(r, "uno.gif")
    ctx.comprobar(c is not None and c["modos"] == ["RGB"], "GIF de 1 frame en paleta: frame en RGB")
    # (d) GIF animado con transparencia: compuesto sobre negro (el píxel transparente no se enciende).
    r = _lanzar_f4(ctx, lambda d: _gif_animado_transparente(d / "transp.gif", (10, 10), cuadros=3), limite=20)
    ctx.igual(r["codigo"], VIVO, "GIF con transparencia: sigue en marcha")
    ctx.igual(r["pintados"][0], 10 * 10 - 1, "GIF con transparencia: 99 LED (el transparente, apagado)")


@s.caso("PF-24", "Los PNG de cualquier modo y ancho dan los frames de RN-1", requisitos=["RF-10", "RF-17"])
def pf24(ctx):
    anchos = {1: 1, 48: 1, 49: 1, 408: 73}
    rellenos = {"1": 1, "L": 120, "LA": (120, 255), "P": 3, "RGB": (10, 20, 30), "RGBA": (10, 20, 30, 255)}

    def escribir(d):
        for modo, relleno in rellenos.items():
            for ancho in anchos:
                _png(d / f"{modo}_{ancho}.png", modo, (ancho, 18), relleno)

    r = _lanzar_f4(ctx, escribir, limite=520)
    ctx.igual(r["codigo"], VIVO, "el panel sigue en marcha (42)")
    for modo in rellenos:
        for ancho, cuadros in anchos.items():
            c = _carga(r, f"{modo}_{ancho}.png")
            ctx.comprobar(c is not None, f"{modo} {ancho}px: se carga")
            ctx.igual(c["frames"], cuadros, f"{modo} {ancho}px: {cuadros} frame(s) (RN-1)")
            ctx.igual(c["tam"], [min(ancho, 48), 18], f"{modo} {ancho}px: frame de {min(ancho, 48)}×18")
            ctx.igual(c["modos"], ["RGB"], f"{modo} {ancho}px: RGB")
            ctx.igual(c["duraciones"], [250], f"{modo} {ancho}px: 250 ms")


@s.caso("PF-25", "Archivos y nombres hostiles no tumban ni cuelgan el panel", requisitos=["RF-9", "RF-10"])
def pf25(ctx):
    def escribir(d):
        (d / "bom.png").write_bytes(b"\xef\xbb\xbf" + b"no es una imagen")
        (d / "latin1.png").write_bytes("ñandú ç ".encode("latin-1") * 200)
        (d / "utf16.gif").write_bytes("texto cualquiera".encode("utf-16"))
        (d / "binario.png").write_bytes(bytes(range(256)) * 60)
        (d / "nul.gif").write_bytes(b"GIF89a" + b"\x00" * 80)
        (d / "linea.png").write_bytes(b"A" * (1024 * 1024))
        _png(d / "uno.png", "RGB", (1, 1), (255, 0, 0))
        _png(d / "miles.png", "RGB", (1000, 1000), (0, 128, 255))
        _png(d / "Foto Ñandú 2026.png", "RGB", (30, 10), (10, 20, 30))

    r = _lanzar_f4(ctx, escribir, limite=250)
    ctx.igual(r["codigo"], VIVO, "el panel sigue en marcha (42): ni se cae ni se cuelga")
    nombres = {c["fichero"] for c in r["cargas"]}
    for roto in ("bom.png", "latin1.png", "utf16.gif", "binario.png", "nul.gif", "linea.png"):
        ctx.comprobar(roto in r["log"], f"{roto}: deja su causa en el log")
        ctx.comprobar(roto not in nombres, f"{roto}: no se reproduce")
    ctx.comprobar("uno.png" in nombres, "un PNG de 1×1 sí se reproduce")
    miles = _carga(r, "miles.png")
    ctx.comprobar(miles is not None and miles["frames"] >= 190, "un PNG de miles de píxeles se reproduce",
                  miles["frames"] if miles else None)
    ctx.comprobar("Foto Ñandú 2026.png" in nombres, "nombre con espacios, acentos y mayúsculas")
    ctx.comprobar("Traceback" not in r["stderr"], "sin traza sin capturar por stderr")


@s.caso("PF-26", "La prueba de paneles admite cualquier número de paneles", requisitos=["RF-11"])
def pf26(ctx):
    def escribir(d):
        _png(d / "ok.png", "RGB", (48, 18), (30, 60, 90))

    for hor, ver, paneles in ((1, 1, 1), (2, 1, 2), (3, 2, 6)):
        r = _lanzar_f4(ctx, escribir, cambios={"panel_hor": hor, "panel_ver": ver}, limite=20)
        etiqueta = f"{hor}×{ver}"
        ctx.igual(r["codigo"], VIVO, f"{etiqueta}: el panel sigue en marcha")
        ctx.comprobar("Traceback" not in r["log"] + r["stderr"], f"{etiqueta}: sin IndexError ni traza")
        ctx.comprobar(f"=== Test de paneles individuales === {paneles} paneles" in r["log"],
                      f"{etiqueta}: prueba {paneles} panel(es)")
        nombres = ["Rojo", "Verde", "Azul", "Amarillo"]
        for n in range(paneles):
            ctx.comprobar(f"Encendiendo Panel {n} ({nombres[n % 4]} color)" in r["log"],
                          f"{etiqueta}: panel {n} en {nombres[n % 4]}")
        ctx.comprobar(f"P0=" in r["log"] and f"P{paneles - 1}=" in r["log"],
                      f"{etiqueta}: el log da los LED de los {paneles} panel(es)")
        ctx.igual(r["esperas_test"][:paneles], [2] * paneles, f"{etiqueta}: cada panel se enciende 2 s")


@s.caso("PF-27", "Tres vueltas con un archivo roto y parada a mitad", requisitos=["RF-9", "RF-17"])
def pf27(ctx):
    def escribir(d):
        (d / "roto.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"malo" * 20)
        _png(d / "z_ok.png", "RGB", (48, 18), (30, 60, 90))

    r = _lanzar_f4(ctx, escribir, limite=3)
    ctx.igual(r["codigo"], VIVO, "tres vueltas sin caer (42)")
    cargas = [c for c in r["cargas"] if c["fichero"] == "z_ok.png"]
    ctx.igual(len(cargas), 3, "el archivo válido se reproduce una vez por vuelta")
    ctx.igual([c["sha"] for c in cargas], [cargas[0]["sha"]] * 3, "el contenido es igual en las tres vueltas")
    errores = [l for l in r["log"].splitlines() if " - ERROR - " in l and "roto.png" in l]
    ctx.igual(len(errores), 3, "el archivo roto deja su causa en cada vuelta")
    causas = {re.sub(r"^\d{4}-\d{2}-\d{2} [\d,:]+ - ", "", l) for l in errores}
    ctx.comprobar(len(causas) == 1, "la causa es la misma las tres veces", sorted(causas)[:1])
    # Parada a mitad (KeyboardInterrupt en el bucle): start() la recoge y para sin ERROR.
    r2 = _lanzar_f4(ctx, lambda d: _png(d / "z_ok.png", "RGB", (48, 18), (30, 60, 90)),
                    modo="ctrl-c-mitad", limite=50)
    ctx.igual(r2["codigo"], 0, "KeyboardInterrupt a mitad: para sin traza (código 0)")
    ctx.comprobar(" - ERROR - " not in r2["log"], "sin línea ERROR en la parada a mitad", r2["log"][-200:])
    ctx.comprobar("Stopped" in r2["log"], "el log dice que el panel se paró")
    # Y una nueva ejecución correcta funciona.
    r3 = _lanzar_f4(ctx, escribir, limite=5)
    ctx.igual(r3["codigo"], VIVO, "nueva ejecución: sigue en marcha")
    ctx.comprobar(_carga(r3, "z_ok.png") is not None, "nueva ejecución: el archivo válido se reproduce")


if __name__ == "__main__":
    raise SystemExit(s.ejecutar())
