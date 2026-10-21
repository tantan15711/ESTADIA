import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './auth/AuthContext';
import { canCaptureDocuments } from './auth/permissions';
import AppLayout from './components/AppLayout';
// Las pantallas se agrupan por modulo en features; pages/ ya no existe.
import LoginPage from './features/otros/LoginPage';
import FormsPage from './features/otros/FormsPage';
import RecordsPage from './features/otros/RecordsPage';
import RecordEditorPage from './features/otros/RecordEditorPage';
import PatListPage from './features/pat/PatListPage';
import PatEditorPage from './features/pat/PatEditorPage';
import DashboardPage from './features/otros/DashboardPage';
import QuarterlyReportPage from './features/informe-trimestral/QuarterlyReportPage';
import QuarterlyReportListPage from './features/informe-trimestral/QuarterlyReportListPage';
import ControlPage from './features/seguimiento/ControlPage';

/** Rutas de la SPA tras restaurar sesion; la autorizacion real siempre vive en Django. */
export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <div className="loading" role="status">Cargando sesión...</div>;
  if (!user) return <LoginPage />;
  const canCapture = canCaptureDocuments(user);
  return <Routes>
    <Route element={<AppLayout />}>
      <Route index element={user.is_superuser || user.role === 'jefe_superior' || (user.role === 'auxiliar' && user.planning_access) ? <ControlPage /> : <DashboardPage />} />
      <Route path="seguimiento" element={<ControlPage />} />
      <Route path="pat" element={<PatListPage />} />
      <Route path="pat/nuevo" element={canCapture ? <PatEditorPage /> : <Navigate to="/seguimiento" replace />} />
      <Route path="pat/:id" element={<PatEditorPage />} />
      <Route path="informe-trimestral" element={canCapture ? <QuarterlyReportPage /> : <Navigate to="/informe-trimestral/entregas" replace />} />
      <Route path="informe-trimestral/guardados" element={<QuarterlyReportListPage />} />
      <Route path="informe-trimestral/entregas" element={<ControlPage kind="report" />} />
      <Route path="informe-trimestral/:id" element={<QuarterlyReportPage />} />
      <Route path="formatos/informe-trimestral/nuevo" element={<Navigate to="/informe-trimestral" replace />} />
      <Route path="formatos" element={canCapture ? <FormsPage /> : <Navigate to="/seguimiento" replace />} />
      <Route path="registros" element={<RecordsPage />} />
      <Route path="formatos/:code/nuevo" element={canCapture ? <RecordEditorPage /> : <Navigate to="/seguimiento" replace />} />
      <Route path="registros/:id" element={<RecordEditorPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Route>
  </Routes>;
}
