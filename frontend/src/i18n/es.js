/** Etiquetas de presentación. Nunca se envían como claves o estados a la API. */
const fields = {
  non_field_errors: 'Formulario', detail: 'Detalle', data: 'Contenido',
  username: 'Usuario', password: 'Contraseña', first_name: 'Nombre', last_name: 'Apellidos',
  id: 'Identificador', title: 'Título', name: 'Nombre', form: 'Formato', kind: 'Formato',
  owner: 'Responsable', department: 'Departamento', year: 'Año', period: 'Periodo', quarter: 'Trimestre',
  state: 'Estado', status: 'Estado', version: 'Versión', schema_version: 'Versión del esquema',
  window: 'Periodo de entrega', plan: 'PAT', plan_version: 'Versión del PAT',
  entries: 'Actividades reportadas', actions: 'Acciones', action: 'Acción', number: 'Número',
  description: 'Descripción', unit: 'Unidad de medida', planned_quantity: 'Cantidad programada',
  realized: 'Cantidad realizada', performed_on: 'Fecha de realización', explanation: 'Resultados o causas',
  government_candidate: 'Propuesto para gobierno', suitable: 'Apto para gobierno',
  months: 'Meses', is_active: 'Activo', pide: 'PIDE', cacei: 'CACEI', seaes: 'SEAES',
  responsible_name: 'Nombre del responsable', affiliation: 'Área de adscripción',
  responsible_position: 'Cargo del responsable', supervisor: 'Jefe inmediato',
  supervisor_name: 'Nombre del jefe inmediato', supervisor_position: 'Cargo del jefe inmediato',
  planning_director_name: 'Nombre del titular de Planeación',
  evaluation_achievements: 'Logros', evaluation_causes: 'Causas de metas no logradas',
  next_year_decisions: 'Decisiones para el siguiente año',
  opens_at: 'Fecha de apertura', closes_at: 'Fecha de cierre', evaluation_date: 'Fecha de evaluación',
  report_max_days: 'Plazo por actividad (días)', enabled: 'Habilitado', late: 'Con retraso',
  submitted_at: 'Fecha de envío', deadline_at_submission: 'Plazo al enviar',
  sender_id: 'Identificador del remitente', sender_username: 'Usuario remitente', sender_name: 'Nombre del remitente',
  extension: 'Prórroga', requested_until: 'Fecha solicitada', until: 'Fecha autorizada',
  reason: 'Motivo', note: 'Observación', user: 'Usuario', before: 'Valor anterior',
  entry: 'Actividad', entry_id: 'Identificador de actividad', obligation: 'Entrega asignada',
};

const events = {
  created: 'Creación', updated: 'Actualización', assigned: 'Asignación de entrega', saved: 'Guardado',
  submit: 'Envío', approve: 'Aprobación', return: 'Devolución', reopen: 'Reapertura',
  window_saved: 'Configuración del periodo', report_access_changed: 'Cambio del permiso de envío',
  extension_requested: 'Solicitud de prórroga', extension_decided: 'Resolución de prórroga',
  government_decided: 'Dictamen para gobierno',
  exempted: 'Exención', exemption_revoked: 'Revocación de exención',
  historical_access_changed: 'Cambio de acceso histórico',
};
const states = {
  draft: 'Borrador', boss: 'Revisión del jefe', planning: 'Revisión de Planeación',
  correction: 'Corrección requerida', accepted: 'Aceptado', exempt: 'Exento', pending: 'Pendiente',
  granted: 'Concedida', denied: 'Denegada', pat: 'PAT', report: 'Informe trimestral',
};

export const fieldLabel = (key) => fields[key] || key;
export const eventLabel = (action) => events[action] || 'Evento registrado';

/** Traduce las claves de la vista histórica, no su contenido libre ni el original. */
export function snapshotForDisplay(value, key = '') {
  if (value === null) return 'Sin dato';
  if (typeof value === 'boolean') return value ? 'Sí' : 'No';
  if (Array.isArray(value)) return value.map((item) => snapshotForDisplay(item));
  if (typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([field, item]) => [fieldLabel(field), snapshotForDisplay(item, field)]));
  if (['state', 'status', 'kind'].includes(key)) return states[value] || value;
  return value;
}
