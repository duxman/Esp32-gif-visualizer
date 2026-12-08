// Versión: 1.1.0
// Última modificación: 2026-12-06 21:23 +01:00
// Función: comportamiento de la página web del panel LED (DA-21, T-44, T-45): lista, sube y borra imágenes, edita la configuración, reinicia el panel, apaga la Raspberry y enseña los logs contra la API de WebServer.py, con el testigo de /api/estado en X-CSRF-Token.
// Último cambio: T-45, control del panel (configuración, reiniciar, apagar y logs).
/**
 * Página de gestión del panel LED (RF-22 a RF-27).
 *
 * Para qué sirve: que desde el móvil, en la red de casa, se vean, suban y
 * borren las imágenes que el panel reproduce, se cambie la configuración, se
 * reinicie o apague y se lean los logs, sin entrar en la Raspberry.
 *
 * Reglas de seguridad que sigue (SEG-1, SEG-6, SEG-10):
 * - Todo dato que llega del servidor (nombres de archivo, mensajes) se pinta
 *   con textContent o como propiedad de un nodo creado; nunca como marcado.
 * - Un nombre de archivo solo entra en una ruta con encodeURIComponent.
 * - Toda petición que cambia algo lleva el testigo en la cabecera X-CSRF-Token;
 *   el testigo vive solo en memoria y no se guarda en el navegador.
 * - Solo se llama a rutas relativas de la propia API.
 *
 * Contrato con el servidor (WebServer.py):
 * - GET /api/estado da { token, ... }.
 * - GET /api/imagenes da una lista de { nombre, bytes }.
 * - GET /api/imagenes/<nombre> da la imagen (vista previa).
 * - POST /api/imagenes?nombre=<nombre> con el archivo en bruto
 *   (application/octet-stream) responde 201 con { nombre, bytes }.
 * - DELETE /api/imagenes/<nombre> responde 200 con { nombre }.
 * - GET /api/estado da además configuracion (10 claves visibles, o null),
 *   editables, tiempo_en_marcha_s (o null), plazo_h, vencido y, si la
 *   configuración no se puede leer, error_configuracion.
 * - PUT /api/configuracion con un objeto JSON de claves editables responde
 *   200; un valor que no cumple RN-19 da 400 con { error, campo }; con la
 *   configuración ilegible, 409.
 * - POST /api/reiniciar y POST /api/apagar, sin cuerpo, responden tras la
 *   orden: 200 con { accion, resultado } o 500 con «la orden falló».
 * - GET /api/log da { panel: [líneas], web: [líneas] }.
 * - Un rechazo trae { error } con el motivo; un 403 suele ser un testigo
 *   caducado porque la web se reinició.
 *
 * Las funciones pedirApi, accionConTestigo y avisar son comunes a todas las
 * acciones de la página.
 */
'use strict';

/**
 * Tamaño máximo que la página envía: 5242880 B (5 MiB, DA-21 y RN-18).
 * Un archivo de exactamente este tamaño sí se envía. Se corta antes en el
 * cliente porque el rechazo del servidor por tamaño puede llegar como un
 * error de red sin motivo (aviso de T-38).
 */
const LIMITE_BYTES = 5 * 1024 * 1024;

/** Milisegundos que se espera a una consulta antes de darla por fallida. */
const ESPERA_CONSULTA_MS = 15000;

/** Milisegundos que se espera a una subida (5 MB por wifi pueden tardar). */
const ESPERA_SUBIDA_MS = 120000;

/** Código HTTP de un testigo que no vale (la web se reinició): hay que recargar. */
const ESTADO_PROHIBIDO = 403;

/**
 * Milisegundos que se espera a reiniciar: el servidor da hasta 60 s a la
 * orden (RESTART_TIMEOUT_SECONDS) y responde después; se deja margen.
 */
const ESPERA_REINICIO_MS = 75000;

/**
 * Milisegundos que se espera a apagar: el servidor da hasta 30 s a la orden
 * (SHUTDOWN_TIMEOUT_SECONDS); se deja margen.
 */
const ESPERA_APAGADO_MS = 45000;

/** Rutas de la API propia (relativas: mismo origen, SEG-10). */
const RUTA_ESTADO = '/api/estado';
const RUTA_IMAGENES = '/api/imagenes';
const RUTA_CONFIGURACION = '/api/configuracion';
const RUTA_REINICIAR = '/api/reiniciar';
const RUTA_APAGAR = '/api/apagar';
const RUTA_LOG = '/api/log';

