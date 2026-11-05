/** Adaptacion pura entre controles React y contrato PAT; sin red ni estado global. */
import { FIRST_EXERCISE_YEAR } from '../seguimiento/periods.js';

export const MONTHS = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];

/** La fecha institucional evita adelantar el ejercicio por la zona horaria del navegador. */
export function institutionalYear(date = new Date()) {
  return Number(new Intl.DateTimeFormat('en-US', {
    timeZone: 'America/Mexico_City', year: 'numeric',
  }).format(date));
}

export function institutionalDate(date = new Date()) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-US', {
    timeZone: 'America/Mexico_City', year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(date).map(({ type, value }) => [type, value]));
  return `${parts.year}-${parts.month}-${parts.day}`;
}

/** Los IDs temporales son exclusivamente de React; nunca se envian como UUID de BD. */
export function newAction() {
  return { key: `new-${crypto.randomUUID()}`, description: '', unit: '',
    pide: '', cacei: '', seaes: '', months: [], realized_months: [], is_active: true };
}

export function newPlan(user, assignedPeriod = null) {
  return { year: assignedPeriod?.year || FIRST_EXERCISE_YEAR, responsible_name: [user.first_name, user.last_name].filter(Boolean).join(' '),
    affiliation: user.affiliation || user.department_name || '',
    department_text: user.department_text || user.department_name || '',
    responsible_position: user.position || '',
    supervisor_name: user.immediate_supervisor_name || '', supervisor_position: user.immediate_supervisor_position || '',
    planning_director_name: user.planning_director_name || '',
    evaluation_achievements: [], evaluation_causes: '', next_year_decisions: '', actions: [] };
}

/** Convierte null de BD en cadena vacia para que los inputs permanezcan controlados. */
export function fromServer(plan) {
  return { ...plan, actions: plan.actions.map((a) => ({ ...a, key: a.id,
    realized_months: a.realized_months || [], pide: a.pide ?? '', cacei: a.cacei ?? '', seaes: a.seaes ?? '' })) };
}

/**
 * Lista blanca: la cantidad programada se deriva de los meses en Django.
 * Los meses realizados se calculan en el servidor desde informes aceptados.
 */
export function toPayload(plan) {
  return {
    year: Number(plan.year),
    actions: plan.actions.map((a) => ({ ...(a.id ? { id: a.id } : {}),
      description: a.description, unit: a.unit,
      pide: a.pide || null, cacei: a.cacei || null, seaes: a.seaes || null,
      months: [...a.months].sort((a, b) => a - b), is_active: a.is_active,
    })),
  };
}

export function monthProgress(action) {
  const planned = (action.months || []).filter((month) => !action.exempt_months?.includes(month)).length;
  const realized = Number(action.realized_count ?? action.realized_months?.length ?? 0);
  return { planned, realized, percentage: planned ? Math.round((100 / planned) * realized * 100) / 100 : null };
}

export function wordCount(text) {
  return text.trim() ? text.trim().split(/\s+/u).length : 0;
}

export function achievementGuidance(year) {
  return `El texto deberá hacer referencia a los logros o resultados alcanzados durante ${year}. `
    + 'Se pueden incluir el número de logros que se consideren relevantes, pero cada logro o resultado debe integrarse en párrafos de máximo 100 palabras. '
    + 'Cuando se estime necesario, podrán incorporarse las tablas, gráficas, notas a pie de página, anexos y demás elementos que proporcione mayor claridad a la interpretación del texto. '
    + 'El texto de las figuras y anexos no se contabilizará para el límite de extensión de las secciones.';
}

/** Un mes tiene un unico trimestre; una accion puede aparecer en varios trimestres. */
export function inQuarter(action, quarter) {
  return action.months.some((month) => Math.ceil(month / 3) === quarter);
}
