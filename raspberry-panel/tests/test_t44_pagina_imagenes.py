# -*- coding: utf-8 -*-
# Versión: 1.0.0
# Última modificación: 2026-12-06 20:08 +01:00
# Función: pruebas unitarias estáticas de T-44 (RF-22, RF-23, RF-24, SEG-1, SEG-6, SEG-10): la página web/index.html, app.js y estilo.css y su servicio por WebServer.py.
"""Pruebas de T-44 (DA-21, DT-20): página de gestión de imágenes, comprobada sin navegador.

Esperado (ficha de T-44 «Hecho cuando», RF-22 a RF-24, SEG-1, SEG-6 y SEG-10, UAT-23 a UAT-25 y
UAT-27 del análisis; DA-20 y DA-21 de la arquitectura):

* ``raspberry-panel/panel/web/`` tiene ``index.html``, ``app.js`` y ``estilo.css``.
* ``app.js`` no usa ``innerHTML``, ``outerHTML``, ``insertAdjacentHTML``, ``document.write``,
  ``eval`` ni ``new Function``: construye la lista con ``createElement`` y ``textContent``.
* ``index.html`` no tiene ``<script>`` sin ``src``, ``<style>``, ``style=`` ni ``on*=`` (la CSP
  ``default-src 'self'`` los bloquea).
* Ninguno de los tres archivos contiene ``http://`` ni ``https://`` (SEG-10).
* ``app.js`` sube como ``application/octet-stream`` con ``X-CSRF-Token`` y no envía un archivo de
  más de 5242880 B (la ficha, DA-21 y RN-18).
* WebServer sirve los tres archivos tal cual desde un diccionario fijo, con la CSP, ``nosniff`` y
  ``no-store`` del borde.

LO QUE ESTAS PRUEBAS NO PUEDEN COMPROBAR (no hay ejecutor de JavaScript, DT-20/AC-3): que la lista
se pinte, que el ``confirm()`` salga antes de borrar, que el 413 o el 403 se traten bien, que a
360 px no haya desplazamiento horizontal, el orden de tabulación, el foco visible y el contraste.
Todo eso es UAT-23 a UAT-25 manual en la verificación de F5 y en T-45. Aquí solo se comprueba su
huella estática (que el código lo mencione y que no haya nada que lo impida).

CONTRATO QUE ESTAS PRUEBAS FIJAN (criterio mínimo por defecto, no está en la arquitectura; anótalo
en «Notas» de T-44 antes de implementar):

* Tamaños: cada archivo <= 100 KiB y el total <= 200 KiB (página para una Pi, sin librerías).
* Los archivos son UTF-8 estricto, sin NUL ni BOM.
* El testigo se lee de la clave ``token`` de ``/api/estado`` (así lo entrega WebServer.py).
* ``app.js`` no usa almacenamiento del navegador (``localStorage``, ``sessionStorage``,
  ``document.cookie``, ``indexedDB``), ni ``XMLHttpRequest``, ``WebSocket``, ``EventSource``,
  ``sendBeacon``, ``importScripts``, ``import()``, ``postMessage`` ni ``window.open``, ni lee
  ``location.hash``, ``location.search``, ``document.referrer`` ni ``window.name`` (SEG-6, SEG-10,
  DOM XSS). No usa ``FormData`` (la subida va sin ``multipart``, DA-21) ni ``blob:``/``data:``
  (la CSP ``default-src 'self'`` bloquearía la vista previa): la vista previa es
  ``/api/imagenes/<nombre>``.
* El nombre de archivo va a una URL solo con ``encodeURIComponent``.
* Estados: la página tiene texto «cargando», un texto de lista vacía y una zona de aviso con
  ``aria-live`` o ``role="status"``/``role="alert"``.
* La página dice que lo subido o borrado se aplica al reiniciar («reinici…») y ante un 403 pide
  recargar («recarg…»).
* Accesibilidad mínima: ``<html lang="es">``, ``<title>`` no vacío, meta ``viewport`` con
  ``width=device-width``, cada ``<input>`` visible con ``<label for>`` o ``aria-label``, el
  ``input`` de archivo con ``accept``, y el CSS no quita el contorno de foco (``outline: none``)
  y define ``:focus`` o ``:focus-visible``.
* Diseño de una columna: ningún ``width``/``min-width`` fijo en ``px`` mayor de 360 y las imágenes
  con ``max-width: 100%``.
* Sin datos personales (SEG-6): ningún ``input`` de tipo ``password``, ``email``, ``tel`` ni
  ``autocomplete`` con datos de persona.

Preguntas abiertas que NO se prueban: el texto exacto de los avisos, los ids de los elementos, el
orden de las funciones, el tamaño de la vista previa, cómo se presenta el motivo de un rechazo
(solo se exige que ``app.js`` lea el campo ``error`` del JSON y lo pinte con ``textContent``) y si
la lista se refresca sola tras subir o borrar.

Seguridad de las pruebas: el servidor solo escucha en 127.0.0.1 con puerto efímero; todo se copia
a una carpeta temporal; ``PANEL_CONFIG`` apunta a una copia temporal; ``subprocess`` y ``os.system``
son trampas. Variable ``T44_WEB_DIR``: solo para validar estas pruebas contra una página de
ejemplo fuera del producto; sin ella se prueba ``raspberry-panel/panel/web``.
"""
import json
import logging
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ_PANEL = Path(__file__).resolve().parents[1]
CODIGO = RAIZ_PANEL / "panel"
WEB = Path(os.environ.get("T44_WEB_DIR") or (CODIGO / "web"))
NOMBRES = ("index.html", "app.js", "estilo.css")

