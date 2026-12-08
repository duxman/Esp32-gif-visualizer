#!/usr/bin/env bash
# Versión: 1.0.0
# Última modificación: 2026-12-06 22:30 +01:00
# Función: instala o actualiza en la Raspberry Pi el panel LED, la web, sus permisos, la regla de sudo y las dos unidades systemd (T-46, DA-23, RF-20, RN-17).
#
# Uso, como pi y sin sudo, desde la carpeta raspberry-panel del repositorio:
#     bash install.sh
#
# Qué hace (DA-23, un paso por bloque, en este orden):
#   1. Comprobaciones previas: no es root, sudo sin contraseña, Python 3.11 o
#      superior y las órdenes de DA-16. Antes de esto no se cambia nada.
#   2. Crea el usuario de sistema panelweb (sin shell ni casa, fuera de sudo)
#      y añade pi a su grupo.
#   3. Crea las carpetas de DA-17 con sus dueños y modos, y da a otros el
#      permiso de paso en /home/pi solo si no lo tiene (PQ-9, RG-20).
#   4. Copia el código a /home/pi/panel sin configuracion.json, logs ni
#      __pycache__.
#   5. Instala configuracion.json en /home/pi/panel-datos solo si allí no hay
#      ninguna. Si existe la de una instalación antigua (/home/pi/panel), se
#      copia esa una sola vez en lugar de la del repositorio; la antigua no se
#      borra.
#   6. Copia las imágenes de primer nivel solo si /home/pi/ficheros está vacía.
#   7. Crea el venv si falta, instala requirements.txt (necesita red) y
#      comprueba import board, neopixel.
#   8. Escribe la regla de sudoers de DA-16, la valida con visudo -cf y la
#      instala con modo 0440.
#   9. Instala y habilita panel.service y panel-web.service.
#  10. Muestra el plazo de apagado y el tiempo en marcha con Shutdown.py y
#      avisa si reiniciar el panel apagará la Pi (RG-22).
#  11. Reinicia panel-web.service y después panel.service. Detrás solo hay
#      mensajes: si el plazo ya venció, ese reinicio apaga la Pi.
#
# Repetible: conserva configuración, logs e imágenes y no borra nada del
# producto; el único borrado es el del archivo temporal de la regla de sudo.
# Un fallo dice en qué paso ocurrió y termina con código distinto de 0.
#
# Contrato con las pruebas (raspberry-panel/tests/test_t46_instalador.py): el
# script es lineal, de arriba abajo; las unidades se nombran literalmente en
# enable y restart; la regla de sudoers va literal en un heredoc; los avisos
# salen desde bash antes del último reinicio; finales de línea LF.

set -Eeuo pipefail

# Carpeta raspberry-panel del repositorio: origen de todo lo que se copia.
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Destinos en la Pi (DA-17) y rutas del sistema (DA-16).
DESTINO=/home/pi/panel
DATOS=/home/pi/panel-datos
FICHEROS=/home/pi/ficheros
VENV=/home/pi/venv
SUDOERS=/etc/sudoers.d/panel-web
UNIDADES=/etc/systemd/system

# Nombre del paso en curso: lo usa al_fallar para decir dónde se paró.
PASO_ACTUAL="inicio"

# Anuncia un paso y lo recuerda para el mensaje de error.
paso() {
    PASO_ACTUAL="$1"
    echo
    echo "== Paso: $1 =="
}

# Termina con un error controlado que nombra el paso en curso.
fallar() {
    echo "Error en el paso «${PASO_ACTUAL}»: $*" >&2
    exit 1
}

# Manejador del trap ERR: nombra el paso que falló, borra el temporal de la
# regla de sudo si llegó a crearse y sale con código distinto de 0.
al_fallar() {
    local codigo=$?
    echo "Error en el paso «${PASO_ACTUAL}» (línea ${BASH_LINENO[0]}, código ${codigo}): la instalación no ha terminado." >&2
    if [ -n "${TMP_SUDOERS:-}" ]; then rm -f "${TMP_SUDOERS:-}"; fi
    exit 1
}

trap al_fallar ERR

# --------------------------------------------------------------------------
paso "1/11 Comprobaciones previas"

