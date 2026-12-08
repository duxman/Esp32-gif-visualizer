# Manual de usuario: Esp32-gif-visualizer

- **Versión documentada:** a3bf10d
- **Cubre:** `doc/tareas/2026-11-22-panel-raspberry-arreglos.md` hasta F3
- **Basado en:** `doc/analisis/2026-11-22-panel-raspberry-arreglos.md`, `doc/arquitectura/2026-11-22-panel-raspberry-arreglos.md`, `doc/tareas/2026-11-22-panel-raspberry-arreglos.md`, `doc/pruebas/2026-11-23-panel-raspberry-arreglos/informe-2026-11-23-135646.md`, `doc/pruebas/2026-11-23-panel-raspberry-arreglos/informe-2026-11-27-100234.md` (APTO para F2), `doc/pruebas/2026-11-23-panel-raspberry-arreglos/informe-2026-12-05-220537.md` (APTO para F3)
- **Estado:** verificado
- **Última actualización:** 2026-12-05

## Introducción

Esp32-gif-visualizer muestra imágenes y GIF animados en paneles de LED. Tiene dos partes: el firmware del ESP32 y el panel de la Raspberry Pi. Esta versión del manual explica dónde está cada parte en el repositorio y cómo consultar el registro de actividad del panel. El uso del resto del panel se documentará al cerrar las fases que lo arreglan.

## Antes de empezar

- **Firmware del ESP32:** se abre y se compila desde la carpeta `esp32/`. Ahí están `platformio.ini`, `src/`, `data/` y `README.md`. Ya no están en la raíz del repositorio.
- **Panel de la Raspberry Pi:** el código vigente está en `raspberry-panel/panel/` (incluidos `configuracion.json`, `panel.service` y `apagado.sh`). Las imágenes originales están en `raspberry-panel/ficheros/`.
- **Pruebas del panel:** `raspberry-panel/tests/` y `raspberry-panel/requirements-dev.txt` sirven para probar el panel en un PC. No hacen falta para usar el panel y no se copian a la Raspberry Pi.
- **Archivos antiguos:** lo que ya no se usa, pero se conserva, está en `archivo/`. No hace falta para usar el producto.

## Primeros pasos

1. Abre la carpeta `esp32/` con PlatformIO para trabajar con el firmware. No abras la raíz del repositorio: el firmware no está allí y PlatformIO no encuentra el entorno `esp32dev`.
2. Para el panel, trabaja con la carpeta `raspberry-panel/panel/`.

Si ves un `platformio.ini` sin entornos en la raíz del repositorio, es una plantilla que PlatformIO crea al abrir la raíz. No es el firmware: el firmware está en `esp32/`.

## Uso

### Abrir el firmware del ESP32

Para qué sirve: compilar o cargar el firmware del ESP32.

1. Abre PlatformIO y elige la carpeta `esp32/` del repositorio.
2. En la lista de entornos debe aparecer `esp32dev`.

### Abrir el código del panel de la Raspberry Pi

Para qué sirve: revisar o modificar el programa que muestra las imágenes en el panel.

1. Ve a la carpeta `raspberry-panel/panel/`.
2. Los archivos `.py` son el programa. `configuracion.json` contiene la configuración que lee el panel.
3. Las imágenes están en `raspberry-panel/ficheros/`, con los nombres `banner1.png` a `banner12.png`. La subcarpeta `iconos/` no la muestra el panel: solo se leen los `.png` y `.gif` del primer nivel.

### Encontrar un archivo antiguo

Para qué sirve: recuperar material que ya no forma parte del producto.

1. Busca el archivo en `archivo/`. Están los archivos que no tenían otra copia, con el mismo contenido. Las copias duplicadas se eliminaron; el original está en `raspberry-panel/` o en `archivo/`.

## Referencia

### Registro de actividad (log)

Para qué sirve: saber qué hizo el panel y por qué se detuvo. El panel guarda todo lo que anuncia en un único archivo.

- **Archivo:** `animation_panel.log`, en la misma carpeta que el código del panel (`raspberry-panel/panel/` en el repositorio).
- **Tamaño:** cuando el archivo llega a 25 MB (26 214 400 bytes), se guarda como copia (`animation_panel.log.1`) y se empieza uno nuevo. Se conservan hasta 5 copias; la más antigua se borra al hacer una nueva.
- **Qué contiene cada línea:** fecha y hora, nombre del módulo que escribe (por ejemplo `Panel`), nivel (`INFO`, `WARNING` o `ERROR`) y el mensaje. Las líneas del programa principal salen con el nombre `__main__`.
- **Qué se registra:** los avisos normales (nivel `INFO`), las advertencias (`WARNING`) y los fallos (`ERROR`). Una parada con Ctrl+C durante el arranque no deja ningún `ERROR`.
- **No hay otros archivos de registro** del panel. Si el panel no arranca y el archivo no existe o no tiene ningún `ERROR`, mira la salida del servicio en el journal de systemd: ahí salen también los mensajes de antes de abrir el registro, como los de librerías de hardware que faltan.

## Mensajes y errores

