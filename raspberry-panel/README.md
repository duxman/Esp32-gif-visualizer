# Panel LED de la Raspberry Pi

**Versión:** 1.12.1 · **Fecha:** 2026-12-08

Este programa reproduce imágenes (GIF y PNG) en una tira de LED NeoPixel
(WS2812B) conectada a una Raspberry Pi. Trae además una página web para
gestionarlo desde el móvil dentro de la red de casa. Todo lo necesario para
instalarlo, actualizarlo y usarlo está en esta carpeta `raspberry-panel/`.

## Qué hay en esta carpeta

| Ruta | Qué es |
|---|---|
| `install.sh` | El instalador. Instala o actualiza el panel y la web en la Pi. |
| `panel/` | El código del panel (`LedMatrixAnimation.py`) y de la web (`WebServer.py`), la configuración inicial (`configuracion.json`), las dependencias de ejecución (`requirements.txt`) y las dos unidades de systemd (`panel.service` y `panel-web.service`). |
| `panel/web/` | La página web (HTML, JavaScript y hoja de estilos). |
| `ficheros/` | Las imágenes de ejemplo que se copian la primera vez. |
| `requirements-dev.txt` | Las dependencias para ejecutar las pruebas en un PC. |
| `tests/` | Las pruebas automáticas. |
| `CHANGELOG.md` | El historial de versiones. |

## Antes de empezar

- Una Raspberry Pi con Raspberry Pi OS y una tira NeoPixel conectada. El panel
  necesita permisos de administrador para hablar con la tira, así que corre
  como `root` (lo lanza systemd; no hace falta que entres tú como root).
- **Python 3.11 o superior.** Compruébalo antes de nada con
  `python3 --version`. El instalador también lo comprueba y se para si es más
  antiguo.
- **Cambia la contraseña de `pi` si tienes SSH activo.** Raspberry Pi OS trae
  la contraseña por defecto; mientras siga puesta, cualquiera que llegue a la
  red puede entrar en la Pi.

## Instalar o actualizar

El mismo procedimiento sirve la primera vez y para actualizar.

1. Copia o clona este repositorio en la Pi.
2. Comprueba Python: `python3 --version` (3.11 o superior).
3. Entra por SSH como `pi` y, desde la carpeta `raspberry-panel/` del
   repositorio, ejecuta:

   ```bash
   bash install.sh
   ```

   Se ejecuta **como `pi` y sin `sudo`**; el instalador pide `sudo` por su
   cuenta en los pasos que lo necesitan. Si lo lanzas como `root`, termina con
   error sin tocar nada.
4. Al terminar, **cierra la sesión SSH y vuelve a entrar.** El instalador mete
   a `pi` en el grupo `panelweb` para que puedas editar por SSH lo que escriba
   la web (imágenes, configuración y `web.log`), pero el grupo nuevo solo vale
   en las sesiones abiertas a partir de entonces.

El instalador anuncia once pasos y, si algo falla, dice en qué paso fue y
termina con un error. Necesita red para instalar las dependencias de Python.

### Qué conserva una actualización

Volver a ejecutar `install.sh` sustituye el código y la unidad del servicio
por los del repositorio, y **conserva**:

- la configuración instalada (`/home/pi/panel-datos/configuracion.json`),
- los logs (`animation_panel.log` y `web.log`),
- las imágenes de `/home/pi/ficheros`.

Las imágenes de ejemplo del repositorio (`ficheros/`) solo se copian la
primera vez o si la carpeta de imágenes está vacía, así que una imagen que
hayas borrado desde la web no vuelve. El instalador no borra nada.

## Permisos, carpetas y quién apaga la Pi

El instalador deja dos procesos con permisos distintos:

- **El panel** (`LedMatrixAnimation.py`) corre como **`root`**, porque la tira
  NeoPixel se lo exige. Apaga la Pi llamando directamente a
  `/usr/sbin/shutdown -h now`, sin `sudo`.
- **La web** (`WebServer.py`) corre como el usuario de sistema **`panelweb`**,
  que no es `root` ni `pi`. Para reiniciar el panel o apagar la Pi usa
  `sudo -n` con una única regla escrita en `/etc/sudoers.d/panel-web`, que solo
  le permite esas dos órdenes: reiniciar `panel.service` y apagar la Pi.

**No hay ningún servicio de apagado.** El apagado lo programa el propio panel
(ver «El apagado por plazo»).

Las carpetas que deja el instalador en la Pi:

| Carpeta | Dueño y modo | Qué contiene | Quién escribe |
|---|---|---|---|
| `/home/pi/panel` | `pi`, 0755 | El código y `animation_panel.log` | `pi`; la web solo lee |
| `/home/pi/panel-datos` | `pi:panelweb`, 2775 | `configuracion.json` y `web.log` | `pi` y la web |
| `/home/pi/ficheros` | `pi:panelweb`, 2775 | Las imágenes | `pi` y la web |
| `/home/pi/venv` | `pi` | El entorno de Python con las dependencias | `pi` |

