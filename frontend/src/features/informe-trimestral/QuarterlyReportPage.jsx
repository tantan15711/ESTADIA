import ControlPage from '../seguimiento/ControlPage';
import './informe-trimestral.css';

/** Entrada trimestral: obligaciones, captura de avances y revision institucional.
 * El flujo comun vive en seguimiento/; los registros anteriores siguen en legacy/.
 * La captura operativa aun no sustituye una exportacion fiel al Word DP-RG.02.
 */
export default function QuarterlyReportPage() {
  return <ControlPage kind="report" />;
}
