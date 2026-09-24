import { useState } from 'react';
import { ArrowRight, Eye, EyeOff } from 'lucide-react';
import { useAuth } from '../../auth/AuthContext';
import { useNavigate } from 'react-router-dom';

/** Formulario de acceso real; AuthProvider conserva identidad y el cliente gestiona CSRF. */
export default function LoginPage() {
  const { login, error: initialError } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [visible, setVisible] = useState(false);
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('');
    const data = new FormData(event.currentTarget);
    try { await login({ username: data.get('username'), password: data.get('password') }); navigate('/', { replace: true }); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  return <main className="login-page">
    <div className="login-brand"><img src="/uptap-logo.png" alt="Universidad Politecnica de Tapachula" /><span>Universidad Politecnica de Tapachula</span></div>
    <section className="login-form">
      <p className="eyebrow">PLANEACION EDUCATIVA</p><h1>SGOE</h1><p className="muted">Acceso al sistema</p>
      <form onSubmit={submit}>
        <label>Usuario<input name="username" autoComplete="username" required maxLength={150} autoFocus /></label>
        <label>Contrasena<div className="password-field"><input name="password" type={visible ? 'text' : 'password'} autoComplete="current-password" required maxLength={1024} /><button type="button" className="icon-button" onClick={() => setVisible(!visible)} aria-label={visible ? 'Ocultar contrasena' : 'Mostrar contrasena'} title={visible ? 'Ocultar contrasena' : 'Mostrar contrasena'}>{visible ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></label>
        {(error || initialError) && <p role="alert" className="error">{error || initialError}</p>}
        <button className="primary login-submit" disabled={busy}>{busy ? 'Ingresando...' : 'Ingresar'}<ArrowRight size={18} /></button>
      </form>
    </section>
    <p className="login-footer">Sistema de Gestion para Organizaciones Educativas</p>
  </main>;
}
