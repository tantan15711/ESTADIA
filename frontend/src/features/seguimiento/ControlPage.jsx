import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { RefreshCw, Download, ExternalLink, Check, X, CalendarDays, ClipboardCheck, BarChart3, Landmark, Users, FolderOpen } from 'lucide-react';
import { useAuth } from '../../auth/AuthContext';
import { controlApi, dateLabel, exportRows, localDateTime } from './api';
import CalendarPanel from './CalendarPanel';
import DeliveryPanel from './DeliveryPanel';
import ReportSummary from './ReportSummary';
import ActionAssessmentPanel from './ActionAssessmentPanel';
import PeoplePanel from './PeoplePanel';
import SavedDocumentsPanel from './SavedDocumentsPanel';
import { deliveryTotals } from './summary';
import './control.css';

function GovernmentRow({ entry, run, busy, admin }) {
  const [reason, setReason] = useState('');
  const decide = (suitable) => run(() => controlApi.government({ obligation: entry.obligation, version: entry.version, entry_id: entry.entry_id, suitable, reason }));
  return <article className="control-review"><div><span className="eyebrow">{entry.department} / {entry.owner} / {entry.year} T{entry.quarter}</span><h2>{entry.description}</h2><p>{entry.explanation}</p><p>{entry.realized} {entry.unit} / {entry.performed_on || 'Sin realización'}</p><p>Enviado: {dateLabel(entry.submitted_at)} (CDMX)</p><span className={`control-state ${entry.state}`}>{entry.state_label}</span><p><strong>{entry.state !== 'accepted' ? 'Pendiente de aceptación del informe' : entry.decision === null ? 'Pendiente de dictamen' : entry.decision ? 'Apta para gobierno' : 'No apta para gobierno'}</strong></p><p>{entry.decision_note}</p></div>
    {admin && entry.can_decide && <div><label>Fundamento del dictamen<textarea maxLength={3000} value={reason} onChange={(e) => setReason(e.target.value)} /></label><div className="control-actions"><button disabled={busy || !reason.trim()} onClick={() => decide(true)}><Check size={17} />Apta</button><button disabled={busy || !reason.trim()} onClick={() => decide(false)}><X size={17} />No apta</button></div></div>}
  </article>;
}

function ExtensionRow({ extension, item, run, busy, admin }) {
  const [until, setUntil] = useState(localDateTime(extension.requested_until));
  const [note, setNote] = useState('');
  const decide = (granted) => run(() => controlApi.decideExtension(extension.id, { granted, until: granted ? new Date(until).toISOString() : null, note }));
  return <article className="control-review"><div><h2>{item?.owner_name} / {item?.label}</h2><p>{extension.reason}</p><p>Solicitada hasta {dateLabel(extension.requested_until)}</p><strong>{{ pending: 'Pendiente', granted: 'Concedida', denied: 'Denegada' }[extension.status]}</strong><p>{extension.decision_note}</p>{extension.granted_until && <p>Plazo autorizado: {dateLabel(extension.granted_until)}</p>}</div>
    {admin && extension.status === 'pending' && <div><label>Autorizar hasta<input type="datetime-local" value={until} onChange={(e) => setUntil(e.target.value)} /></label><label>Motivo<textarea maxLength={3000} value={note} onChange={(e) => setNote(e.target.value)} /></label><div className="control-actions"><button disabled={busy || !note.trim() || !until} onClick={() => decide(true)}><Check size={17} />Conceder</button><button disabled={busy || !note.trim()} onClick={() => decide(false)}><X size={17} />Denegar</button></div></div>}
  </article>;
}

function ExemptionRow({ request, item, run, busy, admin }) {
  const [note, setNote] = useState('');
  const decide = (granted) => run(() => controlApi.decideExemption(request.id, { granted, note }));
  return <article className="control-review"><div><h2>{item?.owner_name} / {item?.label}</h2><p>{request.reason}</p><p>Solicitada: {dateLabel(request.created_at)}</p><strong>{{ pending: 'Pendiente', granted: 'Concedida', denied: 'Denegada' }[request.status]}</strong>{request.decision_note && <p>Resolución: {request.decision_note}</p>}</div>
    {admin && request.status === 'pending' && <div><label>Motivo de la decisión<textarea maxLength={3000} value={note} onChange={(e) => setNote(e.target.value)} /></label><div className="control-actions"><button disabled={busy || !note.trim()} onClick={() => decide(true)}><Check size={17} />Conceder</button><button disabled={busy || !note.trim()} onClick={() => decide(false)}><X size={17} />Denegar</button></div></div>}
  </article>;
}

