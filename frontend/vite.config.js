import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// Proxy solo de desarrollo: el navegador usa su propio origen para cookies y CSRF.
// strictPort evita arrancar inadvertidamente en un origen no autorizado por Django.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_');
  return {
    plugins: [react()],
    server: {
      port: 5173,
      strictPort: true,
      proxy: {
        '/api': { target: env.VITE_BACKEND_TARGET || 'http://127.0.0.1:8000', changeOrigin: false },
      },
    },
  };
});
