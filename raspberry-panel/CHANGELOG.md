# Changelog del panel LED de la Raspberry Pi

Formato: [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Versiones: SemVer 2.0.0.

## [1.12.1] - 2026-12-08

### Fixed

- `panel.service`: se quitan `StandardOutput=inherit` y `StandardError=inherit` (T-26, objeción 1 del acta del Cuestionador, cerrada con la decisión del usuario de 2026-12-08). Con `inherit`, y como la unidad la arranca el PID 1, systemd mandaba la salida del panel a `/dev/null`; sin esas directivas la unidad usa el journal por defecto y `journalctl -u panel` enseña también la salida de error del panel (la traza de una caída), como piden CU-6 y UAT-19. `panel-web.service` ya lo hacía así y no se toca.

### Changed

- `.gitattributes` en la raíz fija `*.sh text eol=lf` y `*.service text eol=lf` (T-29, DA-15, RF-12, RF-15, RF-20). `install.sh`, `panel.service` y `panel-web.service` conservan así los finales de línea LF al copiarlos o clonarlos desde Windows, que es lo que espera systemd.
- El README de `raspberry-panel/` pasa a ser el README de despliegue completo (T-30, RF-12, RF-14, RF-15, RF-20, SEG-12): copiar o clonar y `bash install.sh` como `pi`, qué conserva una actualización, con qué permiso apaga cada proceso, las carpetas y dueños que deja el instalador, `horas_apagado`, la página en `http://<IP>:8080`, cómo consultar los logs y cómo probar en un PC.

## [1.12.0] - 2026-12-06

### Added

- Instalador `install.sh` (T-46, DA-23, RF-20, RN-17, SEG-12). Se ejecuta como `pi`, sin sudo: `bash install.sh` desde `raspberry-panel/`. Como root termina con error sin tocar nada. Antes de cambiar nada comprueba `sudo -n true`, Python 3.11 o superior y que existen `/usr/bin/systemctl` y `/usr/sbin/shutdown`. Anuncia los 11 pasos y, si uno falla, lo nombra y termina con código distinto de 0.
- Crea el usuario de sistema `panelweb` (sin shell, sin casa, fuera de sudo), añade `pi` a su grupo y deja `/home/pi/panel` (0755), `/home/pi/panel-datos` y `/home/pi/ficheros` (`pi:panelweb`, 2775). Da el permiso de paso `o+x` en `/home/pi` solo si falta.
- Copia el código sin `configuracion.json`, logs ni `__pycache__`. Instala la configuración (0664, grupo `panelweb`) solo si no existe; si hay una de la instalación antigua en `/home/pi/panel`, copia esa una sola vez. Copia las imágenes de primer nivel solo si `/home/pi/ficheros` está vacía. No borra nada.
- Crea el venv si falta, instala `requirements.txt` (necesita red) y comprueba `import board, neopixel`. Escribe la regla de sudo de la web, la valida con `visudo -cf` y la instala en `/etc/sudoers.d/panel-web` (root, 0440). Instala y habilita las dos unidades.
- Muestra el plazo de apagado y el tiempo en marcha con `Shutdown.py`. Si el plazo ya venció, avisa de que el reinicio apagará la Pi y espera 15 s para poder cancelar con Ctrl+C. Recuerda cerrar la sesión SSH y volver a entrar, y termina reiniciando `panel-web.service` y después `panel.service`.

## [1.11.0] - 2026-12-06

### Added

- Control del panel en la página web (T-45, RF-25, RF-26, RF-27, SEG-1). **Configuración:** enseña las 10 claves visibles de RN-19; solo `repeticiones`, `repeticiones_gif`, `velocidad` y `horas_apagado` se editan y se guardan con `PUT /api/configuracion`. Ante un 400, la página nombra el campo, lo marca y le da el foco. Si la configuración no se puede leer (`error_configuracion`), lo dice y no deja guardar. También enseña cuánto lleva encendida la Raspberry, el plazo de apagado y si ya ha vencido.
- **Reiniciar:** pide `/api/estado` justo antes y, si el plazo ya ha vencido, avisa en la confirmación de que la Raspberry se apagará; sin confirmar no hace nada. **Apagar:** pide confirmación y avisa de que la conexión se corta. Si una orden falla, se enseña el error. Las dos acciones siguen disponibles con la configuración rota.
- **Logs:** el botón «Ver los últimos logs» enseña por separado las líneas del panel y las de la web, como texto (una etiqueta `<script>` se ve literal), con las líneas largas partidas para que no haya desplazamiento horizontal.

## [1.10.0] - 2026-12-06

### Added

- Página web de gestión de imágenes en `panel/web/` (`index.html`, `app.js` y `estilo.css`, sin librerías), servida por `WebServer.py` en `/`, `/app.js` y `/estilo.css`: lista las imágenes con su vista previa (`/api/imagenes/<nombre>`), nombre y tamaño; sube un PNG o GIF tal cual (`POST /api/imagenes?nombre=…`, `application/octet-stream`) y borra con confirmación que nombra el archivo (T-44, RF-22, RF-23, RF-24).
- El testigo se pide a `/api/estado` al cargar, vive solo en memoria y va en `X-CSRF-Token` en cada subida y borrado. Un archivo de más de 5242880 B (5 MiB) no se envía; uno de exactamente ese tamaño, sí. Un rechazo enseña el motivo del campo `error`; un 403 pide recargar la página. Los avisos se anuncian al lector de pantalla y dicen que el cambio se aplica al reiniciar el panel (SEG-1, SEG-6, SEG-10).
- Todo dato del servidor se pinta como texto, los nombres van a la ruta con `encodeURIComponent`, no hay código ni estilos en línea (CSP `default-src 'self'`) y la página no guarda nada en el navegador. Diseño de una columna para el móvil, sin desplazamiento horizontal a 360 px y con foco visible.

## [1.9.0] - 2026-12-06

### Added

- Logs desde la API de la web: `GET /api/log` (sin testigo y sin parámetros; la consulta se ignora y cualquier sufijo da 404) responde 200 con `{"panel": [...], "web": [...]}`, las últimas 200 líneas de `animation_panel.log` (junto al código) y de `web.log` (junto a la configuración), como texto en JSON (T-43, RF-27, SEG-1).
- Solo se leen los últimos 64 KiB de cada archivo, nunca el archivo entero. Se quitan los bytes nulos, las líneas se parten solo por `\n` (sin el `\r` final de CRLF) y lo que no es UTF-8 sale como carácter de sustitución. Un log ausente, vacío, que es una carpeta o que rota a la vez da una lista vacía o lo que haya, nunca 500; el fallo queda en `web.log` solo con el nombre del archivo y el tipo del error, sin rutas.

## [1.8.0] - 2026-12-06

### Added

- Reiniciar el panel y apagar la Pi desde la API de la web: `POST /api/reiniciar` ejecuta `sudo -n /usr/bin/systemctl restart panel.service` (`WebActions.RESTART_COMMAND`) y `POST /api/apagar`, `sudo -n` más `Shutdown.SHUTDOWN_COMMAND` (`/usr/sbin/shutdown -h now`). Son listas fijas, sin intérprete de órdenes ni datos de la petición, con tiempo límite (60 s el reinicio y 30 s el apagado), y piden el testigo `X-CSRF-Token`; sin él, 403 y no se ejecuta nada (T-42, RF-26, DA-16, SEG-8, SEG-12).
- La respuesta sale tras el resultado de la orden: 200 con `{"accion", "resultado": "ok"}` y una línea INFO en `web.log` con la IP y la acción; si la orden falla (código distinto de 0, tiempo vencido, `sudo` ausente o sin permiso), 500 con «la orden falló» y el código, y una línea ERROR con la IP, la acción y la salida de error recortada. La salida de error no va nunca a la respuesta.
- Una sola orden del sistema a la vez: las dos van bajo el candado único de `WebActions`, y la segunda espera a la primera. `GET /api/estado` responde mientras tanto.

## [1.7.0] - 2026-12-06

### Added

- Estado del panel desde la API de la web: `GET /api/estado` da `token` (el testigo del proceso), `configuracion` con solo las 10 claves visibles de RN-19 (`repeticiones`, `repeticiones_gif`, `velocidad`, `horas_apagado`, `ancho`, `alto`, `panel_hor`, `panel_ver`, `primer_led`, `posicion_vertical`; nunca `directorio` ni `DEBUG`), `editables` (las 4 primeras), `tiempo_en_marcha_s` (de `/proc/uptime`, o `null`), `plazo_h` (el de `Shutdown.deadline_hours`) y `vencido` (tiempo en marcha mayor o igual que el plazo). La configuración se lee en cada petición. Si no se puede leer, `configuracion` es `null` y `error_configuracion` dice el tipo del error, sin rutas (T-41, RF-25, RN-15, RN-19, SEG-7).
- Edición de la configuración: `PUT /api/configuracion` (con `X-CSRF-Token`, cuerpo de objeto JSON en UTF-8) cambia solo las claves enviadas y conserva el resto (también `directorio` y `DEBUG`) y su orden. Admite `repeticiones` y `repeticiones_gif` (entero de 1 a 100), `velocidad` (de 0,01 a 10) y `horas_apagado` (0, o de 0,25 a 24). Responde 200 con la configuración visible y `vencido` calculado con las horas nuevas, y deja una línea INFO en `web.log` con la IP y los cambios (T-41, RF-25, SEG-8).
- Rechazos: una clave no editable, un valor fuera de rango, `NaN`, infinito, booleano, texto o `null` dan 400 con `{"error", "campo"}` (la primera clave que falla, en el orden recibido). Un cuerpo que no es un objeto JSON en UTF-8, anida más de 32 niveles o viene vacío (`{}`) da 400 sin campo. Con la configuración ilegible, 409. En todos estos casos no se escribe nada y queda una línea WARNING con la IP.
- Guardado sin archivos a medias: bajo el candado único se lee, se valida y se escribe un temporal `.configuracion-*.tmp` en la carpeta de la configuración. Se le pone modo 0664, se hace `fsync` y se publica con un solo `os.replace`. Un fallo al escribir da 500, borra el temporal, deja el archivo anterior intacto y una línea ERROR (RG-28).

## [1.6.0] - 2026-12-06

### Added

- Subida de imágenes desde la API de la web: `POST /api/imagenes?nombre=<nombre>` (con `X-CSRF-Token`, cuerpo `application/octet-stream`) publica la imagen en la carpeta de imágenes y responde 201 con `{nombre, bytes}`. La extensión se guarda en minúsculas (`Foto.PNG` se guarda como `Foto.png`) y el archivo queda con modo 0664. La subida deja una línea INFO en `web.log` con la IP y el nombre (T-40, RF-23, DA-22, SEG-8, SEG-9, SEG-11).
- Validación antes de tocar el disco: el nombre cumple RN-18 y la consulta trae un único `nombre` no vacío; el cuerpo pesa como mucho 5 242 880 B y su contenido es del tipo de su extensión; un PNG mide como mucho 10 000 × 1 000 px y pasa la comprobación de CRC; un GIF tiene como mucho 500 frames y 25 000 000 de frames × ancho × alto, y ningún frame se sale de su pantalla lógica (se comprueba sin decodificarlo). Si algo falla: 400 con el motivo y un WARNING en `web.log`.
- Publicación sin archivos a medias: bajo el candado único se comprueban la carpeta (503), el nombre (409 si ya existe) y el espacio libre (507 si no quedan 100 MiB tras guardar). Después se escribe un temporal `.subida-*` en la carpeta, se carga con el cargador del panel (`Animation`, que debe dar al menos 1 frame; si no, 400) y se publica con `os.link`, que nunca sobrescribe. El temporal se borra siempre y la web borra al arrancar los que queden (RG-26, RG-28, RG-29).
- Registro: el 409 y el 507 van a WARNING, igual que el 400.

## [1.5.0] - 2026-12-06

### Added

- Gestión de las imágenes guardadas desde la API de la web: nuevo módulo `WebActions.py`, sin nada de HTTP, y tres rutas en `WebServer.py`. `GET /api/imagenes` da `[{nombre, bytes}]` de cada `.png` y `.gif` regular de la carpeta, sin los que empiezan por punto. `GET /api/imagenes/<nombre>` entrega el archivo como `image/png` o `image/gif`. `DELETE /api/imagenes/<nombre>` (con `X-CSRF-Token`) lo borra bajo el candado único del módulo, deja una línea INFO con la IP y el nombre, y responde 200; si no existe, 404. El nombre se decodifica una vez y debe cumplir RN-18 (1 a 100 caracteres de `A-Z a-z 0-9 _ - .` y espacio, sin punto inicial, extensión `.png` o `.gif`); si no, 400 sin leer ni borrar. Un enlace simbólico o una carpeta con nombre de imagen dan 404 (T-39, RF-24, DA-22, SEG-1, SEG-4, SEG-8).
- Carpeta de imágenes: el `directorio` de la configuración, leído en cada operación. Si la configuración no se puede leer, o `directorio` falta, no es texto, está vacío o es relativo, se usa `DEFAULT_IMAGE_DIR` = `/home/pi/ficheros` con un WARNING en `web.log` en cada uso. Si la carpeta no existe o no es una carpeta: 503 «la carpeta de imágenes no existe»; si falta permiso: 503 «sin permiso en la carpeta de imágenes». La ruta queda en `web.log` y no sale en la respuesta (PA-3, RG-30, SEG-7).
- Registro: el 404 de una imagen inexistente va a INFO (no es un rechazo del borde); un nombre no válido, a WARNING; y el 503 de la carpeta, a ERROR.

## [1.4.0] - 2026-12-06

### Added

- Web local del panel: nuevo módulo `WebServer.py` (`python3 WebServer.py`), con `http.server.ThreadingHTTPServer` de la biblioteca estándar en `0.0.0.0:8080` (solo IPv4), hilos demonio y 10 s de tiempo límite por conexión. Antes de enrutar, cada petición pasa por este borde y en este orden: IP del cliente en loopback, 10/8, 172.16/12, 192.168/16 o 169.254/16; `Host` igual a la IP local de la conexión, al nombre del equipo o a `<nombre>.local`, con o sin `:8080` (`localhost` no vale); en todo método distinto de GET, `Origin` (si viene) igual a `http://<Host>` y `X-CSRF-Token` igual al testigo del proceso (`secrets.token_urlsafe(32)`, comparado con `hmac.compare_digest`). Todo eso da 403. Después se comprueba el cuerpo: `Content-Length` obligatorio en POST y PUT (411; DELETE sin él va con el cuerpo vacío; `Transfer-Encoding` da 411), solo dígitos (si no, 400) y como mucho 6 MB (413 sin leerlo). Por último, solo las rutas conocidas (404). `/`, `/app.js` y `/estilo.css` salen de un diccionario fijo de `web/` con su tipo, y uno que falte en disco da 404 (T-38, RF-22, DA-20, RN-20, SEG-1 a SEG-5, SEG-7, SEG-8, SEG-10, SEG-11).
- Toda respuesta, también las 400, 414, 431, 501 y 505 de `http.server`, lleva `Content-Security-Policy: default-src 'self'; frame-ancestors 'none'`, `X-Content-Type-Options: nosniff` y `Cache-Control: no-store`. Un error interno da 500 con un mensaje genérico y deja la traza en `web.log`. HEAD, PATCH, TRACE y OPTIONS dan 501 sin efecto.
- `web.log` en la carpeta de `config_path()` (sin `PANEL_CONFIG`, junto a `WebServer.py`), con el formato, el nivel y la rotación de `LOGGING_CONFIG`. Cada rechazo deja una línea WARNING con la IP y el valor externo en `%r`; las peticiones correctas van a DEBUG y nada llega a stderr ni a `animation_panel.log`. La web arranca aunque la configuración no se pueda leer.

## [1.3.0] - 2026-12-06

### Added

- Parada limpia con SIGTERM (`systemctl stop`, reinicio o apagado): `main()` instala, tras crear `MainClass`, un manejador que pasa SIGTERM a `SIG_IGN` (una segunda señal no interrumpe el apagado) y lanza `PanelStop`, nueva excepción que deriva de `BaseException`. `main()` la recoge, deja una línea INFO, pone todos los LED a 0, los envía (`show`) y termina con código 0 sin ERROR; en simulación solo deja la línea. Si apagar la tira falla, el error se registra con su traza y el proceso sale con código 1 (DA-4). Una parada durante la carga de una imagen no se trata como archivo roto. Las capturas de `KeyboardInterrupt` y `SystemExit` no cambian (T-37, RF-21, DA-19, RN-21).

## [1.2.0] - 2026-12-06

### Added

- El panel apaga la Pi al vencer el plazo configurado, contado desde el encendido (`/proc/uptime`), de modo que reiniciar el panel no lo alarga. Nuevo módulo `Shutdown.py`: `deadline_hours(valor)` admite de 0,25 a 24 horas; 0 o ausente da 5, y cualquier otro valor (fuera de rango, `NaN`, infinito, booleano, texto) da 5 con una línea WARNING. `schedule(horas, activo)` deja siempre una línea INFO con el plazo; con el plazo vencido pide `/usr/sbin/shutdown -h now` (sin `sudo` ni shell, tiempo límite 30 s) en el acto y, si no, con un `threading.Timer` demonio; si la orden falla, ERROR sin reintento y el panel sigue; si no puede leer el tiempo en marcha, ERROR y no programa (T-35, RF-21, DA-18, RN-15).
- `main()` programa el apagado justo después de leer la configuración y antes de crear la tira, solo con hardware y `DEBUG` = 0; en simulación o con `DEBUG` = 1 deja WARNING «apagado desactivado» y no apaga nada (RN-16).
- Clave `horas_apagado` en `configuracion.json` (5) y atributo `Config.horas_apagado` (`None` si falta: un archivo antiguo sigue cargando).

## [1.1.0] - 2026-12-06

### Changed

- `Config` resuelve una ruta relativa en la carpeta del código (`os.path.join(os.path.dirname(os.path.abspath(__file__)), jsonfile)`), no en `/home/pi/panel/` ni en el directorio de trabajo; una ruta absoluta se usa tal cual. Si falta el archivo, `FileNotFoundError` nombra la ruta buscada. Firma y claves sin cambios (T-25, RF-12, DA-10).
- `panel.service` corre como `root` (antes `User=owner`), porque la tira lo exige, y fija `PANEL_CONFIG=/home/pi/panel-datos/configuracion.json`; el resto de la unidad no cambia (T-26, DA-16, PA-9).

### Added

- `panel-web.service`: unidad de la web como `panelweb:panelweb`, `UMask=0002`, el mismo `PANEL_CONFIG`, `Restart=always` y salida al journal (`journalctl -u panel-web`). Sin `NoNewPrivileges`, porque la web usa sudo para dos órdenes. No hay unidad de apagado (T-26, DA-16, SEG-12).

- `config_path()` (función de `Config.py` y también `Config.config_path()`): devuelve la variable de entorno `PANEL_CONFIG` o, si no está definida o está vacía, `configuracion.json`. `main()` crea `Config(config_path())` (T-25, DA-17). Con `DEBUG` = 0 y sin librerías de hardware el panel completa sus vueltas en PC (RF-18).

## [1.0.10] - 2026-12-06

### Fixed

- `AnimationServer.testPanels` y el contador de LEDs encendidos de `startAnimation` admiten cualquier número de paneles sin `IndexError`: color y nombre cíclicos `colores[n % 4]` y un contador por panel (`paneles_horizontal × paneles_vertical`). La línea «Frame 0 - LEDs encendidos por panel» lista solo los paneles reales (con 2 paneles, P0 y P1) (T-24, RF-11, DA-9, RN-6).

## [1.0.9] - 2026-12-06

### Fixed

- Una vuelta de `MainClass.start` que no reproduce ningún archivo (directorio vacío o inexistente, todos los archivos rotos, o repeticiones aplicables a 0 o menos) deja 1 ERROR con el directorio, si existe y, con repeticiones <= 0, los valores de `repeticiones` y `repeticiones_gif`, y espera `EMPTY_ROUND_WAIT_SECONDS` (10 s, como `RestartSec`) antes de repetir la misma lista, en lugar de girar al 100 % de CPU (T-23, RF-9, RN-5, DEF-2).

## [1.0.8] - 2026-12-06

### Fixed

- El bucle de `MainClass.start` omite el archivo que no carga: solo la construcción de `Animation` va dentro de `try … except ImageLoadError`, que deja la causa en el log (`logger.exception`, con ruta, tipo y mensaje originales) y pasa al siguiente archivo; el servicio ya no cae por un archivo roto (T-22, DA-5, RN-5, RF-9). Un archivo roto deja una traza en cada vuelta. Un fallo de la tira o de programación no se captura y llega a `main()`.

## [1.0.7] - 2026-12-06

### Fixed

- Un archivo que no se puede cargar lanza `ImageLoadError` (nueva, en `panel/Animation.py`) con el mensaje `<ruta>: <TipoOriginal>: <mensaje>` y la excepción original en `__cause__` (T-21, DA-5, RF-9). Un GIF truncado o corrupto se descarta entero: `loadAnimatedGif` ya no captura errores ni entrega frames parciales. Se quita el `except:` sin tipo de `loadFile`: un `KeyboardInterrupt` durante la carga sube tal cual, sin línea ERROR. Hasta T-22, un archivo roto sigue parando el bucle, ahora con mejor mensaje.

## [1.0.6] - 2026-12-06

### Fixed

- `startAnimation` de `panel/AnimationServer.py` recorre solo la zona del frame que cabe en el panel, `min(frame.width, ancho_total)` × `min(frame.height, altura_total)` (T-20, DA-8, RN-8, RF-8): un píxel fuera del panel nunca llega a un LED. Sustituye a la comprobación `matrix_index < len(panel.matriz)`, que dejaba que los píxeles de más a la derecha desbordaran a las filas de abajo.

## [1.0.5] - 2026-12-06

### Fixed

- Un GIF, animado o no, mayor que el panel se reduce hasta caber, en la esquina superior izquierda (T-19, DA-7, RN-3, RF-8): `panel/Animation.py` añade `_fitSize`, que calcula una vez por GIF `s = min(ancho_total/w, altura_total/h)` con lados redondeados y limitados al panel, y reduce cada frame con `Image.Resampling.NEAREST` (no crea colores). Un GIF que cabe no se toca ni se agranda; los PNG siguen RN-1. Requiere Pillow ≥ 9.1 (en la Pi, 12.0.0).

## [1.0.4] - 2026-12-06

### Fixed

- Un `.gif` de un solo frame se muestra como imagen estática (T-18, DA-7, RN-9, RF-7): `loadFile` de `panel/Animation.py` lo pasa por `generateFrames`, como un PNG, y da 1 frame RGB de `velocidad` × 1000 ms que se repite `repeticiones` veces. Antes no generaba ningún frame. Los GIF animados no cambian.

## [1.0.3] - 2026-12-06

### Fixed

- Toda imagen sale de `Animation` en RGB con la transparencia sobre negro (T-17, DA-6, RN-4, RF-10): `panel/Animation.py` añade `_toRgbOnBlack`, que pasa la imagen a RGBA y la compone sobre un fondo negro opaco, y la aplica al empezar `generateFrames` y a cada frame de `loadAnimatedGif`. Un PNG de paleta ya no falla al pintarse y lo transparente (alfa, índice o color `transparency`) queda como LED apagado. Las huellas de las doce pancartas (T-12) no cambian.

## [1.0.2] - 2026-12-05

### Fixed

- Toda excepción no capturada queda en el log (T-16, DA-4, RF-19): `main()` de `panel/LedMatrixAnimation.py` envuelve su cuerpo en `try` / `except Exception`, registra la traza completa con `logger.exception` en `animation_panel.log` y relanza la excepción, así que el proceso sale con código 1 y el error llega también a stderr. `KeyboardInterrupt` y `SystemExit` no dejan esa línea.

## [1.0.1] - 2026-11-27

### Fixed

- Un solo registro del log (T-15, DA-3, RF-6, RF-13): `panel/LedMatrixAnimation.py` define `LOGGING_CONFIG` (un `RotatingFileHandler` en el logger raíz sobre `panel/animation_panel.log`, 25 MB y 5 copias, utf-8, nivel INFO) y la aplica con `logging.config.dictConfig` al arrancar. `Animation`, `AnimationServer` y `Panel` solo piden su logger. `Panel` ya no importa `logger` del módulo `venv`, así que sus trazas llegan al log. Importar un módulo ya no crea el archivo de log.

## [1.0.0] - 2026-11-27

### Added

- Versión y fecha del panel declaradas en `panel/LedMatrixAnimation.py` (`__version__`, `__date__`) y en `README.md` (DA-14).
