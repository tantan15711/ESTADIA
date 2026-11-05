/** API institucional: los permisos y estados vienen de Django, no se simulan. */
import { request } from '../../api/client';
const post = (path, body) => request(`/control/${path}/`, { method: 'POST', body });
export const controlApi = {
  load: () => request('/control/'),
  window: (data) => post('windows', data),
  deleteWindow: (id, data) => post(`windows/${id}/delete`, data),
  assign: (data) => post('assign', data),
  assignBulk: (data) => post('assign-bulk', data),
  supervisorGroup: (data) => post('supervisor-group', data),
  save: (id, data) => post(`deliveries/${id}`, data),
  prepareRecord: (id, data) => post(`prepare-record/${id}`, data),
  transition: (id, data) => post(`transitions/${id}`, data),
  extension: (data) => post('extensions', data),
  decideExtension: (id, data) => post(`extensions/${id}/decide`, data),
  requestExemption: (data) => post('exemption-requests', data),
  decideExemption: (id, data) => post(`exemption-requests/${id}/decide`, data),
  government: (data) => post('government', data),
  assessAction: (id, data) => post(`action-assessments/${id}`, data),
  reportAccess: (id, data) => post(`report-access/${id}`, data),
  exemption: (id, data) => post(`exemptions/${id}`, data),
  historicalAccess: (id, data) => post(`historical-access/${id}`, data),
};

/** datetime-local representa hora local; la API recibe instantes con zona explicita. */
export function localDateTime(value) {
  if (!value) return '';
  const d = new Date(value);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}
// Fecha institucional, no la zona del equipo del revisor. ISO conserva el instante.
export const dateLabel = (value) => value ? new Date(value).toLocaleString('es-MX', { timeZone: 'America/Mexico_City', hour12: false }) : 'Sin entrega';

/** CSV de la vista filtrada. Escapa comillas y neutraliza formulas de hojas de calculo. */
export function exportRows(rows, kind = '') {
  const filename = { pat: 'seguimiento-pat.csv', report: 'seguimiento-informe-trimestral.csv' }[kind] || 'seguimiento-sgoe.csv';
  downloadCSV(filename, [['Persona', 'Área', 'Periodo', 'Estado', 'Primer envío UTC', 'Último envío UTC', 'Retraso'],
    ...rows.map((r) => [r.owner_name, r.department, r.label, r.state_label, r.first_submitted_at, r.submitted_at, r.late || r.overdue ? 'Sí' : 'No'])]);
}

export function exportSummary(rows) {
  downloadCSV('cumplimiento-informes.csv', [['Persona', 'Área', 'Asignados', 'Exentos', 'Enviados', 'Sin enviar', 'Aceptados', 'En corrección', 'Tardíos', 'Pendientes vencidos', 'Entrega %', 'Aceptados %', 'En plazo %', 'Último envío UTC'],
    ...rows.map((p) => [p.name, p.department, p.assigned, p.exempt, p.submitted, p.not_sent, p.accepted, p.corrections, p.late, p.overdue, p.submission_percentage, p.acceptance_percentage, p.timely_percentage, p.latest_submission])]);
}

function downloadCSV(filename, rows) {
  const cell = (v) => {
    let text = String(v ?? '');
    if (/^[\s]*[=+@-]/.test(text)) text = `'${text}`;
    return `"${text.replaceAll('"', '""')}"`;
  };
  const content = rows.map((row) => row.map(cell).join(',')).join('\r\n');
  const url = URL.createObjectURL(new Blob(['\uFEFF', content], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
