# Tareas: Panel Raspberry Pi, reorganización y arreglos

- **Análisis de origen:** `doc/analisis/2026-11-22-panel-raspberry-arreglos.md` (arquitectura: `doc/arquitectura/2026-11-22-panel-raspberry-arreglos.md`)
- **Estado del documento:** aprobado
- **Creado:** 2026-11-22
- **Cuestionamiento:** pendiente (el acta se copia a `doc/decisiones-arquitectura.md` al aprobarse)

## Resumen

Se reorganiza el repositorio (opción A ya autorizada, sobre la línea base `f25ee46`), se fijan con pruebas sin hardware los comportamientos del panel de la Raspberry Pi y después se arreglan los defectos Z-1, Z-2, Z-3, Z-4, Z-5, Z-7, Z-8, Z-9, Z-11 y Z-12, el modo de PC (RF-18) y la excepción no capturada (RF-19). Se deja el despliegue reproducible y la documentación al día. Los arreglos son lo más simple que funcione (cada uno en el módulo que ya tiene esa responsabilidad). La ampliación del 2026-12-05, dentro de F5, añade el instalador `install.sh`, el apagado programado por la propia aplicación y una página web de gestión en la red local.

## Alcance

**Incluye:** reorganización del repositorio (RF-1 a RF-4), pruebas de caracterización (RF-5), los arreglos RF-6 a RF-15, RF-18 y RF-19, la documentación vigente (RF-16), la comprobación de que no hay regresión (RF-17) y la ampliación RF-20 a RF-27 con sus requisitos de seguridad SEG-1 a SEG-12, incluida la eliminación de `apagado.sh` (PA-11 del análisis).
**No incluye:** funcionalidad nueva fuera de RF-20 a RF-27, RU-3, Z-6, Z-10, Z-13; corregir el firmware ESP32 (solo se mueve); instalar o probar nada en la Pi desde el repositorio (lo hace el usuario); cambiar `directorio` ni las rutas `/home/pi/...`; contraseña, HTTPS o acceso de fuera de la red local; desinstalador ni actualización automática (ver «Fuera de alcance» del análisis); recuperar lo que solo existía en `e23949d`; el cierre en la memoria de decisiones y la actualización del grafo, que son del cierre de fase del Orquestador.

## Requisitos

| ID | Requisito | Origen en el análisis |
|---|---|---|
| RF-1 | El código vigente de la Pi vive en `raspberry-panel/panel/` y las imágenes originales en `raspberry-panel/ficheros/`; los `.pyc` dejan de rastrearse | §Requisitos funcionales RF-1 |
| RF-2 | Una sola carpeta de imágenes: se eliminan las copias idénticas por sha256 | RF-2 |
| RF-3 | Lo que no tiene copia se archiva en `archivo/` sin borrarse, con `archivo/README.md` | RF-3 |
| RF-4 | La reorganización no cambia ningún comportamiento; el firmware ESP32 pasa a `esp32/` | RF-4 |
| RF-5 | Pruebas automáticas sin hardware que fijan el comportamiento actual (C-1 a C-4) antes de corregir nada | RF-5 |
| RF-6 | Las trazas de `Panel` llegan al log de la aplicación (Z-1) | RF-6 |
| RF-7 | Un `.gif` no animado que cabe en el panel se muestra como imagen estática (Z-3) | RF-7 |
| RF-8 | Ningún píxel se pinta fuera de su sitio y un GIF mayor que el panel se reduce hasta caber (Z-4) | RF-8 |
| RF-9 | Un archivo que no se puede cargar deja su causa en el log y se omite (Z-9) | RF-9 |
| RF-10 | Toda imagen se reproduce en RGB, con la transparencia compuesta sobre negro (Z-2) | RF-10 |
| RF-11 | La prueba de paneles y el contador de LEDs admiten cualquier número de paneles (Z-5) | RF-11 |
| RF-12 | Despliegue reproducible: la configuración se lee de la carpeta del código (en la Pi, la ruta de `PANEL_CONFIG`, DA-17 y PQ-8), `panel.service` con `User=root` y documentación de instalación con `install.sh` (Z-8) | RF-12 |
| RF-13 | Un único registro de log con rotación (Z-7), con la excepción a la práctica de logging escrita | RF-13 |
| RF-14 | Dependencias de ejecución y de prueba declaradas por separado (Z-11) | RF-14 |
| RF-15 | Sin servicio de apagado ni `apagado.sh`: el apagado lo programa la aplicación y el README dice con qué permiso apaga cada proceso (Z-12) | RF-15 (sustituido el 2026-12-05) |
| RF-16 | La documentación vigente refleja el nuevo estado | RF-16 |
| RF-17 | Sin regresión: colores, tiempos, mapeo de LEDs y orden de reproducción no cambian | RF-17 |
| RF-18 | El modo simulación y el modo `DEBUG` = 1 siguen funcionando en PC (Windows) | RF-18 |
| RF-19 | Toda excepción no capturada se registra con su traza antes de terminar el proceso | RF-19 |
| RF-20 | `install.sh`, ejecutado como `pi`, instala el panel y la web y se puede repetir para actualizar sin perder configuración, logs ni imágenes | RF-20, RN-17 |
| RF-21 | La aplicación apaga la Pi al cumplirse las horas configuradas desde el encendido y, con SIGTERM, deja la tira apagada | RF-21, RN-15, RN-16, RN-21 |
| RF-22 | Página web de gestión en `http://<IP>:8080`, sin contraseña, solo red local, usable a 360 px y viva aunque el panel no arranque | RF-22, RN-20 |
| RF-23 | Subir imágenes desde la página, validadas antes de guardarlas | RF-23, RN-18 |
| RF-24 | Ver y borrar imágenes desde la página | RF-24 |
| RF-25 | Editar la configuración desde la página, validada antes de guardarla | RF-25, RN-19 |
| RF-26 | Reiniciar el panel y apagar la Pi desde la página, con confirmación | RF-26, RN-16 |
| RF-27 | Ver desde la página las últimas 200 líneas de los dos logs, como texto | RF-27 |
| SEG-1 | Nivel L1: toda salida escapada, CSP `default-src 'self'; frame-ancestors 'none'`, `nosniff`, vista previa solo como `image/png` o `image/gif` | §Seguridad SEG-1 |
| SEG-2 | Cualquiera de la red local; un cliente con IP pública recibe 403 | SEG-2 |
| SEG-3 | Sin contraseña (riesgo aceptado) | SEG-3 |
| SEG-4 | Sin roles; una ruta fuera de las imágenes, la configuración o el log se rechaza | SEG-4 |
| SEG-5 | Sin sesión; una acción sin testigo anti-CSRF o con otro `Origin` da 403 sin efecto | SEG-5 |
| SEG-6 | Sin datos personales; HTTP sin cifrar | SEG-6 |
| SEG-7 | Sin secretos; sin modo depuración; un error interno no muestra traza ni rutas | SEG-7 |
| SEG-8 | Cada acción que cambia algo y cada rechazo, con hora e IP, en `web.log`, sin saltos de línea inyectados (ubicación: PQ-8) | SEG-8 |
| SEG-9 | Un archivo subido que incumple RN-18 se rechaza y no queda en disco | SEG-9 |
| SEG-10 | Ninguna salida a otros servicios | SEG-10 |
| SEG-11 | Más de 6 MB da 413 sin guardar; espacio libre mínimo; sin límite de peticiones | SEG-11 |
| SEG-12 | El panel como root; la web con usuario propio, sudo solo para reiniciar el panel y apagar, sin poder escribir el código, el venv ni las unidades | SEG-12 |

## Decisiones técnicas

| ID | Decisión | Alternativa descartada y por qué |
|---|---|---|
| DT-1 | Arreglos dentro de los 5 módulos actuales, sin módulos ni capas nuevos: ver DA-1 | Ver DA-1 (ALT-3) |
| DT-2 | Reorganización opción A sobre `f25ee46`, con la salida del índice de los 12 `.pyc`: ver DA-2 | Ver DA-2 |
| DT-3 | Log único con `LOGGING_CONFIG` y excepción no capturada registrada en `main()`: ver DA-3 y DA-4 | Ver DA-3 y DA-4 |
| DT-4 | Errores de carga con `ImageLoadError` y omisión en el bucle: ver DA-5 | Ver DA-5 |
| DT-5 | Normalización RGB sobre negro, ajuste de GIF y límites al pintar: ver DA-6, DA-7 y DA-8 | Ver DA-6 a DA-8 |
| DT-6 | N paneles y configuración de la carpeta del código: ver DA-9 y DA-10 | Ver DA-9 y DA-10 |
| DT-7 | Dependencias, versión SemVer, finales LF y unidades systemd: ver DA-12, DA-14, DA-15 y DA-16 (DA-11 sustituida) | Ver DA-12 y DA-14 a DA-16 |
| DT-8 | Pruebas en `raspberry-panel/tests/` sin puntos de inyección nuevos: ver DA-13 | Ver DA-13 |
| DT-9 | Orden de fases según RS-1: línea base, reorganización, caracterización, arreglos (log, imágenes, despliegue) y documentación. Cada tarea de la reorganización es un commit (RNF-7), reversible con `git revert`. Los arreglos de más riesgo para lo que se ve (imágenes) van antes que los de despliegue | Una fase por cada fase del plan F0 a F7: más fases sin entregable propio. Un solo commit para toda la reorganización: no es reversible por partes |
| DT-10 | Las pruebas de caracterización (C-1 a C-4, huellas de pancartas, modo DEBUG) las escribe **antes** el `probador-funcional` (modo pruebas unitarias) en archivos propios `raspberry-panel/tests/test_caracterizacion_*.py` que ninguna tarea posterior amplía, y pasan desde el primer momento: llevan «Pruebas: no aplica (caracterización sin rojo)» y no pasan por `tools/tdd.py` (el Orquestador las encarga primero al Probador, no al programador). Si una falla sobre el código sin corregir, la tarea queda `bloqueada` y vuelve al Probador. Al cerrar T-13 se anota el sha256 de esos archivos en «Ejecución» y cada rojo desde T-15 los incluye en `--pruebas`, de modo que `tdd.py verde` falla si cambian dentro de una tarea. `conftest.py` entra en el conjunto congelado (si una tarea posterior necesita fixtures nuevas, van en archivos propios). Como `tdd.py` solo compara del rojo al verde de cada tarea, la «Verificación de fase» de F3, F4 y F5 comprueba además que `git log --oneline -- raspberry-panel/tests/test_caracterizacion_*.py raspberry-panel/tests/conftest.py` solo muestra el commit de F2 (o el de T-14 si PA-1 no amplía C2) y que `git status --porcelain` sobre esas rutas sale vacío. Los arreglos sí llevan «Pruebas: tdd» | Marcarlas «tdd»: `tools/tdd.py rojo` rechaza unas pruebas que pasan («ROJO NO VÁLIDO»). Dejarlas sin congelar: nada detectaría un cambio posterior |
| DT-11 | La comparación de compilación del ESP32 de F0-bis (RS-7) se hace dentro de T-05, por el programador-arduino, que es quien puede compilar. T-01 queda de solo lectura | Que T-01 compile el ESP32: no es de su rol |
| DT-12 | El modo `DEBUG` = 1 se caracteriza antes de los arreglos (T-13), porque RF-7, RF-8, RF-10 y la rotación tocan código que ese modo usa (RI-9). El caso de `DEBUG` = 0 con dos vueltas se prueba en T-25, porque necesita la configuración de la carpeta del código | Probar RF-18 solo al final: un arreglo podría romperlo sin que nadie lo vea |
| DT-13 | La versión 1.0.0 nace en T-14, la primera tarea de los arreglos (DA-14); los commits de la reorganización siguen con la excepción C2. Los commits de F2 (solo pruebas, ningún producto cambia) y el de T-34 (README del ESP32) se tratan como la reorganización si el usuario amplía C2 (PA-1); si no, F2 no tiene commits propios hasta T-14 | Subir la versión en cada commit de la reorganización: ya está decidido que no. Mover T-14 a F2: contradice DA-14 |
| DT-14 | El tablero exige roles `programador-…` (`check_tareas.py`). Las tareas de caracterización (T-09 a T-13) las ejecuta programador-python, que solo verifica y marca, con las pruebas escritas por el Probador (DT-10). El contenido de `doc/diseno/` (T-33) lo escribe el `ingeniero-inverso` por encargo del Orquestador, porque la política no deja a programador-python escribir ahí; programador-python solo verifica rutas y enlaces y marca la tarea | Que programador-python escriba `doc/diseno/`: el guardián lo bloquea. Sacar T-33 del tablero: pierde la trazabilidad de RF-16 |
| DT-15 | Cada commit de tarea se hace con `git add -- <rutas de la tarea>`, sin `doc/tareas/**` ni `doc/pruebas/**` (que `gestor_tareas.py` y el registro de pruebas modifican durante la tarea y se confirman en el commit de cierre de fase). Toda comprobación de `git status` o de «solo renombrados» se acota a las rutas de la tarea | Comprobar sobre todo el árbol: nunca saldría limpio |
| DT-16 | El entorno de la Pi se consulta antes de usarlo, no al desplegar, porque T-19 usa `Image.Resampling` (Pillow ≥ 9.1). Respondido el 2026-12-05 (bitácora): Python 3.13.5, Pillow 12.0.0, instalación nueva | Mirarlo solo en F5/F6: un Pillow antiguo convertiría en omitidos todos los GIF grandes sin que UAT-17 lo viera |
| DT-17 | Ampliación: ver DA-16 a DA-23 (unidades y sudo, carpetas y `PANEL_CONFIG`, apagado, parada limpia, borde web, página, gestión web, instalador) | Ver ALT-5 a ALT-9 de la arquitectura |
| DT-18 | Orden de la ampliación en F5: configuración y unidades; apagado, retirada de `apagado.sh` y parada limpia; borde web y una tarea por funcionalidad de la API; página en dos tareas del programador-frontend; instalador; finales LF y README. La parada limpia depende de T-21 (RG-25). F5 pasa a ser entregable: al cerrarla el usuario instala con `install.sh` y la usa | Una tarea por componente C-9 a C-13: C-11 no se puede verificar de una vez. Página antes que la API: no se puede comprobar. Partir F5 en dos fases: el usuario pidió la ampliación dentro de F5 |
| DT-19 | La ampliación es funcionalidad nueva: el primer commit de F5 (T-25) sube MINOR (1.1.0); los demás, al menos PATCH. A mano mientras no exista `.agentes/version.json`, en `__version__` y `__date__` de `LedMatrixAnimation.py`, el README y el CHANGELOG a la vez | Subir solo PATCH: va contra el proceso común |
| DT-20 | Pruebas de la página: T-44 lleva TDD con pruebas estáticas en pytest sobre los tres archivos. T-45 es manual, como excepción razonada, porque no hay ejecutor de JavaScript (AC-3); las pruebas estáticas deben seguir en verde | Un ejecutor de JavaScript (node, jsdom): dependencia nueva. Las dos en manual: nada protegería SEG-1 y SEG-10 en cambios posteriores |

## Preguntas abiertas

| ID | Pregunta | Bloquea |
|---|---|---|
| PA-1 | Respondida (bitácora 2026-11-23 y 2026-11-27): C2 ampliada a F2 y T-34; se sigue sin `version.json` hasta que el usuario lo cree | — |
| PA-2 | Respondida (bitácora 2026-12-05): datos de la Pi recibidos | — |
| PA-3 | Respondida (bitácora 2026-12-06; DA-22, opción A): con la configuración ilegible, la web usa `DEFAULT_IMAGE_DIR` = `/home/pi/ficheros` y lo anota en `web.log`; se aplica en T-39 y T-40 | — |
| PA-4 | ¿Se parte F5 (17 tareas; orientación de 3 a 8)? A: F5 intermedia «panel listo» (T-25, T-26, T-28, T-35 a T-37) y una fase nueva entregable con la web y el instalador. B: F5 entera, aceptando que no hay cierre ni `/clear` hasta el final | — |

## Fases

| Fase | Objetivo | Entregable comprobable | Verificación de fase | Entregable | Estado |
|---|---|---|---|---|---|
| F0 | Fijar la línea base y los recuentos antes de mover nada | Nota F0-bis en la memoria de decisiones y documentos previos en un commit | Solo lectura; sin casos de prueba | no | cerrada |
| F1 | Reorganizar el repositorio sin cambiar comportamiento | Árbol `esp32/`, `raspberry-panel/`, `archivo/`; duplicados eliminados; firmware compila igual | UAT-1 a UAT-4 (casos PF-n que preparará el Probador funcional) | no | cerrada |
| F2 | Fijar con pruebas el comportamiento actual del panel | `raspberry-panel/tests/` con C-1 a C-4, huellas de las 12 pancartas y modo DEBUG, todo en verde sobre el código sin corregir | UAT-5 (casos PF-n que preparará el Probador funcional) | no | cerrada |
| F3 | Un único log y toda caída registrada | Log único con las trazas de los 5 módulos y la excepción no capturada registrada; versión 1.0.0 declarada | UAT-6, UAT-13 y UAT-19, más la comprobación de `git log` sobre las pruebas de caracterización (DT-10) (casos PF-n que preparará el Probador funcional) | no | cerrada |
| F4 | Todas las imágenes se muestran bien y un archivo roto no tumba el servicio | PNG y GIF de cualquier modo y tamaño se pintan dentro del panel; los rotos se omiten con su causa; N paneles | UAT-7 a UAT-11 y PF-17 (el Probador ajusta antes su esperado a T-23 y añade `repeticiones` = 0), más la comprobación de `git log` de DT-10 (casos PF-n que preparará el Probador funcional) | no | pendiente |
| F5 | Instalar con una orden, apagar solo, gestionar desde el móvil y conservar el modo de PC | `install.sh` instala en la Pi el panel como root y la web como `panelweb`; apagado por la aplicación; página de gestión; README de despliegue | UAT-12, UAT-15, UAT-18 y UAT-22 a UAT-27 en PC; UAT-14, UAT-20, UAT-21, UAT-23 (móvil) y UAT-28 en la Pi por el usuario; con UAT-20, SEG-12 en la Pi: `sudo -l -U panelweb` lista solo las dos órdenes de DA-16, `id panelweb` no incluye `sudo`, y `sudo -u panelweb test -w` falla en `/home/pi/panel`, `/home/pi/panel/LedMatrixAnimation.py`, `/home/pi/panel/__pycache__`, `/home/pi/venv/bin/python3` y `/etc/systemd/system/panel.service` y funciona en `/home/pi/panel-datos` y `/home/pi/ficheros`; además la medida de memoria de RG-29 (150 MB como máximo; si se supera, se para y se consulta el diseño); el Probador ajusta antes PF-31 y los casos que citan `apagado.sh`; comprobación de `git log` de DT-10 (casos PF-n que preparará el Probador funcional) | sí | pendiente |
| F6 | Documentación vigente y comprobación final en la Pi | READMEs, documento de diseño actualizado y UAT en la Pi | UAT-16 y UAT-17 (con un GIF animado mayor que el panel y un GIF de 1 frame en la Pi) más la regresión de F1 a F5 (casos PF-n que preparará el Probador funcional). Requisito previo: el usuario crea `.agentes/version.json` (dos sitios y expresiones de DA-14) y `py -3 tools/version.py --check` da que coinciden y que el CHANGELOG tiene la entrada (antes criterio 4 de T-14) | sí | pendiente |

## Tablero

| ID | Fase | Tarea | Rol | Nivel | Depende de | Estado |
|---|---|---|---|---|---|---|
| T-01 | F0 | Recontar la reorganización sobre la línea base | programador-python | normal | — | hecha |
| T-02 | F0 | Registrar los documentos previos en un commit | programador-python | normal | T-01 | hecha |
| T-03 | F1 | Sacar los .pyc del índice y ampliar .gitignore | programador-python | normal | T-02 | hecha |
| T-04 | F1 | Eliminar los archivos duplicados | programador-python | relevante | T-03 | hecha |
| T-05 | F1 | Mover el firmware ESP32 a esp32/ | programador-arduino | relevante | T-04 | hecha |
| T-06 | F1 | Mover el panel de la Raspberry a raspberry-panel/ | programador-python | relevante | T-05 | hecha |
| T-07 | F1 | Archivar los archivos sin copia | programador-python | relevante | T-06 | hecha |
| T-08 | F2 | Declarar las dependencias de prueba | programador-python | normal | T-07 | hecha |
| T-09 | F2 | Caracterizar la matriz de LEDs y el color | programador-python | normal | T-08 | hecha |
| T-10 | F2 | Caracterizar la generación de frames | programador-python | normal | T-08 | hecha |
| T-11 | F2 | Caracterizar el pintado en la tira simulada | programador-python | normal | T-08 | hecha |
| T-12 | F2 | Fijar las huellas de las doce pancartas | programador-python | normal | T-10, T-11 | hecha |
| T-13 | F2 | Caracterizar el modo DEBUG de PC | programador-python | normal | T-08 | hecha |
| T-14 | F3 | Declarar la versión 1.0.0 del panel | programador-python | normal | T-09, T-10, T-11, T-12, T-13 | hecha |
| T-15 | F3 | Unificar el registro del log | programador-python | relevante | T-14 | hecha |
| T-16 | F3 | Registrar toda excepción no capturada | programador-python | normal | T-15 | hecha |
| T-17 | F4 | Convertir toda imagen a RGB sobre negro | programador-python | normal | T-16 | hecha |
| T-18 | F4 | Mostrar un GIF no animado como imagen estática | programador-python | normal | T-17 | hecha |
| T-19 | F4 | Reducir al panel los GIF mayores | programador-python | normal | T-18 | hecha |
| T-20 | F4 | Limitar el pintado a los límites del panel | programador-python | normal | T-19 | hecha |
| T-21 | F4 | Traducir los errores de carga de imágenes | programador-python | normal | T-20 | hecha |
| T-22 | F4 | Omitir los archivos que no cargan | programador-python | normal | T-21 | hecha |
| T-23 | F4 | Esperar cuando una vuelta no reproduce ningún archivo | programador-python | normal | T-22 | hecha |
| T-24 | F4 | Admitir cualquier número de paneles | programador-python | normal | T-23 | hecha |
| T-25 | F5 | Leer la configuración de la carpeta del código | programador-python | normal | T-24 | hecha |
| T-26 | F5 | Definir las unidades systemd del panel como root | programador-python | relevante | T-25 | hecha |
| T-27 | F5 | Crear el servicio de apagado | programador-python | normal | T-26 | descartada: lo sustituye el apagado por la aplicación (RF-21, DA-16) |
| T-28 | F5 | Declarar las dependencias de ejecución | programador-python | normal | T-26 | hecha |
| T-29 | F5 | Fijar los finales de línea LF del despliegue | programador-python | normal | T-26, T-46 | hecha |
| T-30 | F5 | Escribir el README de despliegue de raspberry-panel | programador-python | normal | T-28, T-29, T-37 | hecha |
| T-31 | F6 | Escribir el README de la raíz | programador-python | normal | T-30 | pendiente |
| T-32 | F6 | Escribir el README de archivo | programador-python | normal | T-30 | pendiente |
| T-33 | F6 | Actualizar el documento de diseño del panel | programador-python | normal | T-30 | pendiente |
| T-34 | F6 | Ajustar el README del ESP32 a su carpeta | programador-arduino | normal | T-30 | pendiente |
| T-35 | F5 | Apagar la Pi al vencer el plazo configurado | programador-python | relevante | T-25 | hecha |
| T-36 | F5 | Eliminar el script apagado.sh sustituido | programador-python | relevante | T-35 | hecha |
| T-37 | F5 | Dejar la tira apagada al recibir SIGTERM | programador-python | relevante | T-21, T-35 | hecha |
| T-38 | F5 | Servir la web local con su borde de seguridad | programador-python | relevante | T-25 | hecha |
| T-39 | F5 | Gestionar las imágenes guardadas desde la API | programador-python | relevante | T-38 | hecha |
| T-40 | F5 | Subir imágenes validadas desde la API | programador-python | relevante | T-21, T-39 | hecha |
| T-41 | F5 | Editar la configuración desde la API | programador-python | relevante | T-35, T-39 | hecha |
| T-42 | F5 | Reiniciar o apagar desde la API | programador-python | relevante | T-35, T-41 | hecha |
| T-43 | F5 | Entregar los logs desde la API | programador-python | normal | T-39 | hecha |
| T-44 | F5 | Construir la página de gestión de imágenes | programador-frontend | relevante | T-40, T-41 | hecha |
| T-45 | F5 | Completar la página con el control del panel | programador-frontend | relevante | T-42, T-43, T-44 | hecha |
| T-46 | F5 | Instalar el panel y la web con install.sh | programador-python | relevante | T-28, T-36, T-37 | hecha |

