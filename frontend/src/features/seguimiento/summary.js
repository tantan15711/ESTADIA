/** Resumen de ENTREGAS, no de metas PAT. La fuente ya viene autorizada por Django.
 * Una obligacion cuenta una vez aunque tenga reenvios. Sin asignaciones, el
 * porcentaje es null (no 0% ni 100%). Las devoluciones siguen contando como
 * recibidas, pero nunca como aceptadas. Los filtros aplican al denominador.
 */
export function summarizeReports(obligations, people, { year = '', quarter = '', search = '' } = {}) {
  const query = search.trim().toLocaleLowerCase('es-MX');
  const rows = obligations.filter((o) => o.kind === 'report' && (!year || o.year === Number(year)) && (!quarter || o.quarter === Number(quarter)));
  const persons = new Map();
  const make = (id, name, department, username = '') => ({ id, name, username, department: department || 'Sin área', assigned: 0, exempt: 0, submitted: 0, accepted: 0, late: 0, overdue: 0, corrections: 0, on_time: 0, latest_submission: null });
  // Incluye trabajadores sin entregas: no desaparecer del panel por no enviar.
  for (const p of people) if (p.role === 'trabajador') persons.set(p.id, make(p.id, [p.first_name, p.last_name].filter(Boolean).join(' ') || p.username, p.department_name, p.username));
  const seen = new Set();
  for (const o of rows) {
    if (seen.has(o.id)) continue;
    seen.add(o.id);
    const p = persons.get(o.owner) || make(o.owner, o.owner_name, o.department);
    // Mantiene el area que quedo registrada con la obligacion del periodo.
    p.department = o.department || p.department;
    if (o.state === 'exempt') {
      p.exempt += 1;
      persons.set(p.id, p);
      continue;
    }
    p.assigned += 1;
    if (o.submitted_at) {
      p.submitted += 1;
      if (o.late) p.late += 1; else p.on_time += 1;
      if (!p.latest_submission || Date.parse(o.submitted_at) > Date.parse(p.latest_submission)) p.latest_submission = o.submitted_at;
    }
    if (o.state === 'accepted') p.accepted += 1;
    if (o.state === 'correction') p.corrections += 1;
    if (o.overdue) p.overdue += 1;
    persons.set(p.id, p);
  }
  const percent = (part, total) => total ? Math.round(part * 10000 / total) / 100 : null;
  return [...persons.values()].filter((p) => !query || `${p.name} ${p.username} ${p.department}`.toLocaleLowerCase('es-MX').includes(query)).map((p) => ({
    ...p, not_sent: p.assigned - p.submitted,
    submission_percentage: percent(p.submitted, p.assigned),
    acceptance_percentage: percent(p.accepted, p.assigned),
    timely_percentage: percent(p.on_time, p.assigned),
  })).sort((a, b) => a.name.localeCompare(b.name, 'es-MX') || a.id - b.id);
}

export function deliveryTotals(rows, user) {
  const monitoring = user.is_superuser || (user.role === 'auxiliar' && user.planning_access);
  const supervised = !monitoring && ['director', 'jefe_superior'].includes(user.role);
  const scope = supervised ? rows.filter((row) => row.supervisor === user.id && row.owner !== user.id) : rows;
  return {
    expected: scope.filter((row) => row.state !== 'exempt').length,
    exempt: scope.filter((row) => row.state === 'exempt').length,
    accepted: scope.filter((row) => row.state === 'accepted').length,
    reviewing: scope.filter((row) => ['boss', 'planning'].includes(row.state)).length,
    overdue: scope.filter((row) => row.overdue).length,
    late: scope.filter((row) => row.late).length,
  };
}