/**
 * Nombre para personas de cada clave visible de la configuración (RN-19).
 * Una clave que no esté aquí se enseña con su nombre técnico.
 */
const NOMBRES_DE_CLAVES = {
  repeticiones: 'Repeticiones de cada imagen',
  repeticiones_gif: 'Repeticiones de cada GIF',
  velocidad: 'Velocidad',
  horas_apagado: 'Horas hasta el apagado',
  ancho: 'Ancho de cada módulo (LED)',
  alto: 'Alto de cada módulo (LED)',
  panel_hor: 'Módulos en horizontal',
  panel_ver: 'Módulos en vertical',
  primer_led: 'Primer LED',
  posicion_vertical: 'Posición vertical',
};

/** Segundos que tiene una hora, para pasar el tiempo en marcha a horas. */
const SEGUNDOS_POR_HORA = 3600;

/** Segundos que tiene un minuto. */
const SEGUNDOS_POR_MINUTO = 60;

/** Mensaje ante un 403: el testigo ya no vale y solo lo arregla recargar. */
const MENSAJE_RECARGAR =
  'La página ha caducado (el servidor web se ha reiniciado). Recarga la página y vuelve a intentarlo.';

/**
 * Estado de la página en memoria: el testigo del servidor y si hay una
 * acción en marcha (para no enviar dos veces).
 */
const estado = {
  testigo: '',
  ocupado: false,
  // True si la configuración no se puede leer: no se deja guardar (T-45).
  configuracionRota: true,
  // Claves editables que dio el servidor y que tienen campo en la página.
  editables: [],
};

/**
 * Error de una llamada a la API con un mensaje ya preparado para el usuario.
 */
class ErrorApi extends Error {
  /**
   * @param {string} mensaje Texto que se enseña al usuario, sin trazas.
   * @param {number} codigo Código HTTP de la respuesta, o 0 si no hubo respuesta.
   * @param {string|null} [campo=null] Clave de la configuración que el servidor
   *   rechazó (400 de PUT /api/configuracion), o null.
   */
  constructor(mensaje, codigo, campo = null) {
    super(mensaje);
    this.name = 'ErrorApi';
    this.codigo = codigo;
    this.campo = campo;
  }
}

/**
 * Saca del cuerpo de un rechazo la clave de configuración que falló.
 *
 * @param {unknown} cuerpo Cuerpo ya leído como JSON, o null.
 * @returns {string|null} El campo, si viene como texto; si no, null.
 */
function campoDeRechazo(cuerpo) {
  if (cuerpo !== null && typeof cuerpo === 'object' && typeof cuerpo.campo === 'string') {
    return cuerpo.campo;
  }
  return null;
}

/**
 * Devuelve un elemento de la página por su id; falla si no existe, porque
 * sin él la página no puede funcionar y es un error de construcción.
 *
 * @param {string} id Identificador del elemento en la página.
 * @returns {HTMLElement} El elemento.
 */
function elemento(id) {
  const encontrado = document.getElementById(id);
  if (encontrado === null) {
    throw new Error('Falta el elemento ' + id + ' en la página');
  }
  return encontrado;
}

/**
 * Muestra un aviso en la zona anunciada por el lector de pantalla.
 *
 * @param {string} texto Mensaje para el usuario; se pinta como texto.
 * @param {boolean} [esError=false] Si es un error, se destaca en rojo.
 */
function avisar(texto, esError = false) {
  const zona = elemento('aviso');
  zona.textContent = texto;
  zona.classList.toggle('es-error', esError);
}

/**
 * Prepara el mensaje de un rechazo del servidor: el campo error del JSON si
 * viene, o uno genérico con el código.
 *
 * @param {number} codigo Código HTTP de la respuesta.
 * @param {unknown} cuerpo Cuerpo ya leído como JSON, o null.
 * @returns {string} Mensaje para el usuario.
 */
function mensajeDeRechazo(codigo, cuerpo) {
  if (codigo === ESTADO_PROHIBIDO) {
    return MENSAJE_RECARGAR;
  }
  // El servidor manda el motivo en { error }: se enseña tal cual, como texto.
  if (cuerpo !== null && typeof cuerpo === 'object' && typeof cuerpo.error === 'string' && cuerpo.error !== '') {
    return 'El panel lo ha rechazado: ' + cuerpo.error;
  }
  return 'El panel ha respondido con un error (código ' + codigo + ').';
}