## Fichas

### T-01 · Recontar la reorganización sobre la línea base

- **Requisitos:** habilitadora
- **Objetivo:** existe una nota escrita con los recuentos y comprobaciones de la reorganización sobre `f25ee46` (F0-bis, RS-7), de solo lectura, que las tareas T-03 a T-07 usan como lista vigente.
- **Archivos:** modificar `doc/decisiones-arquitectura.md` (añadir una nota «F0-bis · 2026-11-22» al final, sin tocar lo escrito) · no tocar nada más
- **Hecho cuando:**
  - [x] La nota contiene el recuento sobre `f25ee46` (`git ls-tree -r`) de archivos a eliminar (el plan decía 141), a archivar (104) y a conservar, con la diferencia explicada si no coinciden y la lista de rutas vigente de cada grupo (A1 a B3 y C). Entrega dos listas: los 12 `.pyc` que salen del índice en T-03 y los archivos que T-04 elimina con `git rm` (A1 a B3 sin los 4 `.pyc` de `navidad/ficheros navidad/panel/__pycache__/`, que están en B3 y entre los 12, con la cifra recalculada).
  - [x] La nota contiene la salida de `git ls-files "*__pycache__*"` (se esperan 12 `.pyc`); si hay otros, la tarea queda `bloqueada` y se informa al usuario, no se decide.
  - [x] La nota contiene la salida de `git ls-files --eol` de `panel/apagado.sh` y `panel/panel.service`, las líneas actuales de `.gitignore` (10, no 5) y la confirmación de que `.agentes/politica.json` da `escribe: ["**"]` a `programador-python` y `programador-arduino` (condición C1).
  - [x] La nota registra `Image.open(p).mode` de `ficheros/banner1.png` a `banner12.png`; si no hay Pillow en el equipo, lo anota y el registro pasa a T-12.
- **Pruebas:** no aplica: es solo lectura y documentación
- **Verificación:** manual · `git status --porcelain -- doc/decisiones-arquitectura.md` lo muestra modificado; la nota contiene los cuatro apartados
- **Riesgo y autorización:** ninguno de borrado. Órdenes de solo lectura: `git ls-tree`, `git ls-files`, `git ls-files --eol`, `git log`. Si el recuento exige un script de solo lectura, se ejecuta como tal.
- **Notas:** `e23949d` no existe: la línea base es `f25ee46` (RS-6). Los 141 eliminados eran 137 por sha256 idéntico más 4 `.pyc` (grupo C) que tras T-03 ya no se rastrean y no se borran del disco. `doc/decisiones-arquitectura.md` ya está modificado sin confirmar por el usuario: se añade al final de su estado actual. Las listas del plan están en `doc/decisiones-arquitectura.md` (sección «Lista exacta de eliminaciones» y «Nota 2026-11-15»).
- **Ejecución:** 2026-11-23 · Nota «F0-bis · 2026-11-22» al final de doc/decisiones-arquitectura.md (7 apartados). Recuento sobre f25ee46 por sha256: 137 a eliminar (133 con git rm en T-04 + 4 .pyc de B3), C 4, archivar 104, conservar 52; total 301 (288 en ficheros/navidad, cuadra con el plan; la Nota 2026-11-15 olvidaba los 4 banners antiguos). Nuevo: panel/__pycache__ (4 cpython-313) rastreado, por eso 12 .pyc. eol i/lf w/crlf; .gitignore 10 líneas; C1 cumplida. Sin Pillow: modos a T-12 (IHDR orientativo: 11 RGB, banner6 RGBA). PA-2 pasa a T-19, T-26 y T-27 (apartado 7). Verificación: git status --porcelain muestra M doc/decisiones-arquitectura.md; la nota contiene los apartados. Sin commit (T-02).

### T-02 · Registrar los documentos previos en un commit

- **Requisitos:** habilitadora
- **Objetivo:** el árbol queda limpio para la reorganización, con el análisis, la arquitectura y la memoria de decisiones en un commit (el documento de tareas lo confirma el cierre de fase, DT-15).
- **Archivos:** modificar el índice de git con `doc/analisis/`, `doc/arquitectura/` y `doc/decisiones-arquitectura.md` · no tocar `.agentes/`, `tools/` ni código
- **Hecho cuando:**
  - [x] Existe un commit que contiene solo esos tres grupos de archivos (DT-15: `doc/tareas/` no va en este commit).
  - [x] `git status --porcelain -- doc/analisis doc/arquitectura doc/decisiones-arquitectura.md` sale vacío.
- **Pruebas:** no aplica: solo registra documentos
- **Verificación:** manual · `git show --stat HEAD` lista solo archivos de `doc/`; `git status --porcelain -- doc/analisis doc/arquitectura doc/decisiones-arquitectura.md` vacío
- **Riesgo y autorización:** necesita `git add` y `git commit` (siempre preguntan). Sin borrados. No se hace `git add -A`: solo esas rutas.
- **Notas:** el árbol puede tener cambios del usuario en `.agentes/` o `tools/`: no se incluyen (C4 del plan). Regla común DT-15 para todos los commits de tarea: `git add -- <rutas de la tarea>` y comprobaciones acotadas a esas rutas.
- **Ejecución:** 2026-11-23 · Commit 0059118 «T-02: análisis, arquitectura y memoria de decisiones de los arreglos del panel»: 3 archivos (doc/analisis/2026-11-22-panel-raspberry-arreglos.md, doc/arquitectura/2026-11-22-panel-raspberry-arreglos.md, doc/decisiones-arquitectura.md), solo doc/. git status --porcelain de esas rutas vacío. doc/tareas/ fuera del commit (DT-15). Sin push.

### T-03 · Sacar los .pyc del índice y ampliar .gitignore

- **Requisitos:** RF-1
- **Objetivo:** los 12 `.pyc` rastreados salen del índice sin borrarse del disco y git ignora `__pycache__/` y el resto de archivos generados (RN-13).
- **Archivos:** modificar `.gitignore` · sacar del índice con `git rm --cached` los 12 `.pyc` listados en T-01 · no tocar código ni archivos del disco
- **Hecho cuando:**
  - [x] `.gitignore` conserva sus líneas y añade `__pycache__/`, `*.py[cod]`, `*.log`, `*.log.*`, `.idea/`, `desktop.ini` y `Thumbs.db`; no ignora `*.pdn`.
  - [x] `git ls-files "*.pyc"` no devuelve ninguno.
  - [x] Los 12 archivos siguen en el disco.
  - [x] Existe 1 commit con solo esos cambios.
- **Pruebas:** no aplica: configuración y salida del índice, sin comportamiento
- **Verificación:** manual · `git ls-files "*.pyc"` vacío; `git check-ignore -v panel/__pycache__/Panel.cpython-313.pyc` lo muestra ignorado; `git show --stat HEAD` solo muestra `.gitignore` y las 12 bajas del índice; `git status --porcelain -- .gitignore panel navidad` vacío (DT-15)
- **Riesgo y autorización:** `git rm --cached` de 12 archivos: autorizado por el usuario (RN-13, RS-4, 2026-11-22). Necesita `git commit`. Antes de cualquier `git restore`, `git status --porcelain -- .gitignore panel navidad` debe mostrar solo lo de la tarea (C4, DT-15).
- **Notas:** el log `animation_panel.log` de `panel/` sigue rastreado: lo ignorado por `*.log` no deja de rastrearse y T-06 lo mueve a `archivo/`. Los 4 `.pyc` de `navidad/panel/__pycache__/` (grupo C) y los 4 de `navidad/ficheros navidad/panel/__pycache__/` (que también figuran en B3) quedan sin seguimiento y sin borrar: T-04 no los toca con `git rm` y viajan con `navidad/` a `archivo/` en T-07, salvo que el usuario autorice borrarlos del disco.
- **Ejecución:** 2026-11-23 · Commit b7cc635 «T-03: sacar los 12 .pyc del índice y ampliar .gitignore»: .gitignore (+7 líneas, conserva las 10) y 12 .pyc fuera del índice con git rm --cached. Verificación: git ls-files "*.pyc" vacío; git check-ignore -v da .gitignore:11:__pycache__/ para panel/__pycache__/Panel.cpython-313.pyc; *.pdn no ignorado; git status --porcelain -- .gitignore panel navidad vacío; los 12 siguen en disco. git show --stat: 13 archivos (.gitignore + 12 bajas). doc/tareas y doc/pruebas fuera (DT-15). Sin push.

### T-04 · Eliminar los archivos duplicados

- **Requisitos:** RF-2
- **Objetivo:** solo queda una carpeta de imágenes originales: se eliminan los archivos cuyo sha256 es idéntico al de otro que se conserva (RN-11).
- **Archivos:** eliminar con `git rm` los grupos A1 a B3 de la segunda lista de T-01 (sin los `.pyc` que T-03 ya sacó del índice; su sha256 se comprueba igualmente como duplicados) · no tocar los archivos que se conservan ni el grupo C (sus `.pyc` ya no se rastrean y siguen en disco) · `navidad/3/` y `navidad/5/` vacías se quitan con `rmdir`
- **Hecho cuando:**
  - [x] Antes de eliminar cada grupo, un script de solo lectura comprueba el sha256 de cada par eliminado = conservado y aborta ese grupo si alguno no coincide.
  - [x] Todos los archivos de la lista de T-01 están eliminados del índice; el recuento coincide con el de T-01.
  - [x] Cada archivo eliminado tiene un par idéntico por sha256 en el árbol, comprobado con la lista de T-01.
  - [x] Existe 1 commit con solo esas eliminaciones.
- **Pruebas:** no aplica: eliminación de duplicados, sin comportamiento
- **Verificación:** manual · el script de sha256 sale con 0 diferencias; `git show --stat HEAD` solo muestra bajas; `git ls-tree -r HEAD -- ficheros panel` sigue mostrando `ficheros/banner1.png` a `banner12.png` y los 5 `.py` de `panel/`
- **Riesgo y autorización:** borrado de unos 137 archivos (cifra de T-01): la lista del plan ya está autorizada (usuario, 2026-11-14), no otras (RS-4, RN-11). Si algún sha256 no coincide, se aborta ese grupo y no se elimina nada de él. Necesita `git rm`, `rmdir` y `git commit`. Pausar la sincronización de OneDrive entre esta tarea y T-07 (RI-5).
- **Notas:** supera el límite de archivos por ser una sola funcionalidad (limpieza por duplicado): partirla en grupos dejaría commits no reversibles de una vez. El script de solo lectura se guarda en el scratchpad. Rutas con espacios y acentos entre comillas (`ficheros - copia`, `Sin título.png`).
- **Ejecución:** 2026-11-23 · Commit b70b25d «T-04: eliminar los 133 archivos duplicados por sha256»: 133 bajas, ninguna otra cosa (git show --name-status: 0 líneas que no sean D). Script de sha256 de solo lectura por grupo: A1 6, A2 1, A3 6, A4 6, A5 12, A6 38, A7 42, B1 12, B2 1, B3 9, todos con 0 diferencias; los 4 .pyc de B3 son iguales a los del grupo C. git rm --pathspec-from-file, primero en simulación (133). Quedan 156 rastreados en ficheros/navidad/panel (301-12-133); HEAD conserva ficheros/banner1-12.png y los 5 .py de panel/. rmdir navidad/3 navidad/5 (vacías). Desviación de la ficha: el script está en tools/t04_verificar_duplicados.py (y sus rutas en tools/t04_rutas.txt), dentro del repo y sin rastrear, en vez de en el scratchpad, porque el arnés bloquea escribir fuera del repositorio; decisión del usuario 2026-11-23. Se borran al terminar T-07. RI-5 no aplica: la carpeta no está en OneDrive (usuario). Sin push.

### T-05 · Mover el firmware ESP32 a esp32/

- **Requisitos:** RF-4
- **Objetivo:** el firmware ESP32 vive en `esp32/` y compila con los mismos recursos que antes de moverlo (RNF-4).
- **Archivos:** crear `esp32/.gitignore` (plantilla de PlatformIO: `.pio` y las 4 líneas de `.vscode/`) · mover con `git mv` `platformio.ini`, `src`, `data` y `README.md` a `esp32/` · mover `.pio` a `esp32/.pio` · no tocar el contenido de `src/`, `data/` ni `platformio.ini`
- **Hecho cuando:**
  - [x] Antes de mover, `pio run -e esp32dev` en la raíz da SUCCESS y se anota RAM y flash; si no son RAM 48 728 B y flash 890 553 B, se para y se pregunta al usuario.
  - [x] Tras mover, `pio run -d esp32 -e esp32dev` da SUCCESS con RAM 48 728 B (14,9 %) y flash 890 553 B (67,9 %).
  - [x] `git show --stat -M HEAD` solo muestra renombrados al 100 % y `A esp32/.gitignore`.
  - [x] Existe 1 commit con solo esos cambios.
- **Pruebas:** no aplica: movimiento de carpeta sin cambio de código; lo comprueba la compilación
- **Verificación:** compilación · `pio run -e esp32dev` antes y `pio run -d esp32 -e esp32dev` después; RAM y flash iguales
- **Riesgo y autorización:** mueve el firmware (varios archivos, hardware afectado solo si cambia el binario). Órdenes: `mkdir`, `git mv`, `mv .pio esp32/.pio`, `pio run`, `git commit`. Si PlatformIO no acepta `.pio` movida y redescarga las `lib_deps`, es red: se pregunta al usuario. Esta tarea es la parte de compilación de F0-bis (DT-11).
- **Notas:** el firmware no se versiona en esta tanda (RG-15). Vuelta atrás: `git revert <commit>` o los `git mv` inversos, `mv esp32/.pio .pio`.
- **Ejecución:** 2026-11-23 · commit af2050d · antes (raiz): pio run -e esp32dev SUCCESS, RAM 48728 B (14,9 %), flash 890553 B (67,9 %) · despues: pio run -d esp32 -e esp32dev SUCCESS, RAM 48728 B (14,9 %), flash 890553 B (67,9 %), identicos · git show --stat -M HEAD: 6 renombrados al 100 % y A esp32/.gitignore · .pio NO movida (mv no autorizado en el encargo): PlatformIO descargo las lib_deps en esp32/.pio (ArduinoJson 6.21.6, Adafruit NeoPixel 1.15.5, AnimatedGIF 1.4.7); la .pio vieja sigue en la raiz, ignorada por .gitignore · el usuario confirmo (2026-11-23) que la descarga de lib_deps por red estaba autorizada (autorizacion general) · la .pio de la raiz la borra el programador-python con autorizacion del usuario

### T-06 · Mover el panel de la Raspberry a raspberry-panel/

- **Requisitos:** RF-1, RF-4
- **Objetivo:** el código vigente de la Pi y sus imágenes viven en `raspberry-panel/`, sin que cambie ningún archivo de contenido (opción A, DA-2).
- **Archivos:** crear `raspberry-panel/` y `archivo/raspberry-panel/` · mover con `git mv` `panel/animation_panel.log` a `archivo/raspberry-panel/animation_panel.log`, `panel` a `raspberry-panel/panel` y `ficheros` a `raspberry-panel/ficheros` · no tocar el contenido de ningún archivo
- **Hecho cuando:**
  - [x] Existen `raspberry-panel/panel/` con los 5 `.py`, `configuracion.json`, `panel.service` y `apagado.sh`, y `raspberry-panel/ficheros/banner1.png` a `banner12.png`.
  - [x] `git ls-files panel ficheros` no devuelve nada y `animation_panel.log` solo está rastreado en `archivo/raspberry-panel/`.
  - [x] Los 5 `.py` compilan y `import Config, Panel` funciona desde `raspberry-panel/panel`.
  - [x] `git show --stat -M HEAD` solo muestra renombrados al 100 %.
  - [x] Si queda `panel/__pycache__/` en disco, se movió (no se borró) a `raspberry-panel/panel/__pycache__/`.
- **Pruebas:** no aplica: movimiento sin cambio de contenido; lo comprueban la compilación y la importación
- **Verificación:** compilación · `py -3 -m py_compile raspberry-panel/panel/*.py`; en `raspberry-panel/panel`: `py -3 -c "import Config, Panel"` (no se importan los módulos que crean el log); `git show --stat -M HEAD`
- **Riesgo y autorización:** mueve el código vigente (varios módulos). Órdenes: `mkdir -p`, `git mv`, `py -3`, `git commit`. Sin borrados. Si queda un `__pycache__` en disco que no se pueda mover, quitarlo lo autoriza el usuario.
- **Notas:** el log de diciembre de 2025 va a `archivo/` rastreado como evidencia de RF-17 (T-12 lo usa). Vuelta atrás: `git revert <commit>`.
- **Ejecución:** 2026-11-23 · Commit 82b5411 «T-06: mover el panel de la Raspberry a raspberry-panel/»: 57 renombrados al 100 % (git show --stat -M), 0 inserciones y 0 borrados. git mv de panel/animation_panel.log a archivo/raspberry-panel/, de panel a raspberry-panel/panel y de ficheros a raspberry-panel/ficheros. git ls-files panel ficheros vacío; el log solo está rastreado en archivo/raspberry-panel/. py -3 -m py_compile de los 5 .py: compilan; py -3 -c 'import Config, Panel' en raspberry-panel/panel: OK, sin crear log. panel/__pycache__/ (4 .pyc cpython-313, sin rastrear) se movió con la carpeta, no se borró; py_compile añadió .pyc cpython-315, ignorados. Sin push.

### T-07 · Archivar los archivos sin copia

- **Requisitos:** RF-3
- **Objetivo:** lo que no tiene copia (imágenes del juego, `navidad/1/`, iconos, `globos/`, `.pdn`, `banner7-1`, `banner8-1`, banners antiguos, código antiguo y el log) queda en `archivo/` con su contenido intacto (P-10).
- **Archivos:** crear `archivo/banners-antiguos/` · mover con `git mv` `raspberry-panel/ficheros/iconos/banners/old/banner1.png`, `banner7.png`, `banner8.png` y `banner9.png` a `archivo/banners-antiguos/` y `navidad` a `archivo/navidad` · quitar con `rmdir` `navidad/3` y `navidad/5` si siguen · no tocar `raspberry-panel/ficheros/banner*.png`
- **Hecho cuando:**
  - [x] Cada archivo único del inventario de T-01 que existe en la línea base está en `archivo/` con el mismo sha256 que el original.
  - [x] El recuento de `archivo/` coincide con el recalculado en T-01 (el plan esperaba 104).
  - [x] `raspberry-panel/ficheros/` conserva `banner1.png` a `banner12.png` en su primer nivel.
  - [x] `git show --stat -M HEAD` solo muestra renombrados al 100 %.
  - [x] Existe 1 commit con solo esos cambios.
- **Pruebas:** no aplica: movimiento de archivos sin comportamiento
- **Verificación:** manual · script de solo lectura con sha256 de cada archivo único (0 diferencias) y `git ls-tree` de comprobación de blobs; `git show --stat -M HEAD`
- **Riesgo y autorización:** mueve más de 100 archivos y no borra ninguno. Órdenes: `mkdir`, `git mv`, `rmdir`, `git commit`, script de solo lectura. El `archivo/README.md` lo escribe T-32, no esta tarea.
- **Notas:** supera el límite de archivos por ser un solo movimiento de carpeta (`git mv navidad`). Lo que solo existía en `e23949d` (p. ej. `navidad/1.bat`) se da por perdido y no se exige (RS-6). Los `.pyc` del grupo C van con la carpeta, ya sin seguimiento. Cuando esta tarea esté hecha se puede reanudar la sincronización de OneDrive.
- **Ejecución:** 2026-11-23 · Commit f66f0f4 «T-07: archivar en archivo/ los archivos sin copia»: 103 renombrados al 100 % (99 de navidad/ a archivo/navidad/ y banner1, 7, 8 y 9 de raspberry-panel/ficheros/iconos/banners/old/ a archivo/banners-antiguos/), 0 inserciones y 0 borrados. archivo/ tiene 104 rastreados (con el log de T-06), como en T-01. sha256 de contenidos, sin script nuevo: 'git ls-files -z -- <rutas> | xargs -0 sha256sum | cut -c1-64 | sort | sha256sum' da adbb01f7…aa016 antes (navidad, banners/old, archivo) y después (archivo). Contra la línea base (objeción 3 del Cuestionador): 'git diff --find-renames=100% --diff-filter=AMT --name-status f25ee46 HEAD' solo muestra M .gitignore, A doc/analisis/…, A doc/arquitectura/…, M doc/decisiones-arquitectura.md y A esp32/.gitignore; nada bajo archivo/ ni raspberry-panel/. raspberry-panel/ficheros conserva banner1-12.png. navidad/3 y navidad/5 ya no existían (T-04). Los .pyc sin rastrear de navidad viajaron con la carpeta. Sin push. Limpieza del cierre de F1 (autorizada por el usuario el 2026-11-23, objeciones 1 y 2 del Cuestionador): borrados tools/t04_verificar_duplicados.py, tools/t04_rutas.txt, la carpeta vacía raspberry-panel/ficheros/iconos/banners/old/ y la .pio de la raíz (esp32/.pio se conserva); nada estaba rastreado y git status no muestra cambios en archivos rastreados.