- **`INFO` con «Total LEDs in panel: …»:** número de LED que el programa calcula para el panel. Con dos paneles de 24 × 18 aparece `864`. Si no coincide con tu montaje, revisa `ancho`, `alto`, `panel_hor` y `panel_ver` en `configuracion.json`.
- **`WARNING` «Hardware no disponible»:** el programa no encuentra las librerías de los LED y no pinta. Qué hacer: revisa la instalación de las librerías del panel.
- **`ERROR` «Error cargando frames del GIF: …» sin traza:** ese GIF no se muestra o se muestra solo en parte, y el panel sigue funcionando. Qué hacer: revisa o sustituye ese archivo.
- **`ERROR` seguido de una traza:** la línea `__main__ - ERROR - Unhandled exception, the panel stops` y, debajo, la traza (empieza por «Traceback (most recent call last):»). El programa se ha parado por un fallo que no estaba previsto. La traza indica dónde ocurrió. Qué hacer: guarda el archivo `animation_panel.log` y la traza completa antes de reiniciar el panel.

## Solución de problemas

- **El panel se ha parado sin aviso en pantalla.** Causa probable: un fallo no previsto. Qué hacer: abre `animation_panel.log` y busca la última línea `ERROR`; la traza que sigue indica el fallo. Si el archivo no existe o no tiene ningún `ERROR`, mira la salida del servicio en el journal de systemd.
- **PlatformIO no muestra el entorno `esp32dev`.** Causa probable: se ha abierto la raíz del repositorio. Qué hacer: abre la carpeta `esp32/`.
- **No encuentras el código del panel.** Causa probable: la ruta antigua `panel/`. Qué hacer: el código está en `raspberry-panel/panel/`.

## Limitaciones conocidas

- Con `panel_hor` o `panel_ver` a 0 en `configuracion.json`, el panel sigue en marcha, no pinta nada y no muestra ningún error. Qué hacer: comprueba que ambos valores sean mayores que 0.
- Con `directorio` que no existe, el programa no termina y, tras la prueba de colores inicial, no pinta nada (en el log aparece «Found PNG files: []»). Con `repeticiones` = -1 (o 0, sin probar) no pinta las imágenes fijas; los GIF animados se siguen mostrando si `repeticiones_gif` es mayor que 0 (en el `configuracion.json` del repositorio vale 3). En el log se repite «Repetitions for this animation: -1». Está previsto corregirlo en la fase 4. Qué hacer: hasta entonces, revisa esos valores antes de arrancar el panel.
- Ctrl+C mientras se muestra una pancarta o la prueba de colores solo corta esa parte: el panel sigue con la siguiente y queda un aviso `INFO` («Stopped» o «Test interrumpido»). Para parar el panel, para el servicio. Si Ctrl+C llega mientras el panel carga una imagen, el panel se para y deja un `ERROR` con traza y el mensaje «Image file … could not be loaded». En ese caso la imagen no está mal: la traza muestra `KeyboardInterrupt`.
- La Raspberry Pi ejecuta el panel desde `/home/pi/panel` y lee las imágenes de `/home/pi/ficheros` (clave `directorio` de `configuracion.json`). Cambiar `raspberry-panel/ficheros/` no cambia lo que muestra la Pi. Para que la Pi use lo que hay en `raspberry-panel/` hay que copiarlo a esas carpetas; el procedimiento se documentará con el README de despliegue (F6).
- Este manual no documenta todavía el comportamiento de las imágenes ni del firmware: se añadirá fase a fase.
- La compilación del firmware tras moverlo no está verificada por pruebas hasta la entrega (PF-08, aplazado). La compilación de T-05 se comprobó a mano, no con un caso de prueba.

## Trazabilidad

| Sección | Requisitos | Casos de prueba |
|---|---|---|
| Antes de empezar | RF-1, RF-3, RF-4 | PF-01, PF-04, PF-07 |
| Abrir el firmware del ESP32 | RF-4 | PF-09, PF-10 |
| Abrir el código del panel de la Raspberry Pi | RF-1, RF-4 | PF-01, PF-07 |
| Encontrar un archivo antiguo | RF-2, RF-3 | PF-03, PF-04 |
| Registro de actividad (log) | RF-6, RF-13, RF-19 | PF-13, PF-14, PF-15 |
| Mensajes y errores | RF-6, RF-19 | PF-13, PF-15, PF-16 |
| Solución de problemas | RF-1, RF-4, RF-19 | PF-01, PF-07, PF-15 |

## Cambios

| Fecha | Versión documentada | Cambio |
|---|---|---|
| 2026-11-23 | f66f0f4 | Primera versión: ubicación del firmware ESP32 (`esp32/`), del panel (`raspberry-panel/`) y de `archivo/` (F1). |
| 2026-11-27 | 5de8d2b | F2: pruebas de caracterización del panel y dependencias de prueba. Ningún cambio en lo que ve el usuario; el contenido no cambia. Informe APTO `informe-2026-11-27-100234.md` (PF-11 pasa). |
| 2026-12-05 | a3bf10d | F3 (versión 1.0.2): un único registro `animation_panel.log` con las trazas de todos los módulos, rotación por tamaño y toda caída registrada con su traza. Nuevas secciones «Registro de actividad (log)» y «Mensajes y errores», y limitaciones DEF-1 y DEF-2. Informe APTO `informe-2026-12-05-220537.md` (PF-13, PF-14, PF-15 y PF-16 pasan). |
