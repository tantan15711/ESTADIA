import { useState } from 'react';
import { CalendarDays, Edit3, Save, UserPlus } from 'lucide-react';
import { controlApi, dateLabel, localDateTime } from './api';
import { FIRST_EXERCISE_YEAR, nextWindowPeriod } from './periods';

const empty = (windows = []) => ({ ...nextWindowPeriod(windows), opens_at: '', closes_at: '', evaluation_date: '', enabled: true, evaluation_open: false });

/** Configurar fechas y elegir destinatarios son operaciones independientes. */
export default function CalendarPanel({ data, run, busy }) {
  const [draft, setDraft] = useState(() => empty(data.windows));
  const [assignment, setAssignment] = useState({ window: '', owners: [] });
  const [search, setSearch] = useState('');
  const selectedWindow = data.windows.find((period) => period.id === assignment.window);
  const assignedIds = new Set(data.obligations.filter((item) => item.window === assignment.window).map((item) => item.owner));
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
      const { label, evaluation_date, ...payload } = draft;
      await controlApi.window({ ...payload, ...(draft.kind === 'pat' ? { evaluation_date } : {}), opens_at: new Date(draft.opens_at).toISOString(), closes_at: new Date(draft.closes_at).toISOString() });
      setDraft(empty(draft.id ? data.windows : [...data.windows, draft]));
    });
  }
  return <>
    <div className="table-scroll"><table className="records-table"><thead><tr><th>Periodo</th><th>Apertura</th><th>Cierre</th><th>Evaluación del PAT</th><th>Captura</th><th></th></tr></thead><tbody>
      {data.windows.map((w) => <tr key={w.id}><td>{w.label}</td><td>{dateLabel(w.opens_at)}</td><td>{dateLabel(w.closes_at)}</td><td>{w.kind === 'pat' ? w.evaluation_date : 'No aplica'}</td><td>{w.enabled ? 'Habilitada' : 'Deshabilitada'}</td><td><button title={`Editar ${w.label}`} aria-label={`Editar ${w.label}`} className="icon-button" onClick={() => setDraft({ ...w, opens_at: localDateTime(w.opens_at), closes_at: localDateTime(w.closes_at) })}><Edit3 size={17} /></button></td></tr>)}
    </tbody></table></div>
    {!data.windows.length && <p className="empty">No hay periodos configurados.</p>}
    <form className="control-section" onSubmit={save}><h2><CalendarDays size={19} />{draft.id ? 'Editar periodo' : 'Nuevo periodo'}</h2><fieldset disabled={busy} className="control-grid">
      <label>Formato<select value={draft.kind} disabled={!!draft.id} onChange={(e) => setDraft({ ...draft, kind: e.target.value, quarter: e.target.value === 'pat' ? 0 : draft.year === FIRST_EXERCISE_YEAR ? 4 : 1, evaluation_date: '', evaluation_open: false })}><option value="pat">PAT</option><option value="report">Informe Trimestral</option></select></label>
      <label>Ejercicio<input required type="number" min={FIRST_EXERCISE_YEAR} max="2100" value={draft.year} disabled={!!draft.id} onChange={(e) => setDraft({ ...draft, year: Number(e.target.value), quarter: draft.kind === 'pat' ? 0 : Number(e.target.value) === FIRST_EXERCISE_YEAR ? 4 : 1 })} /></label>
      {draft.kind === 'report' && <label>Trimestre<select value={draft.quarter} disabled={!!draft.id} onChange={(e) => set('quarter', Number(e.target.value))}>{[1, 2, 3, 4].map((q) => <option key={q} value={q}>{q}</option>)}</select></label>}
      <label>Apertura<input required type="datetime-local" value={draft.opens_at} onChange={(e) => set('opens_at', e.target.value)} /></label>
      <label>Cierre<input required type="datetime-local" value={draft.closes_at} onChange={(e) => set('closes_at', e.target.value)} /></label>
      {draft.kind === 'pat' && <label>Fecha de evaluación del PAT<input required type="date" value={draft.evaluation_date || ''} onChange={(e) => set('evaluation_date', e.target.value)} /></label>}
      <label className="control-check"><input type="checkbox" checked={draft.enabled} onChange={(e) => set('enabled', e.target.checked)} />Captura habilitada</label>
      {draft.kind === 'pat' && <label className="control-check"><input type="checkbox" checked={draft.evaluation_open || false} onChange={(e) => set('evaluation_open', e.target.checked)} />Abrir evaluación anual después del cuarto informe aceptado</label>}
    </fieldset><div className="control-actions"><button className="primary" disabled={busy}><Save size={17} />Guardar periodo</button>{draft.id && <button type="button" onClick={() => setDraft(empty(data.windows))}>Cancelar</button>}</div></form>
    <form className="control-section" onSubmit={(e) => { e.preventDefault(); run(() => controlApi.assignBulk({ window: assignment.window, version: selectedWindow.version, owners: pending })); }}>
      <h2><UserPlus size={19} />Habilitar entregas</h2>
      <div className="assignment-period-row"><label className="assignment-period">Periodo<select required value={assignment.window} onChange={(e) => { setAssignment({ window: Number(e.target.value) || '', owners: [] }); setSearch(''); }}><option value="">Seleccionar periodo</option>{data.windows.map((w) => <option key={w.id} value={w.id}>{w.label}</option>)}</select></label>
        <button className="primary" disabled={busy || !pending.length}><UserPlus size={17} />Habilitar periodo de entrega{selectedWindow ? ` del ${selectedWindow.kind === 'pat' ? 'PAT' : 'Informe Trimestral'}` : ''} ({pending.length})</button>
      </div>
      {selectedWindow && <>
        <div className="assignment-toolbar"><label>Buscar persona o área<input type="search" value={search} onChange={(e) => setSearch(e.target.value)} /></label><div className="control-actions"><button type="button" disabled={busy || !available.length} onClick={() => setAssignment((current) => ({ ...current, owners: available.map((person) => person.id) }))}>Seleccionar todos</button><button type="button" disabled={busy || !pending.length} onClick={() => setAssignment((current) => ({ ...current, owners: [] }))}>Quitar selección</button></div></div>
        <p className="muted">{assignedIds.size} con entrega · {pending.length} {pending.length === 1 ? 'seleccionado' : 'seleccionados'} para habilitar</p>
        <div className="assignment-people">{visible.map((person) => {
          const assigned = assignedIds.has(person.id);
          const canAssign = eligible(person);
          return <label key={person.id} className="assignment-person"><input type="checkbox" checked={assigned || assignment.owners.includes(person.id)} disabled={busy || assigned || !canAssign} onChange={() => toggle(person.id)} /><span><strong>{[person.first_name, person.last_name].filter(Boolean).join(' ') || person.username}</strong><small>{person.role_label} · Área: {person.department_name || 'Sin asignar'} · Jefe: {person.immediate_supervisor_name || 'Sin asignar'}</small></span><small>{assigned ? 'Entrega habilitada' : !canAssign ? 'Configurar cuenta' : ''}</small></label>;
        })}{!visible.length && <p className="empty">No hay personas para esta búsqueda.</p>}</div>
      </>}
    </form>
  </>;
}
