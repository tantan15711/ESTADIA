import { useEffect, useRef, useState } from 'react';
import { Link, useBlocker, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Save, Check, RefreshCw } from 'lucide-react';
import { formsApi, recordsApi } from '../../api/client';
import { formComponents } from './formComponents';
import { useAuth } from '../../auth/AuthContext';

/**
 * Editor comun: /formatos/:code/nuevo crea; /registros/:id recupera y modifica.
 * Controla metadatos, contenido, permisos orientativos y guardado explicito.
 * Los componentes de formato solo editan data; no hacen llamadas a la API.
 */
export default function RecordEditorPage() {
  const { id, code } = useParams();
  const navigate = useNavigate();
  const [form, setForm] = useState(null);
  const [record, setRecord] = useState(null);
  const [title, setTitle] = useState('');
  const [year, setYear] = useState(new Date().getFullYear());
  const [period, setPeriod] = useState(1);
  const [data, setData] = useState({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [dirty, setDirty] = useState(false);
  const [saved, setSaved] = useState(false);
  const [conflict, setConflict] = useState(false);
  const saveLock = useRef(false);
  // La referencia bloquea dobles envios antes del siguiente render de React.
  const { setHasUnsavedChanges } = useAuth();
  const blocker = useBlocker(() => dirty && !saveLock.current);
  // Compartir cambios pendientes con logout y limpiar la marca al desmontar.
  useEffect(() => {
    setHasUnsavedChanges(dirty);
    return () => setHasUnsavedChanges(false);
  }, [dirty, setHasUnsavedChanges]);
  useEffect(() => {
    if (blocker.state === 'blocked') {
      if (window.confirm('Hay cambios sin guardar. ¿Salir del borrador?')) blocker.proceed();
      else blocker.reset();
    }
  }, [blocker]);
  useEffect(() => {
    let active = true;
    // Catalogo y registro deben coincidir; ignorar respuestas de una ruta anterior.
    setLoading(true); setError(''); setSaved(false); setConflict(false);
    Promise.all([formsApi.list(), id ? recordsApi.get(id) : Promise.resolve(null)]).then(([forms, existing]) => {
      if (!active) return;
      const selected = forms.find((f) => f.code === (existing?.form || code));
      if (!selected) throw new Error('El formato no está disponible.');
      setForm(selected); setRecord(existing); setTitle(existing?.title || '');
      setYear(existing?.year || new Date().getFullYear()); setPeriod(existing?.period || 1);
      setData(existing?.data || {}); setDirty(false);
    }).catch((e) => { if (active) setError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [id, code]);
  useEffect(() => {
    const warn = (event) => { if (dirty) { event.preventDefault(); event.returnValue = ''; } };
    // useBlocker cubre la SPA; beforeunload solicita advertencia al cerrar/recargar.
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);
  const change = (setter) => (value) => { setter(value); setDirty(true); setSaved(false); };
  async function save(event) {
    // Solo un exito borra dirty. En 409 se conserva la captura y se bloquea reenviar
    // hasta recargar conscientemente; no hay merge ni autoguardado en esta base.
    event.preventDefault();
    if (saveLock.current) return;
    saveLock.current = true; setBusy(true); setError(''); setSaved(false);
    try {
      const payload = { title, year: Number(year), period: Number(period), data };
      const updated = record ? await recordsApi.update(record.id, { ...payload, version: record.version })
        : await recordsApi.create({ ...payload, form: form.code });
      setRecord(updated); setDirty(false); setSaved(true); setConflict(false);
      if (!record) navigate(`/registros/${updated.id}`, { replace: true });
    } catch (e) { setError(e.message); setConflict(e.status === 409); }
    finally { setBusy(false); saveLock.current = false; }
  }
  if (loading) return <p role="status">Cargando borrador...</p>;
  if (!form) return <><p className="error" role="alert">{error}</p><Link to="/formatos">Volver a formatos</Link></>;
  const Fields = formComponents[form.code];
  const readonly = record && !record.can_edit;
  return <>
    <Link className="back-link" to="/registros"><ArrowLeft size={17} />Registros</Link>
    <div className="page-heading"><div><p className="eyebrow">{record ? 'REGISTRO' : 'NUEVA CAPTURA'}</p><h1>{form.name}</h1></div><span className="status">Borrador</span></div>
    <form className="record-editor" onSubmit={save}>
      <fieldset disabled={busy || readonly}><legend>Datos del registro</legend>
        <label>Título<input name="title" value={title} onChange={(e) => change(setTitle)(e.target.value)} required maxLength={180} /></label>
        <div className="field-grid"><label>Ejercicio<input name="year" type="number" min="2000" max="2100" required value={year} onChange={(e) => change(setYear)(e.target.value)} /></label><label>Periodo<select name="period" value={period} onChange={(e) => change(setPeriod)(e.target.value)}>{Array.from({ length: form.periods_per_year }, (_, i) => <option value={i + 1} key={i}>{form.periods_per_year === 1 ? 'Anual' : `${form.periods_per_year === 4 ? 'Trimestre' : 'Cuatrimestre'} ${i + 1}`}</option>)}</select></label></div>
      </fieldset>
      <fieldset disabled={busy || readonly}><legend>Contenido</legend>{Fields && <Fields data={data} onChange={change(setData)} disabled={busy || readonly} />}</fieldset>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="editor-footer"><span role="status" className={saved ? 'saved' : 'muted'}>{saved ? <><Check size={16} />Guardado</> : dirty ? 'Cambios sin guardar' : record ? `Versión ${record.version} · ${readonly ? 'Solo lectura' : 'Guardado'}` : 'Nuevo borrador'}</span>
        {conflict && <button type="button" onClick={() => { if (window.confirm('Se descartarán los cambios de esta pantalla. ¿Recargar la versión del servidor?')) window.location.reload(); }}><RefreshCw size={17} />Recargar versión</button>}
        {!readonly && <button className="primary" disabled={busy || conflict || (!dirty && !!record)}><Save size={17} />{busy ? 'Guardando...' : 'Guardar borrador'}</button>}
      </div>
    </form>
  </>;
}