CSP = "default-src 'self'; frame-ancestors 'none'"
IP = "127.0.0.1"
LIMITE = 5242880
MAX_ARCHIVO = 100 * 1024
MAX_TOTAL = 200 * 1024
TIPOS = {
    "/": "text/html; charset=utf-8",
    "/app.js": "text/javascript; charset=utf-8",
    "/estilo.css": "text/css; charset=utf-8",
}
ARCHIVO_DE = {"/": "index.html", "/app.js": "app.js", "/estilo.css": "estilo.css"}


# --------------------------------------------------------------------------- utilidades


def leer(nombre):
    """Texto del archivo de la página; falla con un mensaje claro si no existe (rojo de T-44)."""
    ruta = WEB / nombre
    if not ruta.is_file():
        pytest.fail("%s no existe (T-44 lo crea)" % ruta)
    return ruta.read_bytes().decode("utf-8")  # UTF-8 estricto: si no, falla


@pytest.fixture
def html():
    return leer("index.html")


@pytest.fixture
def js():
    return leer("app.js")


@pytest.fixture
def css():
    return leer("estilo.css")


def etiquetas(texto, nombre):
    """Todas las etiquetas de apertura ``<nombre ...>`` (texto de la etiqueta, sin el contenido)."""
    return re.findall(r"<%s\b[^>]*>" % nombre, texto, flags=re.I)


def atributo(etiqueta, nombre):
    m = re.search(r"\s%s\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s>]+))" % re.escape(nombre), etiqueta, flags=re.I)
    if not m:
        return None
    return next(g for g in m.groups()[1:] if g is not None)


# --------------------------------------------------------------------------- existencia y forma


def test_existen_los_tres_archivos_no_vacios():
    # Ficha «Archivos»; DA-21.
    faltan = [n for n in NOMBRES if not (WEB / n).is_file()]
    assert not faltan, "faltan en %s: %s" % (WEB, faltan)
    vacios = [n for n in NOMBRES if (WEB / n).stat().st_size == 0]
    assert not vacios, "vacíos: %s" % vacios


@pytest.mark.parametrize("nombre", NOMBRES)
def test_archivo_utf8_estricto_sin_nul_ni_bom(nombre):
    ruta = WEB / nombre
    assert ruta.is_file(), "%s no existe (T-44 lo crea)" % ruta
    datos = ruta.read_bytes()
    datos.decode("utf-8")  # estricto
    assert b"\x00" not in datos, "bytes nulos en %s" % nombre
    assert not datos.startswith(b"\xef\xbb\xbf"), "BOM en %s" % nombre


def test_tamano_razonable_sin_librerias():
    # Criterio mínimo por defecto (docstring): sin librerías de terceros embebidas.
    tamanos = {}
    for n in NOMBRES:
        assert (WEB / n).is_file(), "%s no existe (T-44 lo crea)" % (WEB / n)
        tamanos[n] = (WEB / n).stat().st_size
    for n, t in tamanos.items():
        assert t <= MAX_ARCHIVO, "%s pesa %d B (> %d)" % (n, t, MAX_ARCHIVO)
    assert sum(tamanos.values()) <= MAX_TOTAL


