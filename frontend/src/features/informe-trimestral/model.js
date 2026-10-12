/** Adaptación pura entre controles React y el JSON `data` del registro informe-trimestral (DP-RG.02); sin red ni estado global. */

export const QUARTERS = [
  { value: '1', label: '1', months: 'Ene-Mzo' },
  { value: '2', label: '2', months: 'Abr-Jun' },
  { value: '3', label: '3', months: 'Jul-Sept' },
  { value: '4', label: '4', months: 'Oct-Dic' },
];

/** El key es solo de React (listas y reordenamiento); nunca se envía al servidor. */
export function newAction() {
  return {
    key: `new-${crypto.randomUUID()}`,
    number: '', pide: '', cacei: '', seaes: '',
    pide_code: '', cacei_code: '', seaes_code: '', // código visible de la referencia elegida (para el PDF)
    in_pat: '', // 'si' | 'no' | ''
    description: '', planned: '', done: '', shortfall_reason: '', impact: '',
    highlight: '', // 'si' | 'no' | '' (destacar para informe de Gobierno)
    done_date: '', evidence_url: '',
  };
}

export function newReport(user = {}) {
  const fullName = [user.first_name, user.last_name].filter(Boolean).join(' ');
  return {
    year: String(new Date().getFullYear()), quarter: '', work_area: '', month_year: '',
    prepared_by: fullName || user.username || '', report_date: '', approved_by: '', received_date: '',
    actions: [newAction()],
  };
}

const text = (value) => (value == null ? '' : String(value));

/**
 * Convierte el registro del servidor en estado de formulario (todo cadenas, inputs controlados).
 * Acepta registros viejos que solo tenían area_trabajo y descripcion_actividades.
 */
export function fromServer(record) {
  const data = record.data || {};
  const blank = newAction();
  const source = Array.isArray(data.actions)
    ? data.actions
    : (data.descripcion_actividades ? [{ description: data.descripcion_actividades }] : []);
  return {
    year: text(record.year), quarter: text(record.period),
    work_area: text(data.work_area ?? data.area_trabajo), month_year: text(data.month_year),
    prepared_by: text(data.prepared_by), report_date: text(data.report_date),
    approved_by: text(data.approved_by), received_date: text(data.received_date),
    actions: source.map((a) => Object.fromEntries(Object.keys(blank).map((field) => (
      [field, field === 'key' ? `new-${crypto.randomUUID()}` : text(a[field])])))),
  };
}

/**
 * Lista blanca del contenido del informe. `previousData` conserva lo que otros flujos
 * (revisión, observaciones) hayan escrito en `data` y que este formulario no maneja.
 */
export function toPayload(report, previousData = {}) {
  return {
    title: `Informe Trimestral - ${report.year} - T${report.quarter}`,
    year: Number(report.year),
    period: Number(report.quarter),
    data: {
      ...previousData,
      // Claves del formulario anterior: las lee seguimiento/ y el esquema vigente del servidor.
      area_trabajo: report.work_area.trim(),
      descripcion_actividades: report.actions.map((a) => a.description.trim()).filter(Boolean).join('\n\n'),
      work_area: report.work_area.trim(), month_year: report.month_year,
      prepared_by: report.prepared_by.trim(), report_date: report.report_date,
      approved_by: report.approved_by.trim(), received_date: report.received_date,
      actions: report.actions.map(({ key, ...action }) => action),
    },
  };
}

/** Cumplimiento = (R / P) * 100, con un decimal; null si no se puede calcular. */
export function compliance(planned, done) {
  const p = Number(planned);
  const r = Number(done);
  if (planned === '' || done === '' || !Number.isFinite(p) || !Number.isFinite(r) || p <= 0) return null;
  return Math.round((r / p) * 1000) / 10;
}

/** Rango de fechas válido para "Fecha de realización" según año y trimestre (sin zonas horarias). */
export function quarterRange(year, quarter) {
  const y = Number(year);
  const q = Number(quarter);
  if (!y || !(q >= 1 && q <= 4)) return {};
  const pad = (n) => String(n).padStart(2, '0');
  const startMonth = (q - 1) * 3 + 1;
  const endMonth = q * 3;
  const lastDay = new Date(y, endMonth, 0).getDate();
  return { min: `${y}-${pad(startMonth)}-01`, max: `${y}-${pad(endMonth)}-${pad(lastDay)}` };
}

/** Un informe se puede guardar con trimestre, área y al menos una acción con descripción. */
export function validate(report) {
  if (!report.quarter) return 'Selecciona un trimestre antes de guardar.';
  if (!report.work_area.trim()) return 'Completa el área de trabajo antes de guardar.';
  if (!report.actions.some((a) => a.description.trim())) return 'Describe las actividades de al menos una acción.';
  return '';
}