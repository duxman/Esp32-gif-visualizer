# Changelog del panel LED de la Raspberry Pi

Formato: [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Versiones: SemVer 2.0.0.

## [1.0.1] - 2026-11-27

### Fixed

- Un solo registro del log (T-15, DA-3, RF-6, RF-13): `panel/LedMatrixAnimation.py` define `LOGGING_CONFIG` (un `RotatingFileHandler` en el logger raíz sobre `panel/animation_panel.log`, 25 MB y 5 copias, utf-8, nivel INFO) y la aplica con `logging.config.dictConfig` al arrancar. `Animation`, `AnimationServer` y `Panel` solo piden su logger. `Panel` ya no importa `logger` del módulo `venv`, así que sus trazas llegan al log. Importar un módulo ya no crea el archivo de log.

## [1.0.0] - 2026-11-27

### Added

- Versión y fecha del panel declaradas en `panel/LedMatrixAnimation.py` (`__version__`, `__date__`) y en `README.md` (DA-14).