def test_ningun_otro_archivo_ni_subcarpeta_en_web():
    # DA-21: «Tres archivos». Nada de librerías ni fuentes junto a la página.
    assert WEB.is_dir(), "%s no existe (T-44 lo crea)" % WEB
    sobran = sorted(p.name for p in WEB.iterdir() if p.name not in NOMBRES and p.name != "__pycache__")
    assert sobran == [], "sobran en web/: %s" % sobran


# --------------------------------------------------------------------------- SEG-1: XSS (app.js)

PROHIBIDO_JS = [
    ("innerHTML", r"innerHTML"),
    ("outerHTML", r"outerHTML"),
    ("insertAdjacentHTML", r"insertAdjacentHTML"),
    ("document.write", r"document\s*\.\s*write(ln)?\b"),
    ("eval", r"\beval\b"),
    ("new Function", r"new\s+Function\b"),
    ("Function(", r"(?<![\w.$])Function\s*\("),
    ("setTimeout/setInterval con texto", r"set(Timeout|Interval)\s*\(\s*['\"`]"),
    ("srcdoc", r"srcdoc"),
    ("jQuery .html(", r"\.html\s*\("),
    ("createContextualFragment", r"createContextualFragment"),
    ("DOMParser", r"DOMParser"),
]


@pytest.mark.parametrize("etiqueta,patron", PROHIBIDO_JS, ids=[p[0] for p in PROHIBIDO_JS])
def test_app_js_sin_api_que_interprete_html_o_codigo(js, etiqueta, patron):
    # Ficha, criterio 1 (SEG-1, UAT-27); frontend-seguridad §1. Se mira todo el texto, comentarios incluidos.
    assert not re.search(patron, js), "app.js contiene %s" % etiqueta


def test_app_js_construye_el_dom_con_createelement_y_textcontent(js):
    assert "createElement" in js
    assert "textContent" in js


def test_app_js_no_lee_entradas_hostiles_del_navegador(js):
    # DOM XSS: la página no necesita la URL, el referrer ni window.name.
    for patron in (r"location\s*\.\s*(hash|search)", r"document\s*\.\s*referrer", r"window\s*\.\s*name\b",
                   r"postMessage", r"window\s*\.\s*open\b", r"\bopen\s*\(\s*['\"`]http"):
        assert not re.search(patron, js), "app.js usa %s" % patron


def test_nombre_de_archivo_solo_va_a_la_url_con_encodeuricomponent(js):
    # UAT-25 (../configuracion.json) y UAT-27: un nombre hostil no puede romper la ruta ni la consulta.
    assert "encodeURIComponent" in js
    sin_codificar = [
        r"""['"`]/api/imagenes/['"`]\s*\+\s*(?!\s*encodeURIComponent)""",
        r"""/api/imagenes/\$\{(?!\s*encodeURIComponent)""",
        r"""['"`]/api/imagenes\?nombre=['"`]\s*\+\s*(?!\s*encodeURIComponent)""",
        r"""/api/imagenes\?nombre=\$\{(?!\s*encodeURIComponent)""",
    ]
    for patron in sin_codificar:
        assert not re.search(patron, js), "nombre sin encodeURIComponent: %s" % patron


# --------------------------------------------------------------------------- CSP (index.html)


def test_index_html_sin_script_en_linea(html):
    # Ficha, criterio 2: la CSP default-src 'self' bloquea los scripts en línea.
    scripts = re.findall(r"<script\b([^>]*)>(.*?)</script\s*>", html, flags=re.I | re.S)
    assert scripts, "index.html no carga ningún script"
    for atrs, cuerpo in scripts:
        assert re.search(r"\ssrc\s*=", atrs, flags=re.I), "<script> sin src"
        assert cuerpo.strip() == "", "<script src> con código dentro"
    assert len(re.findall(r"<script\b", html, flags=re.I)) == len(scripts), "<script> sin cerrar o anidado"


def test_index_html_sin_style_ni_atributos_style_ni_on(html):
    assert not re.search(r"<style\b", html, flags=re.I), "etiqueta <style>"
    assert not re.search(r"\sstyle\s*=", html, flags=re.I), "atributo style="
    assert not re.search(r"\son[a-z]+\s*=", html, flags=re.I), "atributo on*="
    assert not re.search(r"javascript\s*:", html, flags=re.I), "URL javascript:"
    assert not re.search(r"<(iframe|object|embed|applet|form\b[^>]*\saction)", html, flags=re.I)


