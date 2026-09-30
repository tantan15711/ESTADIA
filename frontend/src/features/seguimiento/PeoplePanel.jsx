import { useState } from 'react';
import { ExternalLink, Save } from 'lucide-react';
import { controlApi, dateLabel } from './api';

/** El checkbox prepara un cambio; Guardar lo confirma junto con el motivo.
 * Django comprueba Superadmin y version: un cambio simultaneo no se pisa.
 */
function AccessControl({ person, busy, run }) {
  const [enabled, setEnabled] = useState(person.report_submission_enabled);
  const [reason, setReason] = useState('');
  if (person.is_superuser) return <span>Superadministrador</span>;
  return <form className="report-access-form" onSubmit={(e) => { e.preventDefault(); run(() => controlApi.reportAccess(person.id, { version: person.report_access_version, enabled, reason })); }}>
    <label className="control-check"><input type="checkbox" aria-label={`Envíos habilitados para ${person.username}`} disabled={busy} checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />Envíos habilitados</label>
    <label>Motivo<input required maxLength={1000} aria-label={`Motivo para ${person.username}`} value={reason} onChange={(e) => setReason(e.target.value)} disabled={busy} /></label>
    <button disabled={busy || enabled === person.report_submission_enabled || !reason.trim()} title={`Guardar permiso de ${person.username}`} aria-label={`Guardar permiso de ${person.username}`}><Save size={16} />Guardar</button>
    <small>{person.report_submission_enabled ? 'Envíos actualmente habilitados' : 'Envíos actualmente deshabilitados'}</small>
    {person.report_access_changed_at && <small>{dateLabel(person.report_access_changed_at)}<br />{person.report_access_reason}</small>}
  </form>;
}

export default function PeoplePanel({ data, busy, run, adminUrl }) {
  return <><div className="control-actions"><a href={adminUrl} target="_blank" rel="noreferrer" className="primary"><ExternalLink size={17} />Administrar cuentas</a></div>
    <div className="table-scroll"><table className="records-table"><thead><tr><th>Usuario</th><th>Nombre</th><th>Perfil / Área</th><th>Monitoreo</th><th>Envío de informes</th></tr></thead><tbody>{data.people.map((p) => <tr key={p.id}><td>{p.username}</td><td>{p.first_name} {p.last_name}</td><td>{p.role_label}<small>{p.department_name || 'Sin asignar'}</small></td><td>{p.is_superuser || (p.role === 'auxiliar' && p.planning_access) ? 'Institucional' : 'Propio / asignado'}</td><td><AccessControl key={`${p.id}-${p.report_access_version}`} person={p} busy={busy} run={run} /></td></tr>)}</tbody></table></div>
  </>;
}
