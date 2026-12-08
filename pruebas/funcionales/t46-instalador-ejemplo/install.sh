#!/usr/bin/env bash
# Versión: 1.0.0
# Última modificación: 2026-12-06 00:00 +01:00
# Función: instalador de EJEMPLO, no es el producto; solo valida que las pruebas de T-46 pueden pasar (T46_INSTALL_SH).
set -Eeuo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESTINO=/home/pi/panel
DATOS=/home/pi/panel-datos
FICHEROS=/home/pi/ficheros
VENV=/home/pi/venv
SUDOERS=/etc/sudoers.d/panel-web
UNIDADES=/etc/systemd/system
PASO_ACTUAL="inicio"

paso() {
    PASO_ACTUAL="$*"
    echo "== Paso: $* =="
}

trap 'echo "Error en el paso: ${PASO_ACTUAL}" >&2; exit 1' ERR

paso "Comprobaciones previas"
if [ "$(id -u)" -eq 0 ]; then
    echo "Error: no ejecutes este instalador como root; ejecútalo como pi." >&2
    exit 1
fi
sudo -n true
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'
for orden in /usr/bin/systemctl /usr/sbin/shutdown; do
    [ -x "$orden" ] || { echo "Error: falta la orden $orden" >&2; exit 1; }
done

paso "Crear el usuario de la web"
if ! id -u panelweb >/dev/null 2>&1; then
    sudo useradd --system --no-create-home --shell /usr/sbin/nologin panelweb
fi
sudo usermod -aG panelweb pi

paso "Crear carpetas y permisos"
sudo chmod o+x /home/pi
mkdir -p "$DESTINO"
chmod 0755 "$DESTINO"
sudo install -d -m 2775 -o pi -g panelweb "$DATOS"
sudo install -d -m 2775 -o pi -g panelweb "$FICHEROS"

paso "Copiar el código"
tar -C "$REPO/panel" --exclude=configuracion.json --exclude='*.log' --exclude=__pycache__ -cf - . | tar -C "$DESTINO" -xf -

paso "Copiar la configuración"
if [ ! -e "$DATOS/configuracion.json" ]; then
    sudo install -m 0664 -o pi -g panelweb "$REPO/panel/configuracion.json" "$DATOS/configuracion.json"
fi

paso "Copiar las imágenes"
if [ ! -d "$FICHEROS" ] || [ -z "$(ls -A "$FICHEROS")" ]; then
    find "$REPO/ficheros" -maxdepth 1 -type f -exec cp {} "$FICHEROS/" \;
fi

paso "Crear el entorno de Python"
if [ ! -x "$VENV/bin/python3" ]; then
    python3 -m venv "$VENV"
fi
"$VENV/bin/python3" -m pip install -r "$DESTINO/requirements.txt"
"$VENV/bin/python3" -c 'import board, neopixel'

paso "Regla de sudoers"
tmp="$(mktemp)"
cat > "$tmp" <<'EOF'
panelweb ALL=(root) NOPASSWD: /usr/bin/systemctl restart panel.service, /usr/sbin/shutdown -h now
EOF
sudo visudo -cf "$tmp"
sudo install -m 0440 -o root -g root "$tmp" "$SUDOERS"
rm -f "$tmp"
sudo -n -l -U panelweb

paso "Instalar las unidades"
sudo install -m 0644 "$DESTINO/panel.service" "$UNIDADES/panel.service"
sudo install -m 0644 "$DESTINO/panel-web.service" "$UNIDADES/panel-web.service"
sudo systemctl daemon-reload
sudo systemctl enable panel-web.service panel.service

paso "Plazo de apagado"
"$VENV/bin/python3" - <<'EOF'
import sys
sys.path.insert(0, "/home/pi/panel")
import Shutdown
print(Shutdown.deadline_hours(5), Shutdown.uptime_seconds())
EOF
echo "Aviso: si el plazo venció, reiniciar el panel apagará la Pi."
echo "Aviso: cierra la sesión SSH y vuelve a entrar para usar el grupo nuevo."

paso "Reiniciar los servicios"
sudo systemctl restart panel-web.service panel.service
echo "Instalación terminada."
