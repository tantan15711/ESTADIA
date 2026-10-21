import { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { FileText, FolderOpen, LogOut, LayoutDashboard } from 'lucide-react';
import { useAuth } from '../auth/AuthContext';
import { canCaptureDocuments } from '../auth/permissions';

/** Encabezado, navegacion y Outlet compartidos por las paginas autenticadas. */
export default function AppLayout() {
  const { user, logout, hasUnsavedChanges } = useAuth();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const canCapture = canCaptureDocuments(user);
  async function signOut() {
    // Consultar el estado del editor antes de invalidar la sesion del servidor.
    if (hasUnsavedChanges && !window.confirm('Hay cambios sin guardar. ¿Cerrar sesión?')) return;
    setBusy(true);
    try { await logout(); navigate('/'); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  return <div className="app-shell">
    <header className="topbar">
      <NavLink className="brand" to="/" aria-label="SGOE inicio"><img src="/uptap-logo.png" alt="Universidad Politécnica de Tapachula" /><span>SGOE<small>Planeación Educativa</small></span></NavLink>
      <div className="account"><span>{user.first_name || user.username}<small>{user.role_label}</small></span><button className="icon-button" onClick={signOut} disabled={busy} aria-label="Cerrar sesión" title="Cerrar sesión"><LogOut size={19} /></button></div>
    </header>
    <nav className="main-nav" aria-label="Navegación principal">
      <NavLink end to="/"><LayoutDashboard size={18} />Inicio</NavLink>
      <NavLink to="/pat"><FileText size={18} />PAT</NavLink>
      <NavLink to={canCapture ? '/informe-trimestral' : '/informe-trimestral/entregas'}><FileText size={18} />Informe Trimestral</NavLink>
      <NavLink to="/seguimiento"><LayoutDashboard size={18} />{user.is_superuser || user.planning_access ? 'Planeación' : 'Entregas'}</NavLink>
      <NavLink to="/registros"><FolderOpen size={18} />Mis documentos</NavLink>
      <span className="department" title="Área de adscripción">{user.department_name || 'Sin área asignada'}</span>
    </nav>
    <main>{error && <p className="error" role="alert">{error}</p>}<Outlet /></main>
    <footer className="app-footer">Universidad Politécnica de Tapachula<span>SGOE · Desarrollo</span></footer>
  </div>;
}
