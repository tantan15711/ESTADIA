import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, CalendarDays, ClipboardList, FileText } from 'lucide-react';
import { formsApi } from '../api/client';

const ICONS = { 'planeacion-cuatrimestral': CalendarDays, 'capacitacion-anual': ClipboardList, 'informe-trimestral': FileText };
/** Consulta formatos activos y enlaza cada codigo con una nueva captura. */
export default function FormsPage() {
  const [forms, setForms] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  async function load() { setLoading(true); setError(''); try { setForms(await formsApi.list()); } catch (e) { setError(e.message); } finally { setLoading(false); } }
  useEffect(() => { load(); }, []);
  return <>
    <div className="page-heading"><div><p className="eyebrow">CAPTURA INSTITUCIONAL</p><h1>Formatos</h1></div><Link className="text-link" to="/registros">Ver registros <ArrowUpRight size={17} /></Link></div>
    {error && <div className="error" role="alert">{error}<button onClick={load}>Reintentar</button></div>}
    {loading ? <p role="status">Cargando formatos...</p> : <div className="format-list">{forms.map((form, index) => {
      const Icon = ICONS[form.code] || FileText;
      return <Link key={form.code} className="format-row" to={form.code === 'informe-trimestral' ? '/informe-trimestral' : `/formatos/${form.code}/nuevo`}>
        <span className={`format-icon tone-${index}`}><Icon size={25} /></span>
        <div><h2>{form.name}</h2><p>{form.periods_per_year === 1 ? 'Ejercicio anual' : `${form.periods_per_year} periodos por ejercicio`}</p></div>
        <span className="format-action">{form.code === 'informe-trimestral' ? 'Abrir informe' : 'Nuevo borrador'} <ArrowUpRight size={20} /></span>
      </Link>;
    })}{!forms.length && <p className="empty">No hay formatos disponibles.</p>}</div>}
  </>;
}
