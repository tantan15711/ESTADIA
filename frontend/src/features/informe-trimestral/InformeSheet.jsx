import { RefreshCw, Trash2 } from 'lucide-react';
import { MONTHS_ES, QUARTERS, compliance, isPatAction, monthYearLabel, quarterRange } from './model';

function patCreationLabel(value) {
  const createdAt = value ? new Date(value) : null;
  if (!createdAt || Number.isNaN(createdAt.getTime())) return 'Fecha de creación no disponible';
  return `Creado ${new Intl.DateTimeFormat('es-MX', {
    timeZone: 'America/Mexico_City', day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).format(createdAt)} (CDMX)`;
}

/** Hoja del registro DP-RG.02. Reutiliza las clases sheet-* de ../pat/sheet.css. */
export function SheetHeader() {
  return <header className="sheet-header"><img src="/uptap-logo.png" alt="Universidad Politécnica de Tapachula" /><div><small>Registro</small>Informe Trimestral</div></header>;
}

function YesNo({ label, name, value, onChange, locked = false, options = [['si', 'SÍ'], ['no', 'NO']] }) {
  return <span className="informe-yesno" role="radiogroup" aria-label={label}>
    {options.map(([option, text]) => <label key={option}>
      <input type="radio" name={name} value={option} checked={value === option} disabled={locked} onChange={() => onChange(option)} />{text}
    </label>)}
  </span>;
}

export function GeneralFields({ report, department }) {
  return <>
    <div className="informe-quarters" role="radiogroup" aria-label="Trimestre">
      <span>Trimestre (marcar con una X):</span>
      {QUARTERS.map((q) => <label key={q.value}>
        <input type="radio" name="quarter" value={q.value} checked={report.quarter === q.value} disabled />
        <strong>{q.label}</strong> ({q.months})
      </label>)}
    </div>
    <fieldset className="sheet-general"><legend className="sr-only">Datos generales</legend><div>
      <label htmlFor="inf-area">Área de trabajo:</label><input id="inf-area" value={report.work_area} readOnly aria-readonly="true" />
      <label htmlFor="inf-month">Mes y año:</label><input id="inf-month" value={monthYearLabel(report.month_year)} readOnly aria-readonly="true" />
    </div><div>
      <label htmlFor="inf-year">Año del informe:</label><input id="inf-year" value={report.year} readOnly aria-readonly="true" />
      <label htmlFor="inf-department">Área/Departamento:</label><input id="inf-department" value={department} placeholder="Se asigna al guardar" readOnly />
    </div></fieldset>
  </>;
}

/** Estado de la consulta al PAT: de aquí salen las acciones obligatorias del trimestre. */
export function PatSyncStatus({ state, quarter, year, onRefresh, onPlan }) {
  const { status, plans = [], planId = '', count = 0, message = '' } = state;
  let text = 'Elige el trimestre para cargar las acciones programadas en tu PAT.';
  if (quarter && status === 'loading') text = 'Consultando tus PAT…';
  else if (quarter && status === 'choose') text = `Selecciona el PAT ${year} que corresponde a este informe. No se cargarán acciones hasta que lo confirmes.`;
  else if (quarter && status === 'none') text = `No encontré un PAT ${year} a tu nombre. Solicita que se registre antes de guardar este informe.`;
  else if (quarter && status === 'exempt') text = `El PAT ${year} fue exentado por Planeación. Puedes informar actividades de este trimestre como acciones no previstas en el PAT.`;
  else if (quarter && status === 'error') text = `No se pudo consultar el PAT: ${message}`;
  else if (quarter && status === 'ready') text = count
    ? `Se cargaron ${count} ${count === 1 ? 'actividad' : 'actividades'} programadas o pendientes para el trimestre ${quarter}. Indica si cada una se cumplió.`
    : `Tu PAT ${year} no tiene acciones programadas en el trimestre ${quarter}. Puedes agregar acciones que no estaban en el PAT.`;
  else if (quarter) text = 'Informe guardado. Revisa el PAT seleccionado antes de actualizar sus acciones.';
  return <div className={`informe-pat-status${status === 'error' ? ' is-error' : ''}`} role="status">
    <p>{text}</p>
    {!!plans.length && <label>PAT de este informe
      <select value={planId} onChange={(e) => onPlan(e.target.value)}>
        <option value="">Selecciona el PAT correcto</option>
        {plans.map((plan) => <option key={plan.id} value={plan.id}>PAT {plan.year} · {plan.responsible_name || plan.owner_name} · {plan.workflow_state || 'Borrador'} · {patCreationLabel(plan.created_at)}</option>)}
      </select></label>}
    {quarter && !!planId && <button type="button" onClick={onRefresh} disabled={status === 'loading'}><RefreshCw size={16} />Actualizar desde el PAT</button>}
  </div>;
}

