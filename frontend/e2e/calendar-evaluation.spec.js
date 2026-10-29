import { expect, test } from '@playwright/test';

test('la evaluación del PAT se configura como formato independiente', async ({ page }) => {
  const admin = { id: 90, username: 'titular-prueba', role: 'superadmin', is_superuser: true };
  const data = { blocked: false, windows: [], obligations: [], people: [], plans: [],
    assignments: [], extensions: [], government: [], action_metrics: [] };
  let saved;
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: admin }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'fixture-only' } }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: data }));
  await page.route('**/api/v1/control/windows/', (route) => {
    saved = route.request().postDataJSON();
    return route.fulfill({ json: { id: 1, ...saved, evaluation_date: null } });
  });
  await page.goto('/');
  await page.getByRole('tab', { name: 'Calendario', exact: true }).click();
  const format = page.getByRole('combobox', { name: 'Formato' });
  await expect(page.getByLabel('Fecha de evaluación del PAT', { exact: true })).toHaveCount(0);
  await format.selectOption('evaluation');
  await expect(format).toHaveValue('evaluation');
  await expect(page.getByLabel('Fecha límite para guardar la evaluación')).toBeVisible();
  const year = new Date().getFullYear();
  await page.getByLabel('Apertura', { exact: true }).fill(`${year}-02-01T09:00`);
  await page.getByLabel('Fecha límite para guardar la evaluación').fill(`${year}-02-02T09:00`);
  await page.getByRole('button', { name: 'Guardar periodo' }).click();
  await expect(page.getByText('Cambios guardados.')).toBeVisible();
  expect(saved).not.toHaveProperty('evaluation_date');
  expect(saved.kind).toBe('evaluation');
  expect(saved.quarter).toBe(0);
});
