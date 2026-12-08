# Manual de usuario: Esp32-gif-visualizer

- **Versión documentada:** 60b27f2
- **Cubre:** `doc/tareas/2026-11-22-panel-raspberry-arreglos.md` hasta F4
- **Basado en:** `doc/analisis/2026-11-22-panel-raspberry-arreglos.md`, `doc/arquitectura/2026-11-22-panel-raspberry-arreglos.md`, `doc/tareas/2026-11-22-panel-raspberry-arreglos.md`, `doc/pruebas/2026-11-23-panel-raspberry-arreglos/informe-2026-11-23-135646.md`, `doc/pruebas/2026-11-23-panel-raspberry-arreglos/informe-2026-11-27-100234.md` (APTO para F2), `doc/pruebas/2026-11-23-panel-raspberry-arreglos/informe-2026-12-05-220537.md` (APTO para F3) y `doc/pruebas/2026-11-23-panel-raspberry-arreglos/informe-2026-12-08-220002.md` (APTO para F4)
- **Estado:** verificado
- **Última actualización:** 2026-12-08

## Introducción

Esp32-gif-visualizer muestra imágenes y GIF animados en paneles de LED. Tiene dos partes: el firmware del ESP32 y el panel de la Raspberry Pi. Esta versión del manual explica dónde está cada parte en el repositorio, cómo se ven en el panel las imágenes PNG y GIF de una carpeta y cómo consultar el registro de actividad del panel. El resto del panel se documentará al cerrar las fases que lo completan.

## Antes de empezar

- **Firmware del ESP32:** se abre y se compila desde la carpeta `esp32/`. Ahí están `platformio.ini`, `src/`, `data/` y `README.md`. Ya no están en la raíz del repositorio.
- **Panel de la Raspberry Pi:** el código vigente está en `raspberry-panel/panel/` (el programa, `configuracion.json` y `panel.service`). Las imágenes del repositorio están en `raspberry-panel/ficheros/`; las doce pancartas de ejemplo van en la subcarpeta `raspberry-panel/ficheros/BANNERS/`.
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
2. Los archivos `.py` son el programa. `configuracion.json` es la configuración que lee el panel.
3. Las imágenes del repositorio están en `raspberry-panel/ficheros/`. Las doce pancartas de ejemplo (`banner1.png` a `banner12.png`) están en la subcarpeta `raspberry-panel/ficheros/BANNERS/`.
4. El panel solo lee los `.png` y `.gif` que están en el primer nivel de su carpeta de imágenes, no en subcarpetas. Por eso las imágenes de `BANNERS/` o de `iconos/` no se muestran por estar en una subcarpeta.

### Cómo se ven las imágenes

Para qué sirve: saber qué se verá en el panel para cada archivo y cómo preparar las imágenes.

El panel recorre sin parar los archivos `.png` y `.gif` de su carpeta de imágenes (solo los del primer nivel): primero todos los `.png` y después todos los `.gif`. Para cada archivo decide cómo mostrarlo según su tipo y su tamaño.

- **Imagen fija (un `.png`, o un `.gif` de un solo frame).** Se muestra como una imagen estática, recortada al tamaño del panel y desplazada en horizontal, 5 píxeles por frame. Cada frame dura 250 ms con la velocidad de serie (`velocidad` = 0,25 s) y la imagen se repite `repeticiones` veces (1 por defecto).
  - Ejemplo: una pancarta de 408 × 18 px en un panel de 48 × 18 da 73 frames, o sea unos 18 segundos por vuelta (73 × 250 ms).
- **GIF animado (2 frames o más).** Se reproduce con sus propios frames y sus tiempos, y se repite `repeticiones_gif` veces (3 por defecto).
- **Un GIF mayor que el panel.** Un `.gif` más ancho o más alto que el panel (48 × 18 en la configuración de serie) se reduce hasta caber, conservando su proporción, y se ve arriba a la izquierda; nunca se amplía. Todos sus frames miden lo mismo después de reducir.
  - Ejemplo: en un panel de 48 × 18, un GIF de 100 × 100 se ve de 18 × 18, uno de 100 × 40 se ve de 45 × 18 y uno de 100 × 37 se ve de 48 × 18.
  - Un `.gif` que ya cabe no se toca. Los `.png` no se reducen: se desplazan como una imagen fija.
- **Transparencia.** Un píxel transparente de un `.png` o de un `.gif` se pinta como negro: ese LED queda apagado. Lo que es opaco conserva su color.
  - Ejemplo: en un `.png` con un píxel rojo del todo transparente, ese LED no se enciende.
  - Las doce pancartas de ejemplo se siguen viendo igual que antes de este cambio.