/**
 * Llama a la API propia con un tiempo máximo y devuelve el cuerpo JSON.
 *
 * Para qué: un solo sitio que trata los tiempos, los fallos de red, el 403
 * del testigo y el motivo de los rechazos, para todas las acciones.
 *
 * @param {string} ruta Ruta relativa de la API (empieza por /api/).
 * @param {RequestInit} [opciones={}] Método, cabeceras y cuerpo de fetch.
 * @param {number} [esperaMs=ESPERA_CONSULTA_MS] Tiempo máximo en milisegundos.
 * @returns {Promise<unknown>} El cuerpo de la respuesta, o null si no es JSON.
 * @throws {ErrorApi} Si no hay respuesta, tarda demasiado o el código no es 2xx.
 */
async function pedirApi(ruta, opciones = {}, esperaMs = ESPERA_CONSULTA_MS) {
  const control = new AbortController();
  const reloj = setTimeout(() => control.abort(), esperaMs);
  let respuesta;
  try {
    respuesta = await fetch(ruta, { ...opciones, credentials: 'same-origin', signal: control.signal });
  } catch (fallo) {
    // Sin respuesta: tiempo vencido, red caída o conexión cortada por el servidor.
    if (fallo instanceof DOMException && fallo.name === 'AbortError') {
      throw new ErrorApi('El panel tarda demasiado en responder. Vuelve a intentarlo.', 0);
    }
    throw new ErrorApi('No se pudo conectar con el panel. Comprueba la red y vuelve a intentarlo.', 0);
  } finally {
    clearTimeout(reloj);
  }
  // El cuerpo puede no ser JSON (respuesta del propio http.server): se tolera.
  let cuerpo = null;
  try {
    cuerpo = await respuesta.json();
  } catch (fallo) {
    cuerpo = null;
  }
  if (!respuesta.ok) {
    throw new ErrorApi(mensajeDeRechazo(respuesta.status, cuerpo), respuesta.status, campoDeRechazo(cuerpo));
  }
  return cuerpo;
}

/**
 * Hace una petición que cambia algo en el servidor con el testigo en la
 * cabecera X-CSRF-Token (DA-21, SEG-4).
 *
 * @param {string} ruta Ruta relativa de la API.
 * @param {string} metodo Método de escritura: 'POST', 'PUT' o 'DELETE'.
 * @param {Object<string, string>} [cabeceras={}] Cabeceras adicionales.
 * @param {BodyInit|null} [cuerpo=null] Cuerpo de la petición.
 * @param {number} [esperaMs=ESPERA_CONSULTA_MS] Tiempo máximo en milisegundos.
 * @returns {Promise<unknown>} El cuerpo JSON de la respuesta.
 * @throws {ErrorApi} Si no hay testigo o la petición falla.
 */
async function accionConTestigo(ruta, metodo, cabeceras = {}, cuerpo = null, esperaMs = ESPERA_CONSULTA_MS) {
  if (estado.testigo === '') {
    throw new ErrorApi('La página no tiene permiso para cambiar nada todavía. Recarga la página.', 0);
  }
  const opciones = {
    method: metodo,
    headers: { ...cabeceras, 'X-CSRF-Token': estado.testigo },
  };
  if (cuerpo !== null) {
    opciones.body = cuerpo;
  }
  return pedirApi(ruta, opciones, esperaMs);
}

/**
 * Pide /api/estado, guarda el testigo en memoria y pinta la configuración y
 * el plazo de apagado (RF-25, RN-15).
 *
 * Para qué: sin testigo el servidor rechaza toda acción con un 403; y el
 * estado se vuelve a pedir justo antes de reiniciar para saber si el plazo
 * de apagado ya venció.
 *
 * @param {boolean} [pintarCampos=true] Si se repintan los campos de la
 *   configuración; antes de reiniciar no, para no borrar lo que el usuario
 *   esté escribiendo sin guardar.
 * @returns {Promise<{vencido: boolean}>} Si el plazo de apagado ya venció.
 * @throws {ErrorApi} Si no se puede leer o la respuesta no trae el testigo.
 */
async function cargarEstado(pintarCampos = true) {
  const respuesta = await pedirApi(RUTA_ESTADO);
  if (respuesta === null || typeof respuesta !== 'object' || typeof respuesta.token !== 'string') {
    throw new ErrorApi('El panel no ha dado permiso para cambiar nada. Recarga la página.', 0);
  }
  estado.testigo = respuesta.token;
  if (pintarCampos) {
    pintarConfiguracion(respuesta);
  }
  pintarPlazo(respuesta);
  return { vencido: respuesta.vencido === true };
}