/** Panel de Planeacion y bandeja personal comparten datos autorizados por Django.
 * kind=pat/report limita cada formato; nunca altera los permisos del servidor.
 */
export default function ControlPage({ kind = '' }) {
  const location = useLocation();
  const { user, hasUnsavedChanges } = useAuth();
  const monitor = user.is_superuser || (user.role === 'auxiliar' && user.planning_access);
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState(monitor && !kind ? 'metrics' : 'deliveries');
  const [year, setYear] = useState(String(new Date().getFullYear()));
  const [quarter, setQuarter] = useState('');
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState(null);
  const [message, setMessage] = useState('');
  const [documentType, setDocumentType] = useState('all');
  const [category, setCategory] = useState('all');
  const [governmentState, setGovernmentState] = useState('all');
  useEffect(() => {
    const requested = new URLSearchParams(location.search).get('tab');
    setTab(kind && requested === 'documents' ? 'documents' : monitor && !kind ? 'metrics' : 'deliveries');
    setQuarter('');
    setDocumentType('all');
    setCategory('all');
    setSelected(null);
  }, [kind, location.search, monitor]);
  useEffect(() => {
    let active = true;
    controlApi.load().then((d) => {
      if (!active) return;
      setData(d);
      const deliveryId = Number(new URLSearchParams(location.search).get('delivery'));
      const target = d.obligations.find((entry) => entry.id === deliveryId && (!kind || entry.kind === kind));
      if (target) { setTab('deliveries'); setYear(String(target.year)); setQuarter(String(target.quarter || '')); setSelected(target.id); }
    }).catch((e) => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [kind, location.search]);
  async function run(operation) {
    setBusy(true); setError(''); setMessage('');
    try { await operation(); setData(await controlApi.load()); setMessage('Cambios guardados.'); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  const safeNavigate = (fn) => { if (!hasUnsavedChanges || window.confirm('Hay cambios sin guardar. ¿Continuar?')) fn(); };
  async function refresh() {
    setBusy(true); setError('');
    try { setData(await controlApi.load()); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  const matches = (r) => (!year || r.year === Number(year)) && (!quarter || r.quarter === Number(quarter)) && (!search || `${r.owner_name || r.owner} ${r.department}`.toLowerCase().includes(search.toLowerCase()));
  const rows = data?.obligations.filter((r) => (!kind || r.kind === kind)
    && (kind || documentType === 'all' || r.kind === documentType)
    && matches(r)
    && (category === 'all' || (r.kind === 'report' && (category === 'featured' ? r.government_candidate : !r.government_candidate)))) || [];
  const totals = deliveryTotals(rows, user);
  const item = data?.obligations.find((o) => o.id === selected);
  const government = data?.government.filter((e) => matches(e) && (governmentState === 'all' || (governmentState === 'waiting' ? e.state !== 'accepted' : governmentState === 'pending' ? e.state === 'accepted' && e.decision === null : e.state === 'accepted' && e.decision === (governmentState === 'suitable')))) || [];
  const featuredCount = new Set(data?.government.map((e) => e.obligation) || []).size;
  const annualMetrics = data?.action_metrics.filter((metric) => (!year || metric.year === Number(year))
    && (!search || `${metric.owner} ${metric.department}`.toLowerCase().includes(search.toLowerCase()))) || [];
  const extensions = data?.extensions.filter((extension) => {
    const delivery = data.obligations.find((entry) => entry.id === extension.obligation);
    return delivery && (!kind || delivery.kind === kind) && matches(delivery);
  }) || [];
  const exemptions = data?.exemptions.filter((application) => {
    const delivery = data.obligations.find((entry) => entry.id === application.obligation);
    return delivery && (!kind || delivery.kind === kind) && matches(delivery);
  }) || [];
  const tabs = [['deliveries', 'Entregas', ClipboardCheck], ...(kind ? [['documents', 'Documentos guardados', FolderOpen]] : []), ...(monitor && !kind ? [['metrics', 'Cumplimiento', BarChart3], ['government', 'Gobierno', Landmark]] : []), ['extensions', 'Prórrogas', CalendarDays], ['exemptions', 'Exenciones', ClipboardCheck], ...(user.is_superuser && !kind ? [['calendar', 'Calendario', CalendarDays], ['people', 'Usuarios', Users]] : [])];
  const adminUrl = new URL('/admin/accounts/user/', window.location.origin);
  if (import.meta.env.DEV) adminUrl.port = '8000';
  return <div className="control-page">
    <div className="page-heading"><div><p className="eyebrow">{monitor ? 'DIRECCIÓN DE PLANEACIÓN' : 'SEGUIMIENTO INSTITUCIONAL'}</p><h1>{kind === 'pat' ? 'Programa Anual de Trabajo (PAT)' : kind === 'report' ? 'Informe Trimestral' : monitor ? 'Control de Planeación' : 'Mis entregas y revisiones'}</h1></div>{tab !== 'documents' && <button className="icon-button" aria-label="Actualizar seguimiento" title="Actualizar seguimiento" disabled={busy} onClick={() => safeNavigate(refresh)}><RefreshCw size={18} /></button>}</div>
    {error && <p className="error" role="alert">{error}</p>}{message && <p className="saved" role="status">{message}</p>}
    {!data ? !error && <p role="status">Cargando seguimiento...</p> : <>
      {data.blocked && <p className="error">Tienes informes vencidos. Puedes entregarlos, corregir devoluciones, consultar documentos o solicitar una prórroga.</p>}
      <div className="control-tabs" role="tablist" aria-label="Secciones de seguimiento">{tabs.map(([id, label, Icon]) => <button key={id} role="tab" aria-label={label} aria-selected={tab === id} onClick={() => safeNavigate(() => { setTab(id); setSelected(null); })}><Icon size={17} />{label}{id === 'government' && featuredCount > 0 && <span className="featured-count" title={`${featuredCount} informes destacados`}>{featuredCount}</span>}</button>)}</div>
      {['deliveries', 'documents', 'metrics', 'government', 'extensions', 'exemptions'].includes(tab) && <div className={`control-filters ${kind === 'pat' ? 'control-filters-annual' : ''}`}><label>Ejercicio{kind ? <input aria-label="Ejercicio" type="number" min="2000" max="2100" placeholder="Todos" value={year} onChange={(e) => setYear(e.target.value)} /> : <select aria-label="Ejercicio" value={year} onChange={(e) => setYear(e.target.value)}><option value="">Todos</option>{[...new Set([new Date().getFullYear(), ...data.windows.map((w) => w.year)])].sort((a, b) => b - a).map((y) => <option key={y}>{y}</option>)}</select>}</label>{kind !== 'pat' && <label>Trimestre<select aria-label="Trimestre" value={quarter} onChange={(e) => setQuarter(e.target.value)}><option value="">Todos / anual</option>{[1, 2, 3, 4].map((q) => <option key={q} value={q}>{q}</option>)}</select></label>}<label>Persona o área<input type="search" value={search} onChange={(e) => setSearch(e.target.value)} /></label></div>}
      {tab === 'deliveries' && <>
        {!monitor && ['director', 'jefe_superior'].includes(user.role) && <h2>Equipo a cargo</h2>}
        <div className="control-totals"><div><strong>{totals.expected}</strong><span>Entregas esperadas</span></div><div><strong>{totals.exempt}</strong><span>Exentas</span></div><div><strong>{totals.accepted}</strong><span>Aceptadas</span></div><div><strong>{totals.reviewing}</strong><span>En revisión</span></div><div><strong>{totals.overdue}</strong><span>Pendientes vencidas</span></div><div><strong>{totals.late}</strong><span>Entregas tardías</span></div></div>
        <div className="control-actions">{!kind && <label>Tipo de entrega<select aria-label="Tipo de entrega" value={documentType} onChange={(e) => { setDocumentType(e.target.value); setCategory('all'); setSelected(null); }}><option value="all">PAT e Informes Trimestrales</option><option value="pat">Solo PAT</option><option value="report">Solo Informes Trimestrales</option></select></label>}{kind !== 'pat' && documentType !== 'pat' && <label>Clasificación<select aria-label="Clasificación" value={category} onChange={(e) => setCategory(e.target.value)}><option value="all">Todas las entregas</option><option value="ordinary">Informes ordinarios</option><option value="featured">Destacados para gobierno</option></select></label>}<button disabled={!rows.length} onClick={() => exportRows(rows, kind)}><Download size={17} />Exportar seguimiento</button></div>
        <div className="table-scroll"><table className="records-table"><thead><tr><th>Persona / Área</th><th>Formato</th><th>Periodo</th><th>Estado</th><th>Último envío (CDMX)</th><th>Plazo</th><th>Oportunidad</th><th></th></tr></thead><tbody>{rows.map((r) => <tr key={r.id}><td>{r.owner_name}<small>{r.department}</small></td><td>{r.kind === 'pat' ? 'PAT' : 'Informe Trimestral'}</td><td>{r.label}{r.government_candidate && <small className="featured-label">Destacado para gobierno</small>}</td><td><span className={`control-state ${r.state}`}>{r.state === 'accepted' && r.approved_by_role ? `Aceptado por ${r.approved_by_role}` : r.state_label}</span></td><td>{dateLabel(r.submitted_at)}{r.submissions?.length > 1 && <small>{r.submissions.length} envíos</small>}</td><td>{dateLabel(r.deadline)}</td><td>{r.state === 'exempt' ? 'Exenta' : r.overdue ? 'Pendiente vencida' : r.late ? 'Tardía' : r.submitted_at ? 'En plazo' : 'Pendiente'}</td><td><button onClick={() => safeNavigate(() => setSelected(r.id))}>{r.can_review ? 'Revisar' : r.can_edit ? 'Preparar' : 'Consultar'}</button></td></tr>)}</tbody></table></div>
        {!rows.length && <p className="empty">{!kind && documentType === 'all' ? 'No hay PAT ni Informes Trimestrales asignados para esta consulta.' : 'No hay entregas asignadas para esta consulta.'}</p>}
        {item && <DeliveryPanel key={`${item.id}-${item.version}`} item={item} plans={data.plans} busy={busy} run={run} user={user} onClose={() => setSelected(null)} />}
      </>}
      {tab === 'documents' && kind && <SavedDocumentsPanel kind={kind} year={year} quarter={quarter} search={search} />}
      {tab === 'metrics' && <><ReportSummary obligations={data.obligations} people={data.people} filters={{ year, quarter, search }} />
        {!quarter && <ActionAssessmentPanel metrics={annualMetrics} people={data.people} admin={user.is_superuser} busy={busy} run={run} />}</>}
      {tab === 'government' && <><label className="government-filter">Dictamen<select aria-label="Dictamen" value={governmentState} onChange={(e) => setGovernmentState(e.target.value)}><option value="all">Todos los destacados</option><option value="waiting">Informe aún no aceptado</option><option value="pending">Pendiente de dictamen</option><option value="suitable">Aptos para gobierno</option><option value="unsuitable">No aptos para gobierno</option></select></label>{government.map((e) => <GovernmentRow key={`${e.obligation}-${e.entry_id}`} entry={e} run={run} busy={busy} admin={user.is_superuser} />)}{!government.length && <p className="empty">No hay informes destacados para esta consulta.</p>}</>}
      {tab === 'extensions' && <>{extensions.map((e) => <ExtensionRow key={e.id} extension={e} item={data.obligations.find((o) => o.id === e.obligation)} run={run} busy={busy} admin={user.is_superuser} />)}{!extensions.length && <p className="empty">No hay solicitudes de prórroga.</p>}</>}
      {tab === 'exemptions' && <>{exemptions.map((application) => <ExemptionRow key={application.id} request={application} item={data.obligations.find((o) => o.id === application.obligation)} run={run} busy={busy} admin={user.is_superuser} />)}{!exemptions.length && <p className="empty">No hay solicitudes de exención.</p>}</>}
      {tab === 'calendar' && user.is_superuser && <CalendarPanel data={data} run={run} busy={busy} />}
      {tab === 'people' && user.is_superuser && <PeoplePanel data={data} busy={busy} run={run} adminUrl={adminUrl.href} />}
    </>}
  </div>;
}