def test_index_html_solo_referencia_sus_dos_archivos(html):
    # DA-21; SEG-10: ningún recurso externo ni data:/blob:.
    scripts = [atributo(e, "src") for e in etiquetas(html, "script")]
    assert [s.lstrip("./").lstrip("/") for s in scripts] == ["app.js"], scripts
    hojas = [atributo(e, "href") for e in etiquetas(html, "link") if "stylesheet" in (atributo(e, "rel") or "").lower()]
    assert [h.lstrip("./").lstrip("/") for h in hojas] == ["estilo.css"], hojas
    for e in etiquetas(html, "link") + etiquetas(html, "img") + etiquetas(html, "source") + etiquetas(html, "a"):
        for nombre in ("href", "src", "srcset"):
            valor = (atributo(e, nombre) or "").strip().lower()
            assert not re.match(r"(//|[a-z][a-z0-9+.-]*:)", valor), "referencia externa: %s" % e


def test_app_js_y_css_sin_recursos_ajenos_ni_importaciones():
    for nombre in ("app.js", "estilo.css"):
        texto = leer(nombre)
        assert not re.search(r"@import\b", texto), "@import en %s" % nombre
        assert not re.search(r"url\(\s*['\"]?\s*(//|[a-z][a-z0-9+.-]*:)", texto, flags=re.I), "url() externa en %s" % nombre
        assert not re.search(r"(?<![\w.])import\s*\(|\bimportScripts\b|^\s*import\s", texto, flags=re.M), "import en %s" % nombre
    js = leer("app.js")
    assert "blob:" not in js and "data:" not in js, "la CSP default-src 'self' bloquea blob: y data:"
    assert "createObjectURL" not in js, "la vista previa no puede ser un blob: (CSP)"
    assert not re.search(r"""setAttribute\s*\(\s*['"]style['"]""", js, flags=re.I), "style en línea (CSP)"


@pytest.mark.parametrize("nombre", NOMBRES)
def test_ni_http_ni_https_ni_websockets_en_ningun_archivo(nombre):
    # Ficha, criterio 3 (SEG-10); frontend-seguridad §2.
    texto = leer(nombre)
    for prohibido in ("http://", "https://", "ws://", "wss://", "HTTP://", "HTTPS://"):
        assert prohibido not in texto, "%s contiene %s" % (nombre, prohibido)
    assert not re.search(r"""['"`]\s*//[\w.-]+\.""", texto), "URL con protocolo implícito en %s" % nombre


def test_sin_apis_de_red_que_no_sean_fetch_a_la_api_propia(js):
    for patron in (r"XMLHttpRequest", r"WebSocket", r"EventSource", r"sendBeacon", r"navigator\s*\.\s*serviceWorker",
                   r"""credentials\s*:\s*['"]include""", r"""mode\s*:\s*['"]no-cors"""):
        assert not re.search(patron, js), "app.js usa %s" % patron
    assert "fetch(" in js
    for m in re.finditer(r"fetch\s*\(\s*(['\"`])([^'\"`]*)\1", js):
        assert m.group(2).startswith("/api/"), "fetch a un destino que no es la API propia: %s" % m.group(2)


# --------------------------------------------------------------------------- SEG-6: sin datos personales


def test_la_pagina_no_guarda_nada_en_el_navegador(js):
    for patron in (r"localStorage", r"sessionStorage", r"indexedDB", r"document\s*\.\s*cookie", r"caches\b\s*\.",
                   r"geolocation", r"mediaDevices", r"getUserMedia"):
        assert not re.search(patron, js), "app.js usa %s" % patron


def test_la_pagina_no_pide_datos_personales(html):
    for e in etiquetas(html, "input"):
        tipo = (atributo(e, "type") or "text").lower()
        assert tipo not in ("password", "email", "tel", "url", "search", "date", "datetime-local", "month", "week"), e
        assert atributo(e, "autocomplete") in (None, "off"), "autocomplete con datos de persona: %s" % e
    assert not re.search(r"type\s*=\s*['\"]?password", html, flags=re.I)
    assert not re.search(r"""autocomplete\s*=\s*['"](?!off)""", html, flags=re.I)