/**
 * Convierte un número de la configuración en texto con coma decimal.
 *
 * @param {unknown} valor Valor que da el servidor.
 * @returns {string} El número como texto, o el valor tal cual si no es número.
 */
function textoDeValor(valor) {
  if (typeof valor === 'number') {
    return valor.toLocaleString('es-ES', { maximumFractionDigits: 4 });
  }
  return String(valor);
}

/**
 * Da el nombre para personas de una clave de la configuración.
 *
 * @param {string} clave Clave que da el servidor (dato no fiable).
 * @returns {string} Su nombre en NOMBRES_DE_CLAVES, o la propia clave; solo
 *   se miran propiedades propias, para que una clave como «constructor» no
 *   devuelva algo del prototipo.
 */
function nombreDeClave(clave) {
  return Object.prototype.hasOwnProperty.call(NOMBRES_DE_CLAVES, clave) ? NOMBRES_DE_CLAVES[clave] : String(clave);
}

/**
 * Busca el campo de la página de una clave editable.
 *
 * @param {string} clave Clave de la configuración (RN-19).
 * @returns {HTMLInputElement|null} El campo, o null si la página no lo tiene.
 */
function campoDeClave(clave) {
  return document.getElementById('campo-' + clave);
}

/**
 * Pinta la configuración: rellena los campos editables y pone el resto de
 * claves visibles como texto. Si la configuración no se puede leer, enseña
 * el motivo y bloquea el guardado; el resto de acciones siguen (T-45).
 *
 * @param {Object} respuesta Cuerpo de GET /api/estado ya comprobado.
 */
function pintarConfiguracion(respuesta) {
  const textoEstado = elemento('estado-config');
  const zonaError = elemento('error-config');
  const fija = elemento('config-fija');
  const editables = Array.isArray(respuesta.editables)
    ? respuesta.editables.filter((clave) => typeof clave === 'string' && campoDeClave(clave) !== null)
    : [];
  estado.editables = editables;
  fija.replaceChildren();

  const configuracion = respuesta.configuracion;
  const rota = configuracion === null || typeof configuracion !== 'object' || Array.isArray(configuracion);
  estado.configuracionRota = rota;
  if (rota) {
    // El servidor dice el tipo del error (sin rutas); se enseña como texto.
    const motivo = typeof respuesta.error_configuracion === 'string' ? respuesta.error_configuracion : 'motivo desconocido';
    zonaError.textContent =
      'No se puede leer la configuración del panel: ' + motivo + '. No se puede guardar, pero reiniciar, apagar y los logs siguen disponibles.';
    textoEstado.textContent = '';
    for (const clave of Object.keys(NOMBRES_DE_CLAVES)) {
      const campo = campoDeClave(clave);
      if (campo !== null) {
        campo.value = '';
      }
    }
    actualizarCamposDeConfiguracion();
    return;
  }

  zonaError.textContent = '';
  textoEstado.textContent = '';
  // Se vacían antes los campos: una clave que falte en el archivo no deja un valor viejo.
  for (const clave of editables) {
    campoDeClave(clave).value = '';
  }
  for (const [clave, valor] of Object.entries(configuracion)) {
    const campo = campoDeClave(clave);
    if (editables.includes(clave) && campo !== null) {
      // Campo editable: el valor numérico va tal cual (punto decimal, como pide el campo number).
      campo.value = typeof valor === 'number' ? String(valor) : '';
      campo.removeAttribute('aria-invalid');
    } else {
      // Clave visible que no se edita: nombre y valor como texto (SEG-1).
      const nombre = document.createElement('dt');
      nombre.textContent = nombreDeClave(clave);
      const dato = document.createElement('dd');
      dato.textContent = textoDeValor(valor);
      fija.append(nombre, dato);
    }
  }
  actualizarCamposDeConfiguracion();
}

/**
 * Convierte segundos en un texto como «3 h 12 min».
 *
 * @param {number} segundos Segundos (no negativos).
 * @returns {string} Horas y minutos.
 */
function textoDeDuracion(segundos) {
  const horas = Math.floor(segundos / SEGUNDOS_POR_HORA);
  const minutos = Math.floor((segundos % SEGUNDOS_POR_HORA) / SEGUNDOS_POR_MINUTO);
  return horas + ' h ' + minutos + ' min';
}

/**
 * Pinta el plazo de apagado: cuánto lleva encendida la Raspberry, a cuántas
 * horas se apaga y si el plazo ya venció (RN-15).
 *
 * @param {Object} respuesta Cuerpo de GET /api/estado ya comprobado.
 */
