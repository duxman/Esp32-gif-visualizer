# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 21:36 +01:00
# Función: pruebas unitarias estáticas de T-46 (RF-20, RF-12, SEG-12): el texto de raspberry-panel/install.sh, sin ejecutarlo.
"""Pruebas de T-46 (DA-16, DA-17, DA-23): instalador ``install.sh``, comprobado leyendo su texto.

Esperado (ficha de T-46 «Hecho cuando», RF-20, RF-12, SEG-12, RN-17 y UAT-20 del análisis; DA-15,
DA-16, DA-17 y DA-23 y RG-5, RG-20, RG-22 y RG-24 de la arquitectura):

* Bash con ``set -Eeuo pipefail``, una función que anuncia cada paso y un ``trap ERR`` que nombra
  el paso que falló.
* Como root sale con código distinto de 0 sin tocar nada; antes de cambiar nada comprueba
  ``sudo -n true``, Python 3.11 o superior y las dos órdenes de DA-16.
* Crea ``panelweb`` (sin shell ni casa, fuera de ``sudo``, sin contraseña), añade ``pi`` a su grupo y
  deja las carpetas de DA-17 con sus dueños y modos (``2775`` para ``panel-datos`` y ``ficheros``,
  ``chmod o+x /home/pi`` solo si hace falta).
* Copia el código sin ``configuracion.json``, logs ni ``__pycache__``; la configuración solo si no
  existe; las imágenes solo si la carpeta falta o está vacía; no borra nada; crea el venv,
  instala ``requirements.txt`` y comprueba ``import board, neopixel``.
* La regla de sudoers (root, 0440, ``visudo -cf``) coincide con ``RESTART_COMMAND`` (WebActions.py) y
  ``SHUTDOWN_COMMAND`` (Shutdown.py) (RG-24), y es la única regla que escribe.
* Instala y habilita las dos unidades, coherentes con los ``.service`` del repositorio; muestra
  plazo y tiempo en marcha con ``Shutdown.py``; avisa si reiniciar apagará la Pi y de volver a
  entrar por SSH; su último paso reinicia ``panel-web.service`` y después ``panel.service``.
* Es repetible (idempotente), sin red peligrosa, sin contraseñas, sin abrir puertos, con mensajes
  en español y finales de línea LF.

LO QUE ESTAS PRUEBAS NO PUEDEN COMPROBAR (se leen líneas de texto; nada se ejecuta, RS-15):
que el script haga de verdad lo que dice (usuario creado, carpetas con sus dueños y modos, sudoers
aceptado por ``visudo``, unidades activas, venv e ``import board, neopixel`` en una Pi real), que
una segunda ejecución conserve configuración, logs e imágenes, y que ``panelweb`` llegue a sus
carpetas. Eso es UAT-20 y la verificación de F5, a mano por el usuario en la Pi. El orden de los
pasos solo se comprueba por la posición del texto en el archivo.

CONTRATO QUE ESTAS PRUEBAS FIJAN (criterio mínimo por defecto, no está en la arquitectura; anótalo
en «Notas» de T-46 antes de implementar):

* El primer comando es ``set -Eeuo pipefail`` y el archivo empieza con ``#!/usr/bin/env bash`` o
  ``#!/bin/bash`` y una cabecera (``Versión: X.Y.Z`` y ``Función:``) en sus primeras líneas.
* Los pasos se anuncian con una función propia (cualquier nombre) que asigna una variable con el
  nombre del paso, y el ``trap ERR`` usa esa variable. Se llama al menos 9 veces (DA-23 describe
  11 pasos).
* Las variables de shell de tipo ``NOMBRE=/ruta`` se resuelven antes de mirar rutas; lo asignado
  con ``$(...)`` no.
* Las comprobaciones previas de las dos órdenes de DA-16 usan ``-x``/``-e``/``-f`` o ``command -v``
  (o un ``for`` sobre ellas) y van antes de crear ``panelweb``.
* La advertencia de que reiniciar puede apagar la Pi y la de volver a entrar por SSH salen ANTES del
  último reinicio (si el plazo venció, la Pi se apaga en ese reinicio y no habría nada después).
* Tras el último ``systemctl restart`` solo hay mensajes.
* El archivo temporal de la regla de sudoers se crea con ``mktemp`` (nunca una ruta fija en ``/tmp``).
* Los comandos de red permitidos son los de ``pip`` (dependencias, RF-20: sin red, termina con
  código distinto de 0); nada de ``curl``, ``wget``, ``git clone`` ni ``apt``.
* Solo se borran temporales (``rm`` de algo con ``tmp``/``temp`` en el nombre).
* ``configuracion.json`` instalada queda con modo 0664 y grupo ``panelweb`` (DA-17, DA-22).
* No se pide dry-run: la ficha no lo pide, así que no se prueba.

Preguntas abiertas que NO se prueban: el texto exacto de los mensajes, el nombre de las funciones, si
se usa ``rsync`` o ``cp``, el nombre del archivo temporal, si ``install.sh`` crea ``web.log`` (la web
lo crea con ``UMask=0002``) y si el grupo ``panelweb`` lo crea ``useradd`` o ``groupadd``.

Seguridad de las pruebas: solo leen archivos; el único proceso que lanzan es ``bash -n`` (sintaxis,
sin ejecutar nada) y solo si hay un bash utilizable. Variable ``T46_INSTALL_SH``: solo para validar
estas pruebas contra un instalador de ejemplo fuera del producto; sin ella se prueba
``raspberry-panel/install.sh``.
"""
import ast
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ_PANEL = Path(__file__).resolve().parents[1]
CODIGO = RAIZ_PANEL / "panel"
INSTALL = Path(os.environ.get("T46_INSTALL_SH") or (RAIZ_PANEL / "install.sh"))

