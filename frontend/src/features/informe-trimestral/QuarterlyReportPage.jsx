import { useEffect, useRef, useState } from 'react';
import { Link, useBlocker, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Download, Plus, RefreshCw, Save, Send } from 'lucide-react';
import { formsApi, patApi, recordsApi } from '../../api/client';
import { useAuth } from '../../auth/AuthContext';
import { ActionBlock, GeneralFields, PatSyncStatus, PendingList, SheetHeader, SignatureFields } from './InformeSheet';
import { actionsFromPat, fromServer, hasData, isPatAction, mergeActions, newExtraAction, newReport, pendingIssues, toPayload, validate } from './model';
import { generarInformeTrimestralPdf } from './generarInformeTrimestralPdf';
import '../pat/pat.css';
import '../pat/sheet.css';
import './informe-sheet.css';

const IDLE = { status: 'idle', plans: [], planId: '', count: 0, message: '' };

/**
 * Registro DP-RG.02. Misma estructura que PatEditorPage: la página es dueña del estado,
 * los hijos solo emiten cambios y un único guardado envía todo el borrador dentro de `data`.
 * Al elegir el trimestre se consultan las acciones del PAT del usuario con meta programada en él;
 * entran con "Acción en el PAT = SÍ" y el avance realizado (R) es obligatorio.
 * El envío institucional sigue en entregas/; el PDF se genera en el navegador.
 */
