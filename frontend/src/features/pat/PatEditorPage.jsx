import { useEffect, useRef, useState } from 'react';
import { Link, useBlocker, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Plus, Save, Send, Check, RotateCcw, RefreshCw, Download } from 'lucide-react';
import { patApi } from '../../api/client';
import { useAuth } from '../../auth/AuthContext';
import { SheetHeader, GeneralFields, ActionTable, NameFields } from './PatSheet';
import PatEvaluation from './PatEvaluation';
import { newAction, newPlan, fromServer, toPayload, wordCount } from './model';
import './pat.css';
import './sheet.css';

/**
 * Contenedor del PAT. Es dueno de metadatos, acciones, evaluacion y version.
 * Los hijos solo emiten cambios; un unico PATCH atomico guarda todo el borrador.
 * Conserva lo escrito ante red/409 y protege navegacion, cierre y logout.
 */
export default function PatEditorPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user, setHasUnsavedChanges } = useAuth();
  const [draft, setDraft] = useState(() => newPlan(user));
  const [record, setRecord] = useState(null);
  const [references, setReferences] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [exporting, setExporting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [saved, setSaved] = useState(false);
  const [sending, setSending] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [conflict, setConflict] = useState(false);
  const saveLock = useRef(false);
  const blocker = useBlocker(() => dirty && !saveLock.current);

  useEffect(() => {
    setHasUnsavedChanges(dirty);
    return () => setHasUnsavedChanges(false);
  }, [dirty, setHasUnsavedChanges]);
  useEffect(() => {
    if (blocker.state === 'blocked') {
      if (window.confirm('Hay cambios sin guardar en el PAT. ¿Salir?')) blocker.proceed();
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
    setLoading(true); setLoadError(''); setError(''); setConflict(false); setSaved(false); setSubmitted(false);
    Promise.all([patApi.alignments(), id ? patApi.get(id) : null]).then(([catalog, plan]) => {
      if (!active) return;
      setReferences(catalog); setRecord(plan); setDraft(plan ? fromServer(plan) : newPlan(user)); setDirty(false);
    }).catch((e) => { if (active) setLoadError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [id, retry, user]);

  function change(field, value) {
    setDraft((current) => ({ ...current, [field]: value })); setDirty(true); setSaved(false);
  }
  function changeAction(key, next) {
    change('actions', draft.actions.map((a) => a.key === key ? next : a));
  }
  async function save(event) {
    event.preventDefault();
    if (saveLock.current || conflict) return;
    if (draft.evaluation_achievements.some((text) => wordCount(text) > 100)) {
      setError('Cada logro debe tener un máximo de 100 palabras.'); return;
    }
    saveLock.current = true; setBusy(true); setError(''); setSaved(false);
    try {
      const payload = toPayload(draft);
      const updated = record ? await patApi.update(record.id, { ...payload, version: record.version }) : await patApi.create(payload);
      setRecord(updated); setDraft(fromServer(updated)); setDirty(false); setSaved(true);
      if (!record) navigate(`/pat/${updated.id}`, { replace: true });
    } catch (e) { setError(e.message); setConflict(e.status === 409); }
    finally { saveLock.current = false; setBusy(false); }
  }
  async function download() {
    // Exportar solo la version guardada. No descartar cambios ni guardar por sorpresa.
    if (!record || dirty || busy || exporting) return;
    setExporting(true); setError('');
    try { await patApi.download(record.id, record.version, record.year); }
    catch (e) { setError(e.message); setConflict(e.status === 409); }
    finally { setExporting(false); }
  }
  async function send() {
    // Nunca enviar datos sin guardar ni repetir un POST automáticamente. Un error
    // conserva la captura; Django decide permisos, plazo y jefe de la obligación.
    if (saveLock.current || !record || dirty || busy || exporting || conflict || !record.can_edit || record.owner !== user.id) return;
    if (!window.confirm('¿Enviar el PAT guardado al jefe inmediato asignado? No podrás editarlo mientras esté en revisión.')) return;
    saveLock.current = true; setBusy(true); setSending(true); setError(''); setSaved(false);
    try {
      const updated = await patApi.submit(record.id, record.version);
      setRecord(updated); setDraft(fromServer(updated)); setSubmitted(true);
    } catch (e) { setError(e.message); setConflict(e.status === 409); }
    finally { saveLock.current = false; setBusy(false); setSending(false); }
  }
  if (loading) return <p role="status">Cargando PAT...</p>;
  if (loadError) return <><p className="error" role="alert">{loadError}</p><button onClick={() => setRetry(retry + 1)}><RefreshCw size={17} />Reintentar</button><Link className="back-link" to="/">Volver a PAT</Link></>;
  const readonly = Boolean(record && !record.can_edit);
  const disabled = readonly || busy;
  const active = draft.actions.filter((a) => a.is_active);
  const archived = draft.actions.filter((a) => !a.is_active);
  const evaluationYear = Number(draft.year) >= 2000 && Number(draft.year) <= 2100 ? Number(draft.year) - 1 : '';
  return <>
    <Link className="back-link" to="/pat"><ArrowLeft size={17} />PAT</Link>
    <div className="page-heading"><div><p className="eyebrow">DP-RG.01</p><h1>Programa Anual de Trabajo</h1></div><span className="status">{record?.workflow_state || 'Borrador'}</span></div>
    <Link className="back-link" to="/seguimiento">Entregas y revisión institucional</Link>
    <form onSubmit={save} className="pat-editor">
      <div className="sheet-scroll" role="region" aria-label="Hoja de planeación del PAT" tabIndex="0"><section className="pat-sheet">
        <SheetHeader /><h2 className="sheet-title">PROGRAMA ANUAL DE TRABAJO POR ÁREA: PIDE Y CATEGORÍAS CACEI / SEAES.</h2>
        <GeneralFields draft={draft} department={record?.department_name || user.department_name || 'Sin departamento asignado'} onChange={change} disabled={disabled} />
        <ActionTable actions={active} references={references} disabled={disabled} onChange={changeAction} onArchive={(action) => changeAction(action.key, { ...action, is_active: false })} />
        <p className="sheet-notes">N/E: No especificado en el PIDE / CACEI / SEAES<br />N/A: No aplica.</p>
        <NameFields draft={draft} onChange={change} disabled={disabled} />
      </section></div>
      <div className="pat-section-heading">{!readonly && <button type="button" disabled={busy || draft.actions.length >= 200} onClick={() => change('actions', [...draft.actions, newAction()])}><Plus size={17} />Agregar acción</button>}</div>
        {!!archived.length && <details className="pat-archived"><summary>Acciones archivadas ({archived.length})</summary>{archived.map((action) =>
          <div key={action.key}><span>{action.number ? `Acción ${action.number}` : 'Acción nueva'}: {action.description || 'Sin descripción'}</span>{!readonly && <button type="button" className="icon-button" title="Restaurar acción" aria-label="Restaurar acción" disabled={busy} onClick={() => changeAction(action.key, { ...action, is_active: true })}><RotateCcw size={17} /></button>}</div>)}</details>}
      <div className="sheet-scroll" role="region" aria-label={`Hoja de evaluación ${evaluationYear}`} tabIndex="0"><section className="pat-sheet">
        <SheetHeader /><GeneralFields draft={draft} department={record?.department_name || user.department_name || 'Sin departamento asignado'} repeated />
        <PatEvaluation draft={draft} onChange={change} disabled={disabled} />
      </section></div>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="editor-footer pat-save"><span role="status" className={saved || submitted ? 'saved' : 'muted'}>{submitted ? <><Check size={16} />PAT enviado al jefe inmediato.</> : saved ? <><Check size={16} />Guardado</> : dirty ? 'Cambios sin guardar' : record ? `Versión ${record.version}` : 'Nuevo borrador'}</span>
        {conflict && <button type="button" onClick={() => { if (window.confirm('Se descartarán los cambios de esta pantalla. ¿Recargar el PAT del servidor?')) setRetry(retry + 1); }}><RefreshCw size={17} />Recargar versión</button>}
        {!readonly && <button className="primary" disabled={busy || conflict || (!dirty && !!record)}><Save size={17} />{busy && !sending ? 'Guardando...' : 'Guardar PAT'}</button>}
        {!readonly && (!record || record.owner === user.id) && <button type="button" onClick={send} disabled={!record || dirty || busy || exporting || conflict} title={!record || dirty ? 'Guarda los cambios del PAT antes de enviarlo' : 'Enviar la versión guardada al jefe inmediato asignado'}><Send size={17} />{sending ? 'Enviando...' : 'Enviar al jefe inmediato'}</button>}
        <button type="button" onClick={download} disabled={!record || dirty || busy || exporting || conflict} title={!record || dirty ? 'Guarda el PAT antes de descargar' : 'Descargar versión guardada'}><Download size={17} />{exporting ? 'Generando PDF...' : 'Descargar PDF'}</button>
      </div>
    </form>
  </>;
}
