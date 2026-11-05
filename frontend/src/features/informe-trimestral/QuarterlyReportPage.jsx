import { useEffect, useRef, useState } from 'react';
import { Link, useBlocker, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Download, Plus, RefreshCw, Save, Send } from 'lucide-react';
import { formsApi, patApi, recordsApi } from '../../api/client';
import { useAuth } from '../../auth/AuthContext';
import { ActionBlock, GeneralFields, PatSyncStatus, PendingList, SheetHeader, SignatureFields } from './InformeSheet';
import { actionsFromPat, fromServer, hasData, isPatAction, mergeActions, newExtraAction, newReport, pendingIssues, toPayload } from './model';
import { generarInformeTrimestralPdf } from './generarInformeTrimestralPdf';
import { controlApi } from '../seguimiento/api';
import { nextAssignedPeriod } from '../seguimiento/periods';
import '../pat/pat.css';
import '../pat/sheet.css';
import './informe-sheet.css';

const IDLE = { status: 'idle', plans: [], planId: '', count: 0, message: '' };

async function ownPlans(year, userId) {
  const plans = await patApi.listAll({ year });
  return plans
    .filter((plan) => Number(plan.year) === Number(year) && String(plan.owner) === String(userId))
    .sort((a, b) => String(b.updated_at).localeCompare(String(a.updated_at)));
}

/**
 * Registro DP-RG.02. Misma estructura que PatEditorPage: la página es dueña del estado,
 * los hijos solo emiten cambios y un único guardado envía todo el borrador dentro de `data`.
 * El trimestre del informe nuevo se fija al periodo asignado; se consultan las acciones del PAT con meta programada en él;
 * entran con "Acción en el PAT = SÍ" y el avance realizado (R) es obligatorio.
 * El envío institucional prepara la entrega y la presenta al jefe en una sola acción.
 */