# Como root no se toca nada: el instalador se ejecuta como pi y usa sudo solo
# donde hace falta (DA-23).
if [ "$(id -u)" -eq 0 ]; then
    echo "Error: no ejecutes install.sh como root ni con sudo; ejecútalo como pi: bash install.sh" >&2
    exit 1
fi

# sudo sin contraseña: el resto de pasos lo necesita y no debe quedarse esperando.
if ! sudo -n true 2>/dev/null; then
    fallar "pi necesita sudo sin contraseña (sudo -n true ha fallado)."
fi

# Python 3.11 o superior (RNF-8, PQ-1): con él se crea el venv.
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
    fallar "se necesita python3 en versión 3.11 o superior."
fi

# Las dos órdenes de la regla de sudo (DA-16, RG-5) deben existir en esas rutas.
for orden in /usr/bin/systemctl /usr/sbin/shutdown; do
    if [ ! -x "$orden" ]; then
        fallar "no existe la orden $orden, que necesita la regla de sudo."
    fi
done
echo "Comprobaciones previas correctas."

# --------------------------------------------------------------------------
paso "2/11 Usuario panelweb"

# Usuario de sistema de la web: sin shell, sin casa y sin contraseña.
if ! id -u panelweb >/dev/null 2>&1; then
    sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin panelweb
    echo "Usuario panelweb creado."
else
    echo "El usuario panelweb ya existe: se conserva."
fi
# pi entra en el grupo panelweb para editar lo que escriba la web (DA-17).
sudo usermod -aG panelweb pi

# --------------------------------------------------------------------------
paso "3/11 Carpetas y permisos"

# Código: de pi, 0755. --no-overwrite-dir en la copia conserva este modo.
mkdir -p "$DESTINO"
chmod 0755 "$DESTINO"
# Datos e imágenes: pi:panelweb con setgid (2775) para que lo nuevo herede el grupo.
sudo install -d -m 2775 -o pi -g panelweb "$DATOS"
sudo install -d -m 2775 -o pi -g panelweb "$FICHEROS"

# panelweb necesita el permiso de paso (x, sin lectura) en /home/pi para llegar
# a sus carpetas. Solo se da si otros no lo tienen ya (PQ-9, RG-20).
permisos_home="$(stat -c %A /home/pi)"
if [[ "${permisos_home:9:1}" != [xt] ]]; then
    sudo chmod o+x /home/pi
    echo "Dado a otros el permiso de paso en /home/pi."
fi
echo "Carpetas creadas o comprobadas."

# --------------------------------------------------------------------------
paso "4/11 Copiar el código"

# Se excluyen la configuración (va a panel-datos), los logs y __pycache__.
tar -C "$REPO/panel" \
    --exclude=configuracion.json --exclude='*.log' --exclude='*.log.*' --exclude=__pycache__ \
    -cf - . | tar -C "$DESTINO" --no-overwrite-dir -xf -
echo "Código copiado a $DESTINO."

# --------------------------------------------------------------------------
paso "5/11 Configuración"

# Solo si en panel-datos no hay ninguna (RN-17). Si hay una de la instalación
# antigua junto al código, se toma esa una sola vez; la antigua no se borra.
if [ ! -e "$DATOS/configuracion.json" ]; then
    origen="$REPO/panel/configuracion.json"
    if [ -f "$DESTINO/configuracion.json" ]; then
        origen="$DESTINO/configuracion.json"
        echo "Uso la configuración de la instalación anterior ($DESTINO)."
    fi
    sudo install -m 0664 -o pi -g panelweb "$origen" "$DATOS/configuracion.json"
    echo "Configuración instalada en $DATOS."
else
    echo "La configuración de $DATOS ya existe: se conserva."
fi

# --------------------------------------------------------------------------
paso "6/11 Imágenes"

# Solo el primer nivel de ficheros/ y solo si la carpeta está vacía: así no
# vuelve una imagen que se borró desde la web (RN-17).
if [ -z "$(ls -A "$FICHEROS")" ]; then
    find "$REPO/ficheros" -maxdepth 1 -type f -exec install -m 0664 -t "$FICHEROS" {} +
    echo "Imágenes copiadas a $FICHEROS."
else
    echo "La carpeta $FICHEROS tiene imágenes: se conservan."
fi

# --------------------------------------------------------------------------
paso "7/11 Entorno de Python"