El modo 2775 lleva el bit setgid: lo que crea la web queda en el grupo
`panelweb`, y por eso `pi` (que está en ese grupo) puede editarlo por SSH sin
`sudo`.

## El apagado por plazo (`horas_apagado`)

En `configuracion.json` hay una clave `horas_apagado` que fija en cuántas horas
se apaga la Pi:

- Un número entre **0,25 y 24 horas** (de 15 minutos a un día).
- **0** o la clave sin poner valen **5 horas**. Un valor fuera de rango o de
  otro tipo también da 5, y el panel lo deja anotado en su log.
- El plazo se cuenta **desde que se enciende la Pi**, no desde que arranca el
  panel: reiniciar el panel no lo alarga.
- Cuando vence, la Pi se apaga sola.

Se puede cambiar desde la página web (ver más abajo).

**Aviso:** si reinicias el panel cuando el plazo ya ha vencido, la Pi se apaga
en el acto, porque el panel vuelve a mirar el plazo al arrancar. Por eso el
instalador avisa antes de su último paso (y espera unos segundos por si quieres
cancelar con `Ctrl+C`), y la página web avisa antes de confirmar un reinicio.

## La página web

Con la Pi encendida y en la misma red, abre en el navegador:

```text
http://<IP-de-la-Pi>:8080
```

No pide contraseña. Sirve para ver, subir y borrar imágenes, editar la
configuración, reiniciar el panel, apagar la Pi y ver los últimos logs.

- **Solo funciona en la red local.** El servidor escucha en el puerto 8080 y
  rechaza cualquier petición que venga de fuera de la red de casa. No hay que
  abrir ningún puerto en el router y **no se debe abrir**: está pensado para
  usarse solo desde dentro.
- Si tenías la página abierta y te da error 403, recárgala: cada vez que
  arranca la web cambia una clave interna de seguridad y una página antigua
  deja de servir.

## Los logs

Cuando algo va mal, hay tres sitios donde mirar:

- `journalctl -u panel` y `journalctl -u panel-web`: lo que sabe systemd de
  cada servicio (cuándo arranca, cuándo se reinicia, por qué paró) y lo que
  cada proceso escribe por su salida de error, como la traza de una caída del
  panel.
- `/home/pi/panel/animation_panel.log`: el log propio del panel, con las trazas
  de todos sus módulos (INFO y superiores).
- `/home/pi/panel-datos/web.log`: el log de la web, con cada rechazo y cada
  acción.

Los dos archivos de log rotan por tamaño (25 MB por archivo, 5 copias), así
que no crecen sin límite. Desde la web también se pueden ver las últimas
líneas de los dos.

## Trabajar en el PC

Se puede probar el panel en un PC (Windows incluido), sin la tira de LED:

1. Copia la carpeta `panel/` a un sitio **fuera del repositorio**.
2. Deja junto al código su propio `configuracion.json`, con `directorio`
   apuntando a una carpeta de imágenes que exista en tu PC.
3. Con `DEBUG` = 0, el panel funciona en **simulación**: lee la configuración y
   las imágenes, pero no enciende ningún LED. Con `DEBUG` = 1, abre una ventana
   por cada fotograma.

El panel lee la configuración de la carpeta del código, o de la ruta que diga
la variable de entorno `PANEL_CONFIG`. En la Pi, las dos unidades apuntan
`PANEL_CONFIG` a `/home/pi/panel-datos/configuracion.json`.

## Ejecutar las pruebas

Las pruebas no necesitan la tira ni la red. En un PC con Python 3.11 o
superior:

```bash
python -m pip install -r raspberry-panel/requirements-dev.txt
python -m pytest raspberry-panel/tests
```

## Guardar el entorno de la Pi como registro

No hace falta fijar versiones en los ficheros de dependencias: `requirements.txt`
lleva solo las mínimas. Pero conviene guardar una copia de lo que hay instalado
en la Pi, como registro de lo que funcionó:

```bash
/home/pi/venv/bin/python3 -m pip freeze > registro-pi.txt
```

Es solo un registro para consultar después; no se usa para instalar ni se
fijan versiones con él.

## Para saber más

- `../doc/diseno/panel-raspberry.md`: cómo está hecho el panel por dentro.
- `../doc/decisiones-arquitectura.md`: por qué se decidió cada cosa.
- `../doc/usuario/esp32-gif-visualizer.md`: manual de usuario del producto.
- `CHANGELOG.md`: qué cambió en cada versión.
