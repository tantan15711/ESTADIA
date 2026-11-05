import { useState } from 'react';
import { Check } from 'lucide-react';
import { controlApi, dateLabel } from './api';

/** Los meses informan el dictamen anual; Planeación toma la decisión final. */
export default function ActionAssessmentPanel({ metrics, people = [], admin, busy, run }) {
  const [role, setRole] = useState('');
  const [personId, setPersonId] = useState('');
  const [decisionFilter, setDecisionFilter] = useState('all');
  const [selected, setSelected] = useState(null);
  const [fulfilled, setFulfilled] = useState('');
  const [reason, setReason] = useState('');
  const usersByName = new Map(people.map((person) => [person.username, person]));
  const actions = metrics.map((metric) => {
    const owner = usersByName.get(metric.owner);
    return {
      ...metric,
      owner_id: metric.owner_id ?? owner?.id,
      owner_role: metric.owner_role ?? owner?.role,
      owner_name: metric.owner_name ?? ([owner?.first_name, owner?.last_name].filter(Boolean).join(' ') || metric.owner),
    };
  });
  const choices = [...new Map(actions.filter((metric) => metric.owner_role === role)
    .map((metric) => [String(metric.owner_id), metric])).values()]
    .sort((a, b) => a.owner_name.localeCompare(b.owner_name, 'es'));
  const visibleMetrics = actions.filter((metric) => (!role || metric.owner_role === role)
    && (!personId || String(metric.owner_id) === personId)
    && (decisionFilter === 'all' || (decisionFilter === 'decided'
      ? Boolean(metric.assessment && !metric.assessment.stale)
      : !metric.assessment || metric.assessment.stale)));
  const current = visibleMetrics.find((metric) => metric.action === selected);
  const confirmed = visibleMetrics.filter((metric) => metric.assessment && !metric.assessment.stale && metric.assessment.fulfilled).length;
  const pending = visibleMetrics.filter((metric) => !metric.assessment || metric.assessment.stale).length;
  const open = (metric) => {
    setSelected(metric.action);
    setFulfilled(metric.assessment && !metric.assessment.stale ? String(metric.assessment.fulfilled) : '');
    setReason(metric.assessment && !metric.assessment.stale ? metric.assessment.reason : '');
  };
  const save = (event) => {
    event.preventDefault();
    if (!current || fulfilled === '' || !reason.trim()) return;
    run(() => controlApi.assessAction(current.action, {
      version: current.assessment?.version || 0, fulfilled: fulfilled === 'true', reason: reason.trim(),
    }));
  };
  return <section className="control-section" aria-labelledby="annual-actions-title">
    <h2 id="annual-actions-title">Cumplimiento anual por acción</h2>
    <div className="annual-assessment-filters">
      <label>Perfil a mostrar<select value={role} onChange={(event) => { setRole(event.target.value); setPersonId(''); setSelected(null); }}>
        <option value="">Todos los perfiles</option><option value="trabajador">Trabajador</option><option value="director">Director</option>
      </select></label>
      {role && <label>Selecciona {role === 'director' ? 'director' : 'trabajador'}<select value={personId} onChange={(event) => { setPersonId(event.target.value); setSelected(null); }}>
        <option value="">Todos los {role === 'director' ? 'directores' : 'trabajadores'}</option>
        {choices.map((person) => <option key={person.owner_id} value={person.owner_id}>{person.owner_name === person.owner ? person.owner_name : `${person.owner_name} (${person.owner})`}</option>)}
      </select></label>}
      <label>Estado del dictamen<select value={decisionFilter} onChange={(event) => { setDecisionFilter(event.target.value); setSelected(null); }}>
        <option value="all">Todas las acciones</option>
        <option value="decided">Ya dictaminadas</option>
        <option value="pending">Pendientes de dictamen o revisión</option>
      </select></label>
    </div>
    {visibleMetrics.length ? <p><strong>{confirmed} de {visibleMetrics.length}</strong> acciones dictaminadas como cumplidas por Planeación. {pending} pendientes de dictamen o de revisión.</p>
      : <p className="empty">{decisionFilter === 'all' ? 'No hay acciones de PAT aceptados para esta selección.' : 'No hay acciones con este estado para la selección.'}</p>}
    {!!visibleMetrics.length && <div className="table-scroll"><table className="records-table annual-assessment-table"><thead><tr>
      <th>Persona / Área</th><th>Actividad</th><th>Unidad</th><th>Meses programados</th><th>Meses realizados</th><th>Avance por meses</th><th>Dictamen de Planeación</th>{admin && <th></th>}
    </tr></thead><tbody>{visibleMetrics.map((metric) => {
      const assessment = metric.assessment;
      const status = !assessment ? 'Pendiente' : assessment.stale ? 'Revisar nuevo avance' : assessment.fulfilled ? 'Cumplida' : 'No cumplida';
      return <tr key={metric.action}><td>{metric.owner}<small>{metric.department} / {metric.year}</small></td>
        <td>{metric.description}</td><td>{metric.unit}</td><td>{metric.planned ?? 'Sin meta'}</td><td>{metric.realized}</td>
        <td>{metric.percentage === null ? 'No calculable' : `${metric.percentage}%`}</td>
        <td>{status}{assessment && <small>{assessment.reason} · {assessment.actor} · {dateLabel(assessment.updated_at)}</small>}</td>
        {admin && <td><button type="button" disabled={busy} onClick={() => open(metric)}>{assessment ? 'Revisar' : 'Dictaminar'}</button></td>}
      </tr>;
    })}</tbody></table></div>}
    {admin && current && <form className="annual-assessment-form" onSubmit={save}>
      <h3>Dictamen: {current.description}</h3>
      <p>{current.owner} · Meses realizados en la evaluación: {current.realized}</p>
      <label>¿Se cumplió la acción?<select value={fulfilled} onChange={(event) => setFulfilled(event.target.value)} required>
        <option value="">Seleccionar</option><option value="true">Sí, cumplida</option><option value="false">No cumplida</option>
      </select></label>
      <label>Fundamento<textarea value={reason} maxLength={3000} onChange={(event) => setReason(event.target.value)} required /></label>
      <div className="control-actions"><button type="submit" disabled={busy || fulfilled === '' || !reason.trim()}><Check size={17} />Guardar dictamen</button>
        <button type="button" onClick={() => setSelected(null)}>Cancelar</button></div>
    </form>}
  </section>;
}
