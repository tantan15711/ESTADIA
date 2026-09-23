import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, CalendarDays, ClipboardList, FileText, RefreshCw } from 'lucide-react';
import { formsApi, patApi, recordsApi } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import './dashboard.css';

/** Inicio de trabajo: accesos reales y borradores autorizados por Django.
 * No fabrica metricas ni estados de aprobacion. Cada fuente puede fallar de forma
 * independiente; las otras y los accesos conocidos siguen disponibles.
 */
export default function DashboardPage() {
  const { user } = useAuth();
  const [state, setState] = useState({ loading: true, forms: [], recent: [], errors: [] });
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let active = true;
    setState((s) => ({ ...s, loading: true }));
    Promise.allSettled([formsApi.list(), patApi.list(), recordsApi.list()]).then(([forms, plans, records]) => {
      if (!active) return;
      const recent = [
        ...(plans.status === 'fulfilled' ? plans.value.results.map((p) => ({ id: p.id, title: `PAT ${p.year}`, detail: p.responsible_name, date: p.updated_at, url: `/pat/${p.id}`, type: 'PAT' })) : []),
        ...(records.status === 'fulfilled' ? records.value.results.map((r) => ({ id: r.id, title: r.title, detail: `${r.year} / ${r.period}`, date: r.updated_at, url: `/registros/${r.id}`, type: 'Formato' })) : []),
      ].sort((a, b) => Date.parse(b.date) - Date.parse(a.date)).slice(0, 5);
      setState({ loading: false, recent, forms: forms.status === 'fulfilled' ? forms.value : [], errors: [forms, plans, records].filter((r) => r.status === 'rejected').map((r) => r.reason.message) });
    });
    return () => { active = false; };
  }, [retry]);
  return <>
    <section className="dashboard-heading"><div><p className="eyebrow">UNIVERSIDAD POLITECNICA DE TAPACHULA</p><h1>Hola, {user.first_name || user.username}</h1><p>{user.department_name || 'Sin departamento asignado'} <span className="dashboard-role">{user.role_label}</span></p></div><time dateTime={new Date().toISOString().slice(0, 10)}>{new Date().toLocaleDateString('es-MX', { day: 'numeric', month: 'long', year: 'numeric' })}</time></section>
    <section aria-labelledby="start-title"><h2 id="start-title" className="dashboard-section-title">Crear un documento</h2><div className="dashboard-forms">
      <Link to="/pat/nuevo" className="dashboard-form pat-choice" aria-label="Nuevo PAT"><ClipboardList size={28} /><span className="eyebrow">DP-RG.01 · ANUAL</span><h2>Programa Anual de Trabajo</h2><span className="dashboard-command">Crear PAT <ArrowUpRight size={20} /></span></Link>
      <Link to="/informe-trimestral" className="dashboard-form report-choice" aria-label="Abrir Informe Trimestral"><FileText size={28} /><span className="eyebrow">DP-RG.02 · TRIMESTRAL</span><h2>Informe Trimestral</h2><span className="dashboard-command">Abrir informe <ArrowUpRight size={20} /></span></Link>
    </div></section>
    <section className="dashboard-recent" aria-labelledby="recent-title"><div className="dashboard-section-heading"><h2 id="recent-title">Continuar un borrador</h2><button className="icon-button" title="Actualizar documentos" aria-label="Actualizar documentos" onClick={() => setRetry(retry + 1)} disabled={state.loading}><RefreshCw size={18} /></button></div>
      {state.errors.length > 0 && <p className="error" role="alert">{state.errors.join(' ')}</p>}
      {state.loading ? <p role="status">Cargando documentos...</p> : <>{state.recent.map((r) => <Link className="dashboard-recent-row" to={r.url} key={r.id}><FileText size={20} /><div><strong>{r.title}</strong><small>{r.detail}</small></div><span className="status">Borrador</span><time>{new Date(r.date).toLocaleDateString('es-MX')}</time><ArrowUpRight size={18} /></Link>)}{!state.recent.length && !state.errors.length && <p className="empty">Aun no tienes documentos guardados.</p>}</>}
    </section>
    {!!state.forms.filter((f) => f.code !== 'informe-trimestral').length && <section className="dashboard-other"><h2>Otros formatos</h2>{state.forms.filter((f) => f.code !== 'informe-trimestral').map((f) => <Link to={`/formatos/${f.code}/nuevo`} key={f.code}><CalendarDays size={19} />{f.name}<ArrowUpRight size={16} /></Link>)}</section>}
  </>;
}
