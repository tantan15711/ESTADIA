import { Plus, Trash2 } from 'lucide-react';
import { wordCount } from './model';

/** Segunda hoja: narrativas posteriores al ejercicio y avance por acción.
 * No combina porcentajes de unidades distintas en una cifra oficial.
 */
export default function PatEvaluation({ draft, onChange, disabled, progress = [] }) {
  const year = Number(draft.year);
  const achievements = draft.evaluation_achievements;
  return <section className="sheet-evaluation">
    <h2>EVALUACIÓN DEL PAT {Number.isFinite(year) ? year : ''}</h2>
    {!!progress.length && <div className="sheet-scroll" role="region" aria-label="Avances por acción" tabIndex="0"><table className="records-table"><thead><tr><th>Acción</th><th>Programado</th><th>Realizado</th><th>Cumplimiento</th></tr></thead><tbody>{progress.map((row) => <tr key={row.number}><td>{row.number}. {row.description}</td><td>{row.planned ?? 'Sin meta'} {row.unit}</td><td>{row.realized} {row.unit}</td><td>{row.percentage === null ? 'Sin porcentaje' : `${row.percentage}%`}</td></tr>)}</tbody></table></div>}
    <h3>LOGROS DEL PAT:</h3>
    <p>Logros o resultados alcanzados durante {year}. Máximo 100 palabras por logro.</p>
    <fieldset disabled={disabled}><legend className="sr-only">Logros del PAT</legend>
      {achievements.map((text, i) => <div className="sheet-achievement" key={i}><textarea aria-label={`Logro ${i + 1}`} rows={4} maxLength={2000} value={text} aria-invalid={wordCount(text) > 100} onChange={(e) => onChange('evaluation_achievements', achievements.map((old, n) => n === i ? e.target.value : old))} /><div><small className={wordCount(text) > 100 ? 'pat-invalid' : ''}>{wordCount(text)} / 100 palabras</small><button type="button" className="icon-button" title={`Eliminar logro ${i + 1}`} aria-label={`Eliminar logro ${i + 1}`} onClick={() => onChange('evaluation_achievements', achievements.filter((_, n) => n !== i))}><Trash2 size={16} /></button></div></div>)}
      {!disabled && <button type="button" onClick={() => onChange('evaluation_achievements', [...achievements, ''])} disabled={achievements.length >= 100}><Plus size={16} />Agregar logro</button>}
      {!achievements.length && <div className="sheet-blank-box" />}
    </fieldset>
    <label>EVALUACIÓN DE LAS CAUSAS EN CASO DE NO HABER LOGRADO LAS METAS:<textarea aria-label={`Causas de metas no logradas en ${year}`} rows={5} maxLength={10000} disabled={disabled} value={draft.evaluation_causes} onChange={(e) => onChange('evaluation_causes', e.target.value)} /></label>
    <label>DECISIONES O ACCIONES A CONSIDERAR PARA EL PAT DEL SIGUIENTE AÑO:<textarea aria-label={`Decisiones y acciones para el PAT ${year + 1}`} rows={5} maxLength={10000} disabled={disabled} value={draft.next_year_decisions} onChange={(e) => onChange('next_year_decisions', e.target.value)} /></label>
  </section>;
}
