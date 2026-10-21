import { Download } from 'lucide-react';
import { dateLabel, exportSummary } from './api';
import { summarizeReports } from './summary';

const percent = (value) => value === null ? 'Sin asignaciones' : `${value}%`;

/** Barras HTML accesibles de escala fija 0-100; tabla equivalente para comparar.
 * No agrega metas de unidades distintas ni convierte reenvios en nuevos informes.
 */
export default function ReportSummary({ obligations, people, filters }) {
  const rows = summarizeReports(obligations, people, filters);
  return <section className="report-summary" aria-labelledby="report-summary-title">
    <div className="control-section-heading"><h2 id="report-summary-title">Cumplimiento de entrega por persona</h2><button disabled={!rows.length} onClick={() => exportSummary(rows)}><Download size={17} />Exportar resumen</button></div>
    <div className="report-legend"><span><i className="submitted-key" />Enviados / asignados</span><span><i className="accepted-key" />Aceptados / asignados</span></div>
    <div className="report-chart" aria-label="Gráfica de porcentajes de entrega por persona">
      {rows.map((p) => <div className="report-chart-row" key={p.id}><div className="report-chart-person"><strong>{p.name}</strong><small>{p.department}</small></div><div className="report-chart-bars">
        {p.assigned ? <>{[[p.submission_percentage, 'submitted', 'Enviados'], [p.acceptance_percentage, 'accepted', 'Aceptados']].map(([value, type, label]) => <div className="report-bar-line" key={type}><div className={`report-bar ${type}`} role="meter" aria-label={`${label} de ${p.name}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={value} aria-valuetext={`${value}%`}><span style={{ width: `${value}%` }} /></div><span>{value}%</span></div>)}</> : <span className="muted">Sin asignaciones</span>}
      </div></div>)}
    </div>
    {rows.length ? <div className="table-scroll"><table className="records-table report-summary-table"><thead><tr><th>Persona / Área</th><th>Asignados</th><th>Exentos</th><th>Enviados</th><th>Sin enviar</th><th>Aceptados</th><th>En corrección</th><th>Tardíos</th><th>Pendientes vencidos</th><th>Entrega</th><th>En plazo / asignados</th><th>Último envío (CDMX)</th></tr></thead><tbody>{rows.map((p) => <tr key={p.id}><td>{p.name}<small>{p.department}</small></td><td>{p.assigned}</td><td>{p.exempt}</td><td>{p.submitted}</td><td>{p.not_sent}</td><td>{p.accepted}</td><td>{p.corrections}</td><td>{p.late}</td><td>{p.overdue}</td><td>{percent(p.submission_percentage)}</td><td>{percent(p.timely_percentage)}</td><td>{dateLabel(p.latest_submission)}</td></tr>)}</tbody></table></div> : <p className="empty">No hay personas para esta consulta.</p>}
  </section>;
}