### T-08 · Declarar las dependencias de prueba

- **Requisitos:** RF-14
- **Objetivo:** existe `raspberry-panel/requirements-dev.txt` y un venv de Windows con Python 3.11 o superior desde el que `pytest` arranca sin librerías de hardware.
- **Archivos:** crear `raspberry-panel/requirements-dev.txt` · no tocar `raspberry-panel/panel/`
- **Hecho cuando:**
  - [x] El archivo contiene `Pillow>=9.1` y `pytest>=9.2,<10`, sin `rpi_ws281x` ni `adafruit-*`, y un comentario de cabecera con «Python 3.11 o superior».
  - [x] En un venv de Windows con Python 3.11 o superior, `py -3 -m pytest --version` da 9.x.
- **Pruebas:** no aplica: declaración de dependencias
- **Verificación:** manual · `py -3 -m pytest --version` dentro del venv con el archivo instalado
- **Riesgo y autorización:** instalar paquetes es red y siempre se pregunta: lo hace el usuario (`py -3 -m venv` y `pip install -r raspberry-panel/requirements-dev.txt`) o lo autoriza para este encargo.
- **Notas:** Python 3.11 o superior (RNF-8, PA-5 elevado en la arquitectura). `Pillow>=9.1` figura también en `requirements.txt` (T-28): es la excepción aceptada de DA-12 (PQ-2).
- **Ejecución:** 2026-11-26 · Commit e3a94b9 «T-08: declarar las dependencias de prueba del panel (requirements-dev.txt) e ignorar .venv/»: crea raspberry-panel/requirements-dev.txt (Pillow>=9.1, pytest>=9.2,<10, cabecera con «Python 3.11 o superior», sin rpi_ws281x ni adafruit-*) y añade .venv/ al .gitignore raíz. venv en raspberry-panel/.venv (ignorado, comprobado con git check-ignore) creado con py -3 = Python 3.15.2; instalados pytest 9.2.0 y Pillow 13.0.0. Verificación: raspberry-panel/.venv/Scripts/python.exe -m pytest --version da «pytest 9.2.0» (se llamó al intérprete del venv por su ruta; no se comprobó si py -3 con el venv activado elige ese intérprete). raspberry-panel/panel/ sin tocar. Sin subir versión (excepción C2 a F2). Sin push.

### T-09 · Caracterizar la matriz de LEDs y el color

- **Requisitos:** RF-5
- **Objetivo:** hay pruebas que fijan lo que hace hoy `Panel.calculateMatrix` y `colourTuple` (C-1 y C-3), en verde sobre el código sin corregir.
- **Archivos:** crear `raspberry-panel/tests/conftest.py` y `raspberry-panel/tests/test_caracterizacion_*.py` (los escribe el Probador funcional, no el programador) · no tocar `raspberry-panel/panel/`
- **Hecho cuando:**
  - [x] C-1: con 24×18, 2 paneles, `LEFT` y primer LED abajo, la matriz es la esperada, guardada como dato dentro del `test_caracterizacion_*.py` (no se importa código antiguo).
  - [x] C-3: `colourTuple((255, 0, 0))` da `0xFF0000`.
  - [x] Las pruebas pasan sin `neopixel`, `board` ni `rpi_ws281x`.
- **Pruebas:** no aplica: son pruebas de caracterización que pasan desde el primer momento (DT-10); las escribe el Probador funcional (modo pruebas unitarias)
- **Verificación:** unitaria · `py -3 -m pytest raspberry-panel/tests`: todas pasan
- **Riesgo y autorización:** ninguno; no se toca código de producción. Importar `Panel` crea `animation_panel.log` en `raspberry-panel/panel/` hasta T-15 (ignorado por `*.log`).
- **Notas:** `conftest.py` añade `raspberry-panel/panel` a `sys.path` (DA-13). El programador-python solo ejecuta la verificación y marca la tarea. Los datos esperados van dentro de los `test_caracterizacion_*.py`.
- **Ejecución:** 2026-11-27 · Pruebas escritas por el Probador funcional en raspberry-panel/tests/conftest.py y test_caracterizacion_matriz_pintado.py (C-1 con la matriz esperada como dato dentro de la prueba, C-3 colourTuple((255,0,0)) == 0xFF0000); conftest añade raspberry-panel/panel a sys.path y simula la tira con HARDWARE_AVAILABLE, LedStrip y time.sleep. Verificación: raspberry-panel/.venv/Scripts/python.exe -m pytest raspberry-panel/tests da 30 passed en Windows sin neopixel, board ni rpi_ws281x (se llamó al intérprete del venv por su ruta, como en T-08). raspberry-panel/panel/ y las pruebas sin tocar por el programador. Sin subir versión (C2). Sin push.

### T-10 · Caracterizar la generación de frames

- **Requisitos:** RF-5
- **Objetivo:** hay una prueba que fija lo que hace hoy `generateFrames` con una pancarta (C-2), en verde sobre el código sin corregir.
- **Archivos:** crear o ampliar `raspberry-panel/tests/test_caracterizacion_*.py` (lo escribe el Probador funcional) · no tocar `raspberry-panel/panel/`
- **Hecho cuando:**
  - [x] C-2: una imagen de 408×18 con panel de 48 de ancho da 73 frames de 48×18 y 250 ms por frame con `velocidad` 0,25.
  - [x] La imagen se sintetiza en `tmp_path`.
- **Pruebas:** no aplica: caracterización que pasa desde el primer momento (DT-10)
- **Verificación:** unitaria · `py -3 -m pytest raspberry-panel/tests`: todas pasan
- **Riesgo y autorización:** ninguno
- **Notas:** RN-1: 5 px por frame, y se generan frames mientras `x + ancho_recorte ≤ ancho_imagen`.
- **Ejecución:** 2026-11-27 · Prueba escrita por el Probador funcional en raspberry-panel/tests/test_caracterizacion_frames.py: C-2, una imagen sintetizada en tmp_path de 408x18 con panel de 48 de ancho da 73 frames de 48x18 y frame_durations [250]*73 con velocidad 0,25; además fija el número de frames en los límites de RN-1. Verificación: raspberry-panel/.venv/Scripts/python.exe -m pytest raspberry-panel/tests da 30 passed. raspberry-panel/panel/ y las pruebas sin tocar por el programador. Sin push.

### T-11 · Caracterizar el pintado en la tira simulada

- **Requisitos:** RF-5, RF-17
- **Objetivo:** hay una prueba que fija a qué LED llega cada píxel de un frame (C-4), con una tira simulada, en verde sobre el código sin corregir.
- **Archivos:** crear o ampliar `raspberry-panel/tests/test_caracterizacion_*.py` (lo escribe el Probador funcional) · no tocar `raspberry-panel/panel/`
- **Hecho cuando:**
  - [x] C-4: con un frame de 48×18, cada píxel `(x, y)` llega al LED `matriz[y*48+x]` de la tira simulada y el negro puro `(0,0,0)` no se pinta.
  - [x] La tira se simula con `monkeypatch` sobre `HARDWARE_AVAILABLE`, `LedStrip` y `time.sleep` de `AnimationServer`, y el bucle se corta con una excepción tras una vuelta.
- **Pruebas:** no aplica: caracterización que pasa desde el primer momento (DT-10)
- **Verificación:** unitaria · `py -3 -m pytest raspberry-panel/tests`: todas pasan
- **Riesgo y autorización:** ninguno
- **Notas:** el contrato con las pruebas es `HARDWARE_AVAILABLE`, el atributo `LedStrip` (con `fill`, `__setitem__` y `show`) y el uso de `time.sleep` a través del módulo `time` (DA-13).
- **Ejecución:** 2026-11-27 · Pruebas escritas por el Probador funcional en raspberry-panel/tests/test_caracterizacion_matriz_pintado.py (C-4) con la tira simulada de conftest.py (monkeypatch sobre HARDWARE_AVAILABLE, el atributo LedStrip con fill, __setitem__ y show, y time.sleep del módulo de AnimationServer): con un frame de 48x18 cada píxel (x, y) llega al LED matriz[y*48+x], el negro puro (0,0,0) no se pinta, cada frame parte de la tira apagada y las pausas son las duraciones. Desviación respecto a la ficha: startAnimation recorre los frames una vez y vuelve, así que C-4 no necesita cortar el bucle con una excepción; la excepción de corte tras una vuelta se usa en la prueba del bucle de MainClass (T-13). Verificación: raspberry-panel/.venv/Scripts/python.exe -m pytest raspberry-panel/tests da 30 passed. raspberry-panel/panel/ y las pruebas sin tocar por el programador. Sin push.

### T-12 · Fijar las huellas de las doce pancartas

- **Requisitos:** RF-10, RF-17
- **Objetivo:** hay una huella de lo que llega a cada uno de los 864 LED en cada frame de `banner1.png` a `banner12.png`, y sus frames y duraciones coinciden con el log de diciembre de 2025, para detectar cualquier cambio de color o de tiempo.
- **Archivos:** crear o ampliar `raspberry-panel/tests/test_caracterizacion_*.py` (lo escribe el Probador funcional) · no tocar `raspberry-panel/panel/`
- **Hecho cuando:**
  - [x] Para cada banner, la prueba guarda dentro del `test_caracterizacion_*.py` una huella (p. ej. sha256 de la secuencia de valores por LED, con `colourTuple` o 0 si no se pinta) calculada con la tira simulada.
  - [x] El número de frames de cada banner es igual al de las líneas «Generados N frames» del log archivado en `archivo/raspberry-panel/animation_panel.log`, tomando solo las sesiones con ancho total 48 (sin la primera, de 2025-12-06 15:59 a 16:01, que da 77 en `banner1` frente a 73); la duración es `velocidad` × 1000 (de la línea «Imagen : …»). Si una pancarta tiene más de un valor en las sesiones elegidas, se para y se pregunta.
  - [x] El modo de cada banner (`Image.open(p).mode`) queda anotado; un banner que hoy no se puede pintar (paleta) se señala y no cuenta como cambio.
- **Pruebas:** no aplica: caracterización que pasa desde el primer momento (DT-10)
- **Verificación:** unitaria · `py -3 -m pytest raspberry-panel/tests`: todas pasan sobre el código sin corregir; `grep` del log archivado por pancarta en esas sesiones: un solo valor por banner
- **Riesgo y autorización:** ninguno. Si un banner da error de paleta hoy, queda señalado y se informa; no se corrige aquí.
- **Notas:** si T-01 no pudo registrar los modos por falta de Pillow, se registran aquí. Esta huella es la referencia «antes» de RF-10 (T-17).
- **Ejecución:** 2026-11-27 · Prueba escrita por el Probador funcional en raspberry-panel/tests/test_caracterizacion_pancartas.py: para banner1.png a banner12.png, con el panel real 24x18 x 2 (LEFT, BOTTOM) y velocidad 0,25, guarda el modo PIL, el número de frames y el sha256 de lo que llega a los 864 LED en cada frame (colourTuple o 0 si no se pinta, enteros de 32 bits little-endian) con la tira simulada. Modos: todos RGB salvo banner6, que es RGBA (se pinta hoy; su huella puede cambiar en T-17, ya previsto); ninguno en paleta. Frames: 73, 45, 56, 67, 52, 113, 73, 113, 113, 113, 73 y 151, todos a 250 ms. Verificación: pytest da 30 passed; contraste con el log archivado archivo/raspberry-panel/animation_panel.log (awk de solo lectura sobre las sesiones con wp = 48, que excluye la primera, de ancho 24): un solo valor de frames y de velocidad (0.25s) por pancarta, igual al de la prueba. raspberry-panel/panel/ y las pruebas sin tocar por el programador. Sin push.

### T-13 · Caracterizar el modo DEBUG de PC

- **Requisitos:** RF-18
- **Objetivo:** hay una prueba que fija que con `DEBUG` = 1 `startAnimationTest` abre una ventana por frame escalado ×10, en verde sobre el código sin corregir.
- **Archivos:** crear o ampliar `raspberry-panel/tests/test_caracterizacion_*.py` (lo escribe el Probador funcional) · no tocar `raspberry-panel/panel/`
- **Hecho cuando:**
  - [x] Para una imagen conocida, `startAnimationTest` muestra una ventana por frame y la imagen mostrada mide el frame ×10 (con `Image.show` o el equivalente simulado, sin abrir ventanas reales).
  - [x] La prueba pasa en Windows sin librerías de hardware.
- **Pruebas:** no aplica: caracterización que pasa desde el primer momento (DT-10, DT-12)
- **Verificación:** unitaria · `py -3 -m pytest raspberry-panel/tests`: todas pasan
- **Riesgo y autorización:** ninguno. La comprobación visual de la ventana real la hace el usuario en la verificación de F5 (UAT-18).
- **Notas:** va antes de los arreglos porque RF-7, RF-8, RF-10 y la rotación del log tocan código que ese modo usa (RI-9). Al cerrar esta tarea se anota en «Ejecución» el sha256 de los `test_caracterizacion_*.py` (T-09 a T-13) y cada rojo desde T-15 los lista en `--pruebas` (DT-10).
- **Ejecución:** 2026-11-27 · Pruebas escritas por el Probador funcional en raspberry-panel/tests/test_caracterizacion_debug.py: con una pancarta conocida de 108x18 (13 frames), startAnimationTest muestra una ventana por frame y cada imagen mostrada mide el frame x10, con Image.show simulado (sin ventanas reales); además fija que con debug=1 MainClass usa startAnimationTest y no llama a testPanels ni a startAnimation (el bucle se corta con una excepción tras una vuelta). Verificación: raspberry-panel/.venv/Scripts/python.exe -m pytest raspberry-panel/tests da 30 passed en Windows sin librerías de hardware. Huellas congeladas (DT-10), sha256 comprobados con sha256sum tras añadir el Probador la cabecera de auditoría: conftest.py 102dd148cd9f6910f4706aec00c832175182a96192821d41c877e0d97f104496 · test_caracterizacion_debug.py b55412436c2bfa30ef139090b855344a63d2b3928a54919f6d69460ee703ca62 · test_caracterizacion_frames.py 3800b508344fc2498b13056253a19b7eba820c130cb9b628433705a1f3d0b4e5 · test_caracterizacion_matriz_pintado.py 86f762359fa052d8d4da5c2f7d985bd3e496df66cf1172bcc19c33c67a8934a2 · test_caracterizacion_pancartas.py 6a7a12e5bde0fc502715729e81f0c4940bb4ac92b82f2763a89b0b2883b2c064. Cada rojo desde T-15 los lista en --pruebas. raspberry-panel/panel/ y las pruebas sin tocar por el programador. Sin push.

### T-14 · Declarar la versión 1.0.0 del panel

- **Requisitos:** habilitadora
- **Objetivo:** el panel tiene versión SemVer y fecha en los sitios que `tools/version.py` sincroniza, y un CHANGELOG (DA-14).
- **Archivos:** modificar `raspberry-panel/panel/LedMatrixAnimation.py` (añadir `__version__ = "1.0.0"` y `__date__ = "AAAA-MM-DD"`) · crear `raspberry-panel/README.md` (solo título y la línea `**Versión:** 1.0.0 · **Fecha:** AAAA-MM-DD`; T-30 lo completa) · crear `raspberry-panel/CHANGELOG.md` con `## [1.0.0] - AAAA-MM-DD` · no tocar nada más
- **Hecho cuando:**
  - [x] `LedMatrixAnimation.py` define `__version__` y `__date__`, sin usarlas en otro sitio ni registrarlas en el log.
  - [x] `raspberry-panel/README.md` tiene la línea de versión con el formato exacto de DA-14.
  - [x] `CHANGELOG.md` tiene la entrada `## [1.0.0] - AAAA-MM-DD`.
- **Pruebas:** no aplica: constantes de versión sin comportamiento
- **Verificación:** manual · `grep` de la versión y la fecha en los tres sitios (coinciden); `py -3 -m pytest raspberry-panel/tests` sigue en verde
- **Riesgo y autorización:** ninguno. `tools/version.py --check` no forma parte de esta tarea: es requisito previo de la verificación de F6 (ver tabla de fases y «Cambios»).
- **Notas:** la fecha es la del día de la tarea (ISO 8601). Los commits de F1 siguen con la excepción C2; desde esta tarea cada commit sube al menos PATCH y la fecha con `py -3 tools/version.py --write`. El ESP32 queda sin sitio en `version.json` (RG-15).
- **Ejecución:** 2026-11-27 · Añadidos __version__ = "1.0.0" y __date__ = "2026-11-27" en raspberry-panel/panel/LedMatrixAnimation.py (sin usarlas ni registrarlas en el log; se añadió la cabecera de auditoría, estampada con check_cabecera.py --estampar); creados raspberry-panel/README.md (título y línea de versión de DA-14) y raspberry-panel/CHANGELOG.md con ## [1.0.0] - 2026-11-27. Criterios 1 a 3 marcados. Comprobado con grep que versión 1.0.0 y fecha 2026-11-27 coinciden en __version__/__date__, la línea del README y el CHANGELOG. pytest raspberry-panel/tests: 30 passed. Commit e0a8cd6. La comprobación con py -3 tools/version.py --check pasa a la verificación de F6 por el refaseo (bitácora 2026-11-27), así que la tarea queda hecha. Sin push.

### T-15 · Unificar el registro del log

- **Requisitos:** RF-6, RF-13
- **Objetivo:** un solo gestor con rotación escribe `animation_panel.log` y las trazas de los 5 módulos, incluida `Panel`, llegan a él (DA-3).
- **Archivos:** modificar `raspberry-panel/panel/LedMatrixAnimation.py`, `Panel.py`, `Animation.py` y `AnimationServer.py` · no tocar `Config.py` ni `colourTuple` ni la creación del NeoPixel
- **Hecho cuando:**
  - [x] `LedMatrixAnimation.py` define la constante de módulo `LOGGING_CONFIG` con un único `RotatingFileHandler` de clave `archivo` en el logger raíz: `animation_panel.log` junto al código, 26 214 400 B, 5 copias, formato `%(asctime)s - %(name)s - %(levelname)s - %(message)s`, nivel INFO, utf-8 y `disable_existing_loggers: False`; el bloque `__main__` queda en `logging.config.dictConfig(LOGGING_CONFIG)` y `main()`.
  - [x] Los 5 módulos solo hacen `logging.getLogger(__name__)`, sin gestores ni `setLevel`, y no queda `from venv import logger`.
  - [x] Con `LOGGING_CONFIG` aplicada y `filename` en `tmp_path`, crear un `Panel` deja la línea INFO «Total LEDs in panel: 864» con el logger `Panel`.
  - [x] Los gestores de archivo de los loggers del panel son uno solo, sobre `animation_panel.log`.
  - [x] La excepción a la rotación diaria figura con fecha en la entrada del 2026-11-22 de `doc/decisiones-arquitectura.md` («Excepciones a prácticas declaradas») y en RN-7 del análisis; se comprueba con `Grep`, no se reescribe.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-15`; `py -3 -m pytest raspberry-panel/tests` con C-1 a C-4 y las huellas sin tocar
- **Riesgo y autorización:** cambia el registro de varios módulos (relevante); la arquitectura ya está cuestionada. Sin borrados de funcionalidad: se quitan los 3 bloques de configuración duplicados y `from venv import logger`, que es la corrección pedida. Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** `LOGGING_CONFIG`, el gestor `archivo` y su `filename` son contrato con las pruebas (DA-3). Se aceptan las excepciones a `python-logging` (rotación solo por tamaño y valores en el código), decididas por el usuario el 2026-11-22 (PQ-5). Importar un módulo ya no crea el log. Los mensajes de importación de `AnimationServer` (`:28`, `:33`) salen antes de configurar el log: se acepta (RG-2). Supera el límite de archivos por ser un solo arreglo que quita lo mismo de 4 módulos.
- **Ejecución:** 2026-11-27 · LOGGING_CONFIG en LedMatrixAnimation.py (dictConfig en __main__, un RotatingFileHandler archivo en root, 26214400 B, 5 copias, utf-8, INFO); Animation, AnimationServer y Panel solo getLogger(__name__); quitados los 3 bloques duplicados, from venv import logger e imports sin uso (os, RotatingFileHandler). pytest raspberry-panel/tests: 50 en verde (30 de caracterización + 20 de T-15); tdd.py verde registrado sobre el árbol final con las pruebas intactas. Criterio 5 por Grep: decisiones-arquitectura.md:222-224 y RN-7 del análisis. Versión 1.0.1 subida a mano (sin .agentes/version.json) en __version__, README y CHANGELOG. check_cabecera 0 errores. check_documentacion_codigo: 9 errores previos en código heredado fuera de alcance. Cuestionador (verificar): conforme, 2 condiciones aplicadas; acta en decisiones-arquitectura.md. Grafo pendiente para el cierre de F3.

### T-16 · Registrar toda excepción no capturada

- **Requisitos:** RF-19
- **Objetivo:** cualquier excepción no prevista deja su traza en `animation_panel.log` antes de que el proceso termine con código 1 (DA-4).
- **Archivos:** modificar `raspberry-panel/panel/LedMatrixAnimation.py` · no tocar otros módulos
- **Hecho cuando:**
  - [x] Dentro de `main()`, todo el cuerpo va en `try:` / `except Exception: logger.exception(...)` / `raise`.
  - [x] Con `Config` parcheado para fallar (falta de archivo o de clave), `main()` deja una línea ERROR con la traza completa en el log y relanza la excepción (código de salida 1, error por stderr).
  - [x] Con una tira simulada que lanza al pintar, el log tiene ERROR con la traza y la excepción se propaga.
  - [x] `KeyboardInterrupt` y `SystemExit` no generan esa línea.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-16`; `py -3 -m pytest raspberry-panel/tests`
