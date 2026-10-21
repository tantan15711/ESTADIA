import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Plus, RefreshCw, Search, Trash2 } from 'lucide-react';
import { recordsApi } from '../../api/client';
import { useAuth } from '../../auth/AuthContext';
import { canCaptureDocuments } from '../../auth/permissions';
import './informe-trimestral.css';

/** La API aplica permisos y filtra el formato antes de paginar los borradores. */
export default function QuarterlyReportListPage() {
  const { user } = useAuth();
  const [filters, setFilters] = useState({ form: 'informe-trimestral', search: '', year: '', page: 1 });
  const [result, setResult] = useState({ results: [], count: 0, next: null, previous: null });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [deletingId, setDeletingId] = useState(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    recordsApi.list(filters).then((data) => { if (active) setResult(data); })
      .catch((e) => { if (active) setError(e.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [filters, retry]);

  function search(event) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    setFilters({ form: 'informe-trimestral', search: values.get('search'), year: values.get('year'), page: 1 });
  }
  async function remove(record) {
    if (!window.confirm(`¿Eliminar el borrador «${record.title}»? Esta acción no se puede deshacer.`)) return;
    setDeletingId(record.id);
    setError('');
    try {
      await recordsApi.remove(record.id, record.version);
      if (result.results.length === 1 && filters.page > 1) setFilters((current) => ({ ...current, page: current.page - 1 }));
      else setRetry((current) => current + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setDeletingId(null);
    }
  }

  return <>
    <Link className="back-link" to={canCaptureDocuments(user) ? '/informe-trimestral' : '/informe-trimestral/entregas'}><ArrowLeft size={17} />Informe Trimestral</Link>
    <div className="page-heading"><div><p className="eyebrow">DP-RG.02 · PLANEACIÓN EDUCATIVA</p><h1>Informes guardados</h1></div>{canCaptureDocuments(user) && <Link className="primary" to="/informe-trimestral"><Plus size={17} />Nuevo informe</Link>}</div>
    <form className="informe-list-filters" onSubmit={search}>
      <label>Título<input name="search" type="search" maxLength={180} placeholder="Buscar informes" /></label>
      <label>Año<input name="year" type="number" min="2000" max="2100" placeholder="Todos" /></label>
      <button className="icon-button" aria-label="Buscar informes" title="Buscar informes"><Search size={18} /></button>
      <button type="button" className="icon-button" aria-label="Actualizar informes" title="Actualizar informes" onClick={() => setRetry((value) => value + 1)}><RefreshCw size={18} /></button>
    </form>
    {error && <p className="error" role="alert">{error}</p>}
    {loading ? <p role="status">Cargando informes...</p> : !error && <>
      <div className="table-scroll"><table className="records-table"><thead><tr><th>Informe</th><th>Responsable / Departamento</th><th>Periodo</th><th>Estado</th><th>Actualizado</th><th>Acciones</th></tr></thead><tbody>
        {result.results.map((record) => <tr key={record.id}>
          <td><Link to={`/informe-trimestral/${record.id}`}>{record.title}</Link></td>
          <td>{record.owner_name}<small>{record.department_text || record.department_name}</small></td>
          <td>{record.year} / trimestre {record.period}</td>
          <td><span className="status">Borrador</span>{!record.can_edit && <small>Solo lectura</small>}</td>
          <td>{new Date(record.updated_at).toLocaleDateString('es-MX')}</td>
          <td>{record.can_delete && <button type="button" className="icon-button draft-delete" title="Eliminar borrador de informe" aria-label={`Eliminar borrador ${record.title}`} disabled={deletingId !== null} onClick={() => remove(record)}><Trash2 size={17} /></button>}</td>
        </tr>)}
      </tbody></table></div>
      {!result.results.length && <p className="empty">No hay informes para esta consulta.</p>}
      <div className="pagination"><span>{result.count} informes</span><div><button className="icon-button" aria-label="Página anterior" title="Página anterior" disabled={!result.previous} onClick={() => setFilters({ ...filters, page: filters.page - 1 })}><ArrowLeft size={18} /></button><span>Página {filters.page}</span><button className="icon-button" aria-label="Página siguiente" title="Página siguiente" disabled={!result.next} onClick={() => setFilters({ ...filters, page: filters.page + 1 })}><ArrowRight size={18} /></button></div></div>
    </>}
  </>;
}
