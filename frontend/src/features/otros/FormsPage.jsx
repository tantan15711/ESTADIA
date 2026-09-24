import { Link } from 'react-router-dom';
import { ArrowUpRight, ClipboardList, FileText } from 'lucide-react';

// Los registros historicos conservan sus rutas; aqui se ofrece el alcance vigente.
const FORMS = [
  { path: '/pat/nuevo', name: 'Programa Anual de Trabajo (PAT)', period: 'Ejercicio anual', action: 'Crear PAT', Icon: ClipboardList },
  { path: '/informe-trimestral', name: 'Informe Trimestral', period: '4 periodos por ejercicio', action: 'Abrir informe', Icon: FileText },
];

/** Accesos a los dos formularios institucionales, sin crear datos al navegar. */
export default function FormsPage() {
  return <>
    <div className="page-heading"><div><p className="eyebrow">CAPTURA INSTITUCIONAL</p><h1>Formatos</h1></div><Link className="text-link" to="/registros">Ver registros <ArrowUpRight size={17} /></Link></div>
    <div className="format-list">{FORMS.map(({ path, name, period, action, Icon }, index) =>
      <Link key={path} className="format-row" to={path}>
        <span className={`format-icon tone-${index}`}><Icon size={25} /></span>
        <div><h2>{name}</h2><p>{period}</p></div>
        <span className="format-action">{action} <ArrowUpRight size={20} /></span>
      </Link>
    )}</div>
  </>;
}