# --------------------------------------------------------------------------- testigo y subida


def test_las_mutaciones_llevan_el_testigo_en_la_cabecera(js):
    # DA-21: «Pide el testigo a /api/estado al cargar y lo manda en X-CSRF-Token en cada acción».
    assert "/api/estado" in js
    assert "X-CSRF-Token" in js
    assert re.search(r"\.token\b|\[\s*['\"]token['\"]\s*\]", js), "no lee la clave token de /api/estado"
    # El testigo no viaja en la URL ni se guarda en el DOM visible.
    assert not re.search(r"""[?&](token|csrf)[\w_]*=""", js, flags=re.I), "testigo en la URL"
    # Cada petición con método de escritura está en el código: POST y DELETE.
    assert re.search(r"""['"]POST['"]""", js)
    assert re.search(r"""['"]DELETE['"]""", js)
    assert not re.search(r"""method\s*:\s*['"](GET|get)['"][^}]*body""", js), "GET con cuerpo"


def test_la_subida_es_octet_stream_sin_multipart(js):
    # Ficha, criterio 4; DA-21.
    assert "application/octet-stream" in js
    assert "Content-Type" in js
    assert "FormData" not in js and "multipart" not in js.lower()
    assert re.search(r"/api/imagenes\?nombre=", js), "la subida es POST /api/imagenes?nombre="


def test_la_subida_se_corta_en_el_cliente_por_encima_de_5242880_bytes(js):
    # Ficha, criterio 4; DA-21 (aviso de T-38: el 413 puede llegar como error de red sin motivo).
    assert re.search(r"\.size\b", js), "app.js no mira file.size"
    constantes = re.findall(r"\b5242880\b|\b5\s*\*\s*1024\s*\*\s*1024\b|\b1024\s*\*\s*1024\s*\*\s*5\b|\b5\s*<<\s*20\b|\b5\s*\*\s*1048576\b", js)
    assert constantes, "app.js no declara el límite de 5242880 B"
    # Un límite mayor (6 MB del servidor, 6291456, 10 MB…) no vale: lo pone el cliente en 5 MiB.
    for mayor in (r"\b6291456\b", r"\b6\s*\*\s*1024\s*\*\s*1024\b", r"\b10485760\b", r"\b10\s*\*\s*1024\s*\*\s*1024\b"):
        assert not re.search(mayor, js), "límite de cliente mayor de 5 MiB: %s" % mayor
    # La comparación existe y es estricta por arriba: «mayor que» el límite, no «mayor o igual».
    assert re.search(r"\.size\s*>\s*[\w.$]+|[\w.$]+\s*<\s*[\w.$]*\.size\b", js), "falta `size > límite`"
    assert not re.search(r"\.size\s*>=\s*[\w.$]*(LIMITE|MAX|5242880)", js, flags=re.I), "5242880 B exactos sí se envían"


def test_el_input_de_archivo_ayuda_a_elegir_png_y_gif(html):
    entradas = [e for e in etiquetas(html, "input") if (atributo(e, "type") or "").lower() == "file"]
    assert len(entradas) == 1, "debe haber un input type=file"
    accept = (atributo(entradas[0], "accept") or "").lower()
    assert ".png" in accept and ".gif" in accept, "accept: %r" % accept


# --------------------------------------------------------------------------- confirmación, rutas y mensajes


def test_borrar_pide_confirmacion(js):
    # Ficha «Verificación»: `confirm()` al borrar (UAT-25). Que salga ANTES del DELETE solo se ve a mano.
    assert re.search(r"(?<![\w.])confirm\s*\(", js), "app.js no llama a confirm()"
    assert re.search(r"""['"]DELETE['"]""", js)


def test_usa_las_rutas_de_la_api_de_imagenes(js):
    assert "/api/imagenes" in js  # (T-45 añadirá las demás rutas; no se prohíben)


def test_muestra_el_motivo_del_rechazo_que_manda_el_servidor(js):
    # RF-23 (CU-10 alternativa; UAT-24): «el resto da el motivo». WebServer devuelve {"error": "..."}.
    assert re.search(r"\.error\b|\[\s*['\"]error['\"]\s*\]|\{\s*error\b", js), "no lee el campo error de la respuesta"
    assert re.search(r"\.json\s*\(", js), "no lee la respuesta como JSON"


