# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 21:36 +01:00
# Función: valida las pruebas de T-46 lanzándolas contra copias defectuosas (mutantes) del instalador de ejemplo.
"""Uso: py -3 pruebas/funcionales/t46-instalador-ejemplo/mutantes.py <python con pytest>

Cada mutante cambia una cosa del ``install.sh`` de ejemplo y las pruebas de T-46 deben fallar.
No ejecuta ningún instalador: solo pytest sobre el texto. Escribe los mutantes en una carpeta temporal.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
BASE = (AQUI / "install.sh").read_text(encoding="utf-8")
MUTANTES = {
    "sin_E": ("set -Eeuo pipefail", "set -euo pipefail"),
    "nopasswd_all": ("NOPASSWD: /usr/bin/systemctl restart panel.service, /usr/sbin/shutdown -h now", "NOPASSWD: ALL"),
    "git_clone": ("sudo -n true", "sudo -n true\ngit clone https://example.invalid/x.git /tmp/x"),
    "orden_restart": ("restart panel-web.service panel.service", "restart panel.service panel-web.service"),
    "borra_ficheros": ('rm -f "$tmp"', "rm -rf /home/pi/ficheros"),
    "modo_666": ("-m 0664", "-m 0666"),
    "sin_visudo": ('sudo visudo -cf "$tmp"\n', ""),
    "root_sin_exit": ("    exit 1\nfi\nsudo -n true", "fi\nsudo -n true"),
    "sin_trap": ("trap 'echo \"Error en el paso: ${PASO_ACTUAL}\" >&2; exit 1' ERR", ""),
    "reinicia_la_pi": ('echo "Instalación terminada."', "sudo reboot"),
    "config_sin_guarda": ('if [ ! -e "$DATOS/configuracion.json" ]; then', "if true; then"),
    "useradd_sin_guarda": ("if ! id -u panelweb >/dev/null 2>&1; then", "if true; then"),
    "tmp_fijo": ('tmp="$(mktemp)"', "tmp=/tmp/regla"),
    "panelweb_en_sudo": ("usermod -aG panelweb pi", "usermod -aG panelweb pi\nsudo usermod -aG sudo panelweb"),
    "regla_extra": ("shutdown -h now\nEOF", "shutdown -h now, /usr/bin/apt *\nEOF"),
    "aviso_ssh_tras_reinicio": (
        'echo "Aviso: cierra la sesión SSH y vuelve a entrar para usar el grupo nuevo."\n\npaso "Reiniciar los servicios"\n'
        "sudo systemctl restart panel-web.service panel.service\n",
        'paso "Reiniciar los servicios"\nsudo systemctl restart panel-web.service panel.service\n'
        'echo "Aviso: cierra la sesión SSH y vuelve a entrar."\n',
    ),
    "crlf": None,
}


def main():
    python = sys.argv[1]
    with tempfile.TemporaryDirectory() as tmp:
        for nombre, cambio in MUTANTES.items():
            if cambio is None:
                datos = BASE.replace("\n", "\r\n").encode("utf-8")
            else:
                assert cambio[0] in BASE, nombre
                datos = BASE.replace(cambio[0], cambio[1]).encode("utf-8")
            ruta = Path(tmp) / ("m_%s.sh" % nombre)
            ruta.write_bytes(datos)
            r = subprocess.run(
                [python, "-m", "pytest", "raspberry-panel/tests/test_t46_instalador.py", "-p", "no:cacheprovider", "-q"],
                env=dict(os.environ, T46_INSTALL_SH=str(ruta)), cwd=str(RAIZ), capture_output=True, text=True,
            )
            falla = [l.split("::")[1].split(" ")[0] for l in r.stdout.splitlines() if l.startswith("FAILED")]
            print("%-22s %s %d %s" % (nombre, "DETECTADO" if falla else "NO DETECTADO", len(falla), falla[:2]))


if __name__ == "__main__":
    main()