- **Riesgo y autorización:** ninguno de borrado. Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** `startAnimation` y `testPanels` siguen tragándose `KeyboardInterrupt` por dentro: no se toca (RS-2). Con `Restart=always` systemd relanza a los 10 s con cualquier código.
- **Ejecución:** 2026-12-05 · main() de LedMatrixAnimation.py envuelve todo su cuerpo en try / except Exception con logger.exception(...) y raise (DA-4); docstring ampliado. Sin tocar otros módulos. tdd.py verde registrado (doc/pruebas/unitarias/2026-11-22-panel-raspberry-arreglos/T-16.json), pruebas intactas; pytest raspberry-panel/tests: 72 passed. Versión 1.0.2 y fecha 2026-12-05 subidas a mano (sin .agentes/version.json) en __version__/__date__, README y CHANGELOG; coincidencia comprobada. check_cabecera 0 errores (estampada). check_documentacion_codigo: 2 errores previos de código heredado (docstring de módulo y de MainClass), fuera de alcance. Sin push.

### T-17 · Convertir toda imagen a RGB sobre negro

- **Requisitos:** RF-10
- **Objetivo:** toda imagen que sale de `Animation` está en modo RGB, con la transparencia compuesta sobre negro (DA-6, RN-4).
- **Archivos:** modificar `raspberry-panel/panel/Animation.py` (una función privada de normalización, aplicada al empezar `generateFrames` y a cada frame de `loadAnimatedGif`) · no tocar `colourTuple` ni `AnimationServer.py`
- **Hecho cuando:**
  - [x] Un PNG de paleta de 408×18 genera 73 frames en modo RGB y `startAnimation` los pinta sin excepción.
  - [x] Un PNG RGBA con un píxel rojo totalmente transparente deja ese LED apagado.
  - [x] Un GIF de 1 frame en modo paleta genera frames RGB, y un GIF animado con transparencia compone sus frames sobre negro.
  - [x] Las huellas de `banner1.png` a `banner12.png` de T-12 y C-1 a C-4 pasan sin tocarlas; si una huella difiere, se para y se pregunta al usuario antes de seguir (RN-4).
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-17`; `py -3 -m pytest raspberry-panel/tests`
- **Riesgo y autorización:** cambia lo que se ve con transparencias: aceptado por el usuario (PA-3, RN-4). Las huellas de T-12 son la comprobación de que las 12 pancartas no cambian. Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** `Panel.py` y `colourTuple` no se tocan (RN-12). El PNG de paleta de las pruebas se sintetiza en `tmp_path`.
- **Ejecución:** 2026-12-06 · Animation.py añade _toRgbOnBlack (convert RGBA + alpha_composite sobre negro opaco + RGB), aplicada al empezar generateFrames (sobre una copia local, self.imagen intacta) y a cada frame de loadAnimatedGif (DA-6, RN-4). colourTuple, Panel.py y AnimationServer.py sin tocar. tdd.py verde registrado (doc/pruebas/unitarias/2026-11-22-panel-raspberry-arreglos/T-17.json), pruebas intactas; pytest raspberry-panel/tests con el Python del venv: 87 passed, huellas de banner1 a banner12 (T-12, ahora en ficheros/BANNERS/) y C-1 a C-4 sin cambios. Versión 1.0.3 y fecha 2026-12-06 a mano en __version__/__date__, README y CHANGELOG. check_cabecera estampada en los 2 archivos de producto; check_documentacion_codigo: 2 errores heredados (docstring de módulo y loadFile), fuera de alcance. 2026-12-06 · El usuario aceptó expresamente el verde con la huella cambiada (bitácora 2026-12-06, T-17: verde aceptado con la huella cambiada); el Probador estampó la cabecera de tests/test_t17_rgb_sobre_negro.py (check_cabecera --git: 0 errores) y gestor_tareas pasó T-17 a hecha. Sin commit por orden del usuario.

### T-18 · Mostrar un GIF no animado como imagen estática

- **Requisitos:** RF-7
- **Objetivo:** un `.gif` de un solo frame que cabe en el panel se muestra como una imagen estática, `repeticiones` veces (DA-7, RN-9).
- **Archivos:** modificar `raspberry-panel/panel/Animation.py` · no tocar `AnimationServer.py`
- **Hecho cuando:**
  - [x] Un `.gif` de 48×18 o menor y de 1 frame genera 1 frame, con `is_animated` = False y duración `velocidad` × 1000 ms (250 ms).
  - [x] El frame se pinta arriba a la izquierda y se repite `repeticiones` veces, no `repeticiones_gif`.
  - [x] Un GIF animado se reproduce igual que antes, con `repeticiones_gif`.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-18`; `py -3 -m pytest raspberry-panel/tests`
- **Riesgo y autorización:** ninguno de borrado. Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** un GIF no animado se trata como un PNG: la pasa por `generateFrames`, que ya lo normaliza (T-17). Se ve 250 ms × `repeticiones` (confirmado por el usuario, PQ-4; riesgo RG-6). Un GIF no animado mayor que el panel lo cubre T-19.
- **Ejecución:** 2026-12-06 · Animation.loadFile: un .gif no animado va a generateFrames como un PNG (DA-7, RN-9); AnimationServer.py sin tocar. Canal prueba con el Probador (1 ronda): la prueba de pintado arriba a la izquierda esperaba apagado un LED de fondo verde opaco; el Probador la corrigió (GIF con transparente=True). pytest raspberry-panel/tests con el venv: 94 passed. tdd.py verde rechazado: la huella de test_t18_gif_estatico.py cambió desde el rojo. Versión 1.0.4 y fecha 2026-12-06 a mano en __version__, README y CHANGELOG; check_cabecera estampada en los 2 archivos de producto. 2026-12-06 · El usuario aceptó expresamente el verde con la huella cambiada (bitácora 2026-12-06); el Probador estampó la cabecera de tests/test_t18_gif_estatico.py (check_cabecera --git: 0 errores). Criterios marcados. gestor_tareas rechaza «hecha» porque T-18.json no tiene verde (tdd.py verde sigue rechazando la huella). Sin commit por orden del usuario.

### T-19 · Reducir al panel los GIF mayores

- **Requisitos:** RF-8
- **Objetivo:** un GIF, animado o no, mayor que el panel se reduce hasta caber, en la esquina superior izquierda (DA-7, RN-3).
- **Archivos:** modificar `raspberry-panel/panel/Animation.py` (`loadFile` y `loadAnimatedGif`) · no tocar `AnimationServer.py`
- **Hecho cuando:**
  - [x] Con panel de 48×18, un GIF de 100×100 da frames de 18×18, uno de 100×40 da 45×18 y uno de 100×37 da 48×18.
  - [x] Un GIF de 30×10 o de 48×18 no se toca.
  - [x] Todos los frames de un GIF tienen el mismo tamaño final, calculado una vez con el tamaño del GIF (`s = min(ancho_total/w, altura_total/h)`, lados redondeados y limitados a `[1, ancho_total] × [1, altura_total]`), con el filtro `Image.Resampling.NEAREST`.
  - [x] Un GIF animado se procesa frame a frame (normaliza, ajusta y guarda), sin guardar frames a tamaño original, y un GIF no animado mayor se reduce igual.
  - [x] Los PNG no se reducen: siguen RN-1.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-19`; `py -3 -m pytest raspberry-panel/tests`
- **Riesgo y autorización:** cambia lo que se ve con GIF grandes: aceptado por el usuario (PA-1 del análisis). Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** `Image.Resampling` exige Pillow ≥ 9.1 en la Pi. Requisito previo (PA-2, DT-16): antes de empezar, el usuario pasa la salida de `/home/pi/venv/bin/python3 --version` y `/home/pi/venv/bin/python3 -c "import PIL; print(PIL.__version__)"`, que se anota en el apartado 7 de la nota F0-bis de `doc/decisiones-arquitectura.md`; si Python < 3.11 o Pillow < 9.1, la tarea queda `bloqueada` y se pregunta al usuario. NEAREST porque no crea colores que no estén en el GIF. Un GIF no animado reducido sigue por `generateFrames` como un PNG y da 1 frame con `repeticiones`.
- **Ejecución:** 2026-12-06 · Animation.py añade _fitSize (s = min(ancho_total/w, altura_total/h), lados redondeados y limitados a [1, panel]; None si el GIF cabe: nunca agranda), calculado una vez por GIF. loadAnimatedGif reduce cada frame normalizado con Image.Resampling.NEAREST antes de guardarlo; loadFile reduce el GIF no animado mayor (RGB sobre negro + NEAREST) antes de generateFrames. PNG sin tocar (RN-1); AnimationServer.py sin tocar. Requisito previo PA-2 cumplido (Pi: Python 3.13.5, Pillow 12.0.0). tdd.py verde registrado (doc/pruebas/unitarias/2026-11-22-panel-raspberry-arreglos/T-19.json); pytest raspberry-panel/tests con el venv: 113 passed. Versión 1.0.5 y fecha 2026-12-06 a mano en __version__/__date__, README y CHANGELOG; cabeceras de Animation.py (1.0.3) y LedMatrixAnimation.py (1.0.4) estampadas, 0 errores. Pruebas no tocadas. Sin commit por orden del usuario.

### T-20 · Limitar el pintado a los límites del panel

- **Requisitos:** RF-8
- **Objetivo:** `startAnimation` no escribe ningún LED con un píxel fuera del panel (DA-8, RN-8).
- **Archivos:** modificar `raspberry-panel/panel/AnimationServer.py` · no tocar `Animation.py`
- **Hecho cuando:**
  - [x] `startAnimation` recorre solo `0 ≤ x < min(frame.width, ancho_total)` y `0 ≤ y < min(frame.height, altura_total)`, y sustituye a la comprobación `matrix_index < len(panel.matriz)`.
  - [x] Con un frame de 100×100 sintético sobre un panel de 48×18, ningún píxel con `x ≥ 48` o `y ≥ 18` llega a un LED, y el píxel `(47, 0)` sí llega a `matriz[47]`.
  - [x] C-4 pasa sin tocarla.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-20`; `py -3 -m pytest raspberry-panel/tests`
- **Riesgo y autorización:** toca el único punto que escribe LEDs (zona frágil con C-4 hecha en T-11). Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** es la segunda defensa de RF-8: aunque T-19 reduzca los GIF, un frame mayor por otro camino no debe desbordar.
- **Ejecución:** 2026-12-06 · AnimationServer.startAnimation recorre solo 0<=x<min(frame.width, ancho_total) y 0<=y<min(frame.height, altura_total) (DA-8, RN-8) y quita la comprobacion matrix_index < len(panel.matriz); Animation.py sin tocar. tdd.py verde registrado (doc/pruebas/unitarias/2026-11-22-panel-raspberry-arreglos/T-20.json); pytest raspberry-panel/tests con el venv: 118 passed (C-4 incluida, sin tocar). Version 1.0.6 y fecha 2026-12-06 a mano en __version__, README y CHANGELOG; cabeceras de AnimationServer.py (1.0.2) y LedMatrixAnimation.py (1.0.5) estampadas, 0 errores. Pruebas no tocadas. Sin commit por orden del usuario.

### T-21 · Traducir los errores de carga de imágenes

- **Requisitos:** RF-9
- **Objetivo:** un archivo que no se puede cargar lanza `ImageLoadError` con la ruta y la causa original, y un GIF roto se descarta entero (DA-5).
- **Archivos:** modificar `raspberry-panel/panel/Animation.py` (definir `ImageLoadError(Exception)`; `loadFile` cambia su `except:` por `except Exception as err: raise ImageLoadError(f"{ruta}: {type(err).__name__}: {err}") from err`; `loadAnimatedGif` deja de capturar errores) · no tocar `LedMatrixAnimation.py`
- **Hecho cuando:**
  - [x] Un `.png` con contenido corrupto lanza `ImageLoadError` cuyo mensaje es `«<ruta>: <TipoOriginal>: <mensaje>»` y cuyo `__cause__` es la excepción original.
  - [x] Un `.gif` truncado o corrupto lanza `ImageLoadError` y no entrega frames parciales.
  - [x] Un archivo de longitud 0 lanza `ImageLoadError`.
  - [x] Ninguna imagen válida de las de DE-4 a DE-5 (modos `1`, `L`, `LA`, `P`, `P` con transparencia, `RGB` y `RGBA`; GIF de 1 frame y animados, menores, iguales y mayores que el panel) lanza `ImageLoadError`.
  - [x] No queda ningún `except:` sin tipo en `Animation.py`: un `KeyboardInterrupt` lanzado durante la carga sube tal cual, sin convertirse en `ImageLoadError` ni dejar línea ERROR.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-21`; `py -3 -m pytest raspberry-panel/tests`
- **Riesgo y autorización:** cambia el comportamiento de un GIF roto (hoy muestra los frames ya leídos): aceptado por el usuario (PA-2 del análisis y decisión del 2026-11-22). El `except Exception` traductor es una excepción razonada a `python-basico` aceptada el 2026-11-22 (PQ-7). Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** hasta T-22, un archivo roto sigue tumbando el bucle (como hoy, ahora con mejor mensaje). La condición de las imágenes válidas hace visible un fallo de programación de la carga que esta captura escondería (AC-4). El `except:` sin tipo de `loadFile` es el defecto anotado en el cierre de F3 (Ctrl+C durante una carga deja ERROR y para el panel); T-37 depende de que esté quitado (DA-19, RG-25).
- **Ejecución:** 2026-12-06 · Animation.py define ImageLoadError(Exception); loadFile cambia su except: sin tipo por except Exception as err: raise ImageLoadError('<ruta>: <Tipo>: <msg>') from err (PQ-7), asi KeyboardInterrupt sube tal cual sin linea ERROR; loadAnimatedGif deja de capturar errores, un GIF roto se descarta entero (DA-5). LedMatrixAnimation.py solo cambia __version__. tdd.py verde registrado (doc/pruebas/unitarias/2026-11-22-panel-raspberry-arreglos/T-21.json); pytest raspberry-panel/tests con el venv: 152 passed. Version 1.0.7 y fecha 2026-12-06 a mano en __version__, README y CHANGELOG; cabeceras de Animation.py y LedMatrixAnimation.py estampadas, 0 errores. Pruebas no tocadas. Sin commit por orden del usuario.

### T-22 · Omitir los archivos que no cargan

- **Requisitos:** RF-9
- **Objetivo:** el bucle registra la causa de un archivo que no carga y sigue con el siguiente, sin que el servicio caiga (DA-5, RN-5).
- **Archivos:** modificar `raspberry-panel/panel/LedMatrixAnimation.py` (`MainClass.start`) · no tocar `Animation.py`
- **Hecho cuando:**
  - [x] Solo la construcción de `Animation` va dentro de `try … except ImageLoadError`, que llama a `logger.exception` y pasa al siguiente archivo.
  - [x] Dado un `.png` corrupto y un `.gif` truncado entre dos archivos válidos, el log tiene una línea ERROR por cada uno, con la ruta, el tipo y el mensaje originales, y los dos válidos se reproducen.
  - [x] Un fallo de la tira (`startAnimation`) no se captura y llega a `main()`.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-22`; `py -3 -m pytest raspberry-panel/tests`
- **Riesgo y autorización:** ninguno de borrado. Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** «se reproduce» = se carga sin error, con al menos 1 frame, y se entrega a `startAnimation` o `startAnimationTest`, haya hardware o no (RN-5). Un archivo roto deja una traza en cada vuelta (RG-8).
- **Ejecución:** 2026-12-06 · MainClass.start envuelve solo la construccion de Animation en try/except ImageLoadError (import from Animation import Animation, ImageLoadError), con logger.exception de la ruta y continue: el archivo que no carga se omite con su causa (ruta, tipo y mensaje originales) y el bucle sigue (DA-5, RN-5); un fallo de la tira o de programacion no se captura. Animation.py sin tocar. tdd.py verde registrado (doc/pruebas/unitarias/2026-11-22-panel-raspberry-arreglos/T-22.json); pytest raspberry-panel/tests con el venv: 164 passed. Version 1.0.8 y fecha 2026-12-06 a mano en __version__, README y CHANGELOG; cabecera de LedMatrixAnimation.py (1.0.6) estampada, 0 errores. Pruebas no tocadas. Sin commit por orden del usuario.

### T-23 · Esperar cuando una vuelta no reproduce ningún archivo

- **Requisitos:** RF-9
- **Objetivo:** si una vuelta completa no reproduce ningún archivo, se registra 1 ERROR y se espera 10 s antes de repetir, en lugar de girar al 100 % de CPU (RN-5).
- **Archivos:** modificar `raspberry-panel/panel/LedMatrixAnimation.py` (constante con nombre para los 10 s y `time.sleep` a través del módulo `time`) · no tocar otros módulos
- **Hecho cuando:**
  - [x] Con un directorio vacío, inexistente o con todos los archivos rotos, cada vuelta deja 1 ERROR que nombra el directorio y si existe, y llama a `time.sleep` con 10 s.
  - [x] Tras la espera se repite la misma lista de archivos, sin volver a buscar en el directorio.
  - [x] Una vuelta que reproduce al menos un archivo no espera.
  - [x] Un archivo cuyas repeticiones aplicables (`repeticiones` o `repeticiones_gif`) son 0 o menos no cuenta como reproducido: con archivos válidos y ambas a 0, y también a -1, o solo con PNG, `repeticiones` = 0 y `repeticiones_gif` = 3, cada vuelta deja 1 ERROR, que incluye los dos valores, y llama a `time.sleep` con 10 s; con `repeticiones` = 0, `repeticiones_gif` = 3, PNG válidos y además un GIF animado válido, no espera.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-23`; `py -3 -m pytest raspberry-panel/tests`
- **Riesgo y autorización:** ninguno de borrado. Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** los 10 s igualan `RestartSec` de systemd. El Probador dobla `time.sleep` por el módulo `time` (contrato de DA-13). Corrige DEF-2 (PF-17, diferido a F4 por el usuario); para darlo por cerrado, el Probador ajusta además el esperado de PF-17 en el plan, porque esperar 10 s no termina ni pinta en 30 s: con las repeticiones a 0 o menos, `range()` no entrega el archivo a `startAnimation` ni a `startAnimationTest`; no se pide validar la configuración ni cambiar sus valores.
- **Ejecución:** 2026-12-06 · MainClass.start lleva un indicador reproducida por vuelta (True si un archivo cargado tiene repeticiones aplicables > 0); recorre self.ficheros una vez por vuelta sin copiarla ni reasignarla y sin volver a buscar. Si la vuelta no reproduce nada: 1 logger.error sin exc_info con config.directorio (leido solo ahi), exists/does not exist (os.path.isdir) y, si repeticiones o repeticiones_gif <= 0, ambos valores; despues time.sleep(EMPTY_ROUND_WAIT_SECONDS) con import time y la constante 10 a nivel de modulo. tdd.py verde registrado (doc/pruebas/unitarias/2026-11-22-panel-raspberry-arreglos/T-23.json); pytest raspberry-panel/tests con el venv: 174 passed. Version 1.0.9 y fecha 2026-12-06 a mano en __version__, README y CHANGELOG; cabecera de LedMatrixAnimation.py estampada, 0 errores. Pruebas no tocadas. Sin commit por orden del usuario.

### T-24 · Admitir cualquier número de paneles

- **Requisitos:** RF-11
- **Objetivo:** `testPanels` y el contador de LEDs encendidos funcionan con cualquier número de paneles, sin `IndexError` (DA-9, RN-6).
- **Archivos:** modificar `raspberry-panel/panel/AnimationServer.py` · no tocar `Panel.py`
- **Hecho cuando:**
  - [x] Con 3 paneles horizontales × 2 verticales (6 paneles), `testPanels` y `startAnimation` no lanzan `IndexError`.
  - [x] Cada panel se enciende 2 s con el color `colores[n % 4]` (rojo, verde, azul, amarillo, y vuelta a empezar) y su nombre con el mismo índice.
  - [x] El log da los LEDs encendidos de los 6 paneles, y el contador tiene un elemento por panel (`paneles_horizontal × paneles_vertical`).
  - [x] Con 2 paneles, el panel 0 es rojo y el 1 verde, como hoy.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-24`; `py -3 -m pytest raspberry-panel/tests`
- **Riesgo y autorización:** ninguno de borrado. Con 2 paneles, la línea «Frame 0 - LEDs encendidos por panel» lista P0 y P1 en vez de P0 a P3 (cambio de log aceptado, DA-9). Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** SP-3: con más de 4 paneles los colores se repiten cíclicamente. La prueba de 6 paneles es solo automática: la Pi tiene 2 paneles.
- **Ejecución:** 2026-12-06 · AnimationServer.testPanels usa colores[panel_num % len(colores)] y el nombre con el mismo indice (ciclico, SP-3); startAnimation crea leds_por_panel con un elemento por panel (paneles_horizontal x paneles_vertical) y la linea Frame 0 lista P0..Pn-1 con join (con 2 paneles, P0 y P1: cambio de log aceptado, DA-9). Panel.py sin tocar. tdd.py verde registrado (doc/pruebas/unitarias/2026-11-22-panel-raspberry-arreglos/T-24.json); pytest raspberry-panel/tests con el venv: 179 passed. Version 1.0.10 y fecha 2026-12-06 a mano en __version__, README y CHANGELOG; cabeceras de AnimationServer.py y LedMatrixAnimation.py estampadas, 0 errores. Pruebas no tocadas. Sin commit por orden del usuario.

### T-25 · Leer la configuración de la carpeta del código

