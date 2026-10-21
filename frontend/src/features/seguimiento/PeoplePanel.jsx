import { useEffect, useState } from 'react';
import { ExternalLink, Save, Users } from 'lucide-react';
import { controlApi, dateLabel } from './api';

/** El checkbox prepara un cambio; Guardar lo confirma junto con el motivo.
 * Django comprueba que sea el titular y valida la version del permiso.
 */
function AccessControl({ person, busy, run }) {
  const [enabled, setEnabled] = useState(person.report_submission_enabled);
  const [reason, setReason] = useState('');
  if (person.is_superuser) return <span>Titular de Planeación</span>;
  return <form className="report-access-form" onSubmit={(e) => { e.preventDefault(); run(() => controlApi.reportAccess(person.id, { version: person.report_access_version, enabled, reason })); }}>
    <label className="control-check"><input type="checkbox" aria-label={`Envíos habilitados para ${person.username}`} disabled={busy} checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />Envíos habilitados</label>
    <label>Motivo<input required maxLength={1000} aria-label={`Motivo para ${person.username}`} value={reason} onChange={(e) => setReason(e.target.value)} disabled={busy} /></label>
    <button disabled={busy || enabled === person.report_submission_enabled || !reason.trim()} title={`Guardar permiso de ${person.username}`} aria-label={`Guardar permiso de ${person.username}`}><Save size={16} />Guardar</button>
    <small>{person.report_submission_enabled ? 'Envíos actualmente habilitados' : 'Envíos actualmente deshabilitados'}</small>
    {person.report_access_changed_at && <small>{dateLabel(person.report_access_changed_at)}<br />{person.report_access_reason}</small>}
  </form>;
}

/** El grupo predeterminado afecta entregas futuras; la API registra cada cambio. */
function SupervisorGroup({ people, busy, run }) {
  const [directorId, setDirectorId] = useState('');
  const [selected, setSelected] = useState([]);
  const [effectiveFrom, setEffectiveFrom] = useState(() => new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/Mexico_City' }).format(new Date()));
  const [reason, setReason] = useState('');
  const directors = people.filter((person) => person.role === 'director' && person.department);
  const director = directors.find((person) => person.id === Number(directorId));
  const workers = director ? people.filter((person) => person.role === 'trabajador' && person.department === director.department) : [];
  const assigned = workers.filter((person) => person.immediate_supervisor === director?.id).map((person) => person.id);

  useEffect(() => { setSelected(assigned); }, [directorId, people]);

  function toggle(id) {
    setSelected((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id]);
  }

  async function save(event) {
    event.preventDefault();
    const expected = Object.fromEntries(workers.map((person) => [person.id, person.immediate_supervisor]));
    await run(() => controlApi.supervisorGroup({ director: director.id, workers: selected, expected, effective_from: effectiveFrom, reason }));
  }

  return <section className="control-section supervisor-group"><h2><Users size={19} />Trabajadores por jefe inmediato</h2>
    <form onSubmit={save}>
      <label>Director<select value={directorId} onChange={(event) => setDirectorId(event.target.value)}><option value="">Seleccionar director</option>{directors.map((person) => <option key={person.id} value={person.id}>{[person.first_name, person.last_name].filter(Boolean).join(' ') || person.username} / {person.department_name}</option>)}</select></label>
      {director && <><p className="muted">{workers.length} trabajadores activos en {director.department_name}. La asignación se aplicará a las próximas entregas.</p>
        <div className="supervisor-workers">{workers.map((person) => <label key={person.id} className="supervisor-worker"><input type="checkbox" checked={selected.includes(person.id)} disabled={busy} onChange={() => toggle(person.id)} /><span><strong>{[person.first_name, person.last_name].filter(Boolean).join(' ') || person.username}</strong><small>{person.username}</small>{person.immediate_supervisor_name && person.immediate_supervisor !== director.id && <small>Jefe actual: {person.immediate_supervisor_name}</small>}</span></label>)}
          {!workers.length && <p className="empty">No hay trabajadores activos en esta área.</p>}
        </div>
        <div className="control-grid"><label>Vigente desde<input required type="date" value={effectiveFrom} onChange={(event) => setEffectiveFrom(event.target.value)} /></label><label>Motivo del cambio<input required maxLength={500} value={reason} onChange={(event) => setReason(event.target.value)} /></label></div>
        <button className="primary" disabled={busy || !workers.length || !effectiveFrom || !reason.trim() || [...selected].sort().join(',') === [...assigned].sort().join(',')}><Save size={17} />Guardar grupo</button>
      </>}
    </form>
  </section>;
}

export default function PeoplePanel({ data, busy, run, adminUrl }) {
  return <><div className="control-actions"><a href={adminUrl} target="_blank" rel="noreferrer" className="primary"><ExternalLink size={17} />Administrar cuentas</a></div>
    <SupervisorGroup people={data.people} busy={busy} run={run} />
    <div className="table-scroll"><table className="records-table"><thead><tr><th>Usuario</th><th>Nombre</th><th>Perfil / Área</th><th>Inicio de funciones</th><th>Monitoreo</th><th>Envío de informes</th></tr></thead><tbody>{data.people.map((p) => <tr key={p.id}><td>{p.username}</td><td>{p.first_name} {p.last_name}</td><td>{p.role_label}<small>{p.department_name || 'Sin asignar'}</small></td><td>{p.employment_started_on || 'Sin registrar'}</td><td>{p.is_superuser || (p.role === 'auxiliar' && p.planning_access) ? 'Institucional' : 'Propio / asignado'}</td><td><AccessControl key={`${p.id}-${p.report_access_version}`} person={p} busy={busy} run={run} /></td></tr>)}</tbody></table></div>
    {!!data.assignments?.length && <details className="control-section"><summary>Historial de adscripción y jefaturas</summary><div className="table-scroll"><table className="records-table"><thead><tr><th>Persona</th><th>Área de adscripción</th><th>Jefe</th><th>Vigencia</th><th>Registrado por</th><th>Motivo</th></tr></thead><tbody>{data.assignments.map((entry, index) => <tr key={`${entry.person_id}-${index}`}><td>{entry.person__username}</td><td>{entry.department__name || 'Sin asignar'}</td><td>{entry.supervisor__username || 'Sin asignar'}</td><td>{entry.effective_from || 'Inicio no documentado'} → {entry.effective_until || 'Actual'}</td><td>{entry.actor__username || 'Registro inicial'}</td><td>{entry.reason}</td></tr>)}</tbody></table></div></details>}
  </>;
}