function pintarPlazo(respuesta) {
  const zona = elemento('plazo-apagado');
  const partes = [];
  if (typeof respuesta.tiempo_en_marcha_s === 'number') {
    partes.push('La Raspberry lleva encendida ' + textoDeDuracion(respuesta.tiempo_en_marcha_s) + '.');
  } else {
    partes.push('No se sabe cuánto tiempo lleva encendida la Raspberry.');
  }
  if (typeof respuesta.plazo_h === 'number') {
    partes.push('Se apaga sola a las ' + textoDeValor(respuesta.plazo_h) + ' h de encendido.');
  }
  if (respuesta.vencido === true) {
    partes.push('El plazo ya ha vencido: si reinicias el panel, la Raspberry se apagará.');
  }
  zona.textContent = partes.join(' ');
}

/**
 * Habilita o bloquea los campos y el botón de guardar según el estado: sin
 * testigo, con la configuración rota o con una acción en marcha no se guarda.
 */
function actualizarCamposDeConfiguracion() {
  const bloqueado = estado.ocupado || estado.testigo === '' || estado.configuracionRota;
  for (const clave of Object.keys(NOMBRES_DE_CLAVES)) {
    const campo = campoDeClave(clave);
    if (campo !== null) {
      campo.disabled = bloqueado || !estado.editables.includes(clave);
    }
  }
  elemento('boton-guardar').disabled = bloqueado;
}

/**
 * Ruta de una imagen concreta, con el nombre codificado para que un nombre
 * hostil (barras, puntos, interrogaciones) no cambie la ruta (UAT-25, UAT-27).
 *
 * @param {string} nombre Nombre del archivo tal como lo da el servidor.
 * @returns {string} Ruta relativa de la imagen.
 */
function rutaDeImagen(nombre) {
  return '/api/imagenes/' + encodeURIComponent(nombre);
}

/**
 * Convierte un tamaño en bytes en un texto corto en KB o MB.
 *
 * @param {number} bytes Tamaño en bytes (entero no negativo).
 * @returns {string} Texto como «12,3 KB».
 */
function textoDeTamano(bytes) {
  const BYTES_POR_KB = 1024;
  const BYTES_POR_MB = BYTES_POR_KB * 1024;
  if (bytes >= BYTES_POR_MB) {
    return (bytes / BYTES_POR_MB).toLocaleString('es-ES', { maximumFractionDigits: 1 }) + ' MB';
  }
  return (bytes / BYTES_POR_KB).toLocaleString('es-ES', { maximumFractionDigits: 1 }) + ' KB';
}

/**
 * Crea el elemento de lista de una imagen: vista previa, nombre, tamaño y
 * botón de borrar. Todo con nodos y textContent (SEG-1).
 *
 * @param {{nombre: string, bytes: number}} imagen Imagen que da el servidor.
 * @returns {HTMLLIElement} El elemento listo para añadir a la lista.
 */
function crearElementoDeImagen(imagen) {
  const fila = document.createElement('li');
  fila.className = 'imagen';

  const vista = document.createElement('img');
  vista.className = 'imagen-vista';
  vista.src = rutaDeImagen(imagen.nombre);
  vista.alt = 'Vista previa de ' + imagen.nombre;
  vista.loading = 'lazy';

  const datos = document.createElement('div');
  datos.className = 'imagen-datos';
  const nombre = document.createElement('span');
  nombre.className = 'imagen-nombre';
  nombre.textContent = imagen.nombre;
  const tamano = document.createElement('span');
  tamano.textContent = textoDeTamano(imagen.bytes);
  datos.append(nombre, tamano);

  const borrar = document.createElement('button');
  borrar.type = 'button';
  borrar.className = 'boton boton-borrar';
  borrar.textContent = 'Borrar';
  borrar.setAttribute('aria-label', 'Borrar ' + imagen.nombre);
  borrar.addEventListener('click', () => borrarImagen(imagen.nombre, borrar));

  fila.append(vista, datos, borrar);
  return fila;
}

/**
 * Comprueba que la respuesta de la lista tiene la forma esperada y descarta
 * lo que no la tenga (la respuesta se trata como no fiable).
 *
 * @param {unknown} respuesta Cuerpo de GET /api/imagenes.
 * @returns {Array<{nombre: string, bytes: number}>} Imágenes válidas.
 * @throws {ErrorApi} Si la respuesta no es una lista.
 */
