import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Plus, Search, RefreshCw } from 'lucide-react';
import { formsApi, recordsApi } from '../../api/client';
import { useAuth } from '../../auth/AuthContext';
import { canCaptureDocuments } from '../../auth/permissions';

/** Listado paginado del ambito autorizado; filtros aplicados al enviar el formulario. */
export default function RecordsPage() {
  const { user } = useAuth();
  const [forms, setForms] = useState([]);
  const [filters, setFilters] = useState({ search: '', form: '', year: '', page: 1 });
  const [result, setResult] = useState({ results: [], count: 0, next: null, previous: null });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [reload, setReload] = useState(0);
  useEffect(() => { formsApi.list().then(setForms).catch((e) => setError(e.message)); }, []);
  useEffect(() => {
    // Ignorar respuestas de consultas anteriores al cambiar filtros o desmontar.
    let active = true;
    setLoading(true); setError('');
    recordsApi.list(filters).then((data) => { if (active) setResult(data); }).catch((e) => { if (active) setError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [filters, reload]);
  function search(event) {
    // Una nueva consulta vuelve a la pagina 1; cambiar un input no consulta aun.
    event.preventDefault(); const values = new FormData(event.currentTarget);
    setFilters({ search: values.get('search'), year: values.get('year'), form: values.get('form'), page: 1 });
  }
  return <>
    <div className="page-heading"><div><p className="eyebrow">ARCHIVO DE TRABAJO</p><h1>Registros</h1></div>{canCaptureDocuments(user) && <Link className="primary" to="/formatos"><Plus size={17} />Nuevo registro</Link>}</div>
    <form className="filter-bar" onSubmit={search}>
      <label className="search-field">Título<input type="search" name="search" placeholder="Buscar registros" maxLength={180} /></label>
      <label>Formato<select name="form"><option value="">Todos los formatos</option>{forms.map((f) => <option key={f.code} value={f.code}>{f.name}</option>)}</select></label>
      <label className="year-filter">Ejercicio<input type="number" name="year" min="2000" max="2100" placeholder="Todos" /></label>
      <button type="submit" className="icon-button filter-button" aria-label="Buscar" title="Buscar"><Search size={19} /></button>
      <button type="button" className="icon-button filter-button" onClick={() => setReload(reload + 1)} aria-label="Actualizar" title="Actualizar"><RefreshCw size={18} /></button>
    </form>
    {error && <p role="alert" className="error">{error}</p>}
    {loading ? <p role="status">Cargando registros...</p> : <>
      <div className="table-scroll"><table className="records-table"><thead><tr><th>Registro</th><th>Formato</th><th>Periodo</th><th>Estado</th><th>Actualizado</th></tr></thead><tbody>
        {result.results.map((record) => <tr key={record.id}><td><Link to={record.form === 'informe-trimestral' ? `/informe-trimestral/${record.id}` : `/registros/${record.id}`}>{record.title}</Link><small>{record.owner_name}</small></td><td>{record.form_name}</td><td>{record.year} / {record.period}</td><td><span className="status">Borrador</span></td><td>{new Date(record.updated_at).toLocaleDateString('es-MX')}</td></tr>)}
      </tbody></table></div>
      {!result.results.length && <p className="empty">No hay registros para esta consulta.</p>}
      <div className="pagination"><span>{result.count} registros</span><div><button className="icon-button" title="Página anterior" aria-label="Página anterior" disabled={!result.previous} onClick={() => setFilters({ ...filters, page: filters.page - 1 })}><ArrowLeft size={18} /></button><span>Página {filters.page}</span><button className="icon-button" title="Página siguiente" aria-label="Página siguiente" disabled={!result.next} onClick={() => setFilters({ ...filters, page: filters.page + 1 })}><ArrowRight size={18} /></button></div></div>
    </>}
  </>;
}
