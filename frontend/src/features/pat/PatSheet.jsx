import { Fragment } from 'react';
import { Archive } from 'lucide-react';
import { MONTHS, monthProgress } from './model';

/** Controles en el orden DP-RG.01. En movil solo la hoja se desplaza horizontalmente. */
export function SheetHeader() {
  return <header className="sheet-header"><img src="/uptap-logo.png" alt="Universidad Politécnica de Tapachula" /><div><small>Registro</small>Programa Anual de Trabajo (PAT)</div></header>;
}

export function GeneralFields({ draft, department, onChange, disabled, repeated = false }) {
  if (repeated) return <div className="sheet-general repeated"><div><span>Responsable:</span><strong>{draft.responsible_name || 'Campo no definido'}</strong><span>Área/Departamento:</span><strong>{department}</strong></div><div><span>Área de adscripción:</span><strong>{draft.affiliation || 'Campo no definido'}</strong><span>Programa de Trabajo:</span><strong>{draft.year}</strong></div></div>;
  return <fieldset disabled={disabled} className="sheet-general"><legend className="sr-only">Datos generales</legend><div>
    <label htmlFor="pat-responsible">Responsable:</label><input id="pat-responsible" aria-label="Responsable" value={draft.responsible_name} placeholder="Campo no definido" readOnly />
    <label htmlFor="pat-department">Área/Departamento:</label><input id="pat-department" value={department} readOnly />
  </div><div>
    <label htmlFor="pat-affiliation">Área de adscripción:</label><input id="pat-affiliation" value={draft.affiliation} placeholder="Campo no definido" readOnly />
    <label htmlFor="pat-year">Programa de Trabajo:</label><input id="pat-year" aria-label="Ejercicio del PAT" type="text" inputMode="none" value={draft.year} readOnly aria-readonly="true" />
  </div></fieldset>;
}

export function ActionTable({ actions, references, disabled, reviewIssues = {}, reviewable = false, reviewNotes = {}, reviewBusy = false, onReviewNoteChange, onChange, onArchive }) {
  return <table className="sheet-actions"><colgroup><col className="alignment-col" span="3" /><col className="action-col" /><col className="month-col" span="12" /><col className="unit-col" /><col className="quantity-col" /><col className="progress-col" /></colgroup><thead>
    <tr><th rowSpan="2">EJE / ESTRATEGIA PIDE</th><th rowSpan="2">CAT / IND DE CAT CACEI</th><th rowSpan="2">ÁMBITO / INDICADOR / CRITERIO SEAES</th><th rowSpan="2">ACCIONES</th><th colSpan="12">CALENDARIO / MESES</th><th colSpan="2">META</th><th>AVANCE</th></tr>
    <tr>{MONTHS.map((m) => <th key={m} title={m}>{m[0]}</th>)}<th>Unidad<br />de<br />medida</th><th>Programado / Realizado</th><th>Porcentaje de cumplimiento</th></tr>
  </thead><tbody>{actions.map((a, index) => {
    const { planned, realized, percentage } = monthProgress(a);
    return <Fragment key={a.key}><tr aria-label={`Acción ${a.number || index + 1}`}>
    {['pide', 'cacei', 'seaes'].map((key) => <td key={key}><select aria-label={`${key.toUpperCase()} acción ${index + 1}`} disabled={disabled} value={a[key]} onChange={(e) => onChange(a.key, { ...a, [key]: e.target.value })}>
      <option value="">---</option>{references.filter((r) => r.framework === key.toUpperCase() && (r.is_active || r.id === a[key])).map((r) => <option key={r.id} value={r.id} disabled={!r.is_active} title={`${r.label} (${r.edition})`}>{r.code}</option>)}
    </select></td>)}
    <td><textarea aria-label="Acción" value={a.description} maxLength={5000} rows={5} disabled={disabled} onChange={(e) => onChange(a.key, { ...a, description: e.target.value })} />{!disabled && <button type="button" className="icon-button sheet-archive" title="Archivar acción" aria-label="Archivar acción" onClick={() => onArchive(a)}><Archive size={15} /></button>}</td>
    {MONTHS.map((m, i) => <td key={m} className="month-cell"><div className={`month-stack${a.months.includes(i + 1) ? ' scheduled' : ''}${a.realized_months?.includes(i + 1) ? ' realized' : ''}${a.exempt_months?.includes(i + 1) ? ' exempt' : ''}`}>
      <label className="month-half planned-half" title={a.exempt_months?.includes(i + 1) ? `${m}: exento por resolución de Planeación` : `${m}: programado en acción ${a.number || index + 1}`}><input type="checkbox" aria-label={`${m} programado, acción ${a.number || index + 1}`} checked={a.months.includes(i + 1)} disabled={disabled} onChange={() => onChange(a.key, { ...a, months: a.months.includes(i + 1) ? a.months.filter((v) => v !== i + 1) : [...a.months, i + 1].sort((x, y) => x - y) })} /></label>
      <label className="month-half realized-half" title={`${m}: realización confirmada en un informe aceptado`}><input type="checkbox" aria-label={`${m} realizado, acción ${a.number || index + 1}`} checked={a.realized_months?.includes(i + 1) || false} disabled readOnly /></label>
    </div></td>)}
    <td className="unit-cell"><textarea aria-label="Unidad de medida" value={a.unit} maxLength={150} disabled={disabled} onChange={(e) => onChange(a.key, { ...a, unit: e.target.value })} /></td>
    <td className="quantity-cell"><div className="quantity-stack"><div title="Meses programados">{planned}</div><div title="Actividades confirmadas en informes aceptados">{realized}</div></div></td>
    <td title="(100 / meses programados) × meses realizados; Planeación determina el cumplimiento final">{percentage === null ? '' : `${percentage}%`}</td>
  </tr>{(reviewable || reviewIssues[String(a.id)]) && <tr className="pat-observation-row"><td colSpan="19">
    {reviewIssues[String(a.id)] && <p className="error">Corrección solicitada para la acción {a.number || index + 1}: {reviewIssues[String(a.id)]}</p>}
    {reviewable && <label htmlFor={`pat-observation-${a.id}`}>Observación para la acción {a.number || index + 1}<textarea id={`pat-observation-${a.id}`} maxLength={3000} value={reviewNotes[String(a.id)] || ''} disabled={reviewBusy} onChange={(e) => onReviewNoteChange(String(a.id), e.target.value)} /></label>}
  </td></tr>}</Fragment>})}{!actions.length && <tr><td colSpan="19" className="empty">Sin acciones registradas.</td></tr>}</tbody></table>;
}

export function NameFields({ draft, disabled, onChange }) {
  const input = (key, label) => <input aria-label={label} placeholder="Campo no definido" disabled={disabled} value={draft[key] || ''} readOnly />;
  return <div className="sheet-names"><div><span>{draft.responsible_name || 'Campo no definido'}</span>{input('responsible_position', 'Cargo del responsable')}<span>Responsable</span></div>
    <div>{input('supervisor_name', 'Nombre del jefe inmediato')}{input('supervisor_position', 'Cargo del jefe inmediato')}<span>Vo.Bo. Jefe o Jefa Inmediato Superior</span></div>
    <div>{input('planning_director_name', 'Nombre del titular de Planeación')}<span>Titular de la Dirección de Planeación</span></div>
  </div>;
}