- **Requisitos:** RF-12, RF-18
- **Objetivo:** el panel lee `configuracion.json` de su propia carpeta, en la Pi y en PC (DA-10), y el modo simulación con `DEBUG` = 0 completa 2 vueltas.
- **Archivos:** modificar `raspberry-panel/panel/Config.py` y `LedMatrixAnimation.py` (solo la ruta que pasa a `Config` y la versión) · versión 1.1.0 (`__version__`, `__date__`, README y CHANGELOG) · no tocar `configuracion.json` ni sus valores (`directorio` sigue siendo `/home/pi/ficheros`)
- **Hecho cuando:**
  - [x] `Config` abre `os.path.join(os.path.dirname(os.path.abspath(__file__)), jsonfile)`; una ruta absoluta en `jsonfile` se usa tal cual; firma y claves no cambian.
  - [x] Si falta el archivo, `FileNotFoundError` nombra la ruta buscada.
  - [x] `Config.config_path()` devuelve la variable de entorno `PANEL_CONFIG` o, sin ella, `configuracion.json`; `main()` crea `Config(config_path())` (DA-17).
  - [x] En Windows, sin librerías de hardware y con un `configuracion.json` local cuyo `directorio` existe, con `DEBUG` = 0 el programa completa 2 vueltas (cada archivo aparece 2 veces con «preparamos imagen» en el log), no escribe en ningún LED y no lanza excepción.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-25`; `py -3 -m pytest raspberry-panel/tests`
- **Riesgo y autorización:** cambia de dónde se lee la configuración; en la Pi pasará a `/home/pi/panel-datos` por `PANEL_CONFIG` (PQ-8, aceptado). Si una prueba de T-15 o T-16 falla, se para y se pregunta. Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** en PC se trabaja sobre una copia de `raspberry-panel/panel/` fuera del repositorio con su propio `configuracion.json`; la prueba lo hace en `tmp_path`. La ventana de `DEBUG` = 1 se comprueba a mano en UAT-18. RS-3: no cambian las rutas `/home/pi/...`.
- **Ejecución:** 2026-12-06 · programador-python · Config.py: ruta relativa en la carpeta del código (os.path.join con dirname(abspath(__file__)); absoluta tal cual; open(ruta,'r') sin encoding), config_path() de módulo (PANEL_CONFIG vacía = no definida) y Config.config_path staticmethod; LedMatrixAnimation.py: from Config import Config, config_path y Config(config_path()). Versión 1.1.0 (DT-19) en __version__, README y CHANGELOG. tdd.py verde registrado; pytest raspberry-panel/tests: 195 passed (T-15 y T-16 incluidas). check_documentacion_codigo Config.py sin errores; LedMatrixAnimation.py conserva 2 errores previos (docstring de módulo y de MainClass), fuera del alcance de la ficha.

### T-26 · Definir las unidades systemd del panel como root

- **Requisitos:** RF-12, RF-15, RF-22, SEG-12
- **Objetivo:** el repositorio define el panel como servicio de `root` y la web como servicio de `panelweb`, los dos con la misma ruta de configuración (DA-16).
- **Archivos:** modificar `raspberry-panel/panel/panel.service` · crear `raspberry-panel/panel/panel-web.service` · no crear ninguna unidad de apagado
- **Hecho cuando:**
  - [x] `panel.service` dice `User=root` y `Environment=PANEL_CONFIG=/home/pi/panel-datos/configuracion.json`.
  - [x] En `panel.service` no cambia nada más (`Type=idle`, `ExecStartPre` de 4 s, `Restart=always`, `RestartSec=10`, `ExecStart`, `WorkingDirectory`).
  - [x] `panel-web.service` define `User=panelweb`, `Group=panelweb`, el mismo `Environment`, `ExecStart=/home/pi/venv/bin/python3 /home/pi/panel/WebServer.py` y `UMask=0002`.
  - [x] `panel-web.service` define además `Restart=always`, `RestartSec=10`, `After=network.target` y `WantedBy=multi-user.target`, sin `NoNewPrivileges`.
- **Pruebas:** no aplica: archivos de configuración sin lógica
- **Verificación:** manual · `git diff --ignore-cr-at-eol -- raspberry-panel/panel/panel.service` y lectura de `panel-web.service` contra los criterios; en la Pi, UAT-20 y `systemctl show panel -p User` = `root` (UAT-17)
- **Riesgo y autorización:** el panel pasa a ejecutarse como `root`, decidido por el usuario (PA-9 del análisis) porque la tira lo exige. Instalar en la Pi lo hace el usuario.
- **Notas:** sustituye a la versión anterior (`User=pi`). `WebServer.py` lo crea T-38. La configuración instalada vive en `panel-datos` (PQ-8).
- **Ejecución:** 2026-12-06 · programador-python · panel.service: User=owner pasa a User=root y se añade Environment=PANEL_CONFIG=/home/pi/panel-datos/configuracion.json; sin otros cambios de directivas (solo comentarios de cabecera en líneas propias). Nuevo panel-web.service: Type=simple, User/Group=panelweb, UMask=0002, mismo Environment, WorkingDirectory=/home/pi/panel, ExecStart del venv con WebServer.py, Restart=always, RestartSec=10, After=network.target, WantedBy=multi-user.target, sin NoNewPrivileges y sin StandardOutput/StandardError (salida al journal). Sin unidad de apagado. CHANGELOG 1.1.0 ampliado; sin cambio de versión (la ficha no lo pide). Cuestionador (cuestionar, 1 ronda): se sostiene con condiciones; obj. 1 aplicada en panel-web y abierta para el usuario en panel.service (StandardOutput/StandardError=inherit mandan la salida a /dev/null, contradice CU-6, UAT-19 y T-30); obj. 2 aplicada; obj. 3 dato para T-42: tiempo límite de reinicio de 30 s o más. Verificación: git diff --ignore-cr-at-eol revisado contra los criterios; en la Pi queda UAT-20 y UAT-17 (usuario). · 2026-12-08 · programador-python · Cerrada la objeción 1 con la decisión del usuario del 2026-12-08 (usar el journal): se quitan de `raspberry-panel/panel/panel.service` las directivas `StandardOutput=inherit` y `StandardError=inherit` —con `inherit` y la unidad arrancada por el PID 1 systemd mandaba la salida a `/dev/null`— y el comentario de cabecera explica qué se decidió y por qué (CU-6, UAT-19). Sin esas directivas la unidad usa el journal por defecto, así que `journalctl -u panel` pasa a enseñar también la salida de error del panel, la traza de una caída. No se toca `panel-web.service` (ya llevaba la salida al journal), ni el logging del código, ni ninguna prueba. Comprobado: `git ls-files --eol -- raspberry-panel/panel/panel.service` sigue dando `i/lf w/lf attr/text eol=lf` y la copia de trabajo tiene 0 bytes CR (T-29); `raspberry-panel/.venv/Scripts/python.exe -m pytest raspberry-panel/tests`: 1426 pasan, 2 skips y 2 fallos de `test_t46_instalador.py` (`test_existe_y_tiene_cabecera_de_bash`, `test_modo_estricto_es_el_primer_comando`) por la copia de trabajo de `install.sh`, que empieza por `gr#!/usr/bin/env bash` (defecto ajeno a este cambio: con la versión del índice, sin esas dos letras, las dos pasan). Documentación: entrada en `raspberry-panel/CHANGELOG.md` (`[Sin publicar]`) y el apartado «Los logs» del README de `raspberry-panel/`. Sin commit ni push (orden vigente).

### T-27 · Crear el servicio de apagado

- **Requisitos:** RF-15
- **Objetivo:** el servicio que ejecuta `apagado.sh` al encender la Pi está en el repositorio (DA-11).
- **Archivos:** crear `raspberry-panel/panel/apagado.service` · no tocar `apagado.sh`
- **Hecho cuando:**
  - [ ] El archivo define `Type=simple`, `User=pi`, `ExecStart=/bin/bash /home/pi/panel/apagado.sh` y `WantedBy=multi-user.target`.
  - [ ] Un comentario dice que el archivo está reconstruido y no copiado de la Pi.
- **Pruebas:** no aplica: archivo de configuración sin lógica
- **Verificación:** manual · lectura del archivo contra los cuatro valores; el usuario lo valida en la Pi (UAT-15, RS-5)
- **Riesgo y autorización:** servicio reconstruido sin el original (RI-4): no se puede probar sin la Pi. Si en la Pi ya existe el servicio original con otro nombre, habría dos apagados (RG-12): lo comprueba el usuario al instalar.
- **Notas:** `apagado.sh` usa `sudo shutdown` y apaga a las 5 h; no se cambia. Con `/bin/bash` explícito no depende del bit de ejecución. Requisito previo (PA-2, DT-16): antes de empezar, el usuario pasa la salida de `systemctl list-unit-files` (buscar un apagado ya existente) y `sudo -l`, que se anota en el apartado 7 de la nota F0-bis; si ya existe un servicio de apagado, la tarea queda `bloqueada` y se pregunta.
- **Ejecución:** —

### T-28 · Declarar las dependencias de ejecución

- **Requisitos:** RF-14
- **Objetivo:** `raspberry-panel/panel/requirements.txt` declara lo que el panel necesita en la Pi (DA-12).
- **Archivos:** crear `raspberry-panel/panel/requirements.txt` · no tocar `requirements-dev.txt`
- **Hecho cuando:**
  - [x] El archivo contiene `Pillow>=9.1`, `adafruit-circuitpython-neopixel`, `adafruit-blinka` y `rpi_ws281x`, sin versiones fijas salvo Pillow.
  - [x] Un comentario de cabecera dice «Python 3.11 o superior».
- **Pruebas:** no aplica: declaración de dependencias
- **Verificación:** manual · lectura del archivo; el usuario instala en un venv nuevo de la Pi y el panel arranca (UAT-14)
- **Riesgo y autorización:** instalar en la Pi lo hace el usuario (red). Las versiones de las librerías de la Pi se comprueban al desplegar (SP-4, RI-8).
- **Notas:** `rpi_ws281x` no se instala en Windows: por eso no figura en `requirements-dev.txt`.
- **Ejecución:** 2026-12-06 · Crea raspberry-panel/panel/requirements.txt con Pillow>=9.1, adafruit-circuitpython-neopixel, adafruit-blinka y rpi_ws281x (sin versiones fijas salvo Pillow) y cabecera con «Python 3.11 o superior». Verificación: lectura del archivo (hecha). Pendiente del usuario: instalar en un venv nuevo de la Pi y comprobar que el panel arranca (UAT-14). requirements-dev.txt sin tocar (su comentario «aún no existe» queda desfasado; no se cambia por la ficha). Sin commit ni versión.

### T-29 · Fijar los finales de línea LF del despliegue

- **Requisitos:** RF-12, RF-15, RF-20
- **Objetivo:** `install.sh`, `panel.service` y `panel-web.service` salen siempre con finales LF, también al copiarlos desde Windows (DA-15).
- **Archivos:** crear `.gitattributes` en la raíz con `*.sh text eol=lf` y `*.service text eol=lf` · renormalizar con `git add --renormalize` `raspberry-panel/install.sh`, `panel/panel.service` y `panel/panel-web.service` · no tocar su contenido
- **Hecho cuando:**
  - [x] `.gitattributes` contiene esas dos líneas.
  - [x] `git ls-files --eol` da `i/lf` y `attr/text eol=lf` en los tres archivos, y la copia de trabajo queda en `w/lf`.
  - [x] `git diff --ignore-cr-at-eol` no muestra cambios de contenido en esos archivos.
- **Pruebas:** no aplica: configuración de git sin comportamiento
- **Verificación:** manual · `git ls-files --eol -- raspberry-panel/install.sh raspberry-panel/panel/panel.service raspberry-panel/panel/panel-web.service`; `git diff --ignore-cr-at-eol --stat`
- **Riesgo y autorización:** `git add --renormalize` puede cambiar bytes: el diff parece un cambio de contenido y no lo es (RG-16). Órdenes: `git add`, `git ls-files`.
- **Notas:** `apagado.sh` ya no existe (T-36). Si la copia de trabajo sigue en `w/crlf` tras renormalizar, se vuelve a sacar el archivo del índice a disco, previa autorización.
- **Ejecución:** 2026-12-08 · programador-python · criterios 1, 2 y 3 cerrados por orden del Orquestador (sin commits). git add --renormalize y git add de los tres al índice (install.sh y panel-web.service estaban sin rastrear); sin tocar su contenido. Además .gitattributes (criterio 1) también estaba sin rastrear: se añade al índice (i/lf w/lf) para que el atributo aplique en un clon. git ls-files --eol de los tres: i/lf w/lf attr/text eol=lf. git diff --ignore-cr-at-eol --stat: sin salida (los tres iguales al índice, sin cambios de contenido). git diff --cached --ignore-cr-at-eol: install.sh +263 y panel-web.service +25 (altas nuevas) y panel.service 7+/1- (User=owner pasa a root, Environment=PANEL_CONFIG y comentarios de cabecera, de T-26), no de finales de línea. Copias de trabajo con 0 CR (todo LF). En esta máquina core.autocrlf está activo (aviso de git al añadir .gitattributes); lo neutraliza el eol=lf de los .sh/.service. Sin commit ni push.

### T-30 · Escribir el README de despliegue de raspberry-panel

- **Requisitos:** RF-12, RF-14, RF-15, RF-20, SEG-12
- **Objetivo:** el README de `raspberry-panel/` permite instalar, actualizar y usar el panel en una Pi solo con el repositorio.
- **Archivos:** modificar `raspberry-panel/README.md` (creado en T-14, conserva su línea de versión) · no tocar el código
- **Hecho cuando:**
  - [x] Describe copiar o clonar el repositorio y ejecutar `bash install.sh` como `pi`, comprobar antes Python 3.11 o superior, qué conserva una actualización (RN-17) y que hay que volver a entrar por SSH para editar lo que escriba la web.
  - [x] Dice con qué permiso apaga cada proceso (el panel, como root; la web, con la regla de sudo de `panelweb`), qué carpetas y dueños deja el instalador (DA-17) y que no hay servicio de apagado.
  - [x] Explica `horas_apagado`, que reiniciar con el plazo vencido apaga la Pi, la página en `http://<IP>:8080` sin contraseña y que no se abre el puerto en el router.
  - [x] Explica consultar `journalctl -u panel`, `animation_panel.log` y `web.log`, trabajar en PC sobre una copia de `panel/` fuera del repositorio con su `configuracion.json`, y lanzar las pruebas con `requirements-dev.txt`.
  - [x] Recomienda guardar `pip freeze` del venv de la Pi como registro, sin fijar nada.
- **Pruebas:** no aplica: documentación
- **Verificación:** manual · lectura contra los cinco apartados; las rutas que cita existen (UAT-15)
- **Riesgo y autorización:** ninguno
- **Notas:** avisar de que `pi` no debe conservar la contraseña por defecto con SSH activado (bitácora 2026-12-05).
- **Ejecución:** 2026-12-08 · programador-python · Reescrito raspberry-panel/README.md sin tocar el código. Cubre los cinco apartados de la ficha: (1) copiar o clonar el repositorio y ejecutar bash install.sh como pi y sin sudo, comprobar antes Python 3.11 o superior, qué conserva una actualización (RN-17) y volver a entrar por SSH (grupo panelweb para editar lo que escribe la web); (2) con qué permiso apaga cada proceso (el panel, como root, con /usr/sbin/shutdown -h now; la web, como panelweb, con sudo -n y la regla única de /etc/sudoers.d/panel-web), las carpetas y dueños de DA-17 (/home/pi/panel 0755, /home/pi/panel-datos y /home/pi/ficheros pi:panelweb 2775, /home/pi/venv) y que no hay servicio de apagado; (3) horas_apagado (0,25 a 24 h; 0 o ausente dan 5; cuenta desde el encendido), que reiniciar con el plazo vencido apaga la Pi, la página en http://<IP>:8080 sin contraseña y que no se abre el puerto en el router; (4) consultar journalctl -u panel y -u panel-web, animation_panel.log y web.log, trabajar en PC sobre una copia de panel/ fuera del repositorio con su configuracion.json, y las pruebas con requirements-dev.txt; (5) guardar pip freeze del venv de la Pi como registro, sin fijar nada. Añade el aviso de cambiar la contraseña por defecto de pi con SSH activo (bitácora 2026-12-05). Conserva su línea de versión (1.12.0 · 2026-12-06): solo cambia documentación y no hay commit. Verificación manual: las rutas que cita existen; los cinco apartados leídos contra los criterios; sin unidades de apagado en raspberry-panel/. check_documentacion_codigo: 3 errores previos de Panel.py (código heredado, fuera de alcance); check_cabecera --git: sin archivos de código que revisar. Discrepancia para el Orquestador: panel.service lleva StandardOutput=inherit y StandardError=inherit (objeción 1 de T-26, abierta al usuario); el panel escribe solo en animation_panel.log, así que journalctl -u panel enseña los mensajes de systemd, no las trazas de Python. Resuelta el 2026-12-08: el programador de T-26 quitó esas dos directivas y la unidad usa ya el journal por defecto (ver «Ejecución» de T-26).

### T-31 · Escribir el README de la raíz

- **Requisitos:** RF-16
- **Objetivo:** el `README.md` de la raíz describe el repositorio reorganizado con sus dos productos.
- **Archivos:** crear o sustituir `README.md` de la raíz · no tocar `LICENSE`
- **Hecho cuando:**
  - [ ] Describe los dos productos (`esp32/` y `raspberry-panel/`), la estructura del repositorio y `archivo/` con su regla.
  - [ ] Da la orden `pio run -d esp32` y remite al README de `raspberry-panel/` para desplegar la Pi.
  - [ ] Enlaza a `doc/diseno/` y menciona que `LICENSE` es GPL v3 y el README del ESP32 decía MIT (solo se documenta).
  - [ ] Todos los enlaces relativos existen.
- **Pruebas:** no aplica: documentación
- **Verificación:** manual · se abre cada enlace relativo del README
- **Riesgo y autorización:** ninguno
- **Notas:** el README raíz anterior se sustituye; lo que dijera del ESP32 está en `esp32/README.md` (T-34). El README no es una segunda memoria de decisiones: enlaza a `doc/decisiones-arquitectura.md`.
- **Ejecución:** —

### T-32 · Escribir el README de archivo

- **Requisitos:** RF-3, RF-16
- **Objetivo:** `archivo/README.md` dice qué hay en `archivo/`, su regla y cómo recuperarlo.
- **Archivos:** crear `archivo/README.md` · no tocar el resto de `archivo/`
- **Hecho cuando:**
  - [ ] Dice el origen (`navidad/`, banners antiguos y el log de diciembre de 2025) y la regla («lo único que no tenía copia; no se borra sin decisión del usuario»).
  - [ ] Dice cómo recuperarlo con `git show <commit>:<ruta>` usando la línea base `f25ee46`, y que lo que solo existía en `e23949d` se da por perdido.
  - [ ] Sus rutas existen.
- **Pruebas:** no aplica: documentación
- **Verificación:** manual · se abren las rutas que cita
- **Riesgo y autorización:** ninguno
- **Notas:** decidir si las imágenes de `archivo/` se borran queda para más adelante, del usuario.
- **Ejecución:** —

### T-33 · Actualizar el documento de diseño del panel

- **Requisitos:** RF-16
- **Objetivo:** `doc/diseno/panel-raspberry.md` y `doc/diseno/indice.md` reflejan las rutas nuevas y los defectos arreglados como resueltos.
- **Archivos:** modificar `doc/diseno/panel-raspberry.md` y `doc/diseno/indice.md`, que escribe el `ingeniero-inverso` por encargo del Orquestador (DT-14; programador-python no puede escribir ahí y solo verifica rutas y enlaces y marca la tarea) · no tocar el resto de `doc/`
- **Hecho cuando:**
  - [ ] Las rutas `panel/` y `ficheros/` pasan a `raspberry-panel/panel/` y `raspberry-panel/ficheros/`, y sus enlaces existen.
  - [ ] Z-1, Z-2, Z-3, Z-4, Z-5, Z-7, Z-8, Z-9, Z-11 y Z-12 figuran como resueltos, con la tarea que los arregló; Z-6, Z-10 y Z-13 siguen abiertos.
  - [ ] Las pruebas de caracterización C-1 a C-4 figuran como `hecha`.
- **Pruebas:** no aplica: documentación
- **Verificación:** manual · se abren las rutas y se compara cada Z-n con su tarea
- **Riesgo y autorización:** ninguno
- **Notas:** la ruta de salida del log de `Panel`, `LOGGING_CONFIG` y los demás cambios de comportamiento (transparencia, GIF reducido, GIF roto descartado) se describen como el nuevo estado. También la ampliación: `Shutdown.py`, la parada limpia, la web, `install.sh` y la retirada de `apagado.sh`; y las referencias de línea pendientes del cierre de F3.
- **Ejecución:** —

### T-34 · Ajustar el README del ESP32 a su carpeta

- **Requisitos:** RF-16
- **Objetivo:** `esp32/README.md` queda desenvuelto del bloque de código y con sus órdenes ajustadas a `esp32/`, sin cambiar su contenido técnico.
- **Archivos:** modificar `esp32/README.md` · no tocar `esp32/src`, `data` ni `platformio.ini`
- **Hecho cuando:**
  - [ ] El README ya no está envuelto en un bloque de código.
  - [ ] Sus órdenes usan `esp32/` (`pio run -d esp32 -e esp32dev`) y sus enlaces relativos existen.
  - [ ] El contenido técnico (pines, versión, funciones) no cambia.
- **Pruebas:** no aplica: documentación
- **Verificación:** manual · `git diff -- esp32/README.md` muestra solo el desenvuelto y las rutas
- **Riesgo y autorización:** ninguno
- **Notas:** al abrir la raíz, PlatformIO IDE deja de ver el proyecto: abrir `esp32/` o usar `pio run -d esp32`; el README lo dice. El firmware no se versiona en esta tanda. Su commit va con la documentación de T-31 a T-33 o sigue C2 (DT-13), y no sube la versión del panel.
- **Ejecución:** —

### T-35 · Apagar la Pi al vencer el plazo configurado