function imagenesValidas(respuesta) {
  if (!Array.isArray(respuesta)) {
    throw new ErrorApi('El panel ha devuelto una lista que no se entiende.', 0);
  }
  return respuesta.filter(
    (imagen) =>
      imagen !== null &&
      typeof imagen === 'object' &&
      typeof imagen.nombre === 'string' &&
      typeof imagen.bytes === 'number',
  );
}

/**
 * Pide la lista de imágenes y la pinta, con los estados «cargando», «vacía»
 * y «error» (RF-22, RF-24).
 *
 * @returns {Promise<void>}
 */
async function cargarLista() {
  const textoEstado = elemento('estado-lista');
  const lista = elemento('lista-imagenes');
  textoEstado.textContent = 'Cargando las imágenes…';
  try {
    const imagenes = imagenesValidas(await pedirApi(RUTA_IMAGENES));
    lista.replaceChildren(...imagenes.map(crearElementoDeImagen));
    textoEstado.textContent = imagenes.length === 0 ? 'No hay imágenes en el panel.' : '';
  } catch (fallo) {
    lista.replaceChildren();
    textoEstado.textContent = 'No se pudo cargar la lista de imágenes.';
    avisar(fallo instanceof ErrorApi ? fallo.message : 'No se pudo cargar la lista de imágenes.', true);
  }
}

/**
 * Marca la página como ocupada o libre y bloquea los botones de acción, para
 * que no se envíe dos veces lo mismo.
 *
 * @param {boolean} ocupado Si hay una acción en marcha.
 */
function marcarOcupado(ocupado) {
  estado.ocupado = ocupado;
  const sinTestigo = estado.testigo === '';
  elemento('boton-subir').disabled = ocupado || sinTestigo;
  // Reiniciar y apagar no dependen de la configuración: siguen con ella rota (T-45).
  elemento('boton-reiniciar').disabled = ocupado || sinTestigo;
  elemento('boton-apagar').disabled = ocupado || sinTestigo;
  for (const boton of document.querySelectorAll('.boton-borrar')) {
    boton.disabled = ocupado;
  }
  actualizarCamposDeConfiguracion();
}

/**
 * Borra una imagen tras pedir confirmación con su nombre (RF-24, UAT-25).
 *
 * @param {string} nombre Nombre del archivo que se borra.
 * @param {HTMLButtonElement} boton Botón pulsado, para devolverle el foco si falla.
 * @returns {Promise<void>}
 */
async function borrarImagen(nombre, boton) {
  if (estado.ocupado) {
    return;
  }
  const confirmado = confirm('¿Borrar «' + nombre + '»?\nEl cambio se aplica al reiniciar el panel.');
  if (!confirmado) {
    return;
  }
  marcarOcupado(true);
  avisar('Borrando ' + nombre + '…');
  try {
    await accionConTestigo(rutaDeImagen(nombre), 'DELETE');
    avisar('Se ha borrado ' + nombre + '. El cambio se aplica al reiniciar el panel.');
    marcarOcupado(false);
    await cargarLista();
  } catch (fallo) {
    marcarOcupado(false);
    avisar(fallo instanceof ErrorApi ? fallo.message : 'No se pudo borrar la imagen.', true);
    boton.focus();
  }
}

/**
 * Sube la imagen elegida tal cual, como application/octet-stream y con el
 * nombre en la consulta (RF-23, DA-21). Si pasa de 5 MiB no se envía.
 *
 * @returns {Promise<void>}
 */
async function subirImagen() {
  if (estado.ocupado) {
    return;
  }
  const campo = elemento('archivo');
  const archivo = campo.files && campo.files.length > 0 ? campo.files[0] : null;
  if (archivo === null) {
    avisar('Elige primero una imagen PNG o GIF.', true);
    campo.focus();
    return;
  }
  // Límite del cliente: más de 5242880 B no se envía; exactamente 5242880 B, sí.
  if (archivo.size > LIMITE_BYTES) {
    avisar('La imagen ocupa ' + textoDeTamano(archivo.size) + ' y el máximo es 5 MB: no se ha enviado.', true);
    campo.focus();
    return;
  }
  marcarOcupado(true);
  avisar('Subiendo ' + archivo.name + '…');
  try {
    const ruta = '/api/imagenes?nombre=' + encodeURIComponent(archivo.name);
    await accionConTestigo(ruta, 'POST', { 'Content-Type': 'application/octet-stream' }, archivo, ESPERA_SUBIDA_MS);
    avisar('Se ha subido ' + archivo.name + '. El cambio se aplica al reiniciar el panel.');
    campo.value = '';
    marcarOcupado(false);
    await cargarLista();
  } catch (fallo) {
    marcarOcupado(false);
    avisar(fallo instanceof ErrorApi ? fallo.message : 'No se pudo subir la imagen.', true);
  }
}

