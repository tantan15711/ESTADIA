import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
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
import { PenLine } from 'lucide-react';

/** Rutas de la SPA tras restaurar sesion; la autorizacion real siempre vive en Django. */
export default function App() {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="loading" role="status">Cargando sesión...</div>;
  if (!user) return <LoginPage />;
  const canCapture = canCaptureDocuments(user);
  return <Routes>
    <Route element={<AppLayout />}>
      <Route index element={canCapture ? <DashboardPage /> : <ControlPage />} />
      <Route path="seguimiento" element={canCapture ? <ControlPage /> : <Navigate to={{ pathname: '/', search: location.search }} replace />} />
      <Route path="pat" element={canCapture ? <PatListPage /> : <ControlPage kind="pat" />} />
      <Route path="pat/guardados" element={canCapture ? <PatListPage /> : <Navigate to="/pat?tab=documents" replace />} />
      <Route path="pat/nuevo" element={canCapture ? <PatEditorPage /> : <Navigate to="/" replace />} />
      <Route path="pat/:id" element={<PatEditorPage />} />
      <Route path="informe-trimestral" element={canCapture ? <QuarterlyReportListPage /> : <ControlPage kind="report" />} />
      <Route path="informe-trimestral/guardados" element={<Navigate to={canCapture ? '/informe-trimestral' : '/informe-trimestral?tab=documents'} replace />} />
      <Route path="informe-trimestral/nuevo" element={canCapture ? <QuarterlyReportPage /> : <Navigate to="/" replace />} />
      <Route path="informe-trimestral/entregas" element={<ControlPage kind="report" />} />
      <Route path="informe-trimestral/:id" element={<QuarterlyReportPage />} />
      <Route path="formatos/informe-trimestral/nuevo" element={<Navigate to="/informe-trimestral/nuevo" replace />} />
      <Route path="formatos" element={canCapture ? <FormsPage /> : <Navigate to="/" replace />} />
      <Route path="registros" element={<RecordsPage />} />
      <Route path="formatos/:code/nuevo" element={canCapture ? <RecordEditorPage /> : <Navigate to="/" replace />} />
      <Route path="registros/:id" element={<RecordEditorPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Route>
  </Routes>;
}
 