- **Requisitos:** RF-21
- **Objetivo:** el panel programa al arrancar el apagado de la Pi, contado desde su encendido, y la apaga al vencer (DA-18).
- **Archivos:** crear `raspberry-panel/panel/Shutdown.py` · modificar `LedMatrixAnimation.py`, `Config.py` y `configuracion.json` (añadir `"horas_apagado": 5`) · versión (`LedMatrixAnimation.py`, README y CHANGELOG)
- **Hecho cuando:**
  - [x] `deadline_hours` da el valor de 0,25 a 24; 0 o ausente da 5; fuera de rango, negativo, `NaN`, infinito, booleano o texto da 5 y una línea WARNING (RN-15, DE-9).
  - [x] `schedule` deja siempre una línea INFO con el plazo y, si lo puede leer, el tiempo que falta; en simulación o con `DEBUG` = 1 añade WARNING «apagado desactivado» y no ordena nada.
  - [x] Activo: con el plazo vencido (o en el límite exacto) ordena el apagado en el acto; si no, usa un `threading.Timer` demonio con lo que falta desde el encendido; si no puede leer el tiempo en marcha, ERROR y no programa.
  - [x] Al vencer: INFO con el tiempo en marcha en segundos y `SHUTDOWN_COMMAND` = `["/usr/sbin/shutdown", "-h", "now"]` sin `sudo`; si falla, ERROR con la causa, sin reintento y el panel sigue.
  - [x] `main()` llama a `schedule` justo después de leer la configuración y antes de crear `MainClass`: con la tira que falla al crearse y el plazo vencido, la orden se pide igualmente.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-35`; `py -3 -m pytest raspberry-panel/tests` (UAT-22; UAT-21 en la Pi)
- **Riesgo y autorización:** cambia el comportamiento: la Pi se apaga sola. Las pruebas sustituyen `uptime_seconds`, `subprocess.run` y `threading.Timer`: nunca ejecutan `shutdown`. Toca `main()`: el `try` de DA-4 no cambia; si falla una prueba de T-15 o T-16, se para y se pregunta.
- **Notas:** nombres de contrato: `SHUTDOWN_COMMAND`, `uptime_seconds()` (primer campo de `/proc/uptime`), `deadline_hours(valor)`, `schedule(horas, activo)`; `activo` = `AnimationServer.HARDWARE_AVAILABLE` y `DEBUG` == 0.
- **Ejecución:** 2026-12-06 · programador-python · Shutdown.py nuevo (SHUTDOWN_COMMAND, uptime_seconds, deadline_hours, schedule; Timer demonio; fallos de la orden y de /proc/uptime con ERROR sin propagar); Config.horas_apagado (None si falta); configuracion.json con horas_apagado 5; main() llama a Shutdown.schedule tras Config y antes de MainClass dentro del try de DA-4, activo = AnimationServer.HARDWARE_AVAILABLE y DEBUG 0. Versión 1.2.0 (LedMatrixAnimation, README, CHANGELOG). tdd.py verde registrado; pytest raspberry-panel/tests: 318 passed (T-15, T-16 y T-25 incluidas). check_cabecera: 0 errores. check_documentacion_codigo: 0 errores en Shutdown.py y Config.py; quedan 9 errores previos ajenos (Animation, AnimationServer, Panel, docstring de módulo y MainClass de LedMatrixAnimation). UAT-21 en la Pi pendiente.

### T-36 · Eliminar el script apagado.sh sustituido

- **Requisitos:** RF-15
- **Objetivo:** el repositorio deja de tener un segundo mecanismo de apagado.
- **Archivos:** eliminar `raspberry-panel/panel/apagado.sh` · no tocar el resto
- **Hecho cuando:**
  - [x] `git ls-files raspberry-panel/panel/apagado.sh` no devuelve nada y el archivo no está en disco.
  - [x] `git ls-files` no lista ninguna unidad de apagado.
  - [x] Ningún archivo de `raspberry-panel/panel/` cita `apagado.sh`.
- **Pruebas:** no aplica: eliminación de un script ya sustituido por T-35
- **Verificación:** manual · `git ls-files raspberry-panel` y `Grep` de `apagado.sh` en `raspberry-panel/panel/`
- **Riesgo y autorización:** borrado autorizado por el usuario (PA-11 del análisis y encargo del 2026-12-05). Órdenes: `git rm`, `git commit` (el arnés las pregunta).
- **Notas:** va después de T-35 para no dejar la Pi sin apagado. Los casos del plan de pruebas que exigen `apagado.sh` (PF-31 y el de F1 que lo lista como rastreado) los ajusta el Probador funcional antes de la regresión.
- **Ejecución:** 2026-12-06 · programador-python · git rm raspberry-panel/panel/apagado.sh (borrado preparado en el índice, sin commit). Shutdown.py 1.0.1: el docstring ya no cita apagado.sh (criterio 3). Verificado: git ls-files raspberry-panel/panel sin apagado.sh ni archivo en disco; git ls-files sin unidades de apagado; Grep de apagado.sh en raspberry-panel/ sin resultados. Quedan citas en doc/ y pruebas/funcionales/ (plan PF-31, run.py, análisis, arquitectura, diseño, manual, informes) para el Probador y el Documentador. Sin pruebas (no aplica).

### T-37 · Dejar la tira apagada al recibir SIGTERM

- **Requisitos:** RF-21
- **Objetivo:** al parar, reiniciar o apagar, el panel pone los LED a 0 y termina con código 0 sin ERROR (DA-19, RN-21).
- **Archivos:** modificar `raspberry-panel/panel/LedMatrixAnimation.py` (y `AnimationServer.py` solo si hace falta una función para apagar la tira) · no tocar las capturas de `KeyboardInterrupt` y `SystemExit`
- **Hecho cuando:**
  - [x] Existe `PanelStop`, que deriva de `BaseException`, y un manejador de SIGTERM que la lanza, instalado tras crear `MainClass`.
  - [x] Al llamar al manejador durante `startAnimation` o `testPanels` con tira simulada, todos los LED quedan a 0, se envía (`show`) y `main()` termina sin excepción.
  - [x] El log tiene una línea INFO de la parada y ninguna ERROR; en simulación solo la línea.
  - [x] Un `PanelStop` lanzado durante la carga de una imagen no se convierte en `ImageLoadError`.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-37`; `py -3 -m pytest raspberry-panel/tests` (UAT-22; UAT-28 en la Pi)
- **Riesgo y autorización:** cambia cómo termina el proceso. Órdenes: `py -3 -m pytest`, `py -3 tools/tdd.py`.
- **Notas:** depende de T-21 (RG-25). Las pruebas llaman al manejador directamente; en Windows no se envía la señal.
- **Ejecución:** 2026-12-06 · programador-python · LedMatrixAnimation.py 1.0.9: PanelStop(BaseException); _handle_sigterm pasa SIGTERM a SIG_IGN (P-2) y lanza PanelStop; main() lo instala con signal.signal tras crear MainClass y usa un try interior que recoge PanelStop, deja 1 INFO y apaga la tira (fill 0 + show; nada en simulación); un fallo al apagar llega al except de DA-4 (P-1). AnimationServer.py y Animation.py sin cambios (la carga ya solo captura Exception tras T-21). Producto 1.3.0 (README, CHANGELOG, __version__). Verde: tools/tdd.py verde T-37 registrado; pytest raspberry-panel/tests 332 passed. check_documentacion_codigo: 2 errores previos (docstring del módulo y de MainClass), no tocados por alcance. UAT-28 en la Pi pendiente.

### T-38 · Servir la web local con su borde de seguridad

- **Requisitos:** RF-22, SEG-1, SEG-2, SEG-3, SEG-4, SEG-5, SEG-7, SEG-8, SEG-10, SEG-11
- **Objetivo:** `python3 WebServer.py` escucha en el puerto 8080 (IPv4) y filtra toda petición antes de enrutarla (DA-20).
- **Archivos:** crear `raspberry-panel/panel/WebServer.py` · no tocar los módulos del panel
- **Hecho cuando:**
  - [x] Una IP fuera de loopback y de las redes privadas o de enlace local, o un `Host` que no sea la IP local, el nombre o `<nombre>.local`, recibe 403; un cliente local entra sin identificarse.
  - [x] Un método distinto de GET sin `X-CSRF-Token` correcto o con otro `Origin` recibe 403 sin efecto.
  - [x] Sin `Content-Length` da 411, más de 6 MB da 413 sin leer el cuerpo y una ruta desconocida o con `../` da 404; `/`, `/app.js` y `/estilo.css` salen de un diccionario fijo de `web/`, y uno que falte en disco da 404.
  - [x] Toda respuesta, también las 400, 414 y 501 de `http.server`, lleva la CSP, `nosniff` y `no-store`; un error interno da 500 genérico sin traza ni rutas.
  - [x] `web.log` (en la carpeta de `config_path()`) recibe cada rechazo y cada traza, con valores externos en `%r`, y su formato, nivel y rotación coinciden con `LOGGING_CONFIG`; nada va a `animation_panel.log`; sin `PANEL_CONFIG`, `web.log` va junto a `WebServer.py` sea cual sea la carpeta de trabajo, y la web arranca aunque la configuración no se pueda leer.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-38`; `py -3 -m pytest raspberry-panel/tests` (UAT-23)
- **Riesgo y autorización:** abre un puerto sin contraseña, aceptado por el usuario (SEG-3, PQ-10). Las pruebas solo escuchan en loopback.
- **Notas:** `ThreadingHTTPServer`, `daemon_threads`, tiempo límite por conexión, testigo `secrets.token_urlsafe(32)` con `hmac.compare_digest`; el orden de las comprobaciones es el de DA-20. Sin dependencias nuevas. Supera el límite de líneas: el borde no se verifica por trozos. Los archivos de `web/` los crea T-44; las pruebas de estáticos usan una copia de `panel/` en `tmp_path`.
- **Ejecución:** 2026-12-06 · creado raspberry-panel/panel/WebServer.py (stdlib); versión 1.4.0 en LedMatrixAnimation.py, README y CHANGELOG · verde de tdd.py registrado (155 de T-38; 487 en raspberry-panel/tests) · check_documentacion_codigo y check_cabecera sin errores · Contrato con las pruebas (no se pudo poner en «Notas»: el programador solo escribe este campo): WEB_HOST='0.0.0.0', WEB_PORT=8080, make_server(direccion=(WEB_HOST, WEB_PORT)) devuelve el ThreadingHTTPServer sin arrancar con atributo csrf_token, build_logging_config(), setup_logging(), web_log_path(), main() llama a make_server en posición; IP desde client_address[0]; hmac.compare_digest por módulo; estáticos de web/ junto a WebServer.py · Criterios por defecto (revisión de pruebas): DELETE sin Content-Length con cuerpo vacío; Transfer-Encoding da 411; Host localhost da 403; Host con o sin :8080; HEAD/PATCH/TRACE/OPTIONS dan 501 de http.server; Content-Type fijos con charset=utf-8; ruta comparada cruda, sin la consulta ni decodificar · Decisiones libres: 10 s por conexión, cola de 64, cierre diferido de 1 s y 256 KiB, protocolo HTTP/1.0 (una petición por conexión), default_request_version HTTP/1.0 · Sin web/ en el repositorio: lo crea T-44

### T-39 · Gestionar las imágenes guardadas desde la API

- **Requisitos:** RF-24, SEG-1, SEG-4, SEG-8
- **Objetivo:** la API lista, entrega y borra las imágenes de `directorio` y nada fuera de ellas (DA-22).
- **Archivos:** crear `raspberry-panel/panel/WebActions.py` · modificar `WebServer.py`
- **Hecho cuando:**
  - [x] `GET /api/imagenes` da `{nombre, bytes}` de cada `.png` y `.gif`, sin los que empiezan por punto.
  - [x] `GET /api/imagenes/<nombre>` entrega el archivo solo como `image/png` o `image/gif`.
  - [x] `DELETE /api/imagenes/<nombre>` borra solo ese archivo, deja una línea en `web.log` con la IP y responde 200; si no existe, 404.
  - [x] Un nombre que incumple RN-18 (tras decodificar la URL), un enlace simbólico o `../configuracion.json` se rechazan sin leer ni borrar.
  - [x] La carpeta de imágenes es el `directorio` de la configuración; si esta no se puede leer, o su `directorio` es relativo, se usa `DEFAULT_IMAGE_DIR` = `/home/pi/ficheros` y cada uso deja un WARNING en `web.log`; carpeta inexistente o sin permiso, 503 con el motivo en las cuatro rutas de `/api/imagenes`; una prueba comprueba que `DEFAULT_IMAGE_DIR` coincide con el `directorio` de `raspberry-panel/panel/configuracion.json` (RG-30).
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-39`; `py -3 -m pytest raspberry-panel/tests` (UAT-25)
- **Riesgo y autorización:** borra imágenes del usuario a petición suya; las pruebas solo en `tmp_path`.
- **Notas:** funciones de `WebActions` sin HTTP. El borrado va bajo el `threading.Lock` único del módulo; las lecturas toleran que el archivo desaparezca. RN-18, nombre: 1 a 100 caracteres de `A-Z a-z 0-9 _ - .` y espacio, sin empezar por punto.
- **Ejecución:** 2026-12-06 · Creado raspberry-panel/panel/WebActions.py (1.0.0); modificados WebServer.py (1.1.0), LedMatrixAnimation.py (__version__ 1.5.0, cabecera 1.0.11), README.md y CHANGELOG.md (1.5.0). Verificación: tools/tdd.py verde T-39 registrado (mismas pruebas del rojo, intactas); py -3 -m pytest raspberry-panel/tests: 676 passed, 1 skipped (enlace simbólico no disponible en Windows); check_cabecera y check_documentacion_codigo sin errores ni avisos. Decisión (objeción 1, opción b, autorizada por el Orquestador): el 404 de una imagen que no existe no es un rechazo del borde y se registra a INFO; el 400 por nombre no válido, a WARNING; el 503 de la carpeta, a ERROR con su ruta; el WARNING de DEFAULT_IMAGE_DIR sale en cada operación. Contrato de nombres: WebActions.DEFAULT_IMAGE_DIR (literal de módulo, leído en cada llamada), WebActions._lock (único threading.Lock del módulo; T-40 y T-41 deben reutilizarlo), WebActions.ActionError(status, message, detail), valid_image_name(name), image_dir(), list_images(), read_image(name) -> (bytes, tipo), delete_image(name, client_ip); en WebServer, IMAGES_ROUTE, IMAGE_ROUTE_PREFIX, _run_action y _delete_image; el nombre es todo lo que sigue a /api/imagenes/, decodificado una vez con unquote. La configuración se lee con json.load (no con Config, que exige las demás claves); un OSError al leerla, también PermissionError, da DEFAULT_IMAGE_DIR. Sin desviaciones de la ficha. Notas solo para Windows (en la Pi no ocurren): Windows no deja borrar un archivo abierto (daría 503) y con Python 3.13 o posterior os.path.isabs('/home/pi/ficheros') es False. .agentes/version.json no existe: la versión se subió a mano, como pidió el encargo.

### T-40 · Subir imágenes validadas desde la API

- **Requisitos:** RF-23, SEG-8, SEG-9, SEG-11
- **Objetivo:** `POST /api/imagenes?nombre=…` publica una imagen solo si cumple RN-18, sin dejar nunca un archivo a medias (DA-22).
- **Archivos:** modificar `raspberry-panel/panel/WebActions.py` y `WebServer.py` · no tocar `Animation.py`
- **Hecho cuando:**
  - [x] Un PNG o GIF válido queda en `directorio` (extensión en minúsculas, modo 0664, publicado con `os.link`), responde 201 y deja línea en `web.log`.
  - [x] Nombre no válido, tipo o extensión falsos o contenido corrupto da 400 con el motivo; nombre existente, 409; más de 5 242 880 B, rechazo; sin 100 MB libres tras guardar, 507; carpeta de imágenes inexistente o sin permiso, 503 (la misma resolución de carpeta y `DEFAULT_IMAGE_DIR` de T-39, también para purgar los `.subida-*`): en ningún caso se crea ni cambia un archivo.
  - [x] Se aplican los límites exactos de RN-18 (PNG 10 000 × 1 000; GIF 25 000 000 de frames × ancho × alto y 500 frames) y un frame que se sale de la pantalla lógica se rechaza antes de decodificarlo.
  - [x] Solo se publica si `Animation` genera al menos 1 frame sin `ImageLoadError`.
  - [x] Dos subidas simultáneas del mismo nombre guardan una; el temporal `.subida-*` se borra siempre y la web borra al arrancar los que queden.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-40`; `py -3 -m pytest raspberry-panel/tests` (UAT-24)
- **Riesgo y autorización:** entrada hostil que luego procesa el panel como root (RI-16, aceptado). La memoria se mide en la Pi en la verificación de F5 (RG-29).
- **Notas:** cuerpo copiado por bloques a `tempfile.mkstemp(prefix=".subida-", suffix=ext)` en `directorio`; un único candado; `os.fchmod` se prueba con un doble (RG-26). RG-29 pide un GIF cuyo 2.º frame declare 4 000 × 4 000.
- **Ejecución:** 2026-12-06 · Modificados raspberry-panel/panel/WebActions.py (1.1.0), WebServer.py (1.2.0), LedMatrixAnimation.py (__version__ 1.6.0, cabecera 1.0.12), README.md y CHANGELOG.md (1.6.0); Animation.py sin tocar. Verificación: tools/tdd.py verde T-40 registrado (mismas pruebas del rojo, intactas); pytest raspberry-panel/tests con el .venv (Python 3.15.2, Pillow 13.0.0): 792 passed, 1 skipped; check_cabecera y check_documentacion_codigo sin errores ni avisos. Contrato: POST /api/imagenes?nombre=<n>: la consulta tiene exactamente un parámetro nombre, no vacío, decodificado una vez con unquote (no unquote_plus); si no, 400. WebServer lee el cuerpo entero (6 MB como máximo por el borde) antes de responder, también si lo rechaza, para que no haya RST; si el cuerpo es más corto que Content-Length, 400. Responde 201 {nombre, bytes}. WebActions.upload_image(name, data, client_ip) -> nombre guardado. Hace normalize_upload_name (extensión en minúsculas), valid_image_name y la validación en memoria antes del disco: 5 242 880 B; PNG con firma, IHDR de 10000x1000 como máximo y Image.verify (CRC); GIF recorrido por bloques con struct, sin decodificar: 500 frames como máximo, frames x ancho x alto de la pantalla lógica <= 25 000 000 y cada descriptor dentro de la pantalla (RG-29). Después, bajo WebActions._lock: _checked_dir (503), os.path.lexists (409), shutil.disk_usage(carpeta).free >= cuerpo + MIN_FREE_BYTES (507), tempfile.mkstemp(prefix='.subida-', suffix=ext, dir=carpeta) (PermissionError da 503), escritura, os.fchmod(fd, 0o664), Animation.Animation(temporal, VALIDATION_PANEL_HEIGHT, VALIDATION_PANEL_WIDTH) (ImageLoadError o frames vacío dan 400; el archivo de Pillow se cierra), y os.link(temporal, final) (FileExistsError da 409; cualquier otro OSError, 500 genérico con logger.exception). En finally se borra siempre el temporal. Al final, INFO con la IP y el nombre en %r. WebActions.purge_uploads() no recibe argumentos ni lanza: borra los .subida-* de image_dir() bajo el candado y anota a WARNING con %r lo que no puede listar o borrar. WebServer.main() la llama tras setup_logging() y antes de make_server. Decisiones: MIN_FREE_BYTES = 100 MiB (104 857 600); alto y ancho de validación fijos, 18 x 24 (un panel de configuracion.json; decisión del Orquestador; basta con que salga 1 frame); _run_action registra 409 y 507 a WARNING (antes ERROR; decisión del Orquestador). Las pruebas se corrigieron por las 4 objeciones de la revisión (visibles sin ocultos, carpetas sin mtime en arbol, tile[0][1], aislamiento de T-38). Sin desviaciones de la ficha. Riesgo: en la Pi la validación del GIF de 25 M px con Animation llega a unos 200 MB de pico (una sola a la vez, por el candado); se mide en la verificación de F5. .agentes/version.json no existe: la versión se subió a mano.

### T-41 · Editar la configuración desde la API

- **Requisitos:** RF-25, RF-22, SEG-7, SEG-8
- **Objetivo:** `GET /api/estado` muestra la configuración y el plazo, y `PUT /api/configuracion` guarda solo valores válidos (DA-22).
- **Archivos:** modificar `raspberry-panel/panel/WebActions.py` y `WebServer.py` · no tocar `Config.py` salvo lo imprescindible
- **Hecho cuando:**
  - [x] `/api/estado` da `token`, `configuracion` con solo las 10 claves de RN-19 (sin `directorio` ni `DEBUG`), `editables`, `tiempo_en_marcha_s` (o `null`), `plazo_h` y `vencido`.
  - [x] Si la configuración no se puede leer, `configuracion` es `null`, `error_configuracion` dice el tipo sin rutas y no se puede guardar.
  - [x] Un envío válido cambia solo las claves enviadas, conserva las demás y su orden, responde 200 con `vencido` calculado con las horas nuevas y deja línea en `web.log`.
  - [x] Un valor fuera de RN-19, `NaN`, infinito, booleano, texto o una clave no editable da 400 con `campo` y no cambia el archivo.
  - [x] Se escribe con temporal, modo 0664, `fsync` y `os.replace`: un fallo al escribir deja el archivo anterior intacto.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-41`; `py -3 -m pytest raspberry-panel/tests` (UAT-26)
- **Riesgo y autorización:** escribe `configuracion.json`; las pruebas solo en `tmp_path` con `PANEL_CONFIG`.
- **Notas:** editables: `repeticiones` y `repeticiones_gif` (entero 1 a 100), `velocidad` (0,01 a 10), `horas_apagado` (0 o 0,25 a 24). El plazo sale de `Shutdown.deadline_hours`. PQ-11: `directorio` y `DEBUG` ni se ven ni se editan.
- **Ejecución:** 2026-12-06 · verde con tools/tdd.py (toda la batería de raspberry-panel/tests). WebActions.py 1.2.0: panel_status(), parse_config_body(), update_config(), ActionError.field; WebServer.py 1.3.0: GET /api/estado y PUT /api/configuracion; versión del producto 1.7.0 (LedMatrixAnimation.py, README, CHANGELOG). Contrato fijado por las pruebas: GET /api/estado da token + panel_status(); PUT /api/configuracion recibe un objeto JSON en UTF-8 estricto (json.loads sobre texto, no sobre bytes) y responde 200 con configuracion visible, tiempo_en_marcha_s, plazo_h y vencido, o {error, campo} (campo = primera clave que falla en el orden recibido). Configuración por Config.config_path(); tiempo en marcha con Shutdown.uptime_seconds() (lee Shutdown.UPTIME_FILE al llamar); plazo con Shutdown.deadline_hours. Escritura bajo WebActions._lock (único Lock): validar, leer y escribir en una sección crítica; tempfile.mkstemp(dir=<carpeta de la configuración>) por atributo del módulo, os.fchmod(fd, 0o664), os.fsync(fd), cierre y un solo os.replace; un fallo da 500 limpio, línea ERROR y borra el temporal. Valores externos al registro con %r recortado a 60 caracteres. Preguntas abiertas resueltas (criterio por defecto): cuerpo {} da 400 sin campo; claves repetidas: vale la última (json); 2.0 en repeticiones no vale (solo int); configuración ilegible: PUT da 409 y GET da plazo_h 5 y vencido calculado con él; sin tiempo en marcha, tiempo_en_marcha_s null y vencido false; anidado de más de 32 niveles da 400; floats no finitos del archivo salen como null en el estado. Riesgo: en Windows un antivirus puede retener el temporal y os.replace fallar de forma esporádica (500 limpio, sin reintento); un corte entre mkstemp y replace deja un .configuracion-*.tmp que no se purga al arrancar.

