import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ArrowRight, RefreshCw, Trash2 } from 'lucide-react';
import { patApi, recordsApi } from '../../api/client';

/** Archivo paginado del formato activo; la API determina qué documentos puede consultar cada perfil. */
export default function SavedDocumentsPanel({ kind, year, quarter, search }) {
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [result, setResult] = useState({ results: [], count: 0, next: null, previous: null });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deletingId, setDeletingId] = useState(null);
  const report = kind === 'report';

  useEffect(() => {
    setPage(1);
  }, [kind, year, quarter, search]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    const timer = setTimeout(() => {
      const filters = { year, search, page, ...(report ? { form: 'informe-trimestral', period: quarter } : {}) };
      (report ? recordsApi.list(filters) : patApi.list(filters))
        .then((data) => { if (active) setResult(data); })
        .catch((e) => { if (active) setError(e.message); })
        .finally(() => { if (active) setLoading(false); });
    }, 200);
    return () => { active = false; clearTimeout(timer); };
  }, [report, year, quarter, search, page, retry]);

  async function remove(document) {
    if (!window.confirm(`¿Eliminar el borrador «${report ? document.title : `PAT ${document.year}`}»? Esta acción no se puede deshacer.`)) return;
    setDeletingId(document.id);
    setError('');
    try {
      if (report) await recordsApi.remove(document.id, document.version);
      else await patApi.remove(document.id, document.version);
      if (result.results.length === 1 && page > 1) setPage(page - 1);
      else setRetry((value) => value + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setDeletingId(null);
    }
  }

  const label = report ? (result.count === 1 ? 'informe' : 'informes') : (result.count === 1 ? 'programa' : 'programas');
  return <section className="saved-documents" aria-labelledby="saved-documents-title">
    <div className="control-section-heading"><h2 id="saved-documents-title">Documentos guardados</h2><button className="icon-button" type="button" title="Actualizar documentos" aria-label="Actualizar documentos" disabled={loading} onClick={() => setRetry((value) => value + 1)}><RefreshCw size={18} /></button></div>
    {error && <p className="error" role="alert">{error}</p>}
    {loading ? <p role="status">Cargando documentos...</p> : !error && <>
      <div className="table-scroll"><table className="records-table"><thead><tr><th>Documento</th><th>Responsable / Departamento</th><th>Contenido</th><th>Estado</th><th>Actualizado</th><th>Acciones</th></tr></thead><tbody>
        {result.results.map((document) => <tr key={document.id}>
          <td><Link to={report ? `/informe-trimestral/${document.id}` : `/pat/${document.id}`}>{report ? document.title : `PAT ${document.year}`}</Link></td>
          <td>{report ? document.owner_name : document.responsible_name || document.owner_name}<small>{document.department_text || document.department_name}</small></td>
          <td>{report ? `Trimestre ${document.period}` : `${document.actions.filter((action) => action.is_active).length} ${document.actions.filter((action) => action.is_active).length === 1 ? 'acción' : 'acciones'}`}</td>
          <td><span className="status">{document.workflow_state || 'Borrador'}</span></td>
          <td>{new Date(document.updated_at).toLocaleDateString('es-MX')}</td>
          <td>{document.can_delete && <button type="button" className="icon-button draft-delete" title="Eliminar borrador" aria-label={`Eliminar borrador ${report ? document.title : `PAT ${document.year}`}`} disabled={deletingId !== null} onClick={() => remove(document)}><Trash2 size={17} /></button>}</td>
        </tr>)}
      </tbody></table></div>
      {!result.results.length && <p className="empty">No hay documentos guardados para esta consulta.</p>}
      <div className="pagination"><span>{result.count} {label}</span><div><button type="button" className="icon-button" title="Página anterior" aria-label="Página anterior" disabled={!result.previous} onClick={() => setPage(page - 1)}><ArrowLeft size={18} /></button><span>Página {page}</span><button type="button" className="icon-button" title="Página siguiente" aria-label="Página siguiente" disabled={!result.next} onClick={() => setPage(page + 1)}><ArrowRight size={18} /></button></div></div>
    </>}
  </section>;
}
