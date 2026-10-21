import { test, expect } from '@playwright/test';

const senior = {
  id: 99, username: 'Jefe de prueba', first_name: 'Jefe', role: 'jefe_superior',
  role_label: 'Jefe superior', is_superuser: false, planning_access: false,
  department_name: 'Secretaría Administrativa',
};

test('el jefe superior llega a revisiones y no puede abrir capturas', async ({ page }) => {
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: senior }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: {
    obligations: [], windows: [], people: [], plans: [], extensions: [], assignments: [],
    government: [], action_metrics: [], blocked: false,
  } }));
  await page.route('**/api/v1/annual-plans/**', (route) => route.fulfill({ json: {
    count: 0, results: [], next: null, previous: null,
  } }));

  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Mis entregas y revisiones' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Nuevo PAT' })).toHaveCount(0);
  await page.goto('/pat');
  await expect(page.getByRole('heading', { name: 'Programas anuales de trabajo' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Nuevo PAT' })).toHaveCount(0);

  await page.goto('/pat/nuevo');
  await expect(page).toHaveURL(/\/seguimiento$/);
  await expect(page.getByRole('heading', { name: 'Mis entregas y revisiones' })).toBeVisible();
  await page.goto('/informe-trimestral');
  await expect(page).toHaveURL(/\/informe-trimestral\/entregas$/);
  await expect(page.getByRole('button', { name: 'Guardar informe' })).toHaveCount(0);
  await page.goto('/formatos');
  await expect(page).toHaveURL(/\/seguimiento$/);
});