USUARIO_WEB = "panelweb"
UNIDADES = ("panel.service", "panel-web.service")
RUTA_PANEL = "/home/pi/panel"
RUTA_DATOS = "/home/pi/panel-datos"
RUTA_FICHEROS = "/home/pi/ficheros"
RUTA_VENV = "/home/pi/venv"
RUTA_SUDOERS = "/etc/sudoers.d/panel-web"
RUTA_UNIDADES = "/etc/systemd/system"
ORDEN_SYSTEMCTL = "/usr/bin/systemctl"
ORDEN_SHUTDOWN = "/usr/sbin/shutdown"

# Posición de orden: inicio de línea, tras ; & | ( { ` ! then do else if, o tras sudo con opciones.
_CMD = r"(?:^|[;&|({`!]|\bthen\b|\bdo\b|\belse\b|\bif\b|\bsudo\b(?:\s+-\S+)*)\s*(?:\S*/)?"


# --------------------------------------------------------------------------- utilidades


def _cargar():
    if not INSTALL.is_file():
        pytest.fail("%s no existe (T-46 lo crea)" % INSTALL)
    return INSTALL.read_bytes()


def _sin_comentarios(texto):
    """Sin la línea del intérprete ni las líneas de comentario, y con las continuaciones ``\\`` unidas."""
    lineas = [l for l in texto.splitlines() if not l.lstrip().startswith("#")]
    return re.sub(r"\\\n[ \t]*", " ", "\n".join(lineas))


def _asignaciones(texto):
    """``NOMBRE=valor`` simples (sin ``$(`` ni acentos graves); la primera asignación manda."""
    patron = re.compile(
        r"^[ \t]*(?:(?:readonly|declare\s+-r|export|local)\s+)?([A-Za-z_]\w*)="
        r"(?:\"([^\"\n]*)\"|'([^'\n]*)'|([^\s;&|()$`\"']+))\s*(?:#.*)?$",
        re.M,
    )
    valores = {}
    for m in patron.finditer(texto):
        valor = next(g for g in m.groups()[1:] if g is not None)
        if "$(" in valor or "`" in valor:
            continue
        valores.setdefault(m.group(1), valor)
    return valores


def _expandir(texto):
    valores = _asignaciones(texto)
    for _ in range(6):
        nuevo = re.sub(
            r"\$\{(\w+)\}|\$(\w+)",
            lambda m: valores.get(m.group(1) or m.group(2), m.group(0)),
            texto,
        )
        if nuevo == texto:
            break
        texto = nuevo
    return texto


def _usa(nombre, codigo):
    """True si ``nombre`` aparece en posición de orden (no dentro de un mensaje)."""
    return re.search(_CMD + re.escape(nombre) + r"(?![\w.-])", codigo, re.M) is not None


def _ruta_en(texto, ruta):
    return re.search(re.escape(ruta) + r"(?![\w.-])", texto) is not None


def _pos(patron, texto, flags=re.M):
    m = re.search(patron, texto, flags)
    return m.start() if m else -1


def _lineas_cerca(codigo, patron, antes=6, despues=6):
    """Texto de las ventanas de líneas alrededor de cada línea que casa con ``patron``."""
    lineas = codigo.splitlines()
    vistas = set()
    for i, linea in enumerate(lineas):
        if re.search(patron, linea):
            vistas.update(range(max(0, i - antes), min(len(lineas), i + despues + 1)))
    return "\n".join(lineas[i] for i in sorted(vistas))


def _mutadores(texto):
    return re.compile(
        _CMD + r"(?:sudo|mkdir|cp|install|chmod|chown|useradd|adduser|usermod|groupadd|tee|rm|mv|ln|pip|pip3|rsync)(?![\w.-])",
        re.M,
    ).search(texto)


def _comando_de(archivo, nombre):
    arbol = ast.parse((CODIGO / archivo).read_text(encoding="utf-8"))
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign) and any(isinstance(t, ast.Name) and t.id == nombre for t in nodo.targets):
            return ast.literal_eval(nodo.value)
    pytest.fail("%s no define %s" % (archivo, nombre))


def _unidad(nombre):
    ruta = CODIGO / nombre
    assert ruta.is_file(), "%s no existe" % ruta
    claves = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*([A-Za-z]+)=(.*)$", linea)
        if m:
            claves.setdefault(m.group(1), []).append(m.group(2).strip())
    return claves


@pytest.fixture
def crudo():
    return _cargar()


@pytest.fixture
def texto(crudo):
    return crudo.decode("utf-8")  # UTF-8 estricto: si no, falla


def _sin_heredocs(texto):
    """Quita el cuerpo de los heredocs (la regla de sudoers, el Python incrustado): no son órdenes del script."""
    salida, fin = [], None
    for linea in texto.split("\n"):
        if fin is not None:
            if linea.strip() == fin:
                fin = None
            continue
        salida.append(linea)
        m = re.search(r"<<-?\s*[\"']?(\w+)[\"']?", linea)
        if m:
            fin = m.group(1)
    return "\n".join(salida)


@pytest.fixture
def plano(texto):
    """El script sin comentarios y sin resolver variables."""
    return _sin_comentarios(texto)


@pytest.fixture
def codigo(plano):
    """El script sin comentarios, con las variables simples resueltas."""
    return _expandir(plano)


@pytest.fixture
def ejecutable(plano):
    """Como ``codigo`` pero sin el cuerpo de los heredocs: solo lo que el shell ejecuta."""
    return _expandir(_sin_heredocs(plano))


# --------------------------------------------------------------------------- formato


def test_existe_y_tiene_cabecera_de_bash(texto):
    lineas = texto.splitlines()
    assert lineas[0] in ("#!/usr/bin/env bash", "#!/bin/bash"), "falta el intérprete bash en la primera línea"
    cabecera = "\n".join(lineas[:15])
    assert re.search(r"(?i)versi[oó]n\s*[:=]?\s*v?\d+\.\d+\.\d+", cabecera), "falta «Versión: X.Y.Z» en la cabecera"
    assert re.search(r"(?i)funci[oó]n\s*[:=]", cabecera), "falta «Función:» en la cabecera"