### T-42 · Reiniciar o apagar desde la API

- **Requisitos:** RF-26, SEG-8, SEG-12
- **Objetivo:** `POST /api/reiniciar` y `/api/apagar` ejecutan por sudo las dos únicas órdenes permitidas e informan si fallan (DA-16, DA-22).
- **Archivos:** modificar `raspberry-panel/panel/WebActions.py` y `WebServer.py` · no tocar `Shutdown.py`
- **Hecho cuando:**
  - [x] Reiniciar ejecuta `sudo -n /usr/bin/systemctl restart panel.service` y apagar `sudo -n` más `Shutdown.SHUTDOWN_COMMAND`, como listas fijas, sin `shell=True`, con tiempo límite y sin datos de la petición.
  - [x] Si va bien, 200; si falla o vence el tiempo, 500 con «la orden falló» y el código, y la salida de error en `web.log`.
  - [x] Sin testigo no se ejecuta ninguna orden.
  - [x] Cada acción deja una línea en `web.log` con la IP y el resultado.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-42`; `py -3 -m pytest raspberry-panel/tests` (UAT-28 en la Pi)
- **Riesgo y autorización:** las pruebas sustituyen `subprocess.run`: nunca ejecutan `sudo` ni `shutdown`.
- **Notas:** `RESTART_COMMAND` vive en `WebActions.py` (contrato con T-46).
- **Ejecución:** 2026-12-06 · verde con tools/tdd.py (toda la batería de raspberry-panel/tests; test_t42 160 pasan). WebActions.py 1.3.0: RESTART_COMMAND, SUDO_PREFIX, RESTART_TIMEOUT_SECONDS=60, SHUTDOWN_TIMEOUT_SECONDS=30, restart_panel(ip), shutdown_pi(ip), _run_system_command; WebServer.py 1.4.0: POST /api/reiniciar y /api/apagar (_system_action lee y descarta el cuerpo); versión del producto 1.8.0 (LedMatrixAnimation.py, README, CHANGELOG). Contrato fijado por las pruebas: subprocess.run por atributo del módulo con [sudo, -n] + constante leída al llamar (lista nueva, la constante no se modifica), capture_output en bytes, sin check ni intérprete de órdenes, con timeout; la respuesta sale después del resultado: 200 {accion, resultado: ok} con línea INFO (IP y acción) escrita antes de responder; 500 «la orden falló (código N)», «(tiempo vencido)» o «(TipoDeOSError)» como ActionError, con la acción y la repr de la salida de error (recortada a 300 caracteres) solo en el detalle de la línea ERROR; CalledProcessError se captura aunque no haya check; otros fallos (RuntimeError, ValueError…) dan el 500 genérico. La orden se ejecuta bajo WebActions._lock (único Lock) con espera: la segunda acción espera y da 200; GET /api/estado no usa el candado. El cuerpo, si llega, se lee y se descarta. Riesgos para UAT-28: shutdown -h now puede cortar la conexión antes del 200; durante un reinicio (hasta 60 s) las subidas y los guardados esperan al candado.

### T-43 · Entregar los logs desde la API

- **Requisitos:** RF-27, SEG-1
- **Objetivo:** `GET /api/log` da las últimas líneas de los dos logs como texto (DA-22).
- **Archivos:** modificar `raspberry-panel/panel/WebActions.py` y `WebServer.py`
- **Hecho cuando:**
  - [x] Responde `{"panel": [...], "web": [...]}` con como mucho 200 líneas de cada uno, las últimas.
  - [x] Bytes nulos o no UTF-8 se sustituyen sin error, y una línea con `<script>` llega literal en el JSON.
  - [x] Un log que no existe o rota a la vez da una lista vacía o lo que haya, sin 500.
  - [x] Solo lee un bloque acotado desde el final del archivo.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-43`; `py -3 -m pytest raspberry-panel/tests` (UAT-27)
- **Riesgo y autorización:** ninguno de borrado.
- **Notas:** `animation_panel.log` está junto al código; `web.log`, en la carpeta de `config_path()`.
- **Ejecución:** 2026-12-06 · programador-python · GET /api/log en WebServer.py (LOG_ROUTE, solo GET, consulta ignorada, sufijos y otros métodos 404) y WebActions.read_logs(web_log) / _log_tail en WebActions.py. Contrato: {panel, web} con como mucho 200 líneas, las últimas; bloque final LOG_TAIL_BYTES = 64 KiB (decisión de T-43, objeción menor del revisor: el docstring de las pruebas dice >=16 KiB pero una prueba exige una línea de 20 KB entera), tamaño tomado de la manija abierta; quita NUL, parte solo por \n, quita un \r final, decode utf-8 replace; OSError da [] y una línea en web.log solo con nombre y tipo del error (DEBUG si no existe, WARNING si no), nunca la ruta. Ruta de web.log la pasa WebServer (web_log_path); animation_panel.log en _CODE_DIR. Versión 1.9.0 (2026-12-06) en LedMatrixAnimation.py, README y CHANGELOG. Verde: tools/tdd.py verde con toda la batería de raspberry-panel/tests; T-43: 132 pasan, 1 se salta en Windows (borrar web.log abierto). check_documentacion_codigo: 0 errores.

### T-44 · Construir la página de gestión de imágenes

- **Requisitos:** RF-22, RF-23, RF-24, SEG-1, SEG-6, SEG-10
- **Objetivo:** desde un móvil se ven, suben y borran imágenes (DA-21).
- **Archivos:** crear `raspberry-panel/panel/web/index.html`, `app.js` y `estilo.css` · no tocar los `.py`
- **Hecho cuando:**
  - [x] `app.js` no contiene `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval` ni `new Function`: la lista, con nombre y vista previa, se construye con `createElement` y `textContent`.
  - [x] `index.html` no tiene ningún `<script>` sin `src`, etiquetas `<style>` ni atributos `style=` u `on*=`.
  - [x] Ninguno de los tres archivos contiene `http://` ni `https://`.
  - [x] `app.js` sube como `application/octet-stream` con `X-CSRF-Token` y no envía un archivo de más de 5242880 B.
- **Pruebas:** tdd
- **Verificación:** unitaria (estática, DT-20) · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-44`; `py -3 -m pytest raspberry-panel/tests`. La interacción se comprueba en la verificación de F5 (UAT-23 a UAT-25): a 360 px sin desplazamiento horizontal, sin pedir datos personales, motivo de un rechazo, `confirm()` al borrar, aviso de que se aplica al reiniciar y petición de recargar ante un 403
- **Riesgo y autorización:** ninguno de borrado de código.
- **Notas:** la página, además de los criterios, cumple lo que se verifica en F5 (ver «Verificación»). Sin librerías ni estilo Cencora (RF-22). El testigo se pide a `/api/estado`; la lista y el borrado usan las rutas de T-39.
- **Ejecución:** 2026-12-06 · Creados raspberry-panel/panel/web/index.html, app.js (cabecera 1.0.0) y estilo.css; versión del panel 1.10.0 (LedMatrixAnimation.py __version__ y cabecera 1.0.16, README, CHANGELOG [1.10.0]). Contrato fijado por las pruebas (criterio mínimo por defecto del Probador, aceptado): cada archivo <= 100 KiB y total <= 200 KiB; UTF-8 sin BOM; testigo en la clave token de GET /api/estado, solo en memoria; sin almacenamiento del navegador ni otras API de red que fetch a /api/; nombres a la ruta con encodeURIComponent; límite de cliente archivo.size > 5242880 (5 MiB exactos sí se envían); el 413 y demás rechazos enseñan el campo error; 403 pide recargar; estados cargando/vacío/error con aria-live; confirm() sin prefijo con el nombre; una columna sin anchos fijos > 360 px. Decisiones: script type=module; pedirApi (AbortController, 15 s consulta y 120 s subida), accionConTestigo y avisar son comunes para T-45, que añadirá sus secciones en el hueco marcado de index.html; botones bloqueados durante cada acción (sin doble envío); vista previa a 6rem con image-rendering pixelated. Objeciones de revisión (outline con decimales y @media en px) esquivadas con outline: 3px y max-width en em. Verificación: tdd.py verde T-44 registrado con la batería completa raspberry-panel/tests en verde (66/66 de T-44); check_frontend 0 errores, 2 avisos explicados: [UX] confirm() lo exige la ficha y [CSP] la cabecera la manda WebServer (la comprueban las pruebas); check_cabecera 0 errores. Desviación: check_estilo da 10 errores de tokens Cencora y de tema no cargado, porque la ficha dice «sin librerías ni estilo Cencora» (RF-22) y las pruebas prohíben otros archivos en web/; se deja así, decisión del usuario. No verificado (manual en F5, UAT-23 a UAT-25): pintado real, 360 px, foco y orden de tabulación, contraste, lector de pantalla.

### T-45 · Completar la página con el control del panel

- **Requisitos:** RF-25, RF-26, RF-27, SEG-1
- **Objetivo:** desde la página se edita la configuración, se reinicia o apaga y se leen los logs.
- **Archivos:** modificar `raspberry-panel/panel/web/index.html`, `app.js` y `estilo.css` · no tocar los `.py`
- **Hecho cuando:**
  - [x] Muestra las 10 claves de RN-19, deja editar solo las 4 editables y, ante un 400, nombra el campo; con `error_configuracion` lo muestra y no deja guardar.
  - [x] Reiniciar pide `/api/estado` justo antes, avisa en el `confirm()` si el plazo ya venció (la Pi se apagará) y sin confirmar no hace nada.
  - [x] Apagar pide `confirm()`; si una orden falla se muestra el error.
  - [x] Los dos logs se ven por separado, como texto: un `<script>` se ve literal.
  - [x] A 360 px sigue sin desplazamiento horizontal y las acciones siguen disponibles con la configuración rota.
- **Pruebas:** manual: casos PF que preparará el Probador funcional (UAT-23, UAT-26, UAT-27)
- **Verificación:** manual · `py -3 WebServer.py` sobre una copia de `panel/` con su `configuracion.json`, navegador del PC a 360 px, según el guion; reiniciar y apagar deben mostrar «la orden falló»; informe «apto»; `py -3 -m pytest raspberry-panel/tests` con las estáticas de T-44 en verde
- **Riesgo y autorización:** en el PC no hay `sudo` de Linux: no ejecutar el guion de apagar en la Pi sin el usuario (UAT-28).
- **Notas:** mismas reglas de DA-21 que T-44. Manual por la excepción de DT-20.
- **Ejecución:** 2026-12-06 · Modificados raspberry-panel/panel/web/index.html, app.js (cabecera 1.1.0) y estilo.css; versión del panel 1.11.0 (LedMatrixAnimation.py __version__ y cabecera 1.0.17, README, CHANGELOG [1.11.0]). Hecho: sección Configuración (4 campos number con label para las editables de RN-19 que da el servidor en editables; las otras claves visibles en un dl como texto; PUT /api/configuracion con JSON; 400 con campo: la página nombra el campo, le pone aria-invalid y le da el foco; con error_configuracion enseña el motivo en role=alert y bloquea campos y Guardar; plazo: tiempo en marcha, plazo_h y aviso si vencido). Reiniciar: pide /api/estado justo antes (sin repintar los campos, para no perder lo escrito), confirm() que avisa si el plazo venció (la Pi se apagará), sin confirmar no hace nada; POST /api/reiniciar con espera de 75 s. Apagar: confirm() que avisa de que se corta la conexión; POST /api/apagar con espera de 45 s; si no hay respuesta, se explica que es lo esperado si se estaba apagando. Los errores de las órdenes (500 «la orden falló») se enseñan con el campo error. Logs: botón que pide GET /api/log y pinta panel y web por separado en pre con textContent (pre-wrap, overflow-wrap anywhere, max-height con su propio desplazamiento). Reiniciar, apagar y logs no dependen de la configuración. Botones bloqueados durante cada acción. Las claves del servidor se tratan como datos no fiables (hasOwnProperty, textContent). Verificación automática: pruebas estáticas de T-44 66/66 y batería completa raspberry-panel/tests 1389 pasan y 2 saltadas; check_frontend 0 errores y 4 avisos ([UX] confirm(), que exige la ficha, y [CSP], que manda WebServer); check_cabecera 0 errores. check_estilo: misma desviación aceptada en T-44 (sin Cencora, RF-22). No verificado (manual, UAT-26 a UAT-28 con el guion del Probador): que todo se pinte y funcione en el navegador, a 360 px sin desplazamiento horizontal, «la orden falló» en el PC al reiniciar y apagar, un <script> literal en los logs, el 400 nombrando el campo, la configuración rota, el foco y el contraste. Falta el informe «apto» del Probador para pasar a hecha.

### T-46 · Instalar el panel y la web con install.sh

- **Requisitos:** RF-20, RF-12, SEG-12
- **Objetivo:** `bash install.sh`, como `pi`, instala o actualiza panel, web y permisos en la Pi (DA-23).
- **Archivos:** crear `raspberry-panel/install.sh` · no tocar `panel/`
- **Hecho cuando:**
  - [x] Como root sale con código ≠ 0 sin tocar nada; antes de cambiar nada comprueba `sudo -n true`, Python 3.11 o superior y las dos órdenes de DA-16; cada paso se anuncia y un fallo nombra el paso y sale con código ≠ 0.
  - [x] Crea `panelweb` (sin shell ni casa, fuera de `sudo`), añade `pi` a su grupo y deja carpetas, dueños y modos de DA-17 (incluido `chmod o+x /home/pi` si hace falta, PQ-9).
  - [x] Copia el código sin `configuracion.json`, logs ni `__pycache__`; la configuración solo si no existe; las imágenes solo si la carpeta falta o está vacía; no borra nada; crea el venv, instala `requirements.txt` y comprueba `import board, neopixel`.
  - [x] La regla de sudoers (root, 0440, validada con `visudo -cf`) coincide con `RESTART_COMMAND` y `SHUTDOWN_COMMAND`, comprobado por una prueba (RG-24).
  - [x] Instala y habilita las dos unidades, muestra plazo y tiempo en marcha con `Shutdown.py`, avisa si reiniciar apagará la Pi y de volver a entrar por SSH, y su último paso reinicia los dos servicios.
- **Pruebas:** tdd
- **Verificación:** unitaria · `py -3 tools/tdd.py verde doc/tareas/2026-11-22-panel-raspberry-arreglos.md T-46`; `py -3 -m pytest raspberry-panel/tests`; `bash -n raspberry-panel/install.sh` si hay bash. El comportamiento real, en la Pi por el usuario (UAT-20, verificación de F5)
- **Riesgo y autorización:** crea usuarios, sudoers y servicios en la Pi: solo lo ejecuta el usuario; ningún agente lo ejecuta. Las pruebas solo leen el archivo.
- **Notas:** `set -Eeuo pipefail` y `trap ERR`. Los criterios que solo se ven en la Pi se marcan por revisión del código y los confirma UAT-20. Supera el límite de líneas: un instalador parcial no se puede probar. Los finales LF los fija T-29. Dependencia de T-45 relajada (decisión del usuario, 2026-12-06): `check_tareas.py` solo admite «hecha» como dependencia cumplida y no tiene sintaxis para «por verificar», así que T-45 se quitó de la columna «Depende de». T-45 sigue siendo requisito previo real: T-46 solo puede pasar a `hecha` si T-45 está `por verificar` o `hecha` (la UAT-26 a UAT-28 de T-45 queda pendiente del usuario), y el cierre de F5 exige T-45 `hecha`.
- **Ejecución:** 2026-12-06 · programador-python. Creado raspberry-panel/install.sh (LF, cabecera 1.0.0 manual): bash con set -Eeuo pipefail, paso() anuncia 11 pasos y trap al_fallar ERR nombra el paso y sale con 1. Uso: bash install.sh como pi, sin sudo; como root sale con 1 sin tocar nada. Contrato con test_t46_instalador.py (criterio mínimo del Probador): script lineal, unidades literales en enable y restart, regla de sudoers literal en heredoc sobre un temporal de mktemp, avisos desde bash antes del último reinicio, sin here-strings, solo mensajes tras el último restart, sin dry-run. Decisiones: (1) configuración antigua (decisión del usuario vía Orquestador): si panel-datos no tiene configuracion.json y existe la de la carpeta del código (instalación antigua), se copia esa una sola vez (0664, pi:panelweb) en lugar de la del repositorio; la antigua no se borra; las pruebas lo permiten. (2) Si el plazo ya venció, tras el aviso espera 15 s para poder cancelar con Ctrl+C (mitiga RG-22; DA-23 solo pide avisar). (3) El aviso de SSH sale antes del reinicio y se repite al final. (4) Copia del código con tar --no-overwrite-dir (sin rsync), excluye *.log y *.log.*; imágenes con install -m 0664 vía find -maxdepth 1. (5) useradd --system --user-group. (6) El plazo lo calcula Python con Shutdown.deadline_hours y uptime_seconds (-B, sin __pycache__); configuración ilegible da el plazo por defecto. Versión del producto 1.12.0 (LedMatrixAnimation.py, README, CHANGELOG). Verificación: verde de tdd registrado (doc/pruebas/unitarias/2026-11-22-panel-raspberry-arreglos/T-46.json), batería raspberry-panel/tests en verde, bash -n dentro de las pruebas (Git Bash), check_cabecera --git sin errores. Pendiente en la Pi (UAT-20): ejecución real, repetición y permisos; pip necesita red en cada ejecución; sudo -n exige que pi no tenga contraseña de sudo. No se ejecutó install.sh ni nada con sudo.

## Bitácora

- **2026-11-23 · Aprobación.** El usuario aprueba el documento («Aprobado»). Autoriza para todo el documento: los `git commit` de T-02 a T-07 (uno por tarea, solo con sus rutas). No autoriza por adelantado: `git mv`/`git rm`/`rmdir` de la reorganización, `pio run` (T-05) ni la ampliación de la excepción C2 (PA-1): se piden al llegar a su tarea. Carpeta fuera de OneDrive: no hace falta pausar sincronización. Avisos de `check_tareas.py` sobre T-01, T-14 y T-19 «inexistentes»: falsos positivos (las tareas existen).
- **2026-11-23 · Autorización general.** El usuario: «adelante con todas las tareas sin autorizaciones». Se entiende autorizado de forma expresa para todo el documento: `git commit` por tarea, `git mv`/`git rm`/`rmdir` de la reorganización según la lista vigente de T-01, `pio run` (T-05) y la ampliación de la excepción C2 a F2 y T-34 (PA-1). No cubre lo que el arnés pregunta siempre (borrar, `git commit`, instalar, red): esas preguntas las hace el arnés y no se rodean. Siguen necesitando al usuario: datos de la Pi (PA-2), crear `.agentes/version.json` antes de F3 y la UAT de F6.
- **2026-11-23 · Refaseo.** El criterio 5 de T-01 (datos de la Pi, PA-2) pasa a T-19, T-26 y T-27, para no parar la reorganización (Faseador).
- **2026-11-23 · Cierre de F0.** Fase intermedia. T-01 hecha (nota F0-bis en `doc/decisiones-arquitectura.md`: 133 eliminados, 12 `.pyc`, 104 a archivar, 52 a conservar; C1 cumplida); T-02 hecha (commit `0059118`). (1) Verificar: sin tareas relevantes, no aplica el Cuestionador. (2) Probar: la fase no tiene casos (solo lectura); el plan de pruebas del documento se encarga ahora al Probador (debió encargarse al aprobar). (3) Documentar: la fase no cambia nada del producto; manual, funcional y técnico sin cambios. (5) Desarrollo: la nota F0-bis queda en la memoria de decisiones. Escalera: sin decisiones automáticas (`decision_auto.py resumen --fase F0`).

### 2026-11-23 · Cierre de F0

Entrada con el formato del validador; el detalle está en la línea anterior «Cierre de F0» (las cuatro líneas de arriba no siguen el formato «### AAAA-MM-DD · Hito» y la bitácora solo crece). F0 cerrada: fase intermedia, sin casos; siguiente F1, T-03.

### 2026-11-23 · Cierre de F1

Fase intermedia. T-03 `b7cc635`, T-04 `b70b25d`, T-05 `af2050d`, T-06 `82b5411`, T-07 `f66f0f4`, todas hechas. (1) Verificar: Cuestionador *verificar* F1 conforme con condiciones, 0 bloqueantes; objeción 1 (restos `tools/t04_*`) cerrada con su borrado autorizado; objeción 2 (red y `.pio` de T-05) cerrada: el usuario confirma la red y autoriza borrar la `.pio` de la raíz; objeción 3 resuelta. (2) Probar: plan aprobado (`doc/pruebas/2026-11-23-panel-raspberry-arreglos/plan.md`); informe `informe-2026-11-23-135646.md`: APTO, 10 pasan, PF-08 aplazado (en entrega), 0 defectos. (3) Documentar: manual `doc/usuario/esp32-gif-visualizer.md` verificado (`check_manual.py` 0 avisos); funcional y técnico no se crean en F1 (sin cambio de comportamiento). (5) Desarrollo: grafo pendiente (`graphify update .`, el código cambió de ruta); versión sin subir en F1 (excepción C2). Decisiones del usuario: plantilla de PlatformIO sin rastrear en la raíz se deja. Escalera: sin decisiones automáticas. Siguiente: F2, T-08.

### 2026-11-27 · Idea del usuario (fuera de alcance)

Mejora anotada, no se implementa en este documento («solo arreglar»): orientación de la pancarta según la imagen. Si el PNG es más alto que ancho, la pancarta (slide) se desplaza en vertical; si es más ancho, en horizontal. Debe poder configurarse por imagen en el archivo de propiedades, igual que se configura hoy cada pancarta. Se retoma como petición nueva (análisis funcional) al terminar F6.

### 2026-11-27 · Cierre de F2

Fase intermedia. T-08 `e3a94b9`; T-09 a T-13 `5de8d2b`, todas hechas. Las cinco pruebas de caracterización llevan cabecera y su sha256 está anotado en T-13 (DT-10). En T-11 hay una desviación anotada: no hace falta cortar el bucle con una excepción.
1. Verificar: sin tareas relevantes, no aplica el Cuestionador técnico.
2. Probar: `informe-2026-11-27-100234.md` da APTO, con 11 pasan, PF-08 aplazado y 0 defectos; pytest da 30 pasan. El informe 100213 quedó INCOMPLETO porque PF-11 no estaba programado y es obsoleto.
3. Documentar: el manual está verificado, cubre F2 y documenta 5de8d2b. `check_manual.py` da 0 errores y 0 avisos.
4. Desarrollo: se corrige el comentario de `requirements-dev.txt` (trivial). El grafo sigue pendiente. La versión no sube (PA-1, excepción C2).

Escalera: sin decisiones automáticas. Siguiente: F3, T-14. Antes, el usuario crea `.agentes/version.json`.

### 2026-11-27 · Decisión del usuario: seguir sin version.json

El usuario trabaja en remoto y no puede crear `.agentes/version.json` («podemos hacerlo sin ese paso»). Se decide lo siguiente:
- **T-14** se hace con sus tres primeros criterios. El cuarto (`tools/version.py --check`) queda pendiente hasta que el usuario cree el archivo.
- **Hasta entonces**, cada commit sube versión y fecha a mano en los dos sitios a la vez (`__version__` y `__date__` de `LedMatrixAnimation.py`, y la línea del README) y añade su entrada al CHANGELOG.
- **Cuando exista el archivo**, `--check` verifica todo lo acumulado.
- **Riesgo aceptado:** que los dos sitios se desincronicen sin que la herramienta lo detecte. El programador lo comprueba con `grep` en cada commit.

### 2026-12-05 · Datos de la Pi (PA-2) y confirmación del usuario

Salida pasada por el usuario desde la Pi (RP2), de solo lectura:
- Python 3.13.5 y Pillow 12.0.0: se cumple el requisito previo de T-19.
- El panel no está instalado: no hay `panel.service` (`User=` vacío), ni crontab de `pi` ni de root, ni `/etc/rc.local`, ni proceso de Python en marcha.
- No hay servicio de apagado previo y `sudo -l` da `(ALL) NOPASSWD: ALL`: se cumple el requisito previo de T-27.
- El usuario confirma («sí a las dos») que es una instalación nueva, con los archivos del repositorio al terminar F5, y que el servicio se ejecuta como `pi`: T-26 sigue como está escrita.
- Avisado al usuario: `pi` conserva la contraseña por defecto con SSH activado; debe cambiarla.

### 2026-12-05 · Cierre de F3

Fase intermedia. T-14, T-15 y T-16 hechas (T-16: `0118919` y `127233c`).
1. Verificar: Cuestionador *verificar* conforme con condiciones, 0 bloqueantes. Cumplidas: `git log` de las pruebas de caracterización solo da `5de8d2b` (DT-10); `T-15.json` en git (`30ca9a5`; `T-16.json` entró en el commit de la tarea, desviación de DT-15); `graphify update .` hecho. Z-1 y Z-7 del documento de diseño y las referencias de línea de la arquitectura se dejan a T-33.
2. Probar: `informe-2026-12-05-220537.md` APTO: 16 pasan, PF-08 aplazado. Decisiones del usuario: DEF-1 (`panel_hor`/`panel_ver` = 0 no da error) aceptado como limitación; DEF-2 (bucle sin pintar) diferido a T-23, que ya cubre `repeticiones` <= 0.
3. Documentar: manual actualizado hasta F3; `check_manual.py` 0 errores y 0 avisos.
4. Desarrollo: versión 1.0.2, CHANGELOG y README al día.
5. Pendiente en F4: el Probador ajusta PF-17 a lo que pide T-23 y añade `repeticiones` = 0; defecto anotado por el Documentador: `except:` sin tipo en `Animation.py` (Ctrl+C durante la carga de una imagen deja ERROR y para el panel), a revisar en T-21.

Escalera: sin decisiones automáticas. Siguiente: F4, T-17, tras decidir la ampliación (instalador, apagado y web) que está en análisis.

### 2026-12-05 · Ampliación pedida y respuestas del usuario

El usuario añade a F5: instalador `install.sh`, apagado tras las horas del JSON programado por la app y página web sin contraseña (subir, ver y borrar imágenes, editar configuración, reiniciar, apagar, ver log). La prueba en la Pi (Zero 2 W, 425 MB) muestra que el panel necesita `root`: el servicio del panel corre como `root` y la web nunca. Sustituye a la confirmación de `User=pi` de T-26. «Sí a todo» a PA-10 a PA-20 (incluido eliminar `apagado.sh`), con el límite de GIF rebajado a 25 000 000. El detalle queda en el análisis; T-26, T-27, T-29 y T-30 y la arquitectura quedan pendientes de rediseño y refaseo.

### 2026-12-05 · Análisis ampliado aprobado; sin comité

El usuario responde PA-21 (PNG de 1 000 px de alto como máximo) y aprueba el análisis (`check_analisis.py` 0 errores). El umbral del comité se cumple (27 requisitos; integraciones); el usuario decide no convocarlo.

### 2026-12-06 · Refaseo de la ampliación aprobado; desarrollo seguido

El Faseador refasea (T-35 a T-46, T-27 descartada). El usuario («a y B haz todo el desarrollo sin para y mañana haremos ronda de pruebas y el resto de tareas que requieran autorización»): PA-3 opción A (`/home/pi/ficheros` por defecto, con el motivo en `web.log`); PA-4 opción B (F5 entera); aprueba el documento y pide desarrollar sin paradas. Las pruebas con el usuario, las de la Pi y lo que necesite su autorización quedan para mañana. Entretanto no se hace `/clear` entre fases.

### 2026-12-06 · Autorización del usuario: pruebas de caracterización leen BANNERS/

El usuario movió, sin commit, `banner1.png` a `banner12.png` de `raspberry-panel/ficheros/` a `raspberry-panel/ficheros/BANNERS/` y añadió GIF nuevos en `ficheros/`. Las 12 pruebas de huellas de T-12 fallaban con `FileNotFoundError`. Decisión expresa del usuario: «las pruebas leen BANNERS/». Excepción a DT-10 (pruebas congeladas) autorizada solo para cambiar la ruta de esos PNG; los sha256 de T-13 y de los registros TDD se recalculan, y las huellas de contenido no cambian. PA-3 resuelta en DA-22 (opción A): T-39 y T-40 se desbloquean.

Hecho por el Probador: una sola línea de `test_caracterizacion_pancartas.py` (`FICHEROS / "BANNERS" / "banner{0}.png"`); 12 pruebas en verde. sha256 nuevo de ese archivo: `62a66415ae786595d75c94bef7334d14db5e2c1ad52b7c93523c89244d58c0af` (sustituye al de T-13). `conftest.py` no cambia: `102dd148cd9f6910f4706aec00c832175182a96192821d41c877e0d97f104496`.

### 2026-12-06 · Sin commits hasta nueva orden

El usuario: «he dicho sin commits, continúa sin parar». Desde T-17 los programadores no hacen `git add` ni `git commit`: todo queda en el árbol de trabajo y cada Ejecución lo dice. Los commits, cuando el usuario los pida, se harán juntos (la versión sube a mano en cada tarea, como hasta ahora, y el CHANGELOG conserva una entrada por tarea).

### 2026-12-06 · T-17: verde aceptado con la huella cambiada

`tools/tdd.py verde` rechaza el verde de T-17 porque `test_caracterizacion_pancartas.py` cambió de huella tras el rojo (`62a66415…` a `a76d7d38…`): solo cambió la cabecera (versión 1.0.1 y fecha), por exigencia de `check_cabecera.py`; la herramienta no permite actualizar la huella sin un rojo falso. Decisión expresa del usuario (2026-12-06): aceptar el verde ya registrado (2026-12-06T08:14:38, 87 pruebas, `pruebas_intactas: true`, antes de tocar la cabecera). Las aserciones no cambian. Desde T-18 el rojo toma la huella con la cabecera nueva. Mejora pendiente para el usuario, fuera de alcance: un paso `rehuella` en `tools/tdd.py` (zona protegida).

### 2026-12-06 · T-17: cabecera de la prueba

`gestor_tareas.py` exige además estampar la cabecera de `test_t17_rgb_sobre_negro.py` (desfasada por la hora). Es el mismo caso (solo cambia la cabecera, no las aserciones) y lo cubre la misma aceptación del usuario; lo estampa el Probador, dueño del archivo.

### 2026-12-06 · Regla del usuario: verde con prueba corregida por el canal prueba

T-18: al implementar, un dato de `test_t18_gif_estatico.py` estaba mal (un GIF sin transparencia donde la prueba la suponía); el Probador lo corrigió por el canal `prueba` (1 ronda) sin cambiar el esperado de la ficha, y `tdd.py verde` rechaza el verde por el cambio de huella. Decisión del usuario, para esta y las siguientes tareas: **aceptar y anotar**. Si una prueba se corrige por el canal `prueba` (dato o cabecera, sin cambiar un esperado de la ficha), el Orquestador acepta el verde registrado, lo anota en la bitácora y la tarea pasa a `hecha`; si cambia un esperado, se pregunta al usuario. Las 94 pruebas pasan en el árbol de trabajo.

### 2026-12-06 · Orden del usuario: seguir con el desarrollo de F5, sin cierres

El usuario: «Continúa todo F5 en desarrollo, sáltate todo lo demás». Se encadenan las tareas pendientes (T-23 y T-24 de F4, que son dependencia de F5, y las de F5) sin cerrar fases entre medias: no se hacen el cierre de F4 (verificación, pruebas de fase, documentación, grafo) ni F6. El cierre de F4 y F5 y la fase F6 quedan pendientes de la ronda de pruebas y las autorizaciones que el usuario hará después. Sigue vigente «sin commits».

### 2026-12-06 · T-25: prueba de T-16 y casos no especificados

La prueba `test_t16_excepciones_log.py::test_main_conserva_dentro_del_try_la_carga_de_config_y_el_arranque` busca el texto `Config('configuracion.json')` en `main()`; DA-17 (aprobada) lo cambia a `Config(config_path())`. El comportamiento que fija (la carga de `Config` sigue dentro del `try`) no cambia, solo el texto buscado: el Orquestador autoriza al Probador a actualizarlo en esa sola aserción, bajo la regla del usuario del 2026-12-06 (prueba corregida sin cambiar un esperado de la ficha). Sin especificar y decidido por el Orquestador, con el cambio mínimo: `PANEL_CONFIG` vacía cuenta como no definida; una ruta relativa con `../` no se trata de forma especial.

### 2026-12-06 · Corrección: la prueba de T-16 la decide el usuario

La entrada anterior («T-25: prueba de T-16 y casos no especificados») dice que el Orquestador autoriza al Probador a cambiar la aserción de `test_t16_excepciones_log.py`. No era suya esa decisión: la ficha de T-25 manda parar y preguntar si falla una prueba de T-15 o T-16, y el arnés denegó el encargo. Queda sin efecto esa autorización; se pregunta al usuario. Siguen en pie las decisiones sobre `PANEL_CONFIG` vacía y `../`.

### 2026-12-06 · Autorización del usuario: aserción de la prueba de T-16

El usuario autoriza al Probador a cambiar solo el texto buscado `Config('configuracion.json')` por `Config(config_path())` en `test_main_conserva_dentro_del_try_la_carga_de_config_y_el_arranque` (`test_t16_excepciones_log.py`). La prueba sigue comprobando que la carga de `Config` está dentro del `try`.

### 2026-12-08 · T-29, T-30 y la salida del panel al journal

Retomada la sesión sin cerrar fases (orden del 2026-12-06 sigue vigente).

**T-29 hecha**: los tres archivos del despliegue (`install.sh`, `panel.service` y `panel-web.service`) quedan en `i/lf w/lf attr/text eol=lf`, sin cambios de contenido, y `.gitattributes` entra en el índice (sin rastrearlo no llegaría a un clon, que es el objetivo de la tarea). **T-30 hecha**: README de despliegue de `raspberry-panel/` con los cinco apartados de su ficha.

**T-45 queda `por verificar`**, no `hecha`. El Probador la da por `incompleto` (informe `doc/pruebas/2026-11-23-panel-raspberry-arreglos/informe-2026-12-08-174845.md`, 0 defectos): la sonda HTTP contra `WebServer.py` da 53 comprobaciones sin fallos y la batería 1428 pasan y 2 saltadas, pero el guion manual con navegador a 360 px (UAT-23, UAT-26 y UAT-27) y UAT-28 en la Pi son del usuario, y el Probador no da por bueno lo que no ha visto pintado. El guion de 6 pasos está en la sección «No verificado» de ese informe.

**Decisión del usuario (2026-12-08): `panel.service` usa el journal.** Se quitan `StandardOutput=inherit` y `StandardError=inherit`, que mandaban la salida a `/dev/null` y contradecían CU-6 y UAT-19 (objeción 1 del acta de T-26, abierta al usuario). Aplicado y anotado en la Ejecución de T-26. Detalle y alternativa descartada, en `doc/decisiones-arquitectura.md`.

**Commit del usuario.** El usuario hizo el commit conjunto `60b27f2` («T-17 a T-46: imágenes robustas, apagado por plazo, web local e instalador; versión 1.12.0», 180 archivos) el 2026-12-08 a las 17:44. Dos minutos después, la copia de trabajo de `raspberry-panel/install.sh` apareció con `gr` delante del shebang (`gr#!/usr/bin/env bash`), que rompía 2 pruebas de T-46. Repuesta al contenido del commit (2 bytes), sin más cambios; la batería vuelve a 1428 pasan y 2 saltadas. La causa no se ha identificado.

