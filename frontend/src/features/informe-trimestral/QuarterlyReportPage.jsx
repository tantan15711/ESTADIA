import { useEffect, useRef, useState } from 'react';
import { Link, useBlocker, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Download, Plus, RefreshCw, Save, Send } from 'lucide-react';
import { formsApi, patApi, recordsApi } from '../../api/client';
import { useAuth } from '../../auth/AuthContext';
import { ActionBlock, GeneralFields, SheetHeader, SignatureFields } from './InformeSheet';
import { fromServer, newAction, newReport, toPayload, validate } from './model';
import { generarInformeTrimestralPdf } from './generarInformeTrimestralPdf';
import '../pat/pat.css';
import '../pat/sheet.css';
import './informe-sheet.css';

const withAction = (report) => (report.actions.length ? report : { ...report, actions: [newAction()] });

/**
 * Registro DP-RG.02. Misma estructura que PatEditorPage: la página es dueña del estado,
 * los hijos solo emiten cambios y un único guardado envía todo el borrador dentro de `data`.
 * El envío institucional sigue en entregas/; el PDF se genera en el navegador.
 */
export default function QuarterlyReportPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user, setHasUnsavedChanges } = useAuth();
  const [report, setReport] = useState(() => newReport(user));
  const [record, setRecord] = useState(null);
  const [references, setReferences] = useState([]);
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
    setLoading(true); setLoadError(''); setError(''); setConflict(false); setSaved(false);
    // Si el catálogo no carga, PIDE/CACEI/SEAES caen a texto libre en vez de bloquear el informe.
    Promise.all([patApi.alignments().catch(() => []), id ? recordsApi.get(id) : null]).then(([catalog, saved]) => {
      if (!active) return;
      if (saved && saved.form !== 'informe-trimestral') throw new Error('El registro no es un Informe Trimestral.');
      setReferences(catalog); setRecord(saved); setReport(saved ? withAction(fromServer(saved)) : newReport(user)); setDirty(false);
    }).catch((e) => { if (active) setLoadError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [id, retry, user]);

  const changeField = (key, value) => { setReport((current) => ({ ...current, [key]: value })); setDirty(true); setSaved(false); };
  const changeAction = (key, next) => changeField('actions', report.actions.map((a) => (a.key === key ? next : a)));
  const addAction = () => changeField('actions', [...report.actions, newAction()]);
  const removeAction = (key) => changeField('actions', report.actions.filter((a) => a.key !== key));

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
      if (!Array.isArray(updated.data?.actions)) {
        // El servidor descartó las acciones: se conserva lo capturado en pantalla para no perderlo.
        setError('El servidor guardó el informe pero no conservó las acciones. Pide a backend que permita "actions" en el esquema de informe-trimestral.');
        return;
      }
      setReport(withAction(fromServer(updated))); setDirty(false); setSaved(true);
      if (!record) navigate(`/informe-trimestral/${updated.id}`, { replace: true });
    } catch (e) { setError(e.message || 'No se pudo guardar el informe.'); setConflict(e.status === 409); }
    finally { saveLock.current = false; setBusy(false); }
  }

  async function exportPdf() {
    setError('');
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
          <GeneralFields report={report} department={record?.department_name || user.department_name || ''} onChange={changeField} />
          {report.actions.map((action, index) => (
            <ActionBlock key={action.key} action={action} index={index} report={report} references={references}
              onChange={changeAction} onRemove={removeAction} canRemove={report.actions.length > 1} />
          ))}
          {!readonly && <button type="button" className="informe-add" disabled={busy || report.actions.length >= 50} onClick={addAction}><Plus size={17} />Agregar acción</button>}
          <SignatureFields report={report} onChange={changeField} />
        </fieldset>
      </section></div>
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
