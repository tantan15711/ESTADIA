import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import './informe-trimestral.css';

/** Ruta reservada para DP-RG.02 por acuerdo del 23/09/2026.
 * Deliberadamente sin formulario, guardado, datos simulados ni peticiones de escritura.
 * El formulario institucional se incorporara aqui cuando se retome ese modulo.
 * Los borradores genericos anteriores se conservan en /registros/:id.
 */
export default function QuarterlyReportPage() {
  return <>
    <Link className="back-link" to="/"><ArrowLeft size={17} />Volver al inicio</Link>
    <div className="page-heading"><div><p className="eyebrow">DP-RG.02</p><h1>Informe Trimestral</h1></div><span className="status">Pendiente</span></div>
  </>;
}