**Sin hacer**, por la orden del 2026-12-06: el cierre de F4 y F5, la ronda de pruebas de fase y F6. `graphify update .` sigue pendiente. Sin rastrear quedan la sonda y el informe del Probador.

### 2026-12-08 · Aceptación del usuario: probado en la Pi

El usuario prueba el panel en la Raspberry («lo he probado en raspberry y todo funciona correctamente») y confirma que cubre los cuatro bloques que quedaban pendientes:

- La web desde el móvil: subir, ver y borrar imágenes, editar la configuración, reiniciar, apagar y ver los dos logs (UAT-23, UAT-26 y UAT-27).
- El arranque, el apagado por plazo y el journal del panel, incluido que `systemctl show panel -p StandardOutput -p StandardError` dé `journal` tras el `install.sh` (UAT-12, UAT-19 y UAT-20).
- Las comprobaciones de permisos de SEG-12.
- La medida de memoria de RG-29.

Con esto **T-45 pasa a `hecha`** (el informe del Probador, `informe-2026-12-08-174845.md`, quedaba `incompleto` solo por la parte que no puede hacer un agente) y la verificación de fase de F5 queda cubierta. Se retoma el cierre de F4 y F5, que estaba pendiente de esta ronda.

### 2026-12-08 · Cierre de F4 a medias; se para aquí

Cierre de **F4** empezado y a falta de los últimos pasos. (1) **Verificar:** el Revisor no encuentra hallazgos graves; deja un defecto menor de T-23 —con `repeticiones > 0` la vuelta se da por reproducida antes de pintar, así que sin tira (`AnimationServer.startAnimation` sale sin pintar ni dormir, `AnimationServer.py:301`) el bucle gira al 100 % de CPU—, que **queda como riesgo aceptado** y no bloquea el cierre: en la Pi no se alcanza porque `install.sh` comprueba el import de `board, neopixel` (RG-19). (2) **Probar:** `--hasta-fase F4 --nivel fase` da **APTO** (27 pasa, 1 aplazado —PF-08, «en entrega»—, 9 fuera de ámbito, 0 fallos), con la regresión de F1 a F3 en verde; el plan se ajustó (PF-17 con el esperado de T-23) y se programaron los casos PF-17 a PF-27 (`pruebas/funcionales/panel-raspberry-arreglos/run.py`); **DEF-2 queda cerrado**; informe `informe-2026-12-08-220002.md`. (4) **Grafo:** `graphify update .` hecho (llevaba pendiente desde F1). Versión del producto a **1.12.1 (2026-12-08)**, en los tres sitios, con su entrada de CHANGELOG.

**Al parar aquí queda pendiente:** (3) que el Cuestionador verifique la documentación de F4 (el manual ya está actualizado hasta F4 y `check_manual.py` da 9 secciones trazadas, 0 errores y 0 avisos, pero no ha pasado su revisión) y cerrar F4 en el tablero (`gestor_tareas.py fase`). Y después el cierre entero de F5 (Revisor, Cuestionador en modo verificar, prueba de fase con el ajuste de PF-31 y de los casos que citan `apagado.sh`, documentación y cierre) y F6, que además necesita que el usuario cree `.agentes/version.json`. **Se continúa por aquí.**

## Cambios

| Fecha | Cambio | Motivo |
|---|---|---|
| 2026-11-22 | Creación del documento en estado `borrador` | Encargo del Orquestador, modo fasear |
| 2026-11-22 | Ronda 1 del Cuestionador (1 bloqueante, 6 importantes, 1 menor), las 8 adoptadas: T-33 por el ingeniero-inverso (DT-14); commits con rutas de la tarea (DT-15); listas separadas de `.pyc` y de eliminaciones (T-01, T-03, T-04); entorno de la Pi consultado en F0 (DT-16, PA-2, T-01, T-19, UAT-17); caracterización en `test_caracterizacion_*.py`, congelada con sha256 y encargada primero al Probador (DT-10, T-13); referencia única del log para T-12; PA-1 sobre C2 y `version.json` (DT-13); T-34 sin subir versión. Estado a `cuestionado` | Acta del Cuestionador técnico, ronda 1 |
| 2026-11-22 | Ronda 2 (replicar) aplicada: salto de línea de T-33; T-02 y T-03 coherentes con DT-15; caracterización en `test_caracterizacion_*.py` con `conftest.py` congelado y comprobación de `git log` en la verificación de F3 a F5; PA-1/PA-2 del análisis distinguidas en T-19 y T-21. Sin tercera ronda (máximo dos) | Acta del Cuestionador técnico, ronda 2 |
| 2026-11-23 | Refaseo: se saca de T-01 el criterio 5 (salida de las órdenes de la Pi, PA-2); queda con 4 criterios. PA-2 pasa a bloquear T-19 (Python y Pillow), T-26 (`User`) y T-27 (apagado existente y `sudo -l`) como requisito previo en sus Notas; DT-16 ajustada. No cambian dependencias, estados ni alcance | Encargo del Orquestador, modo refasear: la reorganización no necesita el dato de la Pi |
| 2026-11-27 | Refaseo: se saca de T-14 el criterio 4 (`tools/version.py --check` con `.agentes/version.json`); queda con 3 criterios, y su verificación y riesgo se ajustan. El requisito pasa a la «Verificación de fase» de F6: el usuario crea el archivo y `--check` se ejecuta antes de cerrar F6. No cambian dependencias, estados ni alcance | Encargo del Orquestador, modo refasear: el usuario trabaja en remoto y decidió seguir sin version.json (bitácora 2026-11-27) |
| 2026-12-05 | Refaseo: T-23 gana el criterio 4 (repeticiones a 0 o menos, caso mixto por archivo y valores en el ERROR, tras el Cuestionador) y su nota cita DEF-2 y el ajuste pendiente de PF-17; queda con 4 criterios. No cambian título, dependencias, estados, decisiones técnicas ni otras tareas | DEF-2 (PF-17), diferido por el usuario a F4 |
| 2026-12-05 | Refaseo de la ampliación: requisitos RF-20 a RF-27 y SEG-1 a SEG-12 añadidos; RF-12 y RF-15 actualizados; DT-17 a DT-19; T-25 gana `config_path()`; T-26 pasa a DA-16; T-27 descartada; T-28 depende de T-26; T-29 y T-30 reescritas; nuevas T-35 a T-46 en F5 (T-36 elimina `apagado.sh`, autorizado); F5 pasa a entregable; PA-1 y PA-2 respondidas. T-21 gana el criterio del `except:` sin tipo y F4 cita PF-17. Sin cambios en tareas hechas. Estado del documento a `cuestionado` | Ampliación aprobada por el usuario el 2026-12-05; cierre de F3 |
| 2026-12-06 | Refaseo: PA-3 resuelta en DA-22 (opción A). T-39 gana el criterio 5 (carpeta de imágenes, `DEFAULT_IMAGE_DIR` con WARNING, directorio relativo, 503 y prueba RG-30); queda con 5. T-40 amplía el criterio 2 con el 503 y la misma resolución de carpeta (sin criterio nuevo, para no pasar de 5). T-39 y T-40 pasan de `bloqueada` a `pendiente`. No cambian dependencias, alcance ni tareas hechas | Encargo del Orquestador; decisión del usuario (bitácora 2026-12-06) y DA-22 |
| 2026-12-06 | Refaseo: T-46 deja de depender de T-45 en el tablero (queda en T-28, T-36, T-37) y su nota deja constancia de que T-45 sigue como requisito previo en «por verificar». Así `--siguiente` ofrece T-46, y T-29 (que depende de T-46) y T-30 siguen su cadena. No cambian otras tareas, estados, alcance ni decisiones técnicas; T-45 no pasa a `hecha` hasta su informe apto | Encargo del Orquestador; decisión expresa del usuario (2026-12-06): desarrollar install.sh mientras la prueba manual de T-45 (UAT-26 a UAT-28) está pendiente |
| 2026-12-05 | Ronda 1 del Cuestionador (7 objeciones): aplicadas 2 (T-44 a TDD, DT-20), 3 (SEG-12 en la Pi), 5 (DT-19), 6 (T-38) y 7 (UAT-14 a la Pi). La 1 queda como PA-3 (T-39 y T-40 `bloqueada`) y la 4 como PA-4 | Acta del Cuestionador técnico |