def test_utf8_estricto_sin_bom_ni_nul(crudo):
    assert not crudo.startswith(b"\xef\xbb\xbf"), "BOM: bash no reconoce la primera línea"
    assert b"\x00" not in crudo
    crudo.decode("utf-8")


def test_finales_de_linea_lf_sin_cr(crudo):
    # DA-15 / T-29: con CRLF, bash falla con «\r: orden no encontrada» en la Pi.
    assert b"\r" not in crudo, "el script tiene CR (CRLF)"
    assert crudo.endswith(b"\n"), "falta el salto de línea final"


def test_sintaxis_valida_con_bash_n(crudo):
    bash = shutil.which("bash")
    if not bash:
        pytest.skip("no hay bash en este equipo; la sintaxis queda para la Pi (UAT-20)")
    try:
        r = subprocess.run([bash, "-n"], input=crudo, capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        pytest.skip("bash no se puede lanzar en este equipo")
    err = r.stderr.decode("utf-8", errors="replace")
    if r.returncode != 0 and not re.search(r"syntax error|unexpected|EOF|sintaxis|inesperad", err, re.I):
        pytest.skip("bash no es utilizable aquí (¿lanzador de WSL?): %s" % err[:120])
    assert r.returncode == 0, "bash -n dice: %s" % err[:300]


# --------------------------------------------------------------------------- modo estricto y pasos


def test_modo_estricto_es_el_primer_comando(codigo):
    primera = next((l.strip() for l in codigo.splitlines() if l.strip()), "")
    assert re.match(r"^set\s+-Eeuo\s+pipefail\b", primera), "el primer comando debe ser set -Eeuo pipefail, es: %r" % primera


def test_trap_err_nombra_el_paso_que_falla(plano):
    codigo = plano  # sin resolver variables: la del paso cambia mientras corre
    m = re.search(r"^\s*trap\s+(?:'([^']*)'|\"([^\"]*)\"|(\w+))\s+ERR\b", codigo, re.M)
    assert m, "falta trap ... ERR"
    manejador = next(g for g in m.groups() if g)
    cuerpo = manejador
    if re.fullmatch(r"\w+", manejador):  # nombre de función
        f = re.search(r"^[ \t]*(?:function\s+)?%s\s*\(\)\s*\{(.*?)^\}" % re.escape(manejador), codigo, re.M | re.S)
        assert f, "el trap ERR llama a %s pero no se define" % manejador
        cuerpo = f.group(1)
    variables = re.findall(r"\$\{?([A-Za-z_]\w*)", cuerpo)
    assert variables, "el trap ERR no usa ninguna variable con el nombre del paso"
    asignadas = {v for v in variables if re.search(r"^[ \t]*(?:\w+\s+)?%s=" % re.escape(v), codigo, re.M)}
    assert asignadas, "ninguna variable del trap (%s) se asigna en el script" % variables
    assert re.search(r"\bexit\b", cuerpo) or re.search(r"(?m)^set\s+-\w*e", codigo), "el fallo debe terminar con código distinto de 0"


def test_cada_paso_se_anuncia_con_una_funcion(plano):
    codigo = plano
    funciones = re.findall(r"^[ \t]*(?:function\s+)?([A-Za-z_]\w*)\s*\(\)\s*\{", codigo, re.M)
    candidatas = []
    for nombre in funciones:
        f = re.search(r"^[ \t]*(?:function\s+)?%s\s*\(\)\s*\{(.*?)^\}" % re.escape(nombre), codigo, re.M | re.S)
        cuerpo = f.group(1) if f else ""
        if re.search(r"\b(echo|printf)\b", cuerpo) and re.search(r"^[ \t]*(?:\w+\s+)?[A-Za-z_]\w*=", cuerpo, re.M):
            llamadas = len(re.findall(r"^[ \t]*%s\b" % re.escape(nombre), codigo, re.M))
            candidatas.append((nombre, llamadas))
    assert candidatas, "no hay función que anuncie y recuerde el paso (echo/printf y una asignación)"
    assert max(n for _, n in candidatas) >= 9, "se anuncia en pocos pasos (DA-23 describe 11): %s" % candidatas


# --------------------------------------------------------------------------- root y comprobaciones previas


def test_como_root_sale_con_codigo_distinto_de_cero(codigo):
    m = re.search(r"\bid\s+-u\b|\$EUID|\$\{EUID\}|\bwhoami\b|\bid\s+-un\b", codigo)
    assert m, "no comprueba si es root"
    ventana = re.split(r"\bfi\b", codigo[m.start():m.start() + 400])[0]  # solo el bloque del «if»
    assert re.search(r"\bexit\s+(?:[1-9]\d*|\$\{?\w+\}?)", ventana), "tras comprobar root debe haber exit con código distinto de 0"
    assert re.search(r"(?i)root", ventana), "el mensaje debe decir que no se ejecuta como root"
    assert not re.search(r"\bexit\s+0\b", ventana), "salir con 0 como root no vale"


def test_antes_de_cambiar_nada_comprueba_sudo_python_y_ordenes(ejecutable):
    codigo = ejecutable
    raiz = _pos(r"\bid\s+-u\b|\$EUID|\$\{EUID\}|\bwhoami\b|\bid\s+-un\b", codigo)
    sudo_n = _pos(r"\bsudo\s+-n\s+true\b", codigo)
    python = _pos(r"\bversion_info\b", codigo)
    usuario = _pos(_CMD + r"(?:useradd|adduser)(?![\w.-])", codigo)
    assert raiz >= 0 and sudo_n >= 0 and python >= 0 and usuario >= 0, (
        "falta alguna comprobación previa: raíz=%d sudo -n true=%d version_info=%d useradd=%d" % (raiz, sudo_n, python, usuario)
    )
    assert raiz < sudo_n < usuario, "el orden debe ser: root, sudo -n true, y luego cambios"
    assert raiz < python < usuario, "la versión de Python se comprueba tras root y antes de crear el usuario"
    for orden in (ORDEN_SYSTEMCTL, ORDEN_SHUTDOWN):
        p = min(
            [x for x in (
                _pos(r"(?:-[xefsL]\s+[\"']?|command\s+-v\s+[\"']?|test\s+-\w\s+[\"']?)" + re.escape(orden), codigo),
                _pos(r"\bfor\s+\w+\s+in\s+[^\n;]*?" + re.escape(orden), codigo),
            ) if x >= 0],
            default=-1,
        )
        assert p >= 0, "no comprueba que existe %s (DA-16, RG-5)" % orden
        assert raiz < p < usuario, "%s se comprueba tras root y antes de crear el usuario" % orden


def test_comprueba_python_3_11_o_superior(codigo):
    ventana = _lineas_cerca(codigo, r"version_info", antes=3, despues=3)
    assert re.search(r"\(?\s*3\s*,\s*11\s*\)?|3\.11", ventana), "no compara con Python 3.11"
    assert re.search(r"\bpython3\b|\bpython\b", ventana)
    assert not re.search(r"\|\|\s*(?:true|:)\b", ventana), "no puede ignorar el fallo de la comprobación de Python"


def test_sin_ignorar_fallos_de_comprobaciones_criticas(codigo):
    for linea in codigo.splitlines():
        if re.search(r"visudo|\bpip3?\b|import\s+board|sudo\s+-n\s+true|version_info", linea):
            assert not re.search(r"\|\|\s*(?:true|:)(?![\w])", linea), "ignora un fallo crítico: %r" % linea


# --------------------------------------------------------------------------- usuario panelweb


def test_crea_panelweb_sin_shell_ni_casa_y_solo_si_no_existe(codigo):
    lineas = [l for l in codigo.splitlines() if re.search(_CMD + r"(?:useradd|adduser)(?![\w.-])", l) and USUARIO_WEB in l]
    assert lineas, "no crea el usuario %s" % USUARIO_WEB
    linea = " ".join(lineas)
    assert re.search(r"--system\b|\s-r\b", linea), "debe ser usuario de sistema"
    assert re.search(r"--no-create-home\b|\s-M\b", linea), "sin casa"
    assert not re.search(r"--create-home\b|\s-m\b", linea), "no debe crear casa"
    assert re.search(r"(?:--shell|-s)[ =]\s*[\"']?(?:/usr/sbin/nologin|/sbin/nologin|/usr/sbin/nologin|/bin/false|/usr/bin/false)", linea) or re.search(
        r"--disabled-login", linea
    ), "sin shell de acceso"
    guarda = _lineas_cerca(codigo, r"(?:useradd|adduser)\b[^\n]*" + USUARIO_WEB, antes=3, despues=0)
    assert re.search(r"\bid\s+(?:-u\s+|-g\s+)?[\"']?%s\b|getent\s+passwd\s+%s\b" % (USUARIO_WEB, USUARIO_WEB), guarda), (
        "no está protegido por «ya existe»: repetir el script fallaría"
    )


def test_panelweb_fuera_de_sudo_y_sin_contrasena(codigo):
    for linea in codigo.splitlines():
        if USUARIO_WEB in linea and re.search(r"useradd|adduser|usermod|gpasswd", linea):
            sin_sudo = re.sub(r"^\s*(?:(?:then|do)\s+)?sudo\s+(?:-\S+\s+)*", "", linea, count=1)
            assert not re.search(r"(?:^|[\s,=])(?:sudo|wheel|admin|adm|root)(?=[\s,]|$)", sin_sudo.replace(USUARIO_WEB, "")), (
                "panelweb no debe estar en grupos de administración: %r" % linea
            )
            assert not re.search(r"\s-p\b|--password\b", linea), "sin contraseña: %r" % linea
    assert not _usa("chpasswd", codigo) and not _usa("passwd", codigo), "el instalador no pone contraseñas"
    assert not re.search(r"(?i)\b(password|passwd|secret|api[_-]?key|token)\s*=\s*\S", codigo), "hay una contraseña o secreto en el script"


def test_anade_pi_al_grupo_de_panelweb(codigo):
    assert re.search(
        r"\busermod\s+(?:-aG|-a\s+-G|--append\s+--groups)\s+%s\s+pi\b" % USUARIO_WEB, codigo
    ), "falta usermod -aG panelweb pi (DA-17)"


# --------------------------------------------------------------------------- carpetas y permisos


def test_carpetas_con_sus_duenos_y_modos(codigo):
    assert re.search(r"\bmkdir\s+(?:-\w*p\w*|--parents)\b|\binstall\s+-\w*d", codigo), "las carpetas se crean con mkdir -p o install -d (repetible)"
    for ruta in (RUTA_PANEL, RUTA_DATOS, RUTA_FICHEROS):
        assert _ruta_en(codigo, ruta), "no menciona %s" % ruta
    for ruta in (RUTA_DATOS, RUTA_FICHEROS):
        cerca = _lineas_cerca(codigo, re.escape(ruta) + r"(?![\w.-])")
        assert re.search(r"\b2775\b", cerca), "%s debe quedar con modo 2775 (setgid, DA-17)" % ruta
        assert re.search(r"pi:%s\b|-o\s+pi\s+-g\s+%s\b|-g\s+%s\b" % (USUARIO_WEB, USUARIO_WEB, USUARIO_WEB), cerca), (
            "%s debe quedar con dueño pi y grupo %s" % (ruta, USUARIO_WEB)
        )
    cerca = _lineas_cerca(codigo, re.escape(RUTA_PANEL) + r"(?![\w.-])")
    assert re.search(r"\b0?755\b", cerca), "%s debe quedar con modo 0755" % RUTA_PANEL


def test_paso_en_home_pi_solo_si_hace_falta_y_sin_lectura(codigo):
    m = re.search(r"\bchmod\s+(?:-\w+\s+)*o\+x\s+[\"']?/home/pi[\"']?(?=\s|$|;|&)", codigo, re.M)
    assert m, "falta chmod o+x /home/pi (PQ-9, RG-20)"
    antes = codigo[max(0, m.start() - 300):m.start() + 80]
    assert re.search(r"\bstat\b|\[\s*(?:!\s*)?-|\btest\b|\bif\b|\bnamei\b", antes), "debe hacerlo solo si hace falta (comprobar antes)"
    for linea in codigo.splitlines():
        if re.search(r"\b(?:chmod|chown)\b", linea) and re.search(r"[\"'\s]/home/pi[\"']?(?=\s|$|;|&)", linea + " "):
            assert re.search(r"\bo\+x\b", linea) or re.search(r"\bchown\b", linea) is None, (
                "solo se permite o+x sobre /home/pi, sin lectura: %r" % linea
            )
            assert "-R" not in linea, "nunca recursivo sobre /home/pi: %r" % linea


def test_sin_escritura_para_otros_ni_modos_abiertos(codigo):
    malos = []
    for linea in codigo.splitlines():
        if not re.search(r"\b(chmod|install|mkdir)\b", linea):
            continue
        for m in re.finditer(r"(?:\bchmod\s+(?:-\w+\s+)*|\s-m\s*=?|--mode[= ])[\"']?([0-7]{3,4})\b", linea):
            if int(m.group(1)[-1]) & 2:
                malos.append(linea)
        for m in re.finditer(r"\bchmod\s+(?:-\w+\s+)*([ugoa]*[+=][rwxXst]+)", linea):
            quien = re.match(r"[ugoa]*", m.group(1)).group()
            permisos = m.group(1)[len(quien):].lstrip("+=")
            if ("o" in quien or "a" in quien or quien == "") and "w" in permisos:
                malos.append(linea)
    assert not malos, "modo con escritura para otros: %s" % malos


def test_ni_chmod_ni_chown_recursivos_fuera_de_las_carpetas_del_panel(codigo):
    for linea in codigo.splitlines():
        if re.search(r"\b(?:chmod|chown)\s+(?:-\w*R\w*|--recursive)\b", linea):
            assert not re.search(r"[\s\"'](?:/|/home|/home/pi|/etc|/usr|/var)/?[\"']?(?=\s|$|;|&)", linea + " "), (
                "recursivo sobre una ruta general: %r" % linea
            )


# --------------------------------------------------------------------------- copia del código, configuración e imágenes


def test_el_codigo_se_copia_sin_configuracion_logs_ni_pycache(codigo):
    assert re.search(r"\b(?:cp|rsync|install|tar)\b", codigo), "no copia nada"
    for excluido in ("configuracion.json", "__pycache__"):
        assert excluido in codigo, "no menciona qué excluir: %s" % excluido
    assert re.search(r"\*\.log\b|\.log\b", codigo), "no excluye los logs"
    cerca = _lineas_cerca(codigo, r"__pycache__", antes=4, despues=4)
    assert re.search(r"exclude|-not\s+-name|!\s+-name|-prune|-name|case|\bif\b|\[\[|--filter", cerca), "__pycache__ no parece excluido de la copia"
    assert _ruta_en(codigo, RUTA_PANEL)


def test_configuracion_solo_si_no_existe_con_su_dueno_y_modo(codigo):
    lineas = codigo.splitlines()
    copias = [i for i, l in enumerate(lineas) if "configuracion.json" in l and re.search(r"\b(?:cp|install|rsync|cat|tee)\b", l) and not re.search(r"exclude", l)]
    assert copias, "no instala configuracion.json"
    ventana = "\n".join("\n".join(lineas[max(0, i - 4):i + 2]) for i in copias)
    assert re.search(r"-[efs]\s|\bcp\s+(?:-\w*n\w*|--no-clobber)\b|--ignore-existing|\btest\s+-|\[\s*!", ventana), (
        "debe copiarla solo si no existe (RN-17): conservar la configuración instalada"
    )
    assert re.search(r"\b0?664\b", ventana), "configuracion.json debe quedar con modo 0664 (DA-17)"
    assert re.search(r"pi:%s\b|-g\s+%s\b|chgrp\s+%s\b" % (USUARIO_WEB, USUARIO_WEB, USUARIO_WEB), ventana + "\n" + _lineas_cerca(codigo, r"panel-datos", 6, 6)), (
        "configuracion.json debe quedar en el grupo %s" % USUARIO_WEB
    )
    assert not re.search(r">\s*\S*(?:configuracion\.json|\.log)\b", codigo), "no redirige (> o >>) sobre la configuración ni los logs"


def test_imagenes_solo_si_la_carpeta_falta_o_esta_vacia_y_de_primer_nivel(codigo):
    lineas = codigo.splitlines()
    copias = [i for i, l in enumerate(lineas) if re.search(r"\bficheros\b", l) and re.search(r"\b(?:cp|install|rsync)\b", l)]
    assert copias, "no copia las imágenes de ficheros/ (RN-17)"
    ventana = "\n".join("\n".join(lineas[max(0, i - 6):i + 2]) for i in copias)
    assert re.search(r"ls\s+-\w*A|find\b[^\n]*(?:-mindepth|-quit)|compgen\s+-G|\[\s+-z\b|-z\s+[\"']?\$\(|\[\s*!?\s*-d\b|nullglob|-n\s+[\"']?\$\(", ventana), (
        "no comprueba que la carpeta de destino falte o esté vacía"
    )
    for i in copias:
        for m in re.finditer(r"\b(?:cp|rsync|install)\b((?:\s+-[-\w=]+)*)", lineas[i]):
            assert not re.search(r"(?<![\w-])-[A-Za-z]{0,4}[rRa][A-Za-z]{0,4}(?![\w-])|--recursive|--archive", m.group(1)), (
                "solo el primer nivel de ficheros/, sin recursividad: %r" % lineas[i]
            )


def test_no_borra_nada(codigo):
    assert not re.search(_CMD + r"(?:rmdir|unlink|shred|truncate)(?![\w.-])", codigo, re.M), "no borra carpetas ni archivos (RN-17)"
    assert not re.search(r"\bfind\b[^\n]*(?:-delete|-exec\s+rm)", codigo), "find -delete"
    assert not re.search(r"\brsync\b[^\n]*--(?:delete|remove-source-files)", codigo), "rsync --delete"
    for linea in codigo.splitlines():
        if _usa("rm", linea):
            assert re.search(r"(?i)tmp|temp|mktemp", linea), "borra algo que no es un temporal: %r" % linea
            assert not re.search(r"/home|/etc|\*|panel|ficheros|venv", linea), "borra una ruta del producto: %r" % linea


# --------------------------------------------------------------------------- venv y dependencias


def test_venv_repetible_e_instala_requirements_dentro_del_venv(codigo):
    cerca = _lineas_cerca(codigo, r"-m\s+venv\b|\bvirtualenv\b", antes=3, despues=1)
    assert re.search(r"-m\s+venv\b", cerca), "falta python3 -m venv"
    assert _ruta_en(cerca, RUTA_VENV), "el venv debe ser %s" % RUTA_VENV
    assert re.search(r"-[xdef]\s|\[\s*!|\bif\b|\btest\b", cerca), "debe crear el venv solo si falta (repetible)"
    pip = [l for l in codigo.splitlines() if re.search(r"\bpip3?\b[^\n]*\binstall\b", l)]
    assert pip, "no instala las dependencias"
    for l in pip:
        assert _ruta_en(l, RUTA_VENV) or re.search(r"\bvenv\b", l), "pip debe ser el del venv: %r" % l
        assert re.search(r"-r\s+[\"']?\S*requirements\.txt", l), "debe instalar -r requirements.txt: %r" % l
        assert not re.search(r"\bsudo\b|--break-system-packages|--user\b", l), "pip sin sudo ni fuera del venv: %r" % l
    assert not re.search(r"\bsudo\b[^\n]*\bvenv\b", codigo), "el venv es de pi, no de root"


def test_comprueba_import_board_neopixel_con_el_python_del_venv(codigo):
    cerca = _lineas_cerca(codigo, r"import\s+board\s*,\s*neopixel", antes=2, despues=2)
    assert re.search(r"import\s+board\s*,\s*neopixel", cerca), "falta import board, neopixel (RG-19)"
    assert _ruta_en(cerca, RUTA_VENV) or "venv" in cerca, "debe usar el python del venv"
    assert not re.search(r"\|\|\s*(?:true|:)\b", cerca)


# --------------------------------------------------------------------------- sudoers (RG-24, SEG-12)


def _regla(codigo):
    m = re.search(r"%s\s+ALL=(\([^)]*\))\s+(?:NOPASSWD:)?\s*([^\n\"'\\]*)" % USUARIO_WEB, codigo)
    assert m, "no escribe la regla de sudoers de %s" % USUARIO_WEB
    return m


def test_la_regla_de_sudoers_coincide_con_las_ordenes_del_codigo(codigo):
    # RG-24 / ficha de T-46: la regla se compara con RESTART_COMMAND y SHUTDOWN_COMMAND.
    reinicio = " ".join(_comando_de("WebActions.py", "RESTART_COMMAND"))
    apagado = " ".join(_comando_de("Shutdown.py", "SHUTDOWN_COMMAND"))
    assert reinicio == "/usr/bin/systemctl restart panel.service" and apagado == "/usr/sbin/shutdown -h now", (
        "las órdenes del código cambiaron; revisar DA-16 y esta prueba: %r %r" % (reinicio, apagado)
    )
    m = _regla(codigo)
    assert m.group(1) == "(root)", "la web ejecuta como root, sin otros usuarios"
    ordenes = [re.sub(r"\s+", " ", o.strip()) for o in m.group(2).split(",") if o.strip()]
    assert sorted(ordenes) == sorted([reinicio, apagado]), "la regla de sudoers no coincide con el código: %r" % ordenes
    assert len(re.findall(r"%s\s+ALL=" % USUARIO_WEB, codigo)) == 1, "debe haber una única regla"


def test_la_regla_de_sudoers_no_da_nada_mas(codigo):
    assert "NOPASSWD" in codigo
    assert not re.search(r"NOPASSWD:\s*ALL\b", codigo), "NOPASSWD: ALL"
    m = _regla(codigo)
    assert "*" not in m.group(2) and "ALL" not in m.group(2), "sin comodines ni ALL en las órdenes"
    for linea in codigo.splitlines():
        if re.search(r"\bALL\s*=", linea):
            assert linea.strip().startswith(USUARIO_WEB) or USUARIO_WEB in linea.split("ALL")[0][-20:], (
                "la regla es solo para %s: %r" % (USUARIO_WEB, linea)
            )
    assert not re.search(r"(?m)^[ \t]*(?:pi|%\w+|ALL)\s+ALL\s*=", codigo), "no toca a pi ni a grupos en sudoers"


def test_sudoers_validado_con_visudo_instalado_en_su_sitio_con_modo_0440(codigo):
    assert _ruta_en(codigo, RUTA_SUDOERS), "debe instalar %s" % RUTA_SUDOERS
    visudo = _pos(r"\bvisudo\s+(?:-\w*c\w*f|-c\s+-f|-cf|--check\s+--file)", codigo)
    assert visudo >= 0, "falta visudo -cf"
    destino = min(
        [x for x in (_pos(r"(?:\binstall\b|\bmv\b|\bcp\b|\btee\b)[^\n]*" + re.escape(RUTA_SUDOERS), codigo),) if x >= 0],
        default=-1,
    )
    assert destino >= 0, "no se ve la orden que coloca el archivo de sudoers"
    assert visudo < destino, "visudo -cf debe ir antes de instalar el archivo en /etc/sudoers.d"
    cerca = _lineas_cerca(codigo, re.escape(RUTA_SUDOERS) + r"(?![\w.-])", antes=4, despues=4)
    assert re.search(r"\b0?440\b", cerca), "el archivo de sudoers debe quedar con modo 0440"
    assert re.search(r"-o\s+root\b|root:root|chown\s+root\b", cerca), "el archivo de sudoers debe ser de root"
    assert not re.search(r"[\"'\s]/etc/sudoers(?![\w.])", codigo), "no toca /etc/sudoers"
    assert not re.search(re.escape(RUTA_SUDOERS) + r"[.~]", codigo), "sudoers.d ignora los archivos con . o ~; sin temporales ahí"
    assert not re.search(r"[\"'\s]/tmp/\S", codigo), "ruta fija en /tmp: usa mktemp"
    assert _pos(r"\bmktemp\b", codigo) >= 0, "el archivo temporal de la regla se crea con mktemp"


def test_muestra_los_permisos_de_sudo_de_panelweb(codigo):
    assert re.search(r"\bsudo\s+(?:-n\s+)?-l\s+-U\s+%s\b" % USUARIO_WEB, codigo), "falta sudo -n -l -U panelweb (RG-5, SEG-12)"


# --------------------------------------------------------------------------- unidades


def test_los_usuarios_y_rutas_son_los_de_los_service(codigo):
    web = _unidad("panel-web.service")
    panel = _unidad("panel.service")
    assert panel["User"] == ["root"] and web["User"] == [USUARIO_WEB] and web["Group"] == [USUARIO_WEB], "las unidades cambiaron; revisar esta prueba"
    assert re.search(r"(?:useradd|adduser)\b[^\n]*\b%s\b" % re.escape(web["User"][0]), codigo), "el usuario creado no es el User= de panel-web.service"
    assert re.search(r"pi:%s\b|-g\s+%s\b|-aG\s+%s\b" % ((web["Group"][0],) * 3), codigo), "el grupo de las carpetas no es el Group= de panel-web.service"
    config = panel["Environment"][0].split("=", 1)[1]
    assert config == web["Environment"][0].split("=", 1)[1], "las dos unidades deben compartir PANEL_CONFIG"
    assert config.rsplit("/", 1)[0] == RUTA_DATOS and config.endswith("/configuracion.json")
    assert _ruta_en(codigo, RUTA_DATOS) and "configuracion.json" in codigo
    python = web["ExecStart"][0].split()[0]
    assert python == RUTA_VENV + "/bin/python3" and web["ExecStart"][0].split()[1] == RUTA_PANEL + "/WebServer.py"
    assert _ruta_en(codigo, RUTA_VENV), "el venv no es el que usan las unidades"
    assert web["WorkingDirectory"] == [RUTA_PANEL] == panel["WorkingDirectory"]
    assert panel["ExecStart"][0].split()[1:] == [RUTA_PANEL + "/LedMatrixAnimation.py"]
    assert _ruta_en(codigo, RUTA_PANEL), "el código no se instala donde lo esperan las unidades"


def test_instala_habilita_las_dos_unidades_en_orden(codigo):
    for unidad in UNIDADES:
        assert re.search(r"(?<![\w-])%s\b" % re.escape(unidad), codigo), "no menciona %s" % unidad
    assert _ruta_en(codigo, RUTA_UNIDADES) or re.search(re.escape(RUTA_UNIDADES), codigo), "las unidades van a %s" % RUTA_UNIDADES
    cerca = _lineas_cerca(codigo, re.escape(RUTA_UNIDADES), antes=3, despues=3)
    assert re.search(r"\binstall\b|\bcp\b|\btee\b", cerca)
    assert re.search(r"\b0?644\b", cerca), "las unidades deben quedar con modo 0644"
    assert not re.search(r"\bsed\s+-i\b", codigo), "las unidades se copian tal cual, no se reescriben (User=root/panelweb)"
    recarga = _pos(r"\bdaemon-reload\b", codigo)
    habilita = [m.start() for m in re.finditer(r"\bsystemctl\s+(?:-\S+\s+)*enable\b[^\n]*", codigo)]
    assert recarga >= 0 and habilita, "faltan daemon-reload y enable"
    assert recarga < min(habilita), "daemon-reload antes de enable"
    texto_enable = " ".join(re.findall(r"\bsystemctl\s+(?:-\S+\s+)*enable\b[^\n]*", codigo))
    for unidad in UNIDADES:
        assert re.search(r"(?<![\w-])%s\b" % re.escape(unidad), texto_enable), "no habilita %s" % unidad


# --------------------------------------------------------------------------- plazo, avisos y último paso


def test_muestra_plazo_y_tiempo_con_shutdown_py_sin_repetir_la_regla(codigo):
    for nombre in ("Shutdown", "deadline_hours", "uptime_seconds"):
        assert nombre in codigo, "no usa %s para mostrar el plazo (DA-23 paso 10)" % nombre
    assert "/proc/uptime" not in codigo, "el tiempo en marcha lo da Shutdown.uptime_seconds(), no bash"
    for linea in codigo.splitlines():
        if "horas_apagado" in linea:
            assert not re.search(r"\b(?:grep|sed|awk|jq|cut|tr)\b", linea), "la regla del plazo (RN-15) no se repite en bash: %r" % linea
    assert re.search(r"python3?\b", _lineas_cerca(codigo, r"deadline_hours", 4, 4)) and "venv" in _lineas_cerca(codigo, r"deadline_hours", 8, 8), (
        "debe llamar a Shutdown con el python del venv"
    )


def test_avisa_antes_del_reinicio_final(ejecutable):
    codigo = ejecutable
    ultimo = max((m.start() for m in re.finditer(r"\bsystemctl\s+(?:-\S+\s+)*restart\b", codigo)), default=-1)
    assert ultimo >= 0, "falta el reinicio final"
    apagara = _pos(r"(?i)^[^\n]*(?:reinici[^\n]*apag|apag[^\n]*reinici)[^\n]*", codigo)
    ssh = _pos(r"(?i)^[^\n]*\bssh\b[^\n]*(?:sesi[oó]n|volver a entrar|entrar de nuevo|vuelve a entrar|reconect)[^\n]*", codigo)
    ssh2 = _pos(r"(?i)^[^\n]*(?:sesi[oó]n|volver a entrar|entrar de nuevo|vuelve a entrar)[^\n]*\bssh\b[^\n]*", codigo)
    ssh = min([x for x in (ssh, ssh2) if x >= 0], default=-1)
    assert apagara >= 0, "no avisa de que reiniciar el panel puede apagar la Pi (RG-22)"
    assert ssh >= 0, "no avisa de cerrar la sesión SSH y volver a entrar (DA-23)"
    assert apagara < ultimo and ssh < ultimo, "los avisos deben salir antes del último reinicio"


def test_ultimo_paso_reinicia_web_y_despues_panel_sin_nada_detras(ejecutable):
    codigo = ejecutable
    reinicios = []
    for m in re.finditer(r"\bsystemctl\s+(?:-\S+\s+)*restart\b([^\n;&|]*)", codigo):
        reinicios += [t.strip("\"'") for t in m.group(1).split() if not t.startswith("-")]
    assert reinicios == ["panel-web.service", "panel.service"], (
        "debe reiniciar panel-web.service y después panel.service (si el plazo venció, el panel apaga la Pi): %r" % reinicios
    )
    ultimo = list(re.finditer(r"\bsystemctl\s+(?:-\S+\s+)*restart\b[^\n]*", codigo))[-1]
    resto = codigo[ultimo.end():]
    resto = re.sub(r"\bsystemctl\s+(?:-\S+\s+)*(?:status|is-active|is-enabled)\b", "", resto)
    assert _mutadores(resto) is None, "tras el último reinicio solo puede haber mensajes"
    assert _usa("systemctl", resto) is False


# --------------------------------------------------------------------------- seguridad


def test_sin_red_peligrosa_ni_ejecucion_remota(ejecutable):
    codigo = ejecutable
    for orden in ("curl", "wget", "nc", "ncat", "netcat", "scp", "sftp", "ftp", "telnet", "apt", "apt-get", "aptitude", "dpkg", "eval", "base64"):
        assert not _usa(orden, codigo), "no debe usar %s" % orden
    assert not re.search(_CMD + r"git\s+(?:clone|pull|fetch|remote)\b", codigo, re.M), "el instalador no descarga ni actualiza el repositorio (Fuera de alcance de RF-20)"
    assert not re.search(r"\|\s*(?:sudo\s+)?(?:ba|da|z)?sh\b", codigo), "nada de «| sh»"
    assert not re.search(r"\b(?:bash|sh)\s+-c\s+[\"']?\$\(", codigo), "nada de bash -c $(...)"
    assert not re.search(r"https?://", codigo), "sin URL en el script"
    assert not re.search(r"/dev/tcp/|/dev/udp/", codigo)


def test_no_abre_puertos_ni_toca_ssh_ni_el_cortafuegos(ejecutable):
    codigo = ejecutable
    for orden in ("iptables", "ip6tables", "nft", "ufw", "firewall-cmd", "upnpc", "raspi-config", "sshd", "ssh-keygen", "ssh-copy-id", "passwd"):
        assert not _usa(orden, codigo), "no debe usar %s (el instalador no abre puertos ni cambia SSH)" % orden
    assert not re.search(r"sshd_config|authorized_keys|/etc/ssh|\.ssh/", codigo), "no toca la configuración de SSH"
    assert not re.search(r"\bsystemctl\s+(?:-\S+\s+)*\w+\s+[^\n]*\b(?:ssh|sshd|networking|NetworkManager|dhcpcd|wpa_supplicant)\b", codigo)


def test_no_apaga_ni_reinicia_la_pi_ni_toca_otros_servicios(ejecutable):
    codigo = ejecutable
    for orden in ("reboot", "poweroff", "halt", "shutdown", "init"):
        assert not _usa(orden, codigo), "el instalador no apaga ni reinicia la Pi: %s" % orden
    assert not re.search(r"\bsystemctl\s+(?:-\S+\s+)*(?:reboot|poweroff|halt|kexec|suspend)\b", codigo)
    permitidas = set(UNIDADES)
    for m in re.finditer(r"\bsystemctl\s+(?:-\S+\s+)*(restart|stop|start|reload|disable|mask|enable|try-restart)\b([^\n;&|>]*)", codigo):
        for token in [t.strip("\"'") for t in m.group(2).split() if not t.startswith("-")]:
            assert token in permitidas, "systemctl %s sobre algo que no es del panel: %r" % (m.group(1), token)


def test_sin_escrituras_que_se_acumulan_en_archivos_del_sistema(codigo):
    for linea in codigo.splitlines():
        if re.search(r">>", linea) and not re.search(r">>\s*/dev/null", linea):
            assert not re.search(r"/etc|sudoers|\.service|configuracion|/home/pi|\.log", linea), "añadir (>>) rompe la repetición: %r" % linea


# --------------------------------------------------------------------------- mensajes


def test_mensajes_en_espanol(codigo):
    mensajes = [l for l in codigo.splitlines() if re.search(r"\b(?:echo|printf)\b", l)]
    espanol = [
        l for l in mensajes
        if re.search(r"(?i)\b(instal\w+|cre\w+|copi\w+|comprob\w+|paso|error|fall\w+|conserv\w+|configur\w+|sesi[oó]n|servicio\w*|carpeta\w*|usuario|reinici\w+|termin\w+|necesit\w+|actualiz\w+|plazo)\b", l)
    ]
    assert len(espanol) >= 5, "pocos mensajes en español (%d)" % len(espanol)
    ingles = [l for l in mensajes if re.search(r"(?i)\b(installing|creating|copying|checking|failed|finished|success(?:ful)?|please|usage|done)\b", l)]
    assert not ingles, "mensajes en inglés: %s" % ingles


def test_el_aviso_de_root_nombra_a_pi(codigo):
    m = re.search(r"\bid\s+-u\b|\$EUID|\$\{EUID\}|\bwhoami\b|\bid\s+-un\b", codigo)
    assert m
    ventana = codigo[m.start():m.start() + 400]
    assert re.search(r"\bpi\b", ventana), "el mensaje debe decir que se ejecuta como pi, sin sudo"