- **Un archivo que no carga.** Si un archivo está corrupto, cortado o vacío, el panel lo salta y sigue con el siguiente; deja la causa en el log, en una línea `ERROR` con la ruta del archivo. El panel no se detiene.
  - Ejemplo: un `.png` corrupto entre dos archivos válidos: los dos válidos se ven y el log tiene una línea `ERROR` por el roto.
- **Una vuelta sin nada que mostrar.** Si en una vuelta completa el panel no muestra ningún archivo (carpeta vacía, carpeta que no existe, todos los archivos rotos, o `repeticiones` y `repeticiones_gif` puestas a 0 o menos), deja una línea `ERROR` que nombra la carpeta y espera 10 segundos antes de volver a intentarlo. No se queda girando sin parar.
- **Cualquier número de paneles.** La prueba de colores del arranque y el contador de LEDs funcionan con cualquier número de paneles (`panel_hor` × `panel_ver`). En la Pi, al arrancar, el panel se enciende 2 segundos con un color distinto por panel: panel 0 rojo, 1 verde, 2 azul, 3 amarillo y, a partir del cuarto, se repiten en ese orden.
  - Ejemplo: con 6 paneles (3 × 2), el panel 4 se enciende en rojo y el 5 en verde.

### Encontrar un archivo antiguo

Para qué sirve: recuperar material que ya no forma parte del producto.

1. Busca el archivo en `archivo/`. Están los archivos que no tenían otra copia, con el mismo contenido. Las copias duplicadas se eliminaron; el original está en `raspberry-panel/` o en `archivo/`.

## Referencia

### Archivo de configuración del panel (configuracion.json)

Para qué sirve: ajustar el tamaño y el modo de reproducción del panel. Es el archivo `configuracion.json`, junto al programa del panel.

| Clave | Para qué sirve | Valor de serie |
|---|---|---|
| `ancho`, `alto` | Tamaño de un panel en LED (ancho × alto). | 24 y 18 |
| `panel_hor`, `panel_ver` | Paneles colocados en horizontal y en vertical. | 2 y 1 |
| `primer_led` | Extremo por el que empieza el primer LED del panel. | `LEFT` |
| `posicion_vertical` | Fila por la que empieza el panel. | `BOTTOM` |
| `velocidad` | Segundos que dura cada frame de una imagen fija. | 0,25 |
| `repeticiones` | Veces que se repite una imagen fija (un `.png` o un `.gif` de un frame). | 1 |
| `repeticiones_gif` | Veces que se repite un GIF animado. | 3 |
| `directorio` | Carpeta de la que el panel lee las imágenes. | `/home/pi/ficheros` |
| `DEBUG` | `0` para el uso normal; `1` para ver los frames en ventanas del PC en lugar de en la tira. | 0 |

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
- **`ERROR` «Skipping file that cannot be loaded: …» seguido de una traza:** el archivo de esa ruta no se pudo abrir o leer (está corrupto, cortado o vacío). El panel lo ha omitido y sigue con los demás; ese archivo no se muestra. Qué hacer: revisa o sustituye ese archivo.
- **`ERROR` «No file was played in this round; directory …»:** una vuelta completa no ha mostrado ningún archivo. La línea nombra la carpeta y si existe. El panel espera 10 segundos y lo vuelve a intentar. Qué hacer: comprueba que `directorio` existe y que tiene archivos `.png` o `.gif` válidos, y que `repeticiones` y `repeticiones_gif` son mayores que 0.
- **`ERROR` seguido de una traza:** la línea `__main__ - ERROR - Unhandled exception, the panel stops` y, debajo, la traza (empieza por «Traceback (most recent call last):»). El programa se ha parado por un fallo que no estaba previsto. La traza indica dónde ocurrió. Qué hacer: guarda el archivo `animation_panel.log` y la traza completa antes de reiniciar el panel.

## Solución de problemas

- **El panel se ha parado sin aviso en pantalla.** Causa probable: un fallo no previsto. Qué hacer: abre `animation_panel.log` y busca la última línea `ERROR`; la traza que sigue indica el fallo. Si el archivo no existe o no tiene ningún `ERROR`, mira la salida del servicio en el journal de systemd.
- **El panel está en marcha pero no muestra ninguna imagen.** Causa probable: la carpeta `directorio` está vacía o no existe, o todos los archivos están rotos. Qué hacer: busca en el log la línea `ERROR` «No file was played in this round» y revisa la carpeta y los archivos que nombra.
- **PlatformIO no muestra el entorno `esp32dev`.** Causa probable: se ha abierto la raíz del repositorio. Qué hacer: abre la carpeta `esp32/`.
- **No encuentras el código del panel.** Causa probable: la ruta antigua `panel/`. Qué hacer: el código está en `raspberry-panel/panel/`.