/**
 * Lee los campos editables y prepara los cambios que se envían. Un campo
 * vacío o que no es un número se señala y no se envía nada (ayuda al
 * usuario; el servidor vuelve a validar todo con RN-19).
 *
 * @returns {Object<string, number>|null} Clave y valor numérico de cada
 *   campo editable, o null si alguno no vale (ya señalado y con el foco).
 */
function leerCambiosDeConfiguracion() {
  const cambios = {};
  for (const clave of estado.editables) {
    const campo = campoDeClave(clave);
    campo.removeAttribute('aria-invalid');
  }
  for (const clave of estado.editables) {
    const campo = campoDeClave(clave);
    // Un campo number deja value vacío si lo escrito no es un número.
    const valor = campo.value.trim() === '' ? Number.NaN : Number(campo.value);
    if (!Number.isFinite(valor)) {
      marcarCampoErroneo(clave, 'falta un número válido.');
      return null;
    }
    cambios[clave] = valor;
  }
  return cambios;
}

/**
 * Señala un campo de la configuración como erróneo: lo marca, le da el foco
 * y nombra el campo en el aviso (RF-25: «la página nombra el campo»).
 *
 * @param {string} clave Clave de la configuración que falla.
 * @param {string} motivo Qué le pasa, en una frase para el usuario.
 */
function marcarCampoErroneo(clave, motivo) {
  const nombre = nombreDeClave(clave);
  const campo = campoDeClave(clave);
  if (campo !== null) {
    campo.setAttribute('aria-invalid', 'true');
    campo.focus();
  }
  avisar('No se ha guardado nada. El campo «' + nombre + '» no es válido: ' + motivo, true);
}

/**
 * Guarda las 4 claves editables con PUT /api/configuracion (RF-25). Si el
 * servidor rechaza un valor, nombra el campo; si va bien, vuelve a pedir el
 * estado para enseñar lo guardado y el plazo con las horas nuevas.
 *
 * @returns {Promise<void>}
 */
async function guardarConfiguracion() {
  if (estado.ocupado || estado.configuracionRota) {
    return;
  }
  const cambios = leerCambiosDeConfiguracion();
  if (cambios === null) {
    return;
  }
  marcarOcupado(true);
  avisar('Guardando la configuración…');
  try {
    await accionConTestigo(RUTA_CONFIGURACION, 'PUT', { 'Content-Type': 'application/json' }, JSON.stringify(cambios));
    avisar('Configuración guardada. Se aplica al reiniciar el panel.');
    marcarOcupado(false);
    await cargarEstado();
  } catch (fallo) {
    marcarOcupado(false);
    if (fallo instanceof ErrorApi && fallo.campo !== null) {
      // 400 con campo: el servidor dice qué clave falla y por qué.
      marcarCampoErroneo(fallo.campo, fallo.message);
    } else {
      avisar(fallo instanceof ErrorApi ? fallo.message : 'No se pudo guardar la configuración.', true);
    }
  }
}

/**
 * Reinicia el panel (RF-26). Pide el estado justo antes para saber si el
 * plazo de apagado ya venció y, en ese caso, avisa en la confirmación de que
 * la Raspberry se apagará. Sin confirmar no hace nada.
 *
 * @returns {Promise<void>}
 */
async function reiniciarPanel() {
  if (estado.ocupado) {
    return;
  }
  marcarOcupado(true);
  let vencido;
  try {
    ({ vencido } = await cargarEstado(false));
  } catch (fallo) {
    marcarOcupado(false);
    avisar('No se ha reiniciado: no se pudo comprobar el plazo de apagado. ' +
      (fallo instanceof ErrorApi ? fallo.message : ''), true);
    return;
  }
  const pregunta = vencido
    ? '¿Reiniciar el panel?\nATENCIÓN: el plazo de apagado ya ha vencido. Al reiniciar, la Raspberry se apagará y esta página dejará de responder.'
    : '¿Reiniciar el panel?\nSe aplican las imágenes y la configuración guardadas.';
  if (!confirm(pregunta)) {
    marcarOcupado(false);
    return;
  }
  avisar('Reiniciando el panel… puede tardar hasta un minuto.');
  try {
    await accionConTestigo(RUTA_REINICIAR, 'POST', {}, null, ESPERA_REINICIO_MS);
    avisar(vencido
      ? 'Panel reiniciado. Como el plazo había vencido, la Raspberry se apagará.'
      : 'Panel reiniciado.');
  } catch (fallo) {
    avisar(fallo instanceof ErrorApi ? fallo.message : 'No se pudo reiniciar el panel.', true);
  } finally {
    marcarOcupado(false);
  }
}

