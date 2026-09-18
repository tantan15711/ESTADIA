import { createContext, useContext, useEffect, useState } from 'react';
import { authApi } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
  useEffect(() => {
    let active = true;
    authApi.me().then((data) => { if (active) setUser(data); }).catch((error) => {
      if (active && ![401, 403].includes(error.status)) setError(error.message);
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  const login = async (credentials) => {
    const result = await authApi.login(credentials);
    setUser(result.user); setError('');
  };
  const logout = async () => { await authApi.logout(); setUser(null); };
  return <AuthContext.Provider value={{ user, loading, error, login, logout, hasUnsavedChanges, setHasUnsavedChanges }}>{children}</AuthContext.Provider>;
}

export function useAuth() { return useContext(AuthContext); }