# El venv es de pi; se crea solo si falta.
if [ ! -x "$VENV/bin/python3" ]; then
    python3 -m venv "$VENV"
    echo "Entorno de Python creado en $VENV."
fi
# Necesita red: sin ella pip falla y el paso termina con error (RF-20).
"$VENV/bin/python3" -m pip install -r "$REPO/panel/requirements.txt"
# Las librerías de la tira deben importarse con el python del venv (RG-19).
if ! "$VENV/bin/python3" -c 'import board, neopixel'; then
    fallar "no se pueden importar board y neopixel con el python del venv."
fi
echo "Dependencias instaladas y comprobadas."

# --------------------------------------------------------------------------
paso "8/11 Regla de sudo de la web"

# Las órdenes coinciden con RESTART_COMMAND (WebActions.py) y SHUTDOWN_COMMAND
# (Shutdown.py), RG-24. El temporal se crea con mktemp, fuera de sudoers.d.
TMP_SUDOERS="$(mktemp)"
cat > "$TMP_SUDOERS" <<'REGLA'
# Regla de install.sh (DA-16): la web solo puede reiniciar el panel y apagar la Pi.
panelweb ALL=(root) NOPASSWD: /usr/bin/systemctl restart panel.service, /usr/sbin/shutdown -h now
REGLA
sudo visudo -cf "$TMP_SUDOERS"
sudo install -m 0440 -o root -g root "$TMP_SUDOERS" "$SUDOERS"
rm -f "$TMP_SUDOERS"
echo "Regla de sudo instalada en $SUDOERS; permisos de panelweb:"
sudo -n -l -U panelweb

# --------------------------------------------------------------------------
paso "9/11 Servicios"

# Las unidades se copian tal cual desde el repositorio, sin reescribirlas.
sudo install -m 0644 -o root -g root "$REPO/panel/panel.service" "$UNIDADES/panel.service"
sudo install -m 0644 -o root -g root "$REPO/panel/panel-web.service" "$UNIDADES/panel-web.service"
sudo systemctl daemon-reload
sudo systemctl enable panel-web.service panel.service
echo "Servicios instalados y habilitados."

# --------------------------------------------------------------------------
paso "10/11 Plazo de apagado"

# El plazo y el tiempo en marcha los calculan las funciones de Shutdown.py con
# el python del venv: la regla del plazo (RN-15) no se repite en bash. Los
# datos salen por stderr; por stdout solo «si» o «no» (plazo vencido).
plazo_vencido="$("$VENV/bin/python3" -B - "$DESTINO" "$DATOS/configuracion.json" <<'PY'
import json, sys
sys.path.insert(0, sys.argv[1])
from Shutdown import deadline_hours, uptime_seconds
# Configuración ilegible o no es un objeto: plazo por defecto.
try:
    with open(sys.argv[2], encoding="utf-8") as archivo:
        datos = json.load(archivo)
    horas = datos.get("horas_apagado") if isinstance(datos, dict) else None
except (OSError, ValueError):
    horas = None
plazo = deadline_hours(horas)
tiempo = uptime_seconds()
print("Plazo de apagado: %s h. Tiempo en marcha: %.2f h." % (plazo, tiempo / 3600), file=sys.stderr)
print("si" if tiempo >= plazo * 3600 else "no")
PY
)"

if [ "$plazo_vencido" = "si" ]; then
    echo "AVISO: el plazo de apagado ya venció: al reiniciar el panel en el último paso, la Pi se apagará."
    echo "Pulsa Ctrl+C en los próximos 15 segundos para cancelar sin reiniciar los servicios."
    sleep 15
else
    echo "El plazo no ha vencido: reiniciar el panel ahora no apagará la Pi."
fi
echo "Aviso: el grupo panelweb de pi solo vale en sesiones nuevas; cierra la sesión SSH y vuelve a entrar para editar lo que escriba la web."

# --------------------------------------------------------------------------
paso "11/11 Reiniciar los servicios"

# Primero la web y después el panel: si el plazo venció, el panel apaga la Pi.
sudo systemctl restart panel-web.service
sudo systemctl restart panel.service

echo "Instalación terminada. Estado: systemctl status panel.service panel-web.service"
echo "Recuerda: cierra la sesión SSH y vuelve a entrar para usar el grupo panelweb."