/**
 * Apaga la Raspberry tras confirmarlo (RF-26). Al apagarse se corta la
 * conexión, así que la falta de respuesta se explica en lugar de darla por
 * un fallo seguro.
 *
 * @returns {Promise<void>}
 */
async function apagarRaspberry() {
  if (estado.ocupado) {
    return;
  }
  const pregunta =
    '¿Apagar la Raspberry?\nLa conexión con esta página se cortará y el panel no volverá hasta que se desconecte y se conecte la alimentación.';
  if (!confirm(pregunta)) {
    return;
  }
  marcarOcupado(true);
  avisar('Apagando la Raspberry…');
  try {
    await accionConTestigo(RUTA_APAGAR, 'POST', {}, null, ESPERA_APAGADO_MS);
    avisar('La Raspberry se está apagando. Esta página dejará de responder.');
  } catch (fallo) {
    if (fallo instanceof ErrorApi && fallo.codigo === 0) {
      // Sin respuesta: lo normal si el apagado cortó la conexión antes de contestar.
      avisar('El panel no ha respondido. Si la Raspberry se estaba apagando, es lo esperado; si sigue encendida, vuelve a intentarlo.', true);
    } else {
      avisar(fallo instanceof ErrorApi ? fallo.message : 'No se pudo apagar la Raspberry.', true);
    }
  } finally {
    marcarOcupado(false);
  }
}

/**
 * Pinta las líneas de un log en su bloque, como texto: una etiqueta de
 * marcado en el log se ve literal (RF-27, SEG-1).
 *
 * @param {string} id Identificador del bloque pre.
 * @param {unknown} lineas Lista de líneas que da el servidor.
 */
function pintarLog(id, lineas) {
  const validas = Array.isArray(lineas) ? lineas.filter((linea) => typeof linea === 'string') : [];
  elemento(id).textContent = validas.length === 0 ? '(sin líneas)' : validas.join('\n');
}

/**
 * Pide los dos logs (las últimas líneas del panel y de la web) y los enseña
 * por separado (RF-27). No necesita testigo.
 *
 * @returns {Promise<void>}
 */
async function cargarLogs() {
  const textoEstado = elemento('estado-logs');
  const boton = elemento('boton-logs');
  boton.disabled = true;
  textoEstado.textContent = 'Cargando los logs…';
  try {
    const respuesta = await pedirApi(RUTA_LOG);
    if (respuesta === null || typeof respuesta !== 'object') {
      throw new ErrorApi('El panel ha devuelto unos logs que no se entienden.', 0);
    }
    pintarLog('log-panel', respuesta.panel);
    pintarLog('log-web', respuesta.web);
    textoEstado.textContent = '';
  } catch (fallo) {
    textoEstado.textContent = 'No se pudieron cargar los logs.';
    avisar(fallo instanceof ErrorApi ? fallo.message : 'No se pudieron cargar los logs.', true);
  } finally {
    boton.disabled = false;
  }
}

/**
 * Arranca la página: engancha los botones, pide el estado (testigo y
 * configuración) y carga la lista. La lista y los logs funcionan aunque
 * falle el estado (ver no necesita permiso).
 *
 * @returns {Promise<void>}
 */
async function iniciar() {
  elemento('boton-subir').addEventListener('click', subirImagen);
  elemento('boton-guardar').addEventListener('click', guardarConfiguracion);
  elemento('boton-reiniciar').addEventListener('click', reiniciarPanel);
  elemento('boton-apagar').addEventListener('click', apagarRaspberry);
  elemento('boton-logs').addEventListener('click', cargarLogs);
  try {
    await cargarEstado();
  } catch (fallo) {
    elemento('estado-config').textContent = 'No se pudo cargar la configuración.';
    avisar(fallo instanceof ErrorApi ? fallo.message : 'No se pudo preparar la página. Recarga la página.', true);
  }
  marcarOcupado(false);
  await cargarLista();
}

iniciar().catch(() => avisar('No se pudo preparar la página. Recarga la página.', true));
