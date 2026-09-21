import { defineConfig } from '@playwright/test';

// Requiere servidores ya activos: esta configuracion no los inicia ni crea cuentas.
// Un worker limita escrituras concurrentes con la misma cuenta/base de desarrollo.
export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  use: { baseURL: process.env.E2E_BASE_URL || 'http://127.0.0.1:5173', trace: 'retain-on-failure' },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1440, height: 1000 } } },
    { name: 'mobile', use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
});
