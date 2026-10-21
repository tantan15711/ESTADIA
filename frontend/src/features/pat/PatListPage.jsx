import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, Search, RefreshCw, ArrowLeft, ArrowRight, Trash2 } from 'lucide-react';
import { patApi } from '../../api/client';
import { useAuth } from '../../auth/AuthContext';
import { canCaptureDocuments } from '../../auth/permissions';
import './pat.css';

/** Listado operativo paginado; Django decide el ambito, nunca se filtra por rol en React. */
export default function PatListPage() {
  const { user } = useAuth();
  const [filters, setFilters] = useState({ year: '', search: '', page: 1 });
  const [result, setResult] = useState({ results: [], count: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [deletingId, setDeletingId] = useState(null);
  useEffect(() => {
    let active = true;
    setLoading(true); setError('');
    patApi.list(filters).then((data) => { if (active) setResult(data); }).catch((e) => { if (active) setError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [filters, retry]);
  function search(event) {
    event.preventDefault(); const values = new FormData(event.currentTarget);
    setFilters({ year: values.get('year'), search: values.get('search'), page: 1 });
  }
  async function remove(plan) {
    if (!window.confirm(`¿Eliminar el borrador PAT ${plan.year}? Esta acción no se puede deshacer.`)) return;
    setDeletingId(plan.id);
    setError('');
    try {
      await patApi.remove(plan.id, plan.version);
      if (result.results.length === 1 && filters.page > 1) setFilters((current) => ({ ...current, page: current.page - 1 }));
      else setRetry((current) => current + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setDeletingId(null);
    }
  }
  return <>
    <div className="page-heading"><div><p className="eyebrow">DP-RG.01 · PLANEACIÓN EDUCATIVA</p><h1>Programas anuales de trabajo</h1></div>{canCaptureDocuments(user) && <Link className="primary" to="/pat/nuevo"><Plus size={17} />Nuevo PAT</Link>}</div>
    <form className="pat-filters" onSubmit={search}><label>Responsable<input name="search" type="search" maxLength={150} /></label><label>Ejercicio<input name="year" type="number" min="2000" max="2100" placeholder="Todos" /></label>
      <button className="icon-button" title="Buscar PAT" aria-label="Buscar PAT"><Search size={18} /></button><button type="button" className="icon-button" title="Actualizar PAT" aria-label="Actualizar PAT" onClick={() => setRetry(retry + 1)}><RefreshCw size={18} /></button></form>
    {error && <p className="error" role="alert">{error}</p>}
    {loading ? <p role="status">Cargando programas...</p> : !error && <>
      <div className="table-scroll"><table className="records-table pat-table"><thead><tr><th>Programa</th><th>Responsable / Departamento</th><th>Acciones</th><th>Estado</th><th>Actualizado</th><th>Acciones</th></tr></thead><tbody>{result.results.map((plan) =>
        <tr key={plan.id}><td><Link to={`/pat/${plan.id}`}>PAT {plan.year}</Link><small>Evaluación {plan.evaluation_year}</small></td><td>{plan.responsible_name || plan.owner_name}<small>{plan.department_text || plan.department_name}</small></td><td>{plan.actions.filter((a) => a.is_active).length}</td><td><span className="status">{plan.workflow_state || 'Borrador'}</span>{!plan.can_edit && <small>Solo lectura</small>}</td><td>{new Date(plan.updated_at).toLocaleDateString('es-MX')}</td><td>{plan.can_delete && <button type="button" className="icon-button draft-delete" title="Eliminar borrador de PAT" aria-label={`Eliminar borrador PAT ${plan.year} de ${plan.responsible_name || plan.owner_name}`} disabled={deletingId !== null} onClick={() => remove(plan)}><Trash2 size={17} /></button>}</td></tr>)}</tbody></table></div>
      {!result.results.length && <p className="empty">No hay programas para esta consulta.</p>}
      <div className="pagination"><span>{result.count} programas</span><div><button className="icon-button" title="Página anterior" aria-label="Página anterior" disabled={!result.previous} onClick={() => setFilters({ ...filters, page: filters.page - 1 })}><ArrowLeft size={18} /></button><span>Página {filters.page}</span><button className="icon-button" title="Página siguiente" aria-label="Página siguiente" disabled={!result.next} onClick={() => setFilters({ ...filters, page: filters.page + 1 })}><ArrowRight size={18} /></button></div></div>
    </>}
  </>;
}
