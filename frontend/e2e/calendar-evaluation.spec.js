import { expect, test } from '@playwright/test';

test('la evaluación del PAT se configura como formato independiente', async ({ page }) => {
  const admin = { id: 90, username: 'titular-prueba', role: 'superadmin', is_superuser: true };
  const data = { blocked: false, windows: [], obligations: [],
    people: [{ id: 12, username: 'trabajador', first_name: 'Persona', last_name: 'Prueba',
      department_name: 'Área prueba', immediate_supervisor_name: 'Jefe', role: 'trabajador',
      role_label: 'Trabajador', can_assign: true, is_superuser: false }], plans: [],
    assignments: [], evaluation_assignments: [], extensions: [], government: [], action_metrics: [] };
  let saved, assigned;
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: admin }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'fixture-only' } }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: data }));
  await page.route('**/api/v1/control/windows/', (route) => {
    saved = route.request().postDataJSON();
    data.windows = [{ id: 1, version: 1, label: `Evaluación del PAT ${saved.year}`,
      ...saved, evaluation_date: null }];
    return route.fulfill({ json: data.windows[0] });
  });
  await page.route('**/api/v1/control/assign-bulk/', (route) => {
    assigned = route.request().postDataJSON();
    data.evaluation_assignments.push({ window_id: 1, owner_id: 12 });
    return route.fulfill({ json: { created: 1, already_assigned: 0, window: data.windows[0] } });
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
  await page.getByRole('combobox', { name: 'Periodo' }).selectOption('1');
  await page.getByRole('checkbox', { name: /Persona Prueba/ }).check();
  await page.getByRole('button', { name: 'Habilitar evaluación del PAT (1)' }).click();
  await expect(page.getByText('Evaluación habilitada')).toBeVisible();
  expect(assigned).toEqual({ window: 1, version: 1, owners: [12] });
});
