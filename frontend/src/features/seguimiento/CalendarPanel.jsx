import { useState } from 'react';
import { CalendarDays, ChevronLeft, ChevronRight, Save, Trash2, UserPlus } from 'lucide-react';
import { controlApi, dateLabel } from './api';
import { FIRST_EXERCISE_YEAR, nextWindowPeriod } from './periods';

const empty = (windows = []) => ({ ...nextWindowPeriod(windows), opens_at: '', closes_at: '', evaluation_open: false });

/** Configurar fechas y elegir destinatarios son operaciones independientes. */
export default function CalendarPanel({ data, run, busy }) {
  const currentYear = Math.max(FIRST_EXERCISE_YEAR, new Date().getFullYear());
  const [visibleYear, setVisibleYear] = useState(currentYear);
  const [draft, setDraft] = useState(() => empty(data.windows));
  const [assignment, setAssignment] = useState({ window: '', owners: [] });
  const [search, setSearch] = useState('');
  const year = Math.min(visibleYear, currentYear);
  const yearWindows = data.windows.filter((period) => Number(period.year) === year);
  const selectedWindow = data.windows.find((period) => period.id === assignment.window);
  const assignedIds = new Set(selectedWindow?.kind === 'evaluation'
    ? (data.evaluation_assignments || []).filter((item) => item.window_id === assignment.window).map((item) => item.owner_id)
    : data.obligations.filter((item) => item.window === assignment.window).map((item) => item.owner));
  const people = data.people.filter((person) => !person.is_superuser && ['trabajador', 'director'].includes(person.role));
  const eligible = (person) => person.can_assign === true;
  const available = people.filter((person) => eligible(person) && !assignedIds.has(person.id));
  const pending = assignment.owners.filter((id) => !assignedIds.has(id));
  const visible = people.filter((person) => `${person.first_name} ${person.last_name} ${person.username} ${person.department_name}`.toLocaleLowerCase('es-MX').includes(search.toLocaleLowerCase('es-MX')));
  const set = (key, value) => setDraft((d) => ({ ...d, [key]: value }));
  const toggle = (id) => setAssignment((current) => ({ ...current,
    owners: current.owners.includes(id) ? current.owners.filter((value) => value !== id) : [...current.owners, id],
  }));
  async function save(e) {
    e.preventDefault();
    await run(async () => {
      const payload = { ...draft };
      delete payload.label;
      delete payload.evaluation_date;
      await controlApi.window({ ...payload, opens_at: new Date(draft.opens_at).toISOString(), closes_at: new Date(draft.closes_at).toISOString() });
      setDraft(empty([...data.windows, draft]));
    });
  }
  async function remove(period) {
    const assignments = period.kind === 'evaluation'
      ? (data.evaluation_assignments || []).filter((item) => item.window_id === period.id)
      : data.obligations.filter((item) => item.window === period.id);
    const warning = assignments.length
      ? `¿Deseas eliminar ${period.label}? Al eliminarlo se anularán ${assignments.length} entrega(s) asignada(s). Dejarán de aparecer como pendientes y no afectarán el cumplimiento. El historial se conservará.`
      : `¿Deseas eliminar ${period.label}?`;
    if (!window.confirm(warning)) return;
    await run(async () => {
      await controlApi.deleteWindow(period.id, { version: period.version, confirm_assigned: assignments.length > 0 });
      if (assignment.window === period.id) setAssignment({ window: '', owners: [] });
    });
  }
  return <>
    <nav className="calendar-year-nav" aria-label="Navegar por año de los periodos">
      <button type="button" className="icon-button" aria-label="Año anterior" title="Año anterior" disabled={year <= FIRST_EXERCISE_YEAR} onClick={() => setVisibleYear(year - 1)}><ChevronLeft size={18} /></button>
      <strong aria-live="polite">Periodos de {year}</strong>
      <button type="button" className="icon-button" aria-label="Año siguiente" title="Año siguiente" disabled={year >= currentYear} onClick={() => setVisibleYear(year + 1)}><ChevronRight size={18} /></button>
    </nav>
    <div className="table-scroll"><table className="records-table"><thead><tr><th>Periodo</th><th>Apertura</th><th>Cierre</th><th>Acciones</th></tr></thead><tbody>
      {yearWindows.map((w) => <tr key={w.id}><td>{w.label}</td><td>{dateLabel(w.opens_at)}</td><td>{dateLabel(w.closes_at)}</td><td><button type="button" title={`Eliminar ${w.label}`} aria-label={`Eliminar ${w.label}`} className="icon-button" disabled={busy} onClick={() => remove(w)}><Trash2 size={17} /></button></td></tr>)}
    </tbody></table></div>
    {!yearWindows.length && <p className="empty">No hay periodos configurados para {year}.</p>}
    <form className="control-section" onSubmit={save}><h2><CalendarDays size={19} />Nuevo periodo</h2><fieldset disabled={busy} className="control-grid">
      <label>Formato<select value={draft.kind} onChange={(e) => setDraft({ ...draft, kind: e.target.value, quarter: e.target.value === 'report' ? draft.year === FIRST_EXERCISE_YEAR ? 4 : 1 : 0, evaluation_open: false })}><option value="pat">PAT</option><option value="report">Informe Trimestral</option><option value="evaluation">Evaluación del PAT</option></select></label>
      <label>Ejercicio<input required type="number" min={FIRST_EXERCISE_YEAR} max="2100" value={draft.year} onChange={(e) => setDraft({ ...draft, year: Number(e.target.value), quarter: draft.kind !== 'report' ? 0 : Number(e.target.value) === FIRST_EXERCISE_YEAR ? 4 : 1 })} /></label>
      {draft.kind === 'report' && <label>Trimestre<select value={draft.quarter} onChange={(e) => set('quarter', Number(e.target.value))}>{[1, 2, 3, 4].map((q) => <option key={q} value={q}>{q}</option>)}</select></label>}
      <label>Apertura<input required type="datetime-local" value={draft.opens_at} onChange={(e) => set('opens_at', e.target.value)} /></label>
      <label>{draft.kind === 'evaluation' ? 'Fecha límite para guardar la evaluación' : 'Cierre'}<input required type="datetime-local" value={draft.closes_at} onChange={(e) => set('closes_at', e.target.value)} /></label>
    </fieldset><div className="control-actions"><button className="primary" disabled={busy}><Save size={17} />Guardar periodo</button></div></form>
    <form className="control-section" onSubmit={(e) => { e.preventDefault(); run(() => controlApi.assignBulk({ window: assignment.window, version: selectedWindow.version, owners: pending })); }}>
      <h2><UserPlus size={19} />Habilitar entregas</h2>
      <div className="assignment-period-row"><label className="assignment-period">Periodo<select required value={assignment.window} onChange={(e) => { setAssignment({ window: Number(e.target.value) || '', owners: [] }); setSearch(''); }}><option value="">Seleccionar periodo</option>{data.windows.map((w) => <option key={w.id} value={w.id}>{w.label}</option>)}</select></label>
        <button className="primary" disabled={busy || !pending.length}><UserPlus size={17} />{selectedWindow?.kind === 'evaluation' ? 'Habilitar evaluación del PAT' : `Habilitar periodo de entrega${selectedWindow ? ` del ${selectedWindow.kind === 'pat' ? 'PAT' : 'Informe Trimestral'}` : ''}`} ({pending.length})</button>
      </div>
      {selectedWindow && <>
        <div className="assignment-toolbar"><label>Buscar persona o área<input type="search" value={search} onChange={(e) => setSearch(e.target.value)} /></label><div className="control-actions"><button type="button" disabled={busy || !available.length} onClick={() => setAssignment((current) => ({ ...current, owners: available.map((person) => person.id) }))}>Seleccionar todos</button><button type="button" disabled={busy || !pending.length} onClick={() => setAssignment((current) => ({ ...current, owners: [] }))}>Quitar selección</button></div></div>
        <p className="muted">{assignedIds.size} {selectedWindow.kind === 'evaluation' ? 'con evaluación habilitada' : 'con entrega'} · {pending.length} {pending.length === 1 ? 'seleccionado' : 'seleccionados'} para habilitar</p>
        <div className="assignment-people">{visible.map((person) => {
          const assigned = assignedIds.has(person.id);
          const canAssign = eligible(person);
          return <label key={person.id} className="assignment-person"><input type="checkbox" checked={assigned || assignment.owners.includes(person.id)} disabled={busy || assigned || !canAssign} onChange={() => toggle(person.id)} /><span><strong>{[person.first_name, person.last_name].filter(Boolean).join(' ') || person.username}</strong><small>{person.role_label} · Área: {person.department_name || 'Sin asignar'} · Jefe: {person.immediate_supervisor_name || 'Sin asignar'}</small></span><small>{assigned ? selectedWindow.kind === 'evaluation' ? 'Evaluación habilitada' : 'Entrega habilitada' : !canAssign ? 'Configurar cuenta' : ''}</small></label>;
        })}{!visible.length && <p className="empty">No hay personas para esta búsqueda.</p>}</div>
      </>}
    </form>
  </>;
}
