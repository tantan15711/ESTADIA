/**
 * Transporte unico de la API: JSON, cookies del mismo origen y CSRF en memoria.
 * Nunca reintenta escrituras automaticamente ni guarda credenciales en localStorage.
 */
import { fieldLabel } from '../i18n/es';

const BASE = '/api/v1';
let csrfToken = null;

/** Error HTTP con details original; status=0 representa fallo de transporte. */
export class ApiError extends Error {
  constructor(status, details) {
    const flatten = (value) => typeof value === 'string' ? value : Array.isArray(value)
      ? value.map(flatten).join(' ') : Object.entries(value || {}).map(([key, val]) => `${fieldLabel(key)}: ${flatten(val)}`).join(' ');
    super(details?.detail || flatten(details) || 'No se pudo completar la solicitud.');
    this.status = status;
    this.details = details;
  }
}

/**
 * Ejecuta una llamada relativa a /api/v1 y devuelve su JSON (null para 204).
 * @param {string} path Ruta con slash inicial/final, y query opcional.
 * @param {Object} [options] Opciones de la solicitud.
 * @param {string} [options.method='GET'] Metodo HTTP en mayusculas.
 * @param {Object} [options.body] Cuerpo serializable; no pasar FormData.
 * @param {AbortSignal} [options.signal] Cancelacion opcional del consumidor.
 * @returns {Promise<Object|Array|null>} Cuerpo recibido, sin envolverlo.
 * @throws {ApiError} Respuesta HTTP fallida o fallo de red; AbortError se propaga.
 */
export async function request(path, { method = 'GET', body, signal } = {}) {
  const writing = !['GET', 'HEAD', 'OPTIONS'].includes(method);
  if (writing && !csrfToken) {
    // La cookie CSRF es HttpOnly; obtener el token por el endpoint publico.
    const csrf = await request('/auth/csrf/');
    csrfToken = csrf.csrf_token;
  }
  let response;
  try {
    response = await fetch(`${BASE}${path}`, {
      method, credentials: 'same-origin', signal,
      headers: { Accept: 'application/json', ...(writing ? { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken } : {}) },
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError(0, { detail: 'No hay conexión con el servidor. Tus cambios siguen en pantalla.' });
  }
  const contentType = response.headers.get('content-type') || '';
  const data = response.status === 204 ? null : contentType.includes('application/json') ? await response.json() : null;
  if (!response.ok) {
    // Preparar un nuevo token para el proximo intento manual, sin repetir el POST/PATCH.
    if (response.status === 403) csrfToken = null;
    throw new ApiError(response.status, data || { detail: 'El servidor no está disponible. Intenta de nuevo.' });
  }
  // Django rota el token al iniciar sesion: reemplazar tambien la copia en memoria.
  if (data?.csrf_token) csrfToken = data.csrf_token;
  return data;
}

/** Sesion: me devuelve usuario; login devuelve {user, csrf_token}; logout invalida. */
export const authApi = {
  me: () => request('/auth/me/'),
  login: (credentials) => request('/auth/login/', { method: 'POST', body: credentials }),
  logout: async () => { await request('/auth/logout/', { method: 'POST' }); csrfToken = null; },
};

/** Catalogo no paginado de definiciones activas, incluido su JSON Schema. */
export const formsApi = { list: () => request('/forms/') };

/**
 * PAT relacional. Cada PATCH lleva version y una lista completa de acciones;
 * los UUID se conservan y las acciones archivadas no se borran de la BD.
 * priorYear y quarterlySource son solo lecturas, no calculan cumplimiento.
 */
export const patApi = {
  /** Descarga binaria con la misma sesion; version impide exportar datos obsoletos. */
  download: async (id, version, year) => {
    const response = await fetch(`${BASE}/annual-plans/${id}/pdf/?version=${version}`, { credentials: 'same-origin', headers: { Accept: 'application/pdf' } });
    if (!response.ok) {
      const data = await response.json().catch(() => ({ detail: 'No se pudo generar el PDF.' }));
      throw new ApiError(response.status, data);
    }
    if (!response.headers.get('content-type')?.includes('application/pdf')) throw new Error('El servidor no devolvió un PDF.');
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement('a');
    link.href = url; link.download = `PAT-${year}.pdf`; document.body.appendChild(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
  alignments: () => request('/alignments/'),
  list: (filters = {}) => request(`/annual-plans/?${new URLSearchParams(Object.entries(filters).filter(([, value]) => value !== ''))}`),
  listAll: async (filters = {}) => {
    const results = [];
    let page = 1;
    let next = true;
    while (next) {
      const params = new URLSearchParams({ ...Object.fromEntries(Object.entries(filters).filter(([, value]) => value !== '' )), page: String(page) });
      const data = await request(`/annual-plans/?${params}`);
      results.push(...(data.results || []));
      next = Boolean(data.next);
      page += 1;
    }
    return results;
  },
  get: (id) => request(`/annual-plans/${id}/`),
  create: (data) => request('/annual-plans/', { method: 'POST', body: data }),
  update: (id, data) => request(`/annual-plans/${id}/`, { method: 'PATCH', body: data }),
  remove: (id, version) => request(`/annual-plans/${id}/`, { method: 'DELETE', body: { version } }),
  evaluate: (id, data) => request(`/annual-plans/${id}/evaluation/`, { method: 'POST', body: data }),
  // Django vincula la obligación asignada y envía la versión exacta de forma atómica.
  submit: (id, version) => request(`/annual-plans/${id}/submit/`, { method: 'POST', body: { version } }),
  priorYear: (year, plan) => request(`/annual-plans/prior-year/?${new URLSearchParams({ year, ...(plan ? { plan } : {}) })}`),
  quarterlySource: (id, quarter) => request(`/annual-plans/${id}/quarterly-source/?quarter=${quarter}`),
};
/**
 * Borradores: list acepta form/year/search/page y devuelve una pagina DRF.
 * get/create/update devuelven un registro. update requiere version; data reemplaza
 * el objeto completo. Un 409 exige resolver el conflicto, no incrementar a ciegas.
 */
export const recordsApi = {
  list: (filters = {}) => request(`/records/?${new URLSearchParams(Object.entries(filters).filter(([, value]) => value !== ''))}`),
  get: (id) => request(`/records/${id}/`),
  create: (record) => request('/records/', { method: 'POST', body: record }),
  update: (id, record) => request(`/records/${id}/`, { method: 'PATCH', body: record }),
  remove: (id, version) => request(`/records/${id}/`, { method: 'DELETE', body: { version } }),
};
