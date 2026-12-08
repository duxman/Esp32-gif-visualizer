# Graph Report - Esp32-gif-visualizer  (2026-12-08)

## Corpus Check
- 104 files · ~220,216 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 16 file(s) not represented in the graph (top: (none) 7, .pdn 4, .service 3)

## Summary
- 2052 nodes · 3881 edges · 110 communities (79 shown, 31 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 187 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `60b27f2e`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- main.cpp
- pil
- GifPlayer
- run.py
- Fichas
- Diseño: Panel LED de Navidad en Raspberry Pi (Python)
- F0-bis · 2026-11-22 · Recuentos de la reorganización sobre `f25ee46`
- Casos
- AnimationServer
- test_t39_gestion_imagenes.py
- config_path
- Config
- Manual de usuario: Esp32-gif-visualizer
- navidad/panel/LedMatrixAnimation.py
- Tareas: Panel Raspberry Pi, reorganización y arreglos
- Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos
- Config
- Estado del proyecto
- pil
- Panel
- test_t42_reiniciar_apagar.py
- test_t16_excepciones_log.py
- test_t15_log_unico.py
- test_t43_entregar_logs.py
- Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos
- Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos
- Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos
- test_caracterizacion_matriz_pintado.py
- Changelog del panel LED de la Raspberry Pi
- Animation
- pytest
- WebActions.py
- test_t25_configuracion_carpeta_codigo.py
- Panel LED de la Raspberry Pi
- test_t38_servidor_web_borde.py
- test_t46_instalador.py
- test_t44_pagina_imagenes.py
- test_t37_parada_sigterm.py
- test_t23_esperar_sin_reproducir.py
- app.js
- test_t40_subir_imagenes.py
- test_t22_omitir_archivos_rotos.py
- test_t41_editar_configuracion.py
- Any
- test_t17_rgb_sobre_negro.py
- WebServer.py
- Plan de pruebas funcionales: Panel Raspberry Pi, reorganización y arreglos
- arbol
- test_t35_apagado_por_plazo.py
- arbol
- os
- web
- Shutdown.py
- ._serve
- test_t21_errores_carga.py
- _registros
- temporales
- png_bytes
- web
- test_t19_reducir_gif.py
- raspberry-panel/panel/LedMatrixAnimation.py
- json
- Diseño: Visualizador de GIFs para ESP32 (firmware PlatformIO)
- Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos
- PanelStop
- PanelRequestHandler
- ImageLoadError
- comprobar_cabeceras
- ipToString
- Arquitectura: Panel Raspberry Pi, reorganización y arreglos
- Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos
- test_t18_gif_estatico.py
- _falso_servidor
- Cómo trabajamos
- AnimationServer
- Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos
- Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos
- test_t20_limites_pintado.py
- main_aislado
- sobrantes
- Any
- Any
- ._store_upload
- test_t24_numero_de_paneles.py
- png_de_tamano
- MainClass
- _load_config
- Respuesta
- Respuesta
- Entorno
- TimerFalso
- gif_frame_desbordado
- fixture
- raspberry-panel/install.sh
- subprocess
- AnimacionFalsa
- t46-instalador-ejemplo/install.sh
- test_uptime_seconds_sin_proc_uptime_falla_con_oserror
- test_estado_sin_tiempo_en_marcha_no_se_cae_y_da_null
- LedPanelCfg
- logging
- test_caracterizacion_debug.py
- image_dir
- parse_config_body

## God Nodes (most connected - your core abstractions)
1. `Fichas` - 47 edges
2. `peticion()` - 41 edges
3. `png_bytes()` - 41 edges
4. `entregado()` - 31 edges
5. `PanelRequestHandler` - 29 edges
6. `GifPlayer` - 28 edges
7. `poner()` - 27 edges
8. `Changelog del panel LED de la Raspberry Pi` - 25 edges
9. `arbol()` - 25 edges
10. `Bitácora` - 22 edges

## Surprising Connections (you probably didn't know these)
- `Decisiones técnicas` --references--> `ImageLoadError`  [INFERRED]
  doc/tareas/2026-11-22-panel-raspberry-arreglos.md → raspberry-panel/panel/Animation.py
- `Cambios` --references--> `config_path()`  [INFERRED]
  doc/tareas/2026-11-22-panel-raspberry-arreglos.md → raspberry-panel/panel/Config.py
- `Cómo trabajar con este código` --references--> `GifPlayer`  [INFERRED]
  doc/diseno/esp32-gif-visualizer.md → esp32/src/gif_player.h
- `Módulos` --references--> `GifPlayer`  [INFERRED]
  doc/diseno/esp32-gif-visualizer.md → esp32/src/gif_player.h
- `Bloque de cierre` --references--> `ImageLoadError`  [INFERRED]
  doc/decisiones-arquitectura.md → raspberry-panel/panel/Animation.py

## Import Cycles
- None detected.

## Communities (110 total, 31 thin omitted)

### Community 0 - "main.cpp"
Cohesion: 0.14
Nodes (14): Reglas implícitas, Zonas frágiles, applyNetworkConfig(), currentTimeString(), ensureGifsDir(), handleForceSync(), handleGetConfig(), handleGifList() (+6 more)

### Community 2 - "GifPlayer"
Cohesion: 0.10
Nodes (14): GifPlayer::loop(), GifPlayer::stop(), GIFDrawCallback(), GifPlayer, cfg, currentPath, gif, gifFile (+6 more)

### Community 3 - "run.py"
Cohesion: 0.06
Nodes (64): arbol_actual(), arbol_base(), _base(), _caida_registrada(), _cambios(), _carga(), clasificar(), _commit() (+56 more)

### Community 4 - "Fichas"
Cohesion: 0.05
Nodes (38): Fichas, T-01 · Recontar la reorganización sobre la línea base, T-02 · Registrar los documentos previos en un commit, T-03 · Sacar los .pyc del índice y ampliar .gitignore, T-04 · Eliminar los archivos duplicados, T-05 · Mover el firmware ESP32 a esp32/, T-06 · Mover el panel de la Raspberry a raspberry-panel/, T-07 · Archivar los archivos sin copia (+30 more)

### Community 5 - "Diseño: Panel LED de Navidad en Raspberry Pi (Python)"
Cohesion: 0.04
Nodes (44): Actores, Análisis: Panel Raspberry Pi, reorganización del repositorio y arreglos, AS-IS y TO-BE, Cambios, Casos de uso, Entradas y datos, Fuera de alcance, Glosario (+36 more)

### Community 6 - "F0-bis · 2026-11-22 · Recuentos de la reorganización sobre `f25ee46`"
Cohesion: 0.07
Nodes (26): 1. Recuento sobre `f25ee46`, 2026-11-14 · Reorganización del repositorio (opción A), 2026-11-27 · T-15 · Log único del panel (DA-3), cierre, 2026-12-08 · La salida del panel va al journal (cierre de la objeción 1 de T-26), 2. Lista 1 · los 12 `.pyc` que salen del índice en T-03 (`git ls-files "*__pycache__*"`), 3. Lista 2 · los 133 archivos que T-04 elimina con `git rm`, 4. Lo que se archiva (104) y lo que se conserva (52), 5. Finales de línea, `.gitignore` y zonas (C1) (+18 more)

### Community 7 - "Casos"
Cohesion: 0.11
Nodes (18): Casos, Limitaciones conocidas, PF-01 · Estructura nueva sin restos, PF-02 · `.gitignore` con rutas difíciles, PF-03 · Cada eliminado tiene un par idéntico, PF-04 · Cada único está archivado, PF-05 · Partición exacta, con nombres difíciles, PF-06 · La comprobación no es vacía (+10 more)

### Community 8 - "AnimationServer"
Cohesion: 0.11
Nodes (3): [1.0.10] - 2026-12-06, Fixed, AnimationServer

### Community 9 - "test_t39_gestion_imagenes.py"
Cohesion: 0.05
Nodes (55): candados_del_modulo(), comprobar_cabeceras(), comprobar_error_limpio(), denegar_carpeta(), envolver(), envuelta(), ruta_de(), entorno() (+47 more)

### Community 10 - "config_path"
Cohesion: 0.17
Nodes (11): Componentes, Impacto en lo existente, T-25 · Leer la configuración de la carpeta del código, T-38 · Servir la web local con su borde de seguridad, T-43 · Entregar los logs desde la API, [1.1.0] - 2026-12-06, [1.4.0] - 2026-12-06, Added (+3 more)

### Community 11 - "Config"
Cohesion: 0.12
Nodes (16): Config, apMode, gateway, led, mdnsEnabled, mdnsName, ntpEnabled, ntpServer (+8 more)

### Community 12 - "Manual de usuario: Esp32-gif-visualizer"
Cohesion: 0.12
Nodes (15): Abrir el código del panel de la Raspberry Pi, Abrir el firmware del ESP32, Antes de empezar, Cambios, Encontrar un archivo antiguo, Introducción, Limitaciones conocidas, Manual de usuario: Esp32-gif-visualizer (+7 more)

### Community 14 - "Tareas: Panel Raspberry Pi, reorganización y arreglos"
Cohesion: 0.20
Nodes (9): Alcance, Cambios, Decisiones técnicas, Fases, Preguntas abiertas, Requisitos, Resumen, Tablero (+1 more)

### Community 16 - "Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos"
Cohesion: 0.20
Nodes (9): Avisos, Cobertura de requisitos, Fallos y bloqueos, Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos, Pendientes, Por clase de prueba, Resultados, Resumen (+1 more)

### Community 17 - "Config"
Cohesion: 0.32
Nodes (5): Config, _escribir_config(), test_config_con_horas_apagado_invalido_carga_y_el_plazo_cae_a_5(), test_config_lee_horas_apagado(), test_config_sin_horas_apagado_no_falla_y_da_el_plazo_por_defecto()

### Community 19 - "Estado del proyecto"
Cohesion: 0.29
Nodes (6): Diseño de código existente, Dónde estamos, Estado del proyecto, Manuales de usuario, Tareas: Panel Raspberry Pi, reorganización y arreglos, Última prueba funcional

### Community 20 - "pil"
Cohesion: 0.12
Nodes (6): pausas(), servidor_con_tira(), crear(), TiraSimulada, ventanas(), mostrar_o_cortar()

### Community 22 - "test_t42_reiniciar_apagar.py"
Cohesion: 0.05
Nodes (51): arbol(), candados_del_modulo(), comprobar_cabeceras(), comprobar_error_limpio(), comprobar_orden(), Doble, entorno(), escapada() (+43 more)

### Community 24 - "test_t16_excepciones_log.py"
Cohesion: 0.06
Nodes (40): 2026-11-23 · Cierre de F0, 2026-11-23 · Cierre de F1, 2026-11-27 · Cierre de F2, 2026-11-27 · Decisión del usuario: seguir sin version.json, 2026-11-27 · Idea del usuario (fuera de alcance), 2026-12-05 · Ampliación pedida y respuestas del usuario, 2026-12-05 · Análisis ampliado aprobado; sin comité, 2026-12-05 · Cierre de F3 (+32 more)

### Community 25 - "test_t15_log_unico.py"
Cohesion: 0.13
Nodes (12): _arbol(), _config(), log_aplicado(), test_aplicar_la_configuracion_dos_veces_no_duplica_lineas(), test_bloque_main_aplica_dictconfig_con_la_constante_y_llama_a_main(), test_logging_config_define_un_unico_gestor_archivo_con_rotacion_por_tamano(), test_logging_config_es_dictconfig_v1_sin_desactivar_loggers_existentes(), test_logging_config_escribe_animation_panel_log_junto_al_codigo() (+4 more)

### Community 26 - "test_t43_entregar_logs.py"
Cohesion: 0.08
Nodes (54): arbol(), con_saltos(), contigua(), entorno(), entregado(), es_cola(), escribir_grande(), leer_lineas() (+46 more)

### Community 27 - "Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos"
Cohesion: 0.15
Nodes (12): Avisos, Cobertura de requisitos, Fallos y bloqueos, Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos, Pendientes, PF-14 · Un único gestor de archivo con rotación y su excepción escrita — falla, PF-16 · Configuración mal formada, incompleta o con paneles a 0 — falla, PF-17 · Valores absurdos en la configuración — falla (+4 more)

### Community 28 - "Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos"
Cohesion: 0.20
Nodes (9): Avisos, Cobertura de requisitos, Fallos y bloqueos, Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos, Pendientes, Por clase de prueba, Resultados, Resumen (+1 more)

### Community 29 - "Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos"
Cohesion: 0.20
Nodes (9): Avisos, Cobertura de requisitos, Fallos y bloqueos, Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos, Pendientes, Por clase de prueba, Resultados, Resumen (+1 more)

### Community 31 - "Changelog del panel LED de la Raspberry Pi"
Cohesion: 0.05
Nodes (37): [1.0.0] - 2026-11-27, [1.0.1] - 2026-11-27, [1.0.2] - 2026-12-05, [1.0.3] - 2026-12-06, [1.0.4] - 2026-12-06, [1.0.5] - 2026-12-06, [1.0.6] - 2026-12-06, [1.0.8] - 2026-12-06 (+29 more)

### Community 32 - "Animation"
Cohesion: 0.18
Nodes (3): Animation, _fitSize(), _toRgbOnBlack()

### Community 33 - "pytest"
Cohesion: 0.47
Nodes (3): _png(), test_C2_numero_de_frames_en_los_limites(), test_C2_pancarta_408x18_con_panel_de_48_da_73_frames_de_48x18_y_250_ms()

### Community 34 - "WebActions.py"
Cohesion: 0.13
Nodes (8): _check_content(), _check_gif(), _check_png(), _log_tail(), normalize_upload_name(), read_logs(), _skip_sub_blocks(), _strip_cr()

### Community 35 - "test_t25_configuracion_carpeta_codigo.py"
Cohesion: 0.12
Nodes (11): _config_valida(), _copia_de_config(), test_absoluta_ausente_da_filenotfound_con_esa_ruta(), test_clave_obligatoria_ausente_sigue_dando_keyerror(), test_config_path_con_variable_devuelve_su_valor(), test_firma_y_claves_no_cambian(), test_main_crea_config_con_lo_que_devuelve_config_path(), __init__() (+3 more)

### Community 36 - "Panel LED de la Raspberry Pi"
Cohesion: 0.14
Nodes (13): Antes de empezar, Ejecutar las pruebas, El apagado por plazo (`horas_apagado`), Guardar el entorno de la Pi como registro, Instalar o actualizar, La página web, Los logs, Panel LED de la Raspberry Pi (+5 more)

### Community 37 - "test_t38_servidor_web_borde.py"
Cohesion: 0.06
Nodes (51): comprobar_cabeceras(), con_token(), entorno(), _gestor_unico(), modulo_web(), pedir(), peticion(), Respuesta (+43 more)

### Community 38 - "test_t46_instalador.py"
Cohesion: 0.07
Nodes (56): T-26 · Definir las unidades systemd del panel como root, _asignaciones(), _cargar(), codigo(), _comando_de(), crudo(), ejecutable(), _expandir() (+48 more)

### Community 39 - "test_t44_pagina_imagenes.py"
Cohesion: 0.05
Nodes (26): atributo(), css(), etiquetas(), get(), html(), js(), leer(), pedir() (+18 more)

### Community 40 - "test_t37_parada_sigterm.py"
Cohesion: 0.06
Nodes (21): carpeta(), _comprobar_log_de_parada(), _comprobar_tira_apagada(), _config(), escenario(), fabrica(), parar_en_pausa(), manejadores() (+13 more)

### Community 41 - "test_t23_esperar_sin_reproducir.py"
Cohesion: 0.11
Nodes (18): _avisos(), _contiene_numero(), esperas(), _gif_animado(), ListaCorta, _png_corrupto(), _png_valido(), _principal() (+10 more)

### Community 42 - "app.js"
Cohesion: 0.12
Nodes (43): Avisos, Cobertura de requisitos, Evidencia automática, Fallos y bloqueos, Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos, No verificado (paso exacto para el usuario), Pendientes, Resultados (+35 more)

### Community 43 - "test_t40_subir_imagenes.py"
Cohesion: 0.09
Nodes (21): candados_del_modulo(), gif_bytes(), gif_dos_frames_grandes(), gif_truncado(), gif_un_frame(), instantanea(), png_corrupto(), png_solido() (+13 more)

### Community 44 - "test_t22_omitir_archivos_rotos.py"
Cohesion: 0.19
Nodes (15): _errores(), _gif_animado(), _gif_truncado(), _png_corrupto(), _png_valido(), _principal(), ServidorDoble, test_archivo_vacio_o_de_nombre_hostil_que_no_carga_se_omite_sin_caer() (+7 more)

### Community 45 - "test_t41_editar_configuracion.py"
Cohesion: 0.09
Nodes (6): candados_del_modulo(), _generar(), test_estado_con_valores_hostiles_en_el_archivo_responde_200(), test_put_con_el_candado_unico_tomado_espera_y_al_soltarlo_termina(), test_put_fuzz_con_semilla_solo_guarda_lo_valido_y_el_archivo_siempre_es_coherente(), _valido()

### Community 46 - "Any"
Cohesion: 0.15
Nodes (8): _config_file(), _deadline(), _finite(), _load_config(), panel_status(), update_config(), _uptime(), _visible()

### Community 47 - "test_t17_rgb_sobre_negro.py"
Cohesion: 0.21
Nodes (17): _animacion(), _assert_todos_rgb(), _gif_animado_transparente(), _led(), _paleta(), test_gif_animado_con_transparencia_compone_sus_frames_sobre_negro(), test_gif_de_un_frame_en_paleta_genera_frames_rgb(), test_png_ancho_transparente_se_compone_en_todos_los_frames() (+9 more)

### Community 48 - "WebServer.py"
Cohesion: 0.16
Nodes (4): build_logging_config(), main(), setup_logging(), web_log_path()

### Community 49 - "Plan de pruebas funcionales: Panel Raspberry Pi, reorganización y arreglos"
Cohesion: 0.13
Nodes (9): Cambios, Entorno y precondiciones, Fuera de alcance, Inventario de entradas, Plan de pruebas funcionales: Panel Raspberry Pi, reorganización y arreglos, Preguntas abiertas, Requisitos, test_el_servidor_escucha_en_todas_las_interfaces_ipv4_puerto_8080() (+1 more)

### Community 50 - "arbol"
Cohesion: 0.16
Nodes (17): arbol(), gif_de_frames(), peticion_subida(), rechazada(), test_con_el_directorio_relativo_o_de_otro_tipo_sube_a_default_image_dir(), test_con_la_configuracion_ilegible_sube_a_default_image_dir_con_warning(), test_contenido_falso_o_corrupto_da_400_y_no_deja_nada(), test_cuerpo_mas_corto_que_su_content_length_da_400_sin_colgarse() (+9 more)

### Community 51 - "test_t35_apagado_por_plazo.py"
Cohesion: 0.11
Nodes (4): _config_main(), test_main_con_debug_1_no_activa_el_apagado(), test_main_pasa_el_plazo_validado_y_activo_con_hardware_y_debug_0(), test_main_valida_el_plazo_con_deadline_hours()

### Community 52 - "arbol"
Cohesion: 0.16
Nodes (18): arbol(), rechazada(), test_estado_es_de_solo_lectura_no_crea_ni_cambia_nada(), test_estado_plazo_h_sigue_deadline_hours_de_rn15(), test_estado_vencido_cuando_el_tiempo_en_marcha_alcanza_el_plazo_incluido_el_limite(), test_put_clave_no_editable_da_400_con_el_campo_y_no_cambia_nada(), test_put_clave_oculta_o_visible_no_editable_no_se_acepta_ni_con_valor_valido(), test_put_con_dos_campos_invalidos_nombra_uno_de_ellos_y_no_cambia_nada() (+10 more)

### Community 53 - "os"
Cohesion: 0.16
Nodes (10): ActionError, _checked_dir(), delete_image(), list_images(), read_image(), _regular_file(), _remove_temporary(), upload_image() (+2 more)

### Community 54 - "web"
Cohesion: 0.11
Nodes (10): entorno(), modulos(), peticion(), registro_restaurado(), web(), en_carpeta(), get(), mkstemp() (+2 more)

### Community 55 - "Shutdown.py"
Cohesion: 0.16
Nodes (11): Decisiones, Interfaces y contratos, Lo que no se decide aquí, T-35 · Apagar la Pi al vencer el plazo configurado, T-41 · Editar la configuración desde la API, [1.7.0] - 2026-12-06, Added, deadline_hours() (+3 more)

### Community 57 - "test_t21_errores_carga.py"
Cohesion: 0.22
Nodes (13): _animacion(), _comprobar_traduccion(), _gif_animado(), _imagen_valida(), test_archivo_de_longitud_cero_lanza_image_load_error(), test_gif_animado_truncado_lanza_y_no_entrega_frames_parciales(), test_gif_con_cuerpo_corrupto_lanza_image_load_error(), test_gif_valido_estatico_y_animado_no_lanza() (+5 more)

### Community 58 - "_registros"
Cohesion: 0.16
Nodes (18): _mensajes(), _registros(), test_activo_con_plazo_no_vencido_crea_un_timer_demonio_con_lo_que_falta(), test_activo_sin_poder_leer_el_tiempo_deja_error_y_no_programa(), test_al_vencer_el_timer_ordena_el_apagado_e_informa_del_tiempo_en_marcha(), test_con_el_plazo_vencido_o_en_el_limite_exacto_ordena_el_apagado_en_el_acto(), test_deadline_hours_acepta_de_0_25_a_24_incluidos_los_extremos(), test_deadline_hours_con_cero_o_ausente_da_5_sin_warning() (+10 more)

### Community 59 - "temporales"
Cohesion: 0.13
Nodes (16): _catalogo(), comprobar_cabeceras(), comprobar_error_limpio(), escapada(), temporales(), test_carpeta_inexistente_da_503_sin_ruta_en_el_cuerpo_y_no_la_crea(), test_con_la_configuracion_ilegible_y_sin_carpeta_por_defecto_da_503(), test_directorio_que_es_un_archivo_da_503() (+8 more)

### Community 60 - "png_bytes"
Cohesion: 0.13
Nodes (16): animacion(), _en_paralelo(), png_bytes(), test_animation_con_image_load_error_o_sin_frames_da_400_y_con_un_frame_se_publica(), test_arreglar_la_configuracion_vale_sin_reiniciar_la_web(), test_con_espacio_de_sobra_se_publica(), test_con_la_configuracion_ausente_sube_a_default_image_dir(), test_el_nombre_no_inyecta_lineas_falsas_en_el_registro() (+8 more)

### Community 61 - "web"
Cohesion: 0.15
Nodes (9): normal(), peticion_get(), peticion_put(), web(), estado(), mkstemp(), put(), put_bytes() (+1 more)

### Community 62 - "test_t19_reducir_gif.py"
Cohesion: 0.29
Nodes (10): _animacion(), _gif_animado(), _gif_estatico(), _tablero(), test_gif_animado_mayor_se_reduce_con_todos_los_frames_iguales(), test_gif_animado_que_cabe_no_se_toca(), test_gif_no_animado_mayor_se_reduce_y_da_un_frame(), test_la_reduccion_no_crea_colores_que_no_esten_en_el_gif() (+2 more)

### Community 63 - "raspberry-panel/panel/LedMatrixAnimation.py"
Cohesion: 0.17
Nodes (3): _handle_sigterm(), main(), _turn_off_strip()

### Community 64 - "json"
Cohesion: 0.12
Nodes (3): Config, _FakeSub, jc()

### Community 65 - "Diseño: Visualizador de GIFs para ESP32 (firmware PlatformIO)"
Cohesion: 0.15
Nodes (13): Cambios, Contexto y límites, Contratos externos, Cómo trabajar con este código, Decisiones deducidas, Diseño: Visualizador de GIFs para ESP32 (firmware PlatformIO), Finalidad, Funcionalidades (+5 more)

### Community 66 - "Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos"
Cohesion: 0.14
Nodes (13): Avisos, Cobertura de requisitos, Fallos y bloqueos, Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos, Pendientes, PF-13 · El arranque deja la traza de Panel en el log — falla, PF-14 · Un único gestor de archivo con rotación y su excepción escrita — falla, PF-15 · Toda caída queda registrada; las paradas normales no — falla (+5 more)

### Community 67 - "PanelStop"
Cohesion: 0.17
Nodes (11): Errores, concurrencia y seguridad, Riesgos, 2026-12-05 · Arquitectura de la ampliación del panel: instalador, apagado por la aplicación y web de gestión, Acta de cuestionamiento · 2026-12-05 · Ampliación, rondas 1 y 2, Alternativas descartadas, Bloque de cierre, Decisiones del usuario (2026-12-05), T-37 · Dejar la tira apagada al recibir SIGTERM (+3 more)

### Community 69 - "ImageLoadError"
Cohesion: 0.17
Nodes (11): Atributos de calidad, 2026-11-22 · Arquitectura de los arreglos del panel de la Raspberry Pi, Acta de cuestionamiento · 2026-11-22 · Arquitectura de los arreglos del panel de la Raspberry Pi (rondas 1 y 2), Alternativas descartadas, Bloque de cierre, Excepciones a prácticas declaradas (aceptadas por el usuario el 2026-11-22), T-21 · Traducir los errores de carga de imágenes, T-40 · Subir imágenes validadas desde la API (+3 more)

### Community 70 - "comprobar_cabeceras"
Cohesion: 0.17
Nodes (11): comprobar_cabeceras(), comprobar_error_limpio(), _dejar_ilegible(), escapada(), test_estado_con_la_configuracion_ilegible_da_null_y_el_tipo_del_error_sin_rutas(), test_estado_da_las_seis_claves_y_las_cabeceras_de_seguridad(), test_estado_no_muestra_directorio_ni_debug_ni_rutas(), test_put_con_la_configuracion_ilegible_no_guarda_nada() (+3 more)

### Community 71 - "ipToString"
Cohesion: 0.18
Nodes (13): Datos y estado, Flujos, handlePostConfig(), ipToString(), loadConfig(), parseHHMM(), saveConfig(), ScheduleEntry (+5 more)

### Community 72 - "Arquitectura: Panel Raspberry Pi, reorganización y arreglos"
Cohesion: 0.20
Nodes (9): Alternativas, Arquitectura: Panel Raspberry Pi, reorganización y arreglos, Cambios, Contexto y alcance, Datos, Plataformas y versiones, Preguntas abiertas, Restricciones (+1 more)

### Community 73 - "Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos"
Cohesion: 0.17
Nodes (11): Avisos, Cobertura de requisitos, Fallos y bloqueos, Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos, Pendientes, PF-16 · Configuración mal formada, incompleta o con paneles a 0 — falla, PF-17 · Valores absurdos en la configuración — falla, Por clase de prueba (+3 more)

### Community 74 - "test_t18_gif_estatico.py"
Cohesion: 0.32
Nodes (8): _animacion(), _gif_un_frame(), _led(), test_generar_frames_dos_veces_da_el_mismo_resultado(), test_gif_animado_sigue_como_antes(), test_gif_de_un_frame_con_transparencia_deja_el_led_apagado(), test_gif_de_un_frame_que_cabe_genera_un_frame_estatico_rgb(), test_gif_de_un_frame_se_pinta_arriba_a_la_izquierda()

### Community 75 - "_falso_servidor"
Cohesion: 0.20
Nodes (7): _ensuciar(), _falso_servidor(), crear(), test_al_arrancar_main_borra_los_subida_antes_de_abrir_el_puerto_y_solo_esos(), test_la_purga_usa_la_carpeta_por_defecto_si_la_configuracion_no_se_lee_y_lo_anota(), test_la_web_arranca_aunque_no_pueda_borrar_los_subida_y_lo_anota(), test_purge_uploads_borra_solo_los_subida_y_no_lanza_aunque_no_haya_ninguno()

### Community 76 - "Cómo trabajamos"
Cohesion: 0.20
Nodes (9): Avanzar sin parar, Cómo trabajamos, Documentación, Grafo del proyecto, Hacer lo justo, Modos, Seguridad, Si eres un agente con encargo (+1 more)

### Community 78 - "Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos"
Cohesion: 0.20
Nodes (9): Avisos, Cobertura de requisitos, Fallos y bloqueos, Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos, Pendientes, Por clase de prueba, Resultados, Resumen (+1 more)

### Community 79 - "Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos"
Cohesion: 0.20
Nodes (9): Avisos, Cobertura de requisitos, Fallos y bloqueos, Informe de pruebas funcionales: Panel Raspberry Pi: reorganización y arreglos, Pendientes, Por clase de prueba, Resultados, Resumen (+1 more)

### Community 80 - "test_t20_limites_pintado.py"
Cohesion: 0.38
Nodes (7): _frame(), _reproducir(), test_el_limite_sale_del_ancho_del_panel_y_no_de_un_numero_fijo(), test_frame_100x100_en_panel_48x18_solo_llega_el_pixel_47_0(), test_frame_ancho_100x10_no_desborda_a_las_filas_de_abajo(), test_frame_menor_que_el_panel_pinta_en_su_sitio(), test_frame_solo_mas_alto_que_el_panel_pinta_las_18_filas()

### Community 82 - "sobrantes"
Cohesion: 0.20
Nodes (6): _eventos(), sobrantes(), test_put_dos_hilos_sobre_claves_distintas_no_pierden_ninguna_actualizacion(), test_put_escribe_con_temporal_modo_0664_fsync_y_un_solo_replace_en_ese_orden(), test_put_muchos_hilos_a_la_vez_dejan_un_archivo_valido_con_uno_de_los_valores(), test_put_un_fallo_al_escribir_deja_el_archivo_anterior_intacto_y_se_recupera()

### Community 84 - "Any"
Cohesion: 0.15
Nodes (7): _check_changes(), _excerpt(), restart_panel(), _run_system_command(), shutdown_pi(), _stderr_excerpt(), _valid_value()

### Community 86 - "test_t24_numero_de_paneles.py"
Cohesion: 0.31
Nodes (4): _seis(), test_seis_paneles_cada_uno_se_enciende_2_s_con_su_color_ciclico(), test_seis_paneles_el_log_de_startanimation_da_los_leds_de_los_seis(), test_seis_paneles_el_nombre_en_el_log_usa_el_mismo_indice_que_el_color()

### Community 87 - "png_de_tamano"
Cohesion: 0.25
Nodes (6): png_con_cabecera(), png_de_tamano(), test_el_tamano_exacto_de_5_mb_se_admite(), test_png_que_declara_dimensiones_gigantes_se_rechaza_sin_caerse(), test_un_byte_por_encima_de_5_mb_se_rechaza_sin_crear_nada(), _trozo_png()

### Community 96 - "fixture"
Cohesion: 0.33
Nodes (3): entorno(), modulos(), registro_restaurado()

### Community 97 - "raspberry-panel/install.sh"
Cohesion: 0.60
Nodes (3): fallar(), paso(), install.sh script

### Community 105 - "LedPanelCfg"
Cohesion: 0.20
Nodes (8): LedPanelCfg, chainX, chainY, firstCorner, panelHeight, panelWidth, pin, serpentine

### Community 107 - "test_caracterizacion_debug.py"
Cohesion: 0.60
Nodes (3): _pancarta(), test_con_debug_1_el_bucle_usa_startAnimationTest_y_no_prueba_los_paneles(), test_startAnimationTest_muestra_una_ventana_por_frame_escalada_x10()

## Knowledge Gaps
- **33 isolated node(s):** `apMode`, `gateway`, `led`, `mdnsEnabled`, `mdnsName` (+28 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 889 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **31 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Diseño: Visualizador de GIFs para ESP32 (firmware PlatformIO)` connect `Diseño: Visualizador de GIFs para ESP32 (firmware PlatformIO)` to `main.cpp`, `Diseño: Panel LED de Navidad en Raspberry Pi (Python)`, `ipToString`?**
  _High betweenness centrality (0.057) - this node is a cross-community bridge._
- **What connects `apMode`, `gateway`, `led` to the rest of the system?**
  _33 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `main.cpp` be split into smaller, more focused modules?**
  _Cohesion score 0.14492753623188406 - nodes in this community are weakly interconnected._
- **Why does `config_path()` connect `config_path` to `json`, `PanelStop`, `Tareas: Panel Raspberry Pi, reorganización y arreglos`, `Shutdown.py`?**
  _High betweenness centrality (0.052) - this node is a cross-community bridge._
- **Should `GifPlayer` be split into smaller, more focused modules?**
  _Cohesion score 0.0967741935483871 - nodes in this community are weakly interconnected._
- **Why does `Fichas` connect `Fichas` to `PanelStop`, `ImageLoadError`, `test_t46_instalador.py`, `config_path`, `Tareas: Panel Raspberry Pi, reorganización y arreglos`, `Shutdown.py`?**
  _High betweenness centrality (0.040) - this node is a cross-community bridge._
- **Should `run.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06442577030812324 - nodes in this community are weakly interconnected._