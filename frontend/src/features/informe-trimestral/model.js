/** Adaptación pura entre controles React y el JSON `data` del registro informe-trimestral (DP-RG.02); sin red ni estado global. */
import { inQuarter, institutionalDate } from '../pat/model.js';
import { FIRST_EXERCISE_YEAR } from '../seguimiento/periods.js';

export const QUARTERS = [
  { value: '1', label: '1', months: 'Ene-Mzo' },
  { value: '2', label: '2', months: 'Abr-Jun' },
  { value: '3', label: '3', months: 'Jul-Sept' },
  { value: '4', label: '4', months: 'Oct-Dic' },
];

export const MONTHS_ES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
  'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

export function monthYearLabel(value) {
  const [year, month] = (value || '').split('-');
  const name = MONTHS_ES[Number(month) - 1];
  return /^\d{4}$/.test(year || '') && name ? `${name[0].toUpperCase()}${name.slice(1)} de ${year}` : '';
}

/** Campos que captura la persona; son los únicos que se conservan al volver a consultar el PAT. */
const USER_FIELDS = ['completion', 'planned', 'done', 'description', 'shortfall_reason', 'impact', 'highlight', 'done_date', 'evidence_url'];

/** El key es solo de React (listas y reordenamiento); nunca se envía al servidor. */
export function newAction() {
  const entryId = crypto.randomUUID();
  return {
    key: entryId, entry_id: entryId,
    number: '', pide: '', cacei: '', seaes: '',
    pide_code: '', cacei_code: '', seaes_code: '', // código visible de la referencia elegida (para el PDF)
    in_pat: '', // 'si' | 'no' | ''
    pat_action: '', // texto de la acción especificada en el PAT (o descripción de la que no está en el PAT)
    pat_action_id: '', // id de la acción del PAT; vacío si la acción no estaba en el PAT
    unit: '', pat_annual: '', // unidad y meses anuales programados en el PAT al momento de cargarla
    description: '', scheduled_month: '', completion: '', planned: '', done: '', shortfall_reason: '', impact: '',
    highlight: '', // 'si' | 'no' | '' (destacar para informe de Gobierno)
    done_date: '', evidence_url: '',
  };
}

/** Acción que no estaba en el PAT vigente: en_PAT = NO y meta programada P = 0. */
export function newExtraAction() {
  return { ...newAction(), in_pat: 'no', planned: '0' };
}

/** Las acciones del PAT llevan el id de origen; ese vínculo permite comparar lo planeado contra lo realizado. */
export const isPatAction = (action) => Boolean(action.pat_action_id);

export function newReport(user = {}, assignedPeriod = null) {
  const fullName = [user.first_name, user.last_name].filter(Boolean).join(' ');
  const elaboratedOn = institutionalDate();
  return {
    year: String(assignedPeriod?.year || FIRST_EXERCISE_YEAR), quarter: String(assignedPeriod?.quarter || 1),
    work_area: user.department_name || '', month_year: elaboratedOn.slice(0, 7),
    prepared_by: fullName, report_date: elaboratedOn, approved_by: user.immediate_supervisor_name || '', received_date: '',
    pat_plan_id: '', // PAT del que se cargaron las acciones
    actions: [],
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
    pat_plan_id: text(data.pat_plan_id),
    actions: source.map((a) => {
      const entryId = a.entry_id || crypto.randomUUID();
      return { ...Object.fromEntries(Object.keys(blank).map((field) => (
        [field, field === 'key' ? entryId : field === 'entry_id' ? entryId : text(a[field])]))),
        legacy: !record.data?.reporting_mode };
    }),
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
      pat_plan_id: report.pat_plan_id,
      reporting_mode: report.actions.some((action) => !action.legacy) ? 'monthly' : previousData.reporting_mode,
      actions: report.actions.map(({ key, legacy, ...action }) => action),
    },
  };
}

/** Cumplimiento = (R / P) * 100, con un decimal; null si no se puede calcular (por ejemplo P = 0). */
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

const codeOf = (references, framework, id) => (
  id == null || id === '' ? '' : (references.find((r) => r.framework === framework && String(r.id) === String(id))?.code ?? ''));

/**
 * Una actividad por mes programado del trimestre, más las actividades de meses
 * anteriores que se enviaron como incumplidas y aún no se recuperan.
 */
export function actionsFromPat(plan, quarter, references = [], priorDeliveries = []) {
  const q = Number(quarter);
  const actions = (plan.actions || []).filter((a) => a.is_active !== false);
  const pending = new Set();
  for (const delivery of [...priorDeliveries].filter((item) => item.kind === 'report' && item.submitted_at
    && Number(item.year) === Number(plan.year) && Number(item.quarter) < q && String(item.plan) === String(plan.id))
    .sort((a, b) => a.quarter - b.quarter)) {
    for (const entry of delivery.entries || []) {
      const action = actions.find((a) => String(a.id) === String(entry.action));
      if (!action) continue;
      const months = entry.scheduled_month ? [Number(entry.scheduled_month)]
        : Number(entry.realized) === 0 ? (action.months || []).filter((m) => Math.ceil(m / 3) === Number(delivery.quarter)) : [];
      for (const month of months) {
        const key = `${action.id}:${month}`;
        if (Number(entry.realized) > 0) pending.delete(key); else pending.add(key);
      }
    }
  }
  return actions
    .sort((a, b) => Number(a.number || 0) - Number(b.number || 0))
    .flatMap((a) => (a.months || []).filter((month) => Math.ceil(month / 3) === q || pending.has(`${a.id}:${month}`))
      .sort((x, y) => x - y).map((month) => ({
      ...newAction(),
      in_pat: 'si', pat_action_id: text(a.id), number: text(a.number), pat_action: text(a.description),
      unit: text(a.unit), pat_annual: text(a.planned_quantity), scheduled_month: text(month), planned: '1',
      pide: text(a.pide), cacei: text(a.cacei), seaes: text(a.seaes),
      pide_code: codeOf(references, 'PIDE', a.pide), cacei_code: codeOf(references, 'CACEI', a.cacei), seaes_code: codeOf(references, 'SEAES', a.seaes),
    })));
}

