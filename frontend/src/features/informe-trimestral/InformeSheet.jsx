import { Trash2 } from 'lucide-react';
import { QUARTERS, compliance, quarterRange } from './model';

/** Hoja del registro DP-RG.02. Reutiliza las clases sheet-* de ../pat/sheet.css. */
export function SheetHeader() {
  return <header className="sheet-header"><img src="/uptap-logo.png" alt="Universidad Politécnica de Tapachula" /><div><small>Registro</small>Informe Trimestral</div></header>;
}

function YesNo({ label, name, value, onChange }) {
  return <span className="informe-yesno" role="radiogroup" aria-label={label}>
    {[['si', 'SÍ'], ['no', 'NO']].map(([option, text]) => <label key={option}>
      <input type="radio" name={name} value={option} checked={value === option} onChange={() => onChange(option)} />{text}
    </label>)}
  </span>;
}

export function GeneralFields({ report, department, onChange }) {
  return <>
    <div className="informe-quarters" role="radiogroup" aria-label="Trimestre">
      <span>Trimestre (marcar con una X):</span>
      {QUARTERS.map((q) => <label key={q.value}>
        <input type="radio" name="quarter" value={q.value} checked={report.quarter === q.value} onChange={() => onChange('quarter', q.value)} />
        <strong>{q.label}</strong> ({q.months})
      </label>)}
    </div>
    <fieldset className="sheet-general"><legend className="sr-only">Datos generales</legend><div>
      <label htmlFor="inf-area">Área de trabajo:</label><input id="inf-area" value={report.work_area} maxLength={150} onChange={(e) => onChange('work_area', e.target.value)} />
      <label htmlFor="inf-month">Mes y año:</label><input id="inf-month" type="month" value={report.month_year} onChange={(e) => onChange('month_year', e.target.value)} />
    </div><div>
      <label htmlFor="inf-year">Año del informe:</label><input id="inf-year" type="number" min="2000" max="2100" required value={report.year} onChange={(e) => onChange('year', e.target.value)} />
      <label htmlFor="inf-department">Área/Departamento:</label><input id="inf-department" value={department} placeholder="Se asigna al guardar" readOnly />
    </div></fieldset>
  </>;
}

/** Un bloque por acción reportada: el Word pide repetirlo para cada acción. */
export function ActionBlock({ action, index, report, references = [], onChange, onRemove, canRemove }) {
  const set = (field) => (e) => onChange(action.key, { ...action, [field]: e.target.value });
  const setValue = (field) => (value) => onChange(action.key, { ...action, [field]: value });
  // Se guarda el id del catálogo y su código, para que el PDF no dependa de volver a consultarlo.
  const setReference = (field) => (e) => {
    const reference = references.find((r) => String(r.id) === e.target.value);
    onChange(action.key, { ...action, [field]: e.target.value, [`${field}_code`]: reference?.code || '' });
  };
  const percent = compliance(action.planned, action.done);
  const range = quarterRange(report.year, report.quarter);
  const id = (name) => `inf-${name}-${action.key}`;
  return <section className="informe-action" aria-label={`Acción ${index + 1}`}>
    <div className="informe-action-head"><span>Acción {action.number || index + 1}</span>
      {canRemove && <button type="button" className="icon-button" title={`Quitar acción ${index + 1}`} aria-label={`Quitar acción ${index + 1}`} onClick={() => onRemove(action.key)}><Trash2 size={16} /></button>}
    </div>
    <div className="informe-grid">
      {['pide', 'cacei', 'seaes'].map((field) => <label key={field} htmlFor={id(field)}>{field.toUpperCase()}
        {references.length ? <select id={id(field)} value={action[field]} onChange={setReference(field)}>
          <option value="">---</option>
          {references.filter((r) => r.framework === field.toUpperCase() && (r.is_active || String(r.id) === action[field])).map((r) => <option key={r.id} value={r.id} disabled={!r.is_active} title={`${r.label} (${r.edition})`}>{r.code}</option>)}
        </select> : <input id={id(field)} value={action[field]} maxLength={150} onChange={set(field)} />}
      </label>)}
      <label htmlFor={id('number')}>Número de acción<input id={id('number')} value={action.number} maxLength={30} onChange={set('number')} /></label>
      <div className="informe-field">Acción especificada en el PAT (marcar con una X)
        <YesNo label={`Acción ${index + 1} especificada en el PAT`} name={id('in_pat')} value={action.in_pat} onChange={setValue('in_pat')} />
      </div>
      <label className="wide" htmlFor={id('description')}>Descripción de actividades desarrolladas
        <small>Redacta de forma precisa las actividades realizadas para alcanzar las metas en el trimestre. Si una meta no se cumplió al 100%, indica el porcentaje de avance o el motivo.</small>
        <textarea id={id('description')} rows={6} maxLength={10000} value={action.description} onChange={set('description')} />
      </label>
      <label htmlFor={id('planned')}>Programado (P)<small>Meta trimestral</small><input id={id('planned')} type="number" min="0" step="0.01" value={action.planned} onChange={set('planned')} /></label>
      <label htmlFor={id('done')}>Realizado (R)<small>Acciones realizadas en el trimestre</small><input id={id('done')} type="number" min="0" step="0.01" value={action.done} onChange={set('done')} /></label>
      <div className="informe-field">Cumplimiento ((R/P)*100)<output className="informe-percent" aria-label={`Cumplimiento de la acción ${index + 1}`}>{percent === null ? 'Sin dato' : `${percent}%`}</output></div>
      <label className="wide" htmlFor={id('shortfall')}>Justificación de incumplimiento
        <small>Motivo por el cual no se realizó la acción o qué falta por hacer, con fecha tentativa de cumplimiento.</small>
        <textarea id={id('shortfall')} rows={3} maxLength={5000} value={action.shortfall_reason} onChange={set('shortfall_reason')} />
      </label>
      <label className="wide" htmlFor={id('impact')}>Impacto de la actividad
        <small>Resultados obtenidos y quiénes se beneficiaron de las acciones realizadas.</small>
        <textarea id={id('impact')} rows={4} maxLength={5000} value={action.impact} onChange={set('impact')} />
      </label>
      <div className="informe-field">Destacar para informe de Gobierno
        <YesNo label={`Destacar acción ${index + 1} para informe de Gobierno`} name={id('highlight')} value={action.highlight} onChange={setValue('highlight')} />
      </div>
      <label htmlFor={id('date')}>Fecha de realización<input id={id('date')} type="date" min={range.min} max={range.max} value={action.done_date} onChange={set('done_date')} /></label>
      <label className="wide" htmlFor={id('evidence')}>Evidencia fotográfica (enlace a Drive)
        <small>Carpeta de Drive con las fotografías más representativas en JPG, nombradas con la nomenclatura NúmTrimestre_NúmAcción.</small>
        <input id={id('evidence')} type="url" placeholder="https://drive.google.com/..." value={action.evidence_url} onChange={set('evidence_url')} />
      </label>
    </div>
  </section>;
}

export function SignatureFields({ report, onChange }) {
  const input = (key, label, type = 'text') => <label className="informe-sign">{label}<input type={type} maxLength={150} value={report[key]} onChange={(e) => onChange(key, e.target.value)} /></label>;
  return <div className="informe-signatures">
    {input('prepared_by', 'Elaboró')}
    {input('report_date', 'Tapachula, Chiapas, a', 'date')}
    {input('approved_by', 'Vo.Bo.')}
    {input('received_date', 'Fecha de recepción', 'date')}
  </div>;
}