/** Un bloque por acción reportada: el Word pide repetirlo para cada acción. */
export function ActionBlock({ action, index, report, references = [], reviewIssue, onChange, onRemove }) {
  const isPat = isPatAction(action);
  const set = (field) => (e) => onChange(action.key, { ...action, [field]: e.target.value });
  const setValue = (field) => (value) => onChange(action.key, { ...action, [field]: value });
  const setCompletion = (value) => onChange(action.key, {
    ...action, completion: value, planned: isPat ? '1' : '0', done: value === 'si' ? '1' : value === 'no' ? '0' : '',
    ...(value === 'no' ? { done_date: '', impact: '', evidence_url: '', highlight: '' } : { shortfall_reason: '' }),
  });
  // Se guarda el id del catálogo y su código, para que el PDF no dependa de volver a consultarlo.
  const setReference = (field) => (e) => {
    const reference = references.find((r) => String(r.id) === e.target.value);
    onChange(action.key, { ...action, [field]: e.target.value, [`${field}_code`]: reference?.code || '' });
  };
  const percent = compliance(action.planned, action.done);
  const percentText = percent !== null ? `${percent}%` : (!isPat && action.done !== '' ? 'N/A' : 'Sin dato');
  const range = quarterRange(report.year, report.quarter);
  const id = (name) => `inf-${name}-${action.key}`;
  const reference = (field) => {
    const name = field.toUpperCase();
    if (isPat) return <input id={id(field)} readOnly value={action[`${field}_code`] || (action[field] ? 'Sin código' : '—')} />;
    return references.length
      ? <select id={id(field)} value={action[field]} onChange={setReference(field)}>
        <option value="">---</option>
        {references.filter((r) => r.framework === name && (r.is_active || String(r.id) === action[field])).map((r) => <option key={r.id} value={r.id} disabled={!r.is_active} title={`${r.label} (${r.edition})`}>{r.code}</option>)}
      </select>
      : <input id={id(field)} value={action[field]} maxLength={150} onChange={set(field)} />;
  };
  return <section className="informe-action" aria-label={`Acción ${index + 1}`}>
    {reviewIssue && <p className="error">Corrección solicitada por {reviewIssue.actor}: {reviewIssue.comment}</p>}
    <div className="informe-action-head">
      <span>Acción {action.number || index + 1}{action.scheduled_month && ` · Programada para ${MONTHS_ES[Number(action.scheduled_month) - 1]}`}
        <em className={`informe-badge${isPat ? ' is-pat' : ''}`}>{isPat ? 'Del PAT' : 'Fuera del PAT'}</em></span>
      {!isPat && <button type="button" className="icon-button" title={`Quitar acción ${index + 1}`} aria-label={`Quitar acción ${index + 1}`} onClick={() => onRemove(action.key)}><Trash2 size={16} /></button>}
    </div>
    <div className="informe-grid">
      {['pide', 'cacei', 'seaes'].map((field) => <label key={field} htmlFor={id(field)}>{field.toUpperCase()}{reference(field)}</label>)}
      <label htmlFor={id('number')}>Número de acción<input id={id('number')} value={action.number} maxLength={30} readOnly={isPat} onChange={set('number')} /></label>
      <div className="informe-field">Acción especificada en el PAT (marcar con una X)
        <YesNo label={`Acción ${index + 1} especificada en el PAT`} name={id('in_pat')} value={action.in_pat} onChange={setValue('in_pat')} locked />
      </div>
      <label className="wide" htmlFor={id('pat_action')}>{isPat ? 'Acción especificada en el PAT' : 'Describe la acción (no estaba en el PAT vigente)'}
        <textarea id={id('pat_action')} rows={3} maxLength={5000} readOnly={isPat} value={action.pat_action} onChange={set('pat_action')} />
      </label>
      <label className="wide" htmlFor={id('description')}>Descripción de actividades desarrolladas
        <textarea id={id('description')} rows={6} maxLength={10000} value={action.description} onChange={set('description')} />
      </label>
      {action.legacy ? <><label htmlFor={id('planned')}>Programado (P){isPat ? ' *' : ''}
        <small>{isPat ? `Meta del trimestre${action.unit ? ` (${action.unit})` : ''}.` : 'Fuera del PAT: P = 0.'}</small>
        <input id={id('planned')} type="number" min="0" step="0.01" readOnly={!isPat} required={isPat} value={isPat ? action.planned : '0'} onChange={set('planned')} />
      </label>
      <label htmlFor={id('done')}>Realizado (R) *<small>Lo realizado en el trimestre{action.unit ? ` (${action.unit})` : ''}.</small>
        <input id={id('done')} type="number" min="0" step="0.01" required value={action.done} onChange={set('done')} /></label>
      <div className="informe-field">Cumplimiento ((R/P)*100)<output className="informe-percent" aria-label={`Cumplimiento de la acción ${index + 1}`}>{percentText}</output></div></>
        : <div className="informe-field wide">Estado de esta actividad *
          <YesNo label={`Cumplimiento de la acción ${index + 1}`} name={id('completion')} value={action.completion}
            onChange={setCompletion} options={[["si", "Cumplido"], ["no", "Incumplido"]]} />
        </div>}
      {(action.legacy || action.completion === 'no') && <label className="wide" htmlFor={id('shortfall')}>Justificación de incumplimiento
        <textarea id={id('shortfall')} rows={3} maxLength={5000} value={action.shortfall_reason} onChange={set('shortfall_reason')} />
      </label>}
      {(action.legacy || action.completion === 'si') && <>
        <label className="wide" htmlFor={id('impact')}>Impacto de la actividad
          <textarea id={id('impact')} rows={4} maxLength={5000} value={action.impact} onChange={set('impact')} />
        </label>
        <div className="informe-field">Destacar para informe de Gobierno
          <YesNo label={`Destacar acción ${index + 1} para informe de Gobierno`} name={id('highlight')} value={action.highlight} onChange={setValue('highlight')} />
        </div>
        <label htmlFor={id('date')}>Fecha de realización<input id={id('date')} type="date" min={range.min} max={range.max} value={action.done_date} onChange={set('done_date')} /></label>
        <label className="wide" htmlFor={id('evidence')}>Evidencia fotográfica (enlace a Drive)
          <input id={id('evidence')} type="url" placeholder="https://drive.google.com/..." value={action.evidence_url} onChange={set('evidence_url')} />
        </label>
      </>}
    </div>
  </section>;
}

export function SignatureFields({ report, onChange }) {
  const input = (key, label, type = 'text', locked = false) => <label className="informe-sign">{label}<input type={type} maxLength={150} value={report[key] || ''} readOnly={locked} aria-readonly={locked} placeholder={locked ? 'Campo no definido' : undefined} onChange={locked ? undefined : (e) => onChange(key, e.target.value)} /></label>;
  return <div className="informe-signatures">
    {input('prepared_by', 'Elaboró', 'text', true)}
    {input('report_date', 'Tapachula, Chiapas, a', 'date', true)}
    {input('approved_by', 'Vo.Bo.', 'text', true)}
    {input('received_date', 'Fecha de recepción', 'date', true)}
  </div>;
}

/** Lo que falta para poder enviar el informe; guardar un borrador incompleto sí se permite. */
export function PendingList({ issues }) {
  if (!issues.length) return null;
  return <details className="informe-pending" open>
    <summary>Pendientes antes de enviar ({issues.length})</summary>
    <ul>{issues.map((issue) => <li key={issue}>{issue}</li>)}</ul>
  </details>;
}