export default function QuarterlyReportPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user, setHasUnsavedChanges } = useAuth();
  const [report, setReport] = useState(() => newReport(user));
  const [record, setRecord] = useState(null);
  const [references, setReferences] = useState([]);
  const [priorDeliveries, setPriorDeliveries] = useState([]);
  const [hasExemptPat, setHasExemptPat] = useState(false);
  const [patState, setPatState] = useState(IDLE);
  const [formDefinition, setFormDefinition] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [busy, setBusy] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [sending, setSending] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [saved, setSaved] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [conflict, setConflict] = useState(false);
  const saveLock = useRef(false);
  const syncToken = useRef(0);
  const blocker = useBlocker(() => dirty && !saveLock.current);

  useEffect(() => {
    setHasUnsavedChanges(dirty);
    return () => setHasUnsavedChanges(false);
  }, [dirty, setHasUnsavedChanges]);
  useEffect(() => {
    if (blocker.state === 'blocked') {
      if (window.confirm('Hay cambios sin guardar en el informe. ¿Salir?')) blocker.proceed();
      else blocker.reset();
    }
  }, [blocker]);
  useEffect(() => {
    const warn = (event) => { if (dirty) { event.preventDefault(); event.returnValue = ''; } };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);
  useEffect(() => {
    let active = true;
    setLoading(true); setLoadError(''); setError(''); setConflict(false); setSaved(false); setSubmitted(false); setPatState(IDLE);
    // Si el catálogo no carga, PIDE/CACEI/SEAES caen a texto libre en vez de bloquear el informe.
    Promise.all([patApi.alignments().catch(() => []), id ? recordsApi.get(id) : null,
      id ? controlApi.load().catch(() => null) : controlApi.load()]).then(async ([catalog, saved, control]) => {
      if (!active) return;
      if (saved && saved.form !== 'informe-trimestral') throw new Error('El registro no es un Informe Trimestral.');
      const assigned = control ? nextAssignedPeriod(control.obligations, user.id, 'report') : null;
      const loaded = saved ? fromServer(saved) : newReport(user, assigned);
      const exemptPat = Boolean(control?.obligations?.some((item) => item.kind === 'pat'
        && item.state === 'exempt' && String(item.owner) === String(user.id)
        && Number(item.year) === Number(loaded.year)));
      const plans = loaded.quarter && (!saved || saved.can_edit) && !exemptPat ? await ownPlans(loaded.year, user.id) : [];
      if (!active) return;
      const stalePlan = Boolean(saved?.can_edit && loaded.pat_plan_id
        && !plans.some((plan) => String(plan.id) === loaded.pat_plan_id));
      setReferences(catalog); setPriorDeliveries(control?.obligations || []); setHasExemptPat(exemptPat); setRecord(saved); setReport(loaded); setDirty(false);
      setPatState({ status: stalePlan ? 'error' : saved && !saved.can_edit ? 'saved' : exemptPat ? 'exempt' : plans.length ? loaded.pat_plan_id ? 'saved' : 'choose' : loaded.quarter ? 'none' : 'idle',
        plans, planId: stalePlan ? '' : loaded.pat_plan_id, count: loaded.actions.filter(isPatAction).length,
        message: stalePlan ? 'El PAT guardado no pertenece a este responsable y ejercicio. Selecciona el PAT correcto y actualiza las acciones.' : '' });
    }).catch((e) => { if (active) setLoadError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [id, retry, user]);

  /**
   * Consulta el PAT del usuario para el año y trimestre indicados y deja las acciones con meta
   * programada en él. Con `carry` conserva lo ya capturado; sin él (otro trimestre) las parte de cero.
   */
  async function syncFromPat({ quarter, year, planId = '', carry }) {
    if (!quarter || !/^\d{4}$/.test(String(year))) return;
    const token = ++syncToken.current;
    setPatState((current) => ({ ...current, status: 'loading', message: '' }));
    try {
      // El listado visible puede contener PAT de otras personas y estar paginado.
      const mine = await ownPlans(year, user.id);
      if (token !== syncToken.current) return;
      if (!mine.length) {
        setReport((current) => ({ ...current, pat_plan_id: '', actions: mergeActions(current.actions, [], { carry }) }));
        setPatState({ ...IDLE, status: hasExemptPat ? 'exempt' : 'none' }); setDirty(true); setSaved(false);
        return;
      }
      const chosen = mine.find((plan) => String(plan.id) === String(planId));
      if (!chosen) {
        setReport((current) => ({ ...current, pat_plan_id: '', actions: mergeActions(current.actions, [], { carry: false }) }));
        setPatState({ status: 'choose', plans: mine, planId: '', count: 0, message: '' });
        setDirty(true); setSaved(false);
        return;
      }
      const plan = await patApi.get(chosen.id);
      if (token !== syncToken.current) return;
      const fresh = actionsFromPat(plan, quarter, references, priorDeliveries);
      setReport((current) => ({ ...current, pat_plan_id: String(chosen.id), actions: mergeActions(current.actions, fresh, { carry }) }));
      setPatState({ status: 'ready', plans: mine, planId: String(chosen.id), count: fresh.length, message: '' });
      setDirty(true); setSaved(false);
    } catch (e) {
      if (token === syncToken.current) setPatState((current) => ({ ...current, status: 'error', message: e.message }));
    }
  }

  function changeField(key, value) {
    setReport((current) => ({ ...current, [key]: value }));
    setDirty(true); setSaved(false);
  }
  const changeAction = (key, next) => changeField('actions', report.actions.map((a) => (a.key === key ? next : a)));
  const addAction = () => changeField('actions', [...report.actions, newExtraAction()]);
  // Solo se pueden quitar las acciones agregadas a mano: las del PAT son obligatorias.
  const removeAction = (key) => changeField('actions', report.actions.filter((a) => a.key !== key || isPatAction(a)));
  const refresh = (planId) => {
    if (record && !record.data?.reporting_mode && report.actions.length) {
      setError('Este informe histórico conserva sus capturas por acción. Continúa editándolo sin actualizar desde el PAT.');
      return;
    }
    const selected = planId ?? (patState.planId || report.pat_plan_id);
    if (selected !== report.pat_plan_id && report.actions.some((action) => isPatAction(action) && hasData(action))
      && !window.confirm('Cambiar de PAT reemplazará las acciones ya capturadas que no estén en el nuevo. ¿Continuar?')) return;
    syncFromPat({ quarter: report.quarter, year: report.year, planId: selected, carry: true });
  };

  async function save(event) {
    event.preventDefault();
    if (saveLock.current || conflict || readonly) return;
    saveLock.current = true; setBusy(true); setError(''); setSaved(false);
    try {
      const payload = toPayload(report, record?.data || {});
      let updated;
      if (record) {
        updated = await recordsApi.update(record.id, { ...payload, version: record.version });
      } else {
        let form = formDefinition;
        if (!form) {
          form = (await formsApi.list()).find((item) => item.code === 'informe-trimestral');
          if (!form) throw new Error('El formato Informe Trimestral no está disponible.');
          setFormDefinition(form);
        }
        updated = await recordsApi.create({ form: form.code, ...payload });
      }
      setRecord(updated);
      if (!Array.isArray(updated.data?.actions)) {
        // El servidor descartó las acciones: se conserva lo capturado en pantalla para no perderlo.
        setError('El servidor guardó el informe pero no conservó las acciones. Pide a backend que permita "actions" en el esquema de informe-trimestral.');
        return;
      }
      setReport(fromServer(updated)); setDirty(false); setSaved(true);
      if (!record) navigate(`/informe-trimestral/${updated.id}`, { replace: true });
    } catch (e) { setError(e.message || 'No se pudo guardar el informe.'); setConflict(e.status === 409); }
    finally { saveLock.current = false; setBusy(false); }
  }

  async function exportPdf() {
    if (!record || dirty || busy || exporting || conflict) return;
    setExporting(true); setError('');
    try { await generarInformeTrimestralPdf({ ...record.data, year: record.year, quarter: record.period }); }
    catch (e) { setError(e.message || 'No se pudo generar el PDF.'); setConflict(e.status === 409); }
    finally { setExporting(false); }
  }

  async function send() {
    if (saveLock.current || !record || dirty || readonly || busy || exporting || conflict || record.owner !== user.id) return;
    const pending = pendingIssues(report, hasExemptPat);
    if (pending.length) { setError(pending[0]); return; }
    if (!window.confirm('¿Enviar el informe guardado al jefe inmediato asignado? No podrás editarlo mientras esté en revisión.')) return;
    saveLock.current = true; setBusy(true); setSending(true); setError(''); setSaved(false);
    try {
      const data = await controlApi.load();
      const item = data.obligations.find((delivery) => delivery.kind === 'report'
        && String(delivery.owner) === String(user.id) && delivery.year === Number(report.year)
        && delivery.quarter === Number(report.quarter));
      if (!item) throw new Error('Planeación todavía no te ha habilitado la entrega de este trimestre.');
      const prepared = await controlApi.prepareRecord(record.id, {
        record_version: record.version, obligation_version: item.version,
      });
      const sent = await controlApi.transition(prepared.id, { version: prepared.version, action: 'submit' });
      setSubmitted(true);
      try {
        const updated = await recordsApi.get(record.id);
        setRecord(updated); setReport(fromServer(updated));
      } catch {
        setRecord({ ...record, can_edit: false, workflow_state: sent.state_label || 'Revisión del jefe' });
        setError('El informe se envió, pero no se pudo actualizar la vista. Recarga la página para ver su estado.');
      }
    } catch (e) { setError(e.message || 'No se pudo enviar el informe.'); setConflict(e.status === 409); }
    finally { saveLock.current = false; setBusy(false); setSending(false); }
  }

  if (loading) return <p role="status">Cargando informe...</p>;
  if (loadError) return <><p className="error" role="alert">{loadError}</p><button onClick={() => setRetry(retry + 1)}><RefreshCw size={17} />Reintentar</button><Link className="back-link" to="/informe-trimestral">Volver a informes</Link></>;
  const readonly = Boolean(record && !record.can_edit);
  const disabled = readonly || busy;
  return <>
    <Link className="back-link" to="/informe-trimestral"><ArrowLeft size={17} />Informes trimestrales</Link>
    <div className="page-heading"><div><p className="eyebrow">DP-RG.02</p><h1>{record?.workflow_state?.startsWith('Exento') ? 'Informe Trimestral exento' : 'Informe Trimestral'}</h1></div><span className="status">{record ? record.workflow_state : 'Nuevo'}</span></div>
    <Link className="back-link" to="/informe-trimestral/entregas">Entregas y revisiones</Link>
    {record && <p className="informe-record-meta">Guardado por {record.owner_name} · {record.department_text || record.department_name}{readonly ? ' · Solo lectura' : ''}</p>}
    <form onSubmit={save} className="pat-editor">
      <div className="sheet-scroll" role="region" aria-label="Hoja del informe trimestral" tabIndex="0"><section className="pat-sheet">
        <SheetHeader />
        <fieldset className="informe-fields" disabled={disabled}>
          <GeneralFields report={report} department={record?.department_text || user.department_text || record?.department_name || user.department_name || ''} />
          <PatSyncStatus state={patState} quarter={report.quarter} year={report.year} onRefresh={() => refresh()} onPlan={refresh} />
          {report.actions.map((action, index) => (
            <ActionBlock key={action.key} action={action} index={index} report={report} references={references}
              reviewIssue={record?.review_issues?.find((issue) => issue.target_id === action.entry_id)}
              onChange={changeAction} onRemove={removeAction} />
          ))}
          {!readonly && <button type="button" className="informe-add" disabled={busy || report.actions.length >= 50} onClick={addAction}><Plus size={17} />Agregar acción que no estaba en el PAT</button>}
          <SignatureFields report={report} onChange={changeField} />
        </fieldset>
      </section></div>
      <PendingList issues={pendingIssues(report, hasExemptPat)} />
      {error && <p className="error" role="alert">{error}</p>}
      <div className="editor-footer pat-save"><span role="status" className={saved || submitted ? 'saved' : 'muted'}>{submitted ? <><Check size={16} />Informe enviado al jefe inmediato.</> : saved ? <><Check size={16} />Guardado</> : dirty ? 'Cambios sin guardar' : record ? `Versión ${record.version}` : 'Nuevo borrador'}</span>
        {conflict && <button type="button" onClick={() => { if (window.confirm('Se descartarán los cambios de esta pantalla. ¿Recargar el informe del servidor?')) setRetry(retry + 1); }}><RefreshCw size={17} />Recargar versión</button>}
        {!readonly && <button className="primary" disabled={busy || conflict || (!dirty && !!record)}><Save size={17} />{busy && !sending ? 'Guardando...' : 'Guardar informe'}</button>}
        {!readonly && (!record || record.owner === user.id) && <button type="button" onClick={send} disabled={!record || dirty || busy || exporting || conflict} title={!record || dirty ? 'Guarda los cambios del informe antes de enviarlo' : 'Enviar la versión guardada al jefe inmediato asignado'}><Send size={17} />{sending ? 'Enviando...' : 'Enviar al jefe inmediato'}</button>}
        <button type="button" onClick={exportPdf} disabled={!record || dirty || busy || exporting || conflict} title={!record || dirty ? 'Guarda los cambios antes de descargar' : 'Descargar versión guardada'}><Download size={17} />{exporting ? 'Generando PDF...' : 'Descargar PDF'}</button>
      </div>
    </form>
  </>;
}