/** ¿La persona ya capturó algo en esta acción del PAT? */
export const hasData = (action) => USER_FIELDS.some((field) => text(action[field]).trim() !== '');

/**
 * Sustituye las acciones del PAT por las recién consultadas y conserva las agregadas a mano.
 * Con `carry` (mismo trimestre) se conserva lo capturado en las acciones que siguen vigentes.
 */
export function mergeActions(current, fresh, { carry = false } = {}) {
  const previous = new Map(current.filter(isPatAction).map((a) => [`${a.pat_action_id}:${a.scheduled_month}`, a]));
  const fromPat = fresh.map((action) => {
    const old = carry ? previous.get(`${action.pat_action_id}:${action.scheduled_month}`) : null;
    return old ? { ...action, key: old.key, entry_id: old.entry_id,
      ...Object.fromEntries(USER_FIELDS.map((field) => [field, old[field]])) } : action;
  });
  return [...fromPat, ...current.filter((a) => !isPatAction(a))];
}

/** Lo que falta para poder enviar el informe. Guardar un borrador incompleto sí se permite. */
export function pendingIssues(report, hasExemptPat = false) {
  const issues = [];
  const { min, max } = quarterRange(report.year, report.quarter);
  if (!report.prepared_by?.trim()) issues.push('Nombre de quien elaboró no configurado. Pide al Titular de Planeación que corrija el perfil.');
  if (!report.report_date) issues.push('Fecha de elaboración no definida. Recarga el informe.');
  if (!report.approved_by?.trim()) issues.push('Nombre del jefe inmediato no configurado. Pide al Titular de Planeación que corrija el perfil.');
  if (!report.quarter) issues.push('Selecciona el trimestre.');
  if (!report.pat_plan_id && !hasExemptPat) issues.push('Selecciona el PAT de origen.');
  if (!report.work_area.trim()) issues.push('Completa el área de trabajo.');
  if (!report.actions.length) issues.push('No hay acciones que reportar.');
  report.actions.forEach((a, i) => {
    const name = `Acción ${a.number || i + 1}`;
    if (!a.legacy) {
      if (!['si', 'no'].includes(a.completion)) issues.push(`${name}: indica si se cumplió o incumplió.`);
      if (a.completion === 'si' && !a.done_date) issues.push(`${name}: indica la fecha de realización.`);
      if (a.completion === 'no' && !a.shortfall_reason.trim()) issues.push(`${name}: justifica el incumplimiento.`);
      if (a.completion === 'si' && !a.description.trim()) issues.push(`${name}: describe las actividades desarrolladas.`);
      if (a.done_date && (a.done_date < min || a.done_date > max)) issues.push(`${name}: la fecha debe corresponder al trimestre del informe.`);
      if (a.evidence_url.trim()) {
        try {
          const url = new URL(a.evidence_url);
          if (url.protocol !== 'https:' || !['drive.google.com', 'docs.google.com'].includes(url.hostname)) issues.push(`${name}: la evidencia debe ser un enlace HTTPS de Google Drive.`);
        } catch { issues.push(`${name}: la evidencia debe ser un enlace HTTPS de Google Drive.`); }
      }
      if (!isPatAction(a) && !a.pat_action.trim()) issues.push(`${name}: describe la acción que no estaba en el PAT.`);
      if (!a.unit.trim()) issues.push(`${name}: indica la unidad de medida.`);
      return;
    }
    if (isPatAction(a)) {
      if (a.planned === '' || !Number.isFinite(Number(a.planned)) || Number(a.planned) < 0) issues.push(`${name}: captura el Programado (P) del trimestre, igual o mayor a 0.`);
    } else if (!a.pat_action.trim()) {
      issues.push(`${name}: describe la acción que no estaba en el PAT.`);
    }
    if (!a.unit.trim()) issues.push(`${name}: indica la unidad de medida.`);
    if (a.done === '' || !Number.isFinite(Number(a.done)) || Number(a.done) < 0) issues.push(`${name}: captura el Realizado (R).`);
    if (Number(a.done) > 0 && !a.done_date) issues.push(`${name}: indica la fecha de realización.`);
    if (a.done_date && (a.done_date < min || a.done_date > max)) issues.push(`${name}: la fecha debe corresponder al trimestre del informe.`);
    if (a.done !== '' && Number(a.done) === 0 && !a.shortfall_reason.trim()) issues.push(`${name}: explica por qué no se realizó.`);
    if (!a.description.trim()) issues.push(`${name}: describe las actividades desarrolladas.`);
    if (a.evidence_url.trim()) {
      try {
        const url = new URL(a.evidence_url);
        if (url.protocol !== 'https:' || !['drive.google.com', 'docs.google.com'].includes(url.hostname)) {
          issues.push(`${name}: la evidencia debe ser un enlace HTTPS de Google Drive.`);
        }
      } catch {
        issues.push(`${name}: la evidencia debe ser un enlace HTTPS de Google Drive.`);
      }
    }
  });
  return issues;
}
