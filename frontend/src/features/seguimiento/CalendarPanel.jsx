import { useState } from 'react';
import { CalendarDays, Edit3, Save, UserPlus } from 'lucide-react';
import { controlApi, dateLabel, localDateTime } from './api';

const empty = () => ({ kind: 'pat', year: new Date().getFullYear(), quarter: 0, opens_at: '', closes_at: '', evaluation_date: '', report_max_days: 30, enabled: true });

/** Calendario y obligaciones son decisiones explicitas del Superadmin. */
export default function CalendarPanel({ data, run, busy }) {
  const [draft, setDraft] = useState(empty);
  const [assignment, setAssignment] = useState({ window: '', owner: '', supervisor: '' });
  const set = (key, value) => setDraft((d) => ({ ...d, [key]: value }));
  async function save(e) {
    e.preventDefault();
    await run(async () => {
      const { label, ...payload } = draft;
      await controlApi.window({ ...payload, opens_at: new Date(draft.opens_at).toISOString(), closes_at: new Date(draft.closes_at).toISOString() });
      setDraft(empty());
    });
  }
  return <>
    <div className="table-scroll"><table className="records-table"><thead><tr><th>Periodo</th><th>Apertura</th><th>Cierre</th><th>Evaluación</th><th>Captura</th><th></th></tr></thead><tbody>
      {data.windows.map((w) => <tr key={w.id}><td>{w.label}</td><td>{dateLabel(w.opens_at)}</td><td>{dateLabel(w.closes_at)}</td><td>{w.evaluation_date}</td><td>{w.enabled ? 'Habilitada' : 'Deshabilitada'}</td><td><button title={`Editar ${w.label}`} aria-label={`Editar ${w.label}`} className="icon-button" onClick={() => setDraft({ ...w, opens_at: localDateTime(w.opens_at), closes_at: localDateTime(w.closes_at) })}><Edit3 size={17} /></button></td></tr>)}
    </tbody></table></div>
    {!data.windows.length && <p className="empty">No hay periodos configurados.</p>}
    <form className="control-section" onSubmit={save}><h2><CalendarDays size={19} />{draft.id ? 'Editar periodo' : 'Nuevo periodo'}</h2><fieldset disabled={busy} className="control-grid">
      <label>Formato<select value={draft.kind} disabled={!!draft.id} onChange={(e) => setDraft({ ...draft, kind: e.target.value, quarter: e.target.value === 'pat' ? 0 : 1 })}><option value="pat">PAT</option><option value="report">Informe Trimestral</option></select></label>
      <label>Ejercicio<input required type="number" min="2000" max="2100" value={draft.year} disabled={!!draft.id} onChange={(e) => set('year', Number(e.target.value))} /></label>
      {draft.kind === 'report' && <label>Trimestre<select value={draft.quarter} disabled={!!draft.id} onChange={(e) => set('quarter', Number(e.target.value))}>{[1, 2, 3, 4].map((q) => <option key={q} value={q}>{q}</option>)}</select></label>}
      <label>Apertura<input required type="datetime-local" value={draft.opens_at} onChange={(e) => set('opens_at', e.target.value)} /></label>
      <label>Cierre<input required type="datetime-local" value={draft.closes_at} onChange={(e) => set('closes_at', e.target.value)} /></label>
      <label>Fecha de evaluación<input required type="date" value={draft.evaluation_date} onChange={(e) => set('evaluation_date', e.target.value)} /></label>
      <label>Plazo por actividad (días)<input required type="number" min="1" max="365" value={draft.report_max_days} onChange={(e) => set('report_max_days', Number(e.target.value))} /></label>
      <label className="control-check"><input type="checkbox" checked={draft.enabled} onChange={(e) => set('enabled', e.target.checked)} />Captura habilitada</label>
    </fieldset><div className="control-actions"><button className="primary" disabled={busy}><Save size={17} />Guardar periodo</button>{draft.id && <button type="button" onClick={() => setDraft(empty())}>Cancelar</button>}</div></form>
    <form className="control-section" onSubmit={(e) => { e.preventDefault(); run(() => controlApi.assign(assignment)); }}><h2><UserPlus size={19} />Asignar entrega</h2><fieldset className="control-grid" disabled={busy}>
      <label>Periodo<select required value={assignment.window} onChange={(e) => setAssignment({ ...assignment, window: Number(e.target.value) })}><option value="">Seleccionar</option>{data.windows.map((w) => <option key={w.id} value={w.id}>{w.label}</option>)}</select></label>
      <label>Responsable<select required value={assignment.owner} onChange={(e) => setAssignment({ ...assignment, owner: Number(e.target.value) })}><option value="">Seleccionar</option>{data.people.filter((p) => p.department).map((p) => <option key={p.id} value={p.id}>{p.username} / {p.department_name}</option>)}</select></label>
      <label>Jefe inmediato<select required value={assignment.supervisor} onChange={(e) => setAssignment({ ...assignment, supervisor: Number(e.target.value) })}><option value="">Seleccionar</option>{data.people.filter((p) => (p.is_superuser || p.role === 'director') && p.id !== assignment.owner).map((p) => <option key={p.id} value={p.id}>{p.username}</option>)}</select></label>
    </fieldset><button className="primary" disabled={busy}><UserPlus size={17} />Asignar</button></form>
  </>;
}
