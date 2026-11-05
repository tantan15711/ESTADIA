import { useEffect, useState } from 'react';
import { Link, useBlocker } from 'react-router-dom';
import { Plus, Save, Send, Check, Undo2, Trash2 } from 'lucide-react';
import { useAuth } from '../../auth/AuthContext';
import { controlApi, dateLabel, localDateTime } from './api';
import { eventLabel } from '../../i18n/es';
import { visibleReviewIssues } from './reviewIssues';

function blank(action = null) {
  return { id: crypto.randomUUID(), action: action?.id || null, description: action?.description || '', unit: action?.unit || '', realized: '0', performed_on: null, explanation: '', government_candidate: false };
}

/** Captura/revision de una obligacion. Cantidades por trimestre, nunca acumuladas. */
export default function DeliveryPanel({ item, plans, busy, run, user, onClose }) {
  const [planId, setPlanId] = useState(item.plan || '');
  const [entries, setEntries] = useState(item.entries);
  const [note, setNote] = useState('');
  const [issues, setIssues] = useState({});
  const [until, setUntil] = useState('');
  const [historicalUntil, setHistoricalUntil] = useState(localDateTime(item.historical_access_until));
  const [adminReason, setAdminReason] = useState('');
  const [dirty, setDirty] = useState(false);
  const linkedReport = item.kind === 'report' && Boolean(item.source_record);
  const { setHasUnsavedChanges } = useAuth();
  const blocker = useBlocker(() => dirty);
  useEffect(() => { if (blocker.state === 'blocked') { if (window.confirm('Hay cambios sin guardar. ¿Salir?')) blocker.proceed(); else blocker.reset(); } }, [blocker]);
  useEffect(() => { setHasUnsavedChanges(dirty); return () => setHasUnsavedChanges(false); }, [dirty, setHasUnsavedChanges]);
  useEffect(() => { const warn = (e) => { if (dirty) { e.preventDefault(); e.returnValue = ''; } }; window.addEventListener('beforeunload', warn); return () => window.removeEventListener('beforeunload', warn); }, [dirty]);
  const available = plans.filter((p) => p.year === item.year && (item.kind === 'pat' || p.accepted));
  const plan = available.find((p) => p.id === planId);
  const previousIssues = new Map(visibleReviewIssues(item, user).map((issue) => [issue.target_id, issue.comment]));
  const markedIssues = Object.entries(issues).filter(([, comment]) => comment.trim()).map(([target_id, comment]) => ({ target_id, comment: comment.trim() }));
  function choose(id) {
    setPlanId(id); setDirty(true);
    const p = available.find((p) => p.id === id);
    if (item.kind === 'report') setEntries((p?.actions || []).filter((a) => a.months.some((m) => Math.ceil(m / 3) === item.quarter)).map((a) => blank(a)));
  }
  function update(id, key, value) { setEntries((rows) => rows.map((r) => r.id === id ? { ...r, [key]: value } : r)); setDirty(true); }
  async function save(e) {
    e.preventDefault();
    await run(async () => {
      await controlApi.save(item.id, { version: item.version, plan: planId, plan_version: plan?.version || item.plan_version, entries: item.kind === 'report' ? entries : [] });
      setDirty(false);
    });
  }
  const transition = (action) => run(() => controlApi.transition(item.id, { version: item.version, action, note, issues: action === 'return' ? markedIssues : [] }));
  return <section className="control-detail">
    <div className="page-heading"><div><p className="eyebrow">{item.owner_name} / {item.department}</p><h2>{item.label}</h2><span className={`control-state ${item.state}`}>{item.state === 'accepted' && item.approved_by_role ? `Aceptado por ${item.approved_by_role}` : item.state_label}</span></div><button onClick={() => { if (!dirty || window.confirm('Hay cambios sin guardar. ¿Cerrar?')) onClose(); }}>Cerrar detalle</button></div>
    <p>Jefe inmediato: <strong>{item.supervisor_name}</strong><br />Fecha límite: {dateLabel(item.deadline)}</p>
    {!!item.reviewers?.length && <p>Ruta de revisión: {item.reviewers.join(' → ')} → Planeación{item.state === 'boss' && item.current_reviewer_name ? ` · Turno de ${item.current_reviewer_name}` : ''}</p>}
    {item.submitted_at && <div className="submission-receipt"><strong>Enviado por {item.submissions?.at(-1)?.name || item.owner_name}</strong><span>Primer envío: {dateLabel(item.first_submitted_at)} (CDMX)</span><span>Último envío: {dateLabel(item.submitted_at)} (CDMX)</span></div>}
    {item.can_edit && item.submission_block_reason && <p className="error">{item.submission_block_reason}</p>}
    {item.state === 'exempt' && <div className="control-section" aria-label="Documento exento"><h3>{item.exemption_snapshot?.title || (item.kind === 'pat' ? 'PAT exento' : 'Informe Trimestral exento')}</h3><p>Responsable: {item.exemption_snapshot?.owner_name || item.owner_name}</p><p>Área de adscripción: {item.exemption_snapshot?.affiliation || item.department}</p><p>Departamento: {item.exemption_snapshot?.department || item.department}</p><p>Ejercicio: {item.exemption_snapshot?.year || item.year}{item.kind === 'report' ? ` · Trimestre ${item.exemption_snapshot?.quarter || item.quarter}` : ''}</p><p>Exención autorizada el {dateLabel(item.exempted_at)}. Esta entrega no contiene actividades ni puede modificarse.</p></div>}
    {item.historical_access_until && <p>Reapertura individual hasta {dateLabel(item.historical_access_until)}. {item.historical_access_reason}</p>}
    {item.state !== 'exempt' && item.plan && <Link className="text-link" to={`/pat/${item.plan}${item.kind === 'pat' && item.can_review ? `?review=${item.id}` : ''}`}>{item.kind === 'pat' && item.can_review ? 'Revisar acciones y anotar observaciones en el PAT' : 'Abrir PAT vinculado'}</Link>}
    {item.state !== 'exempt' && linkedReport && <p><Link className="text-link" to={`/informe-trimestral/${item.source_record}`}>Abrir Informe Trimestral DP-RG.02 vinculado</Link></p>}
    <form onSubmit={save}>
      {item.can_edit && !linkedReport && <label className="control-plan">{item.kind === 'pat' ? 'PAT a presentar' : 'PAT aceptado del ejercicio'}<select required value={planId} disabled={busy} onChange={(e) => choose(e.target.value)}><option value="">Seleccionar PAT</option>{available.map((p) => <option key={p.id} value={p.id}>PAT {p.year} / {p.name || 'Sin nombre'} / {p.id.slice(0, 8)}</option>)}</select></label>}
      {item.can_edit && !available.length && <p className="empty">{item.kind === 'pat' ? 'No hay PAT guardados para este ejercicio.' : 'Aún no tienes un PAT aceptado para este ejercicio.'}</p>}
      {item.state !== 'exempt' && entries.map((entry, index) => <fieldset className="report-entry" key={entry.id} disabled={busy}><legend>Actividad {index + 1}{entry.action ? ' / PAT' : ' / Extraordinaria'}</legend>
        <div className="control-grid"><label className="control-wide">Actividad<textarea required maxLength={5000} value={entry.description} disabled={!item.can_edit || linkedReport} readOnly={!!entry.action} onChange={(e) => update(entry.id, 'description', e.target.value)} /></label>
          <label>Unidad de medida<input required value={entry.unit} disabled={!item.can_edit || linkedReport} readOnly={!!entry.action} maxLength={150} onChange={(e) => update(entry.id, 'unit', e.target.value)} /></label>
          <label>Realizado en este trimestre<input required type="number" min="0" step="0.01" value={entry.realized} disabled={!item.can_edit || linkedReport} onChange={(e) => update(entry.id, 'realized', e.target.value)} /></label>
          <label>Fecha real de realización<input type="date" required={Number(entry.realized) > 0} value={entry.performed_on || ''} disabled={!item.can_edit || linkedReport} onChange={(e) => update(entry.id, 'performed_on', e.target.value || null)} /></label>
          <label className="control-wide">Resultados o causas de incumplimiento<textarea required={Number(entry.realized) === 0} value={entry.explanation} disabled={!item.can_edit || linkedReport} maxLength={10000} onChange={(e) => update(entry.id, 'explanation', e.target.value)} /></label>
          <label className="control-check"><input type="checkbox" checked={entry.government_candidate} disabled={!item.can_edit || linkedReport} onChange={(e) => update(entry.id, 'government_candidate', e.target.checked)} />Propuesto para reporte al gobierno</label>
        </div>{previousIssues.has(entry.id) && <p className="error">Corrección solicitada: {previousIssues.get(entry.id)}</p>}
        {linkedReport && <div><p><strong>Programado:</strong> {entry.planned ?? 'Sin dato'} · <strong>Impacto:</strong> {entry.impact || 'Sin captura'}</p>{entry.evidence_url && <a href={entry.evidence_url} target="_blank" rel="noreferrer">Abrir evidencia en Drive</a>}</div>}
        {item.can_review && <label className="control-wide">Observación sobre esta actividad<textarea maxLength={3000} value={issues[entry.id] || ''} onChange={(e) => setIssues((current) => ({ ...current, [entry.id]: e.target.value }))} /></label>}
        {!entry.action && item.can_edit && <button type="button" className="icon-button" title="Quitar actividad extraordinaria" aria-label="Quitar actividad extraordinaria" onClick={() => { setEntries(entries.filter((r) => r.id !== entry.id)); setDirty(true); }}><Trash2 size={17} /></button>}
      </fieldset>)}
      {item.kind === 'report' && item.can_edit && !linkedReport && plan && <div className="control-actions"><button type="button" disabled={busy} onClick={() => { setEntries([...entries, blank()]); setDirty(true); }}><Plus size={17} />Actividad extraordinaria</button>
        <label>Recuperar actividad de otro trimestre<select value="" disabled={busy} onChange={(e) => { const a = plan.actions.find((a) => a.id === e.target.value); if (a) { setEntries([...entries, blank(a)]); setDirty(true); } }}><option value="">Seleccionar actividad</option>{plan.actions.filter((a) => !entries.some((e) => e.action === a.id)).map((a) => <option value={a.id} key={a.id}>{a.description}</option>)}</select></label></div>}
      {item.can_edit && <div className="control-actions">{!linkedReport && <button className="primary" disabled={busy || !planId}><Save size={17} />Guardar entrega</button>}<button type="button" disabled={busy || dirty || !item.plan || !item.can_submit} onClick={() => transition('submit')}><Send size={17} />Enviar al jefe</button></div>}
    </form>
    {(item.can_review || item.can_edit || (user.is_superuser && item.state === 'accepted')) && <div className="control-section"><label>Observación o motivo<textarea maxLength={3000} value={note} onChange={(e) => setNote(e.target.value)} /></label>
      {item.can_review && <div className="control-actions">{item.can_approve && <button disabled={busy} className="primary" onClick={() => transition('approve')}><Check size={17} />{item.state === 'boss' ? 'Dar visto bueno' : 'Aceptar entrega'}</button>}<button disabled={busy || (!note.trim() && !markedIssues.length)} onClick={() => transition('return')}><Undo2 size={17} />Devolver para corregir</button></div>}
      {user.is_superuser && item.state === 'accepted' && <button disabled={busy || !note.trim()} onClick={() => transition('reopen')}><Undo2 size={17} />Reabrir para corrección</button>}
      {item.can_edit && <div className="control-actions"><label>Solicitar plazo hasta<input type="datetime-local" value={until} onChange={(e) => setUntil(e.target.value)} /></label><button disabled={busy || !until || !note.trim()} onClick={() => run(() => controlApi.extension({ obligation: item.id, reason: note, requested_until: new Date(until).toISOString() }))}>Solicitar prórroga</button>{item.state === 'draft' && !item.submitted_at && <button disabled={busy || !note.trim()} onClick={() => run(() => controlApi.requestExemption({ obligation: item.id, reason: note }))}>Solicitar exención</button>}</div>}
    </div>}
    {user.is_superuser && item.kind === 'report' && ((item.state === 'draft' && !item.submitted_at) || item.state === 'exempt' || (item.year < new Date().getFullYear() && ['draft', 'correction'].includes(item.state))) && <section className="control-section"><h3>Decisiones del titular</h3>
      <label>Motivo de la decisión<textarea maxLength={3000} value={adminReason} onChange={(e) => setAdminReason(e.target.value)} /></label>
      {item.state === 'exempt' && <button type="button" disabled={busy || !adminReason.trim()} onClick={() => run(() => controlApi.exemption(item.id, { version: item.version, reason: adminReason, revoke: true }))}>Revocar exención</button>}
      {item.year < new Date().getFullYear() && ['draft', 'correction'].includes(item.state) && <div className="control-actions"><label>Autorizar envío histórico hasta<input type="datetime-local" value={historicalUntil} onChange={(e) => setHistoricalUntil(e.target.value)} /></label><button type="button" disabled={busy || !adminReason.trim() || !historicalUntil} onClick={() => run(() => controlApi.historicalAccess(item.id, { version: item.version, reason: adminReason, until: new Date(historicalUntil).toISOString() }))}>Autorizar envío</button>{item.historical_access_until && <button type="button" disabled={busy || !adminReason.trim()} onClick={() => run(() => controlApi.historicalAccess(item.id, { version: item.version, reason: adminReason, until: null }))}>Revocar acceso</button>}</div>}
    </section>}
    {!!item.submissions?.length && <section className="control-section"><h2>Envíos y reenvíos</h2><ol className="submission-timeline">{item.submissions.map((s, i) => <li key={i}><strong>{i === 0 ? 'Envío inicial' : `Reenvío ${i}`} / {s.name} ({s.username})</strong><time dateTime={s.at}>{dateLabel(s.at)} (CDMX)</time></li>)}</ol></section>}
    <details className="control-section"><summary>Historial de la entrega ({item.history.length})</summary>{item.history.map((h, i) => <article className="control-history" key={i}><strong>{eventLabel(h.action)} / {h.actor__username}</strong><small>{dateLabel(h.created_at)}</small><p>{h.note}</p>{h.snapshot?.issues?.map((issue) => <p key={issue.target_id}>Actividad {issue.target_id.slice(0, 8)}: {issue.comment}</p>)}</article>)}</details>
  </section>;
}