def test_ante_un_403_pide_recargar_la_pagina(js):
    # Ficha «Verificación»: petición de recargar ante un 403 (el testigo caduca al reiniciar la web).
    assert "403" in js
    assert re.search(r"recarg", js + leer("index.html"), flags=re.I), "ningún texto pide recargar"


def test_avisa_de_que_los_cambios_se_aplican_al_reiniciar(js, html):
    # RF-24: «la página dice que se aplica al reiniciar».
    assert re.search(r"reinici", js + html, flags=re.I)


# --------------------------------------------------------------------------- estados y accesibilidad


def test_estados_cargando_vacio_y_error_con_zona_de_aviso(html, js):
    conjunto = html + js
    assert re.search(r"cargando", conjunto, flags=re.I), "falta el estado «cargando»"
    assert re.search(r"no hay\s+im[aá]genes|sin\s+im[aá]genes|ninguna\s+im[aá]gen|no\s+hay\s+ning[uú]n|vac[ií]a", conjunto, flags=re.I), \
        "falta el estado de lista vacía"
    assert re.search(r"\saria-live\s*=|\srole\s*=\s*['\"](status|alert)['\"]", html, flags=re.I), \
        "falta una zona de aviso (aria-live, role=status o role=alert)"
    assert re.search(r"error|no se pudo|fall[oó]", js, flags=re.I), "app.js no trata los errores"
    assert re.search(r"\.catch\s*\(|\btry\b", js), "app.js no captura los fallos de red"


def test_accesibilidad_basica_del_html(html):
    raiz = etiquetas(html, "html")
    assert raiz and (atributo(raiz[0], "lang") or "").lower().startswith("es"), "<html lang=\"es\">"
    assert re.search(r"<title>\s*\S[^<]*</title>", html, flags=re.I), "<title> vacío o ausente"
    assert re.search(r"<meta\b[^>]*charset\s*=\s*['\"]?utf-8", html, flags=re.I)
    meta = [e for e in etiquetas(html, "meta") if (atributo(e, "name") or "").lower() == "viewport"]
    assert meta, "falta <meta name=viewport> (RF-22: móvil)"
    contenido = (atributo(meta[0], "content") or "").replace(" ", "").lower()
    assert "width=device-width" in contenido
    assert "user-scalable=no" not in contenido and "maximum-scale=1" not in contenido, "no impedir el zoom"
    assert re.search(r"<h1\b", html, flags=re.I), "falta un <h1>"


def test_cada_campo_visible_tiene_etiqueta(html):
    for e in etiquetas(html, "input") + etiquetas(html, "select") + etiquetas(html, "textarea"):
        if (atributo(e, "type") or "").lower() == "hidden":
            continue
        ident = atributo(e, "id")
        rotulado = (atributo(e, "aria-label") or "").strip() or (atributo(e, "aria-labelledby") or "").strip()
        con_label = ident and re.search(r"<label\b[^>]*\sfor\s*=\s*['\"]?%s['\"\s>]" % re.escape(ident), html, flags=re.I)
        assert rotulado or con_label, "campo sin <label for> ni aria-label: %s" % e
    for b in re.findall(r"<button\b[^>]*>(.*?)</button\s*>", html, flags=re.I | re.S):
        assert re.sub(r"<[^>]+>", "", b).strip(), "<button> sin texto"


def test_las_imagenes_de_la_lista_llevan_texto_alternativo(js):
    # RF-24: vista previa. El nombre (dato hostil) va como texto alternativo vía propiedad, no como HTML.
    assert re.search(r"\.alt\s*=|setAttribute\s*\(\s*['\"]alt['\"]", js), "las <img> creadas no tienen alt"
    assert re.search(r"""createElement\s*\(\s*['"]img['"]""", js), "la vista previa es una <img> (src=/api/imagenes/<nombre>)"
    assert re.search(r"/api/imagenes/", js)


def test_css_no_quita_el_foco_y_lo_define(css):
    # Orden de tabulación y foco visible: manual en UAT (sección 7 de la guía); aquí, que no se suprima.
    assert not re.search(r"outline\s*:\s*(none|0)\b", css, flags=re.I), "outline: none quita el foco visible"
    assert re.search(r":focus(-visible)?\b", css), "ninguna regla :focus / :focus-visible"


