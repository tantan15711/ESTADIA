import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './auth/AuthContext';
import AppLayout from './components/AppLayout';
import LoginPage from './pages/LoginPage';
import FormsPage from './pages/FormsPage';
import RecordsPage from './pages/RecordsPage';
import RecordEditorPage from './pages/RecordEditorPage';
import PatListPage from './pages/PatListPage';
import PatEditorPage from './pages/PatEditorPage';
import DashboardPage from './pages/DashboardPage';
import QuarterlyReportPage from './pages/QuarterlyReportPage';

/** Rutas de la SPA tras restaurar sesion; la autorizacion real siempre vive en Django. */
export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <div className="loading" role="status">Cargando sesion...</div>;
  if (!user) return <LoginPage />;
  return <Routes>
    <Route element={<AppLayout />}>
      <Route index element={<DashboardPage />} />
      <Route path="pat" element={<PatListPage />} />
      <Route path="pat/nuevo" element={<PatEditorPage />} />
      <Route path="pat/:id" element={<PatEditorPage />} />
      <Route path="informe-trimestral" element={<QuarterlyReportPage />} />
      <Route path="formatos/informe-trimestral/nuevo" element={<Navigate to="/informe-trimestral" replace />} />
      <Route path="formatos" element={<FormsPage />} />
      <Route path="registros" element={<RecordsPage />} />
      <Route path="formatos/:code/nuevo" element={<RecordEditorPage />} />
      <Route path="registros/:id" element={<RecordEditorPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Route>
  </Routes>;
}