export default function QuarterlyReportPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user, setHasUnsavedChanges } = useAuth();
  const [report, setReport] = useState(() => newReport(user));
  const [record, setRecord] = useState(null);
  const [savedQuarters, setSavedQuarters] = useState([]);
  const [quartersLoading, setQuartersLoading] = useState(false);
  const [references, setReferences] = useState([]);
  const [patState, setPatState] = useState(IDLE);
  const [formDefinition, setFormDefinition] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [saved, setSaved] = useState(false);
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
    setLoading(true); setLoadError(''); setError(''); setConflict(false); setSaved(false); setPatState(IDLE);
    // Si el catálogo no carga, PIDE/CACEI/SEAES caen a texto libre en vez de bloquear el informe.
    Promise.all([patApi.alignments().catch(() => []), id ? recordsApi.get(id) : null]).then(([catalog, saved]) => {
      if (!active) return;
      if (saved && saved.form !== 'informe-trimestral') throw new Error('El registro no es un Informe Trimestral.');
      const loaded = saved ? fromServer(saved) : newReport(user);
      setReferences(catalog); setRecord(saved); setReport(loaded); setDirty(false);
      setPatState({ ...IDLE, planId: loaded.pat_plan_id });
    }).catch((e) => { if (active) setLoadError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [id, retry, user]);
  useEffect(() => {
    let active = true;

    async function loadSavedQuarters() {
      setQuartersLoading(true);

      try {
        const forms = await formsApi.list();
        const formItems = Array.isArray(forms) ? forms : (forms.results || []);
        const form = formItems.find(
          (item) => item.code === 'informe-trimestral'
        );

        if (!form) {
          throw new Error('No se encontró el formato Informe Trimestral.');
        }

        const result = await recordsApi.list({
          form: form.id ?? form.code,
          year: String(report.year),
        });

        if (!active) return;

        const items = Array.isArray(result)
          ? result
          : (result.results || []);

        const periods = items
          .filter((item) => Number(item.year) === Number(report.year))
          .map((item) => Number(item.period))
          .filter((period) => period >= 1 && period <= 4);

        setSavedQuarters([...new Set(periods)]);
      } catch (e) {
        if (active) {
          setSavedQuarters([]);
          console.error('No se pudieron consultar los trimestres guardados:', e);
        }
      } finally {
        if (active) setQuartersLoading(false);
      }
    }

    loadSavedQuarters();

    return () => {
      active = false;
    };
  }, [report.year, record?.id]);

  /**
   * Consulta el PAT del usuario para el año y trimestre indicados y deja las acciones con meta
   * programada en él. Con `carry` conserva lo ya capturado; sin él (otro trimestre) las parte de cero.
   */
  async function syncFromPat({ quarter, year, planId = '', carry }) {
    if (!quarter || !/^\d{4}$/.test(String(year))) return;
    const token = ++syncToken.current;
    setPatState((current) => ({ ...current, status: 'loading', message: '' }));
    try {
      const list = await patApi.list({ year, search: '', page: 1 });
      // Solo el PAT propio: Django ya limita el listado, pero un director o superadmin ve más de uno.
      const mine = list.results
        .filter((plan) => Number(plan.year) === Number(year) && (plan.owner === undefined ? plan.can_edit : String(plan.owner) === String(user.id)))
        .sort((a, b) => String(b.updated_at).localeCompare(String(a.updated_at)));
      if (token !== syncToken.current) return;
      if (!mine.length) {
        setReport((current) => ({ ...current, pat_plan_id: '', actions: mergeActions(current.actions, [], { carry }) }));
        setPatState({ ...IDLE, status: 'none' }); setDirty(true); setSaved(false);
        return;
      }
      const chosen = mine.find((plan) => String(plan.id) === String(planId)) || mine[0];
      const plan = await patApi.get(chosen.id);
      if (token !== syncToken.current) return;
      const fresh = actionsFromPat(plan, quarter, references);
      setReport((current) => ({ ...current, pat_plan_id: String(chosen.id), actions: mergeActions(current.actions, fresh, { carry }) }));
      setPatState({ status: 'ready', plans: mine, planId: String(chosen.id), count: fresh.length, message: '' });
      setDirty(true); setSaved(false);
    } catch (e) {
      if (token === syncToken.current) setPatState((current) => ({ ...current, status: 'error', message: e.message }));
    }
  }

  function isQuarterEnabled(quarter) {
    const selected = Number(quarter);
    if (selected === 1) return true;
    if (quartersLoading) return false;

    for (let previous = 1; previous < selected; previous += 1) {
      if (!savedQuarters.includes(previous)) return false;
    }
    return selected >= 2 && selected <= 4;
  }
  function changeField(key, value) {
    if (key === 'quarter' && !isQuarterEnabled(value)) return;
    const resync = key === 'quarter' || key === 'year';
    // Cambiar de trimestre reemplaza las acciones del PAT: no se hace en silencio si ya hay captura.
    if (resync && report.actions.some((a) => isPatAction(a) && hasData(a))
      && !window.confirm('Cambiar el trimestre o el año reemplaza las acciones del PAT que ya capturaste. ¿Continuar?')) return;
    const next = { ...report, [key]: value };
    setReport(next); setDirty(true); setSaved(false);
    if (resync) syncFromPat({ quarter: next.quarter, year: next.year, carry: false });
  }
  const changeAction = (key, next) => changeField('actions', report.actions.map((a) => (a.key === key ? next : a)));
  const addAction = () => changeField('actions', [...report.actions, newExtraAction()]);
  // Solo se pueden quitar las acciones agregadas a mano: las del PAT son obligatorias.
  const removeAction = (key) => changeField('actions', report.actions.filter((a) => a.key !== key || isPatAction(a)));
  const refresh = (planId) => syncFromPat({ quarter: report.quarter, year: report.year, planId: planId ?? (patState.planId || report.pat_plan_id), carry: true });

  async function save(event) {
    event.preventDefault();
    if (saveLock.current || conflict) return;
    const problem = validate(report);
    if (problem) { setError(problem); return; }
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
      setSavedQuarters((current) => {
        const savedYear = Number(updated.year ?? report.year);
        const savedPeriod = Number(updated.period ?? report.quarter);

        if (savedYear !== Number(report.year) || savedPeriod < 1 || savedPeriod > 4) {
          return current;
        }

        return [...new Set([...current, savedPeriod])];
      });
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
    setError('');
    const pending = pendingIssues(report);
    if (pending.length && !window.confirm(`El informe tiene ${pending.length} pendiente(s) por completar. ¿Descargar el PDF de todos modos?`)) return;
    try {
      await generarInformeTrimestralPdf({ ...toPayload(report, record?.data).data, year: report.year, quarter: report.quarter });
    } catch (e) { setError(e.message || 'No se pudo generar el PDF.'); }
  }

  if (loading) return <p role="status">Cargando informe...</p>;
  if (loadError) return <><p className="error" role="alert">{loadError}</p><button onClick={() => setRetry(retry + 1)}><RefreshCw size={17} />Reintentar</button><Link className="back-link" to="/informe-trimestral/guardados">Volver a informes guardados</Link></>;
  const readonly = Boolean(record && !record.can_edit);
  const disabled = readonly || busy;
  return <>
    <Link className="back-link" to="/informe-trimestral/guardados"><ArrowLeft size={17} />Informes guardados</Link>
    <div className="page-heading"><div><p className="eyebrow">DP-RG.02</p><h1>Informe Trimestral</h1></div><span className="status">{record ? 'Borrador' : 'Nuevo'}</span></div>
    <Link className="back-link" to="/informe-trimestral/entregas">Entregas y revisiones</Link>
    {record && <p className="informe-record-meta">Guardado por {record.owner_name} · {record.department_name}{readonly ? ' · Solo lectura' : ''}</p>}
    <form onSubmit={save} className="pat-editor">
      <div className="sheet-scroll" role="region" aria-label="Hoja del informe trimestral" tabIndex="0"><section className="pat-sheet">
        <SheetHeader />
        <fieldset className="informe-fields" disabled={disabled}>
          <GeneralFields report={report} department={record?.department_name || user.department_name || ''} onChange={changeField} isQuarterEnabled={isQuarterEnabled} />
          <PatSyncStatus state={patState} quarter={report.quarter} year={report.year} onRefresh={() => refresh()} onPlan={refresh} />
          {report.actions.map((action, index) => (
            <ActionBlock key={action.key} action={action} index={index} report={report} references={references}
              onChange={changeAction} onRemove={removeAction} />
          ))}
          {!readonly && <button type="button" className="informe-add" disabled={busy || report.actions.length >= 50} onClick={addAction}><Plus size={17} />Agregar acción que no estaba en el PAT</button>}
          <SignatureFields report={report} onChange={changeField} />
        </fieldset>
      </section></div>
      <PendingList issues={pendingIssues(report)} />
      {error && <p className="error" role="alert">{error}</p>}
      <div className="editor-footer pat-save"><span role="status" className={saved ? 'saved' : 'muted'}>{saved ? <><Check size={16} />Guardado</> : dirty ? 'Cambios sin guardar' : record ? `Versión ${record.version}` : 'Nuevo borrador'}</span>
        {conflict && <button type="button" onClick={() => { if (window.confirm('Se descartarán los cambios de esta pantalla. ¿Recargar el informe del servidor?')) setRetry(retry + 1); }}><RefreshCw size={17} />Recargar versión</button>}
        {!readonly && <button className="primary" disabled={busy || conflict || (!dirty && !!record)}><Save size={17} />{busy ? 'Guardando...' : 'Guardar informe'}</button>}
        <Link to="/informe-trimestral/entregas" title="Los envíos se preparan desde Entregas"><Send size={17} />Preparar envío institucional</Link>
        <button type="button" onClick={exportPdf} disabled={busy}><Download size={17} />Descargar PDF</button>
      </div>
    </form>
  </>;
}