def test_css_de_una_columna_sin_anchos_fijos_mayores_de_360px(css):
    # DA-21: «Diseño de una columna, sin ancho fijo mayor de 360 px»; UAT-23: sin desplazamiento a 360 px.
    for m in re.finditer(r"(?<![\w-])(min-width|width)\s*:\s*(\d+(?:\.\d+)?)px", css, flags=re.I):
        assert float(m.group(2)) <= 360, "%s: %spx" % (m.group(1), m.group(2))
    assert re.search(r"max-width\s*:\s*100%", css), "las imágenes deben poder encoger (max-width: 100%)"
    assert not re.search(r"white-space\s*:\s*nowrap", css, flags=re.I), "nowrap rompe 360 px con nombres largos"


def test_css_ajusta_nombres_largos(css):
    # Un nombre de archivo de 100 caracteres sin espacios no debe ensanchar la página (UAT-23, hostil).
    assert re.search(r"overflow-wrap\s*:\s*(anywhere|break-word)|word-break\s*:\s*(break-all|break-word)", css, flags=re.I)


def test_viewport_y_box_sizing_en_el_css(css, html):
    assert re.search(r"box-sizing\s*:\s*border-box", css), "sin border-box los 100% desbordan con relleno"


# --------------------------------------------------------------------------- servicio por WebServer (DA-20)


def pedir(puerto, crudo, espera=15.0):
    with socket.create_connection((IP, puerto), timeout=espera) as s:
        try:
            s.sendall(crudo)
            s.shutdown(socket.SHUT_WR)
        except OSError:
            pass
        datos = b""
        try:
            while True:
                bloque = s.recv(65536)
                if not bloque:
                    break
                datos += bloque
        except socket.timeout:
            raise AssertionError("R4: el servidor no respondió en %s s" % espera)
        except ConnectionResetError:
            pass
    assert datos.startswith(b"HTTP/"), "sin respuesta HTTP"
    cabeza, _, cuerpo = datos.partition(b"\r\n\r\n")
    lineas = cabeza.decode("latin-1").split("\r\n")
    cab = {}
    for linea in lineas[1:]:
        nombre, _, valor = linea.partition(":")
        cab[nombre.strip().lower()] = valor.strip()
    return SimpleNamespace(estado=int(lineas[0].split(" ", 2)[1]), cab=cab, cuerpo=cuerpo)


def get(puerto, ruta):
    crudo = ("GET %s HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n" % (ruta, IP)).encode("latin-1")
    return pedir(puerto, crudo)


@pytest.fixture
def servidor(tmp_path_factory, monkeypatch):
    """WebServer real en 127.0.0.1 (puerto efímero) sirviendo una copia de la página."""
    for n in NOMBRES:
        if not (WEB / n).is_file():
            pytest.fail("%s no existe (T-44 lo crea)" % (WEB / n))
    base = tmp_path_factory.mktemp("t44")
    codigo, datos, imagenes = base / "panel", base / "datos", base / "img"
    for carpeta in (codigo, datos, imagenes, codigo / "web"):
        carpeta.mkdir()
    for fichero in CODIGO.glob("*.py"):
        shutil.copy(fichero, codigo)
    shutil.copy(CODIGO / "configuracion.json", codigo)
    for n in NOMBRES:
        shutil.copy(WEB / n, codigo / "web" / n)
    config = json.loads((CODIGO / "configuracion.json").read_text(encoding="utf-8"))
    config["directorio"] = str(imagenes)
    ruta = datos / "configuracion.json"
    ruta.write_text(json.dumps(config, indent=4), encoding="utf-8")
    monkeypatch.setenv("PANEL_CONFIG", str(ruta))

    def trampa(nombre):
        def _t(*a, **k):
            raise AssertionError("las pruebas de T-44 no pueden ejecutar nada (%s)" % nombre)
        return _t

    for nombre in ("run", "Popen", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, nombre, trampa("subprocess." + nombre))
    for nombre in ("system", "popen"):
        monkeypatch.setattr(os, nombre, trampa("os." + nombre))

    nombres = [f.stem for f in codigo.glob("*.py")]
    guardados = {n: sys.modules.pop(n) for n in nombres if n in sys.modules}
    monkeypatch.syspath_prepend(str(codigo))
    import WebServer  # noqa: E402

    raiz = logging.getLogger()
    manejadores, nivel = raiz.handlers[:], raiz.level
    WebServer.setup_logging()
    srv = WebServer.make_server((IP, 0))
    hilo = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    hilo.start()
    yield SimpleNamespace(puerto=srv.server_address[1], web=codigo / "web", srv=srv)
    srv.shutdown()
    srv.server_close()
    hilo.join(5)
    for h in [h for h in raiz.handlers if h not in manejadores]:
        h.close()
    raiz.handlers[:] = manejadores
    raiz.setLevel(nivel)
    for n in nombres:
        sys.modules.pop(n, None)
    sys.modules.update(guardados)


