const BASE = '/api/v1';
let csrfToken = null;

export class ApiError extends Error {
  constructor(status, details) {
    const flatten = (value) => typeof value === 'string' ? value : Array.isArray(value)
      ? value.map(flatten).join(' ') : Object.entries(value || {}).map(([key, val]) => `${key}: ${flatten(val)}`).join(' ');
    super(details?.detail || flatten(details) || 'No se pudo completar la solicitud.');
    this.status = status;
    this.details = details;
  }
}

export async function request(path, { method = 'GET', body, signal } = {}) {
  const writing = !['GET', 'HEAD', 'OPTIONS'].includes(method);
  if (writing && !csrfToken) {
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
    throw new ApiError(0, { detail: 'No hay conexion con el servidor. Tus cambios siguen en pantalla.' });
  }
  const contentType = response.headers.get('content-type') || '';
  const data = response.status === 204 ? null : contentType.includes('application/json') ? await response.json() : null;
  if (!response.ok) {
    if (response.status === 403) csrfToken = null;
    throw new ApiError(response.status, data || { detail: 'El servidor no esta disponible. Intenta de nuevo.' });
  }
  if (data?.csrf_token) csrfToken = data.csrf_token;
  return data;
}

export const authApi = {
  me: () => request('/auth/me/'),
  login: (credentials) => request('/auth/login/', { method: 'POST', body: credentials }),
  logout: async () => { await request('/auth/logout/', { method: 'POST' }); csrfToken = null; },
};

export const formsApi = { list: () => request('/forms/') };
export const recordsApi = {
  list: (filters = {}) => request(`/records/?${new URLSearchParams(Object.entries(filters).filter(([, value]) => value !== ''))}`),
  get: (id) => request(`/records/${id}/`),
  create: (record) => request('/records/', { method: 'POST', body: record }),
  update: (id, record) => request(`/records/${id}/`, { method: 'PATCH', body: record }),
};