## Limitaciones conocidas

- Con `panel_hor` o `panel_ver` a 0 en `configuracion.json`, el panel sigue en marcha, no pinta nada y no muestra ningún error. Qué hacer: comprueba que ambos valores sean mayores que 0.
- Ctrl+C mientras se muestra una pancarta o la prueba de colores solo corta esa parte: el panel sigue con la siguiente y queda un aviso `INFO` («Stopped» o «Test interrumpido»). Para parar el panel, para el servicio. Si Ctrl+C llega mientras el panel carga una imagen, la carga se interrumpe y el panel se detiene con el aviso `INFO` «Stopped», sin dejar ningún `ERROR`.
- La Raspberry Pi ejecuta el panel desde `/home/pi/panel` y lee las imágenes de `/home/pi/ficheros` (clave `directorio` de `configuracion.json`). Cambiar `raspberry-panel/ficheros/` no cambia lo que muestra la Pi. Para que la Pi use lo que hay en `raspberry-panel/` hay que copiarlo a esas carpetas; el procedimiento está en el README de despliegue, `raspberry-panel/README.md`.
- Este manual no documenta todavía el comportamiento del firmware ESP32: se añadirá fase a fase.
- La compilación del firmware tras moverlo no está verificada por pruebas hasta la entrega (PF-08, aplazado). La compilación de T-05 se comprobó a mano, no con un caso de prueba.

## Trazabilidad

| Sección | Requisitos | Casos de prueba |
|---|---|---|
| Antes de empezar | RF-1, RF-3, RF-4 | PF-01, PF-04, PF-07 |
| Abrir el firmware del ESP32 | RF-4 | PF-07, PF-09, PF-10 |
| Abrir el código del panel de la Raspberry Pi | RF-1 | PF-01, PF-02, PF-07 |
| Cómo se ven las imágenes | RF-7, RF-8, RF-9, RF-10, RF-11, RF-17 | PF-11, PF-18, PF-19, PF-20, PF-21, PF-22, PF-23, PF-24, PF-26 |
| Encontrar un archivo antiguo | RF-2, RF-3 | PF-04, PF-05 |
| Archivo de configuración del panel (configuracion.json) | RF-19 | PF-16, PF-17 |
| Registro de actividad (log) | RF-6, RF-13, RF-19 | PF-13, PF-14, PF-15 |
| Mensajes y errores | RF-9, RF-19 | PF-15, PF-16, PF-20, PF-21, PF-22 |
| Solución de problemas | RF-1, RF-9, RF-19 | PF-01, PF-15, PF-22 |

## Cambios

| Fecha | Versión documentada | Cambio |
|---|---|---|
| 2026-11-23 | f66f0f4 | Primera versión: ubicación del firmware ESP32 (`esp32/`), del panel (`raspberry-panel/`) y de `archivo/` (F1). |
| 2026-11-27 | 5de8d2b | F2: pruebas de caracterización del panel y dependencias de prueba. Ningún cambio en lo que ve el usuario; el contenido no cambia. Informe APTO `informe-2026-11-27-100234.md` (PF-11 pasa). |
| 2026-12-05 | a3bf10d | F3 (versión 1.0.2): un único registro `animation_panel.log` con las trazas de todos los módulos, rotación por tamaño y toda caída registrada con su traza. Nuevas secciones «Registro de actividad (log)» y «Mensajes y errores», y limitaciones DEF-1 y DEF-2. Informe APTO `informe-2026-12-05-220537.md` (PF-13, PF-14, PF-15 y PF-16 pasan). |
| 2026-12-08 | 60b27f2 | F4 (versión 1.0.10): nueva sección «Cómo se ven las imágenes» (imagen fija, GIF animado, GIF mayor que el panel, transparencia sobre negro, archivo que no carga, vuelta sin nada que mostrar y cualquier número de paneles), nueva sección «Archivo de configuración del panel» y nuevas entradas en «Mensajes y errores» y «Solución de problemas». Se retira la limitación DEF-2 (corregida en T-23) y se corrige la de Ctrl+C. Las imágenes de ejemplo siguen en `raspberry-panel/ficheros/` y las pancartas en `BANNERS/`. Informe APTO `informe-2026-12-08-220002.md` (PF-17 a PF-27 pasan, con PF-08 aplazado). |