@pytest.mark.parametrize("ruta", list(TIPOS))
def test_webserver_sirve_cada_archivo_tal_cual_con_sus_cabeceras(servidor, ruta):
    # DA-20/DA-21; RF-22. Cuerpo idéntico al archivo (no un marcador), tipo fijo, CSP, nosniff, no-store.
    r = get(servidor.puerto, ruta)
    assert r.estado == 200
    assert r.cuerpo == (servidor.web / ARCHIVO_DE[ruta]).read_bytes()
    assert r.cab["content-type"] == TIPOS[ruta]
    assert r.cab["content-security-policy"] == CSP
    assert r.cab["x-content-type-options"] == "nosniff"
    assert r.cab["cache-control"] == "no-store"
    assert int(r.cab["content-length"]) == len(r.cuerpo)


def test_cada_script_y_hoja_que_pide_la_pagina_la_sirve_webserver(servidor):
    # La página sigue funcionando bajo la CSP: lo que referencia es del mismo origen y existe.
    texto = (servidor.web / "index.html").read_text(encoding="utf-8")
    pedidos = re.findall(r"""(?:src|href)\s*=\s*['"]([^'"]+)['"]""", texto, flags=re.I)
    assert pedidos, "la página no referencia sus archivos"
    for p in pedidos:
        destino = "/" + p.lstrip("./").lstrip("/")
        assert destino in TIPOS and destino != "/", "la página pide %s, que WebServer no sirve" % p
        assert get(servidor.puerto, destino).estado == 200


@pytest.mark.parametrize("ruta", ["/index.html", "/web/app.js", "/web/index.html", "/APP.JS", "/estilo.css/",
                                  "/../panel/WebServer.py", "/..%2fpanel%2fWebServer.py", "/%2e%2e/configuracion.json",
                                  "/WebServer.py", "/configuracion.json", "/app.js%00.png", "//app.js"])
def test_webserver_no_sirve_ninguna_otra_ruta_estatica(servidor, ruta):
    # DA-20: diccionario fijo; hostil (rutas con ../) y R1/R5: ni 5xx ni código ni configuración.
    r = get(servidor.puerto, ruta)
    assert 400 <= r.estado < 500, "%s -> %d" % (ruta, r.estado)
    assert b"class " not in r.cuerpo and b"directorio" not in r.cuerpo and b"import " not in r.cuerpo


def test_la_pagina_se_sirve_igual_bajo_peticiones_concurrentes(servidor):
    # Robustez: 16 clientes a la vez reciben el mismo cuerpo completo (el estático se lee en cada petición).
    esperado = (servidor.web / "index.html").read_bytes()
    resultados = []

    def cliente():
        try:
            r = get(servidor.puerto, "/")
            resultados.append((r.estado, r.cuerpo == esperado))
        except Exception as e:  # noqa: BLE001
            resultados.append(repr(e))

    hilos = [threading.Thread(target=cliente) for _ in range(16)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(30)
    assert resultados == [(200, True)] * 16, resultados


def test_la_pagina_se_recupera_tras_una_peticion_rota(servidor):
    # Robustez R1/R6: una petición basura no impide servir la página después.
    for crudo in (b"\x00\xff\xfe\r\n\r\n", b"GET / HTTP/1.1\r\n", b"GET / HTTP/9.9\r\nHost: " + IP.encode() + b"\r\n\r\n"):
        try:
            pedir(servidor.puerto, crudo, espera=5.0)
        except AssertionError:
            pass  # sin respuesta HTTP: aceptable ante basura; lo que importa es lo siguiente
    r = get(servidor.puerto, "/")
    assert r.estado == 200 and r.cuerpo == (servidor.web / "index.html").read_bytes()
