import { expect, test } from '@playwright/test';

test('Entregas reúne los PAT e informes asignados y permite filtrarlos', async ({ page }, testInfo) => {
  const year = new Date().getFullYear();
  const base = {
    owner: 1, owner_name: 'Ana Prueba', department: 'Servicios Escolares', year,
    state: 'draft', state_label: 'Borrador', can_edit: true, can_review: false,
    overdue: false, late: false, submitted_at: null, deadline: null,
    government_candidate: false,
  };
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: {
    id: 1, username: 'ana-prueba', role: 'trabajador', department_name: 'Servicios Escolares',
  } }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: {
    blocked: false, windows: [], people: [], plans: [], assignments: [], government: [],
    action_metrics: [], extensions: [], obligations: [
      { ...base, id: 1, kind: 'pat', quarter: 0, label: `PAT ${year}` },
      { ...base, id: 2, kind: 'report', quarter: 1, label: `Informe T1 ${year}` },
    ],
  } }));

  await page.goto('/seguimiento');
  await expect(page.getByRole('heading', { name: 'Mis entregas y revisiones' })).toBeVisible();
  const rows = page.locator('.records-table tbody tr');
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(0)).toContainText('PAT');
  await expect(rows.nth(1)).toContainText('Informe Trimestral');
  await expect(page.locator('.control-totals strong').first()).toHaveText('2');
  await page.screenshot({ path: testInfo.outputPath('entregas-ambos-formatos.png'), fullPage: true });

  await page.getByRole('combobox', { name: 'Tipo de entrega' }).selectOption('pat');
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText(`PAT ${year}`);
  await expect(page.getByRole('combobox', { name: 'Clasificación' })).toHaveCount(0);

  await page.getByRole('combobox', { name: 'Tipo de entrega' }).selectOption('report');
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText(`Informe T1 ${year}`);
  await page.getByRole('combobox', { name: 'Tipo de entrega' }).selectOption('all');
  await expect(rows).toHaveCount(2);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('el director ve su entrega en la tabla pero no la cuenta como esperada de su equipo', async ({ page }) => {
  const year = new Date().getFullYear();
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: {
    id: 20, username: 'director-prueba', role: 'director', department_name: 'Servicios Escolares',
  } }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: {
    blocked: false, windows: [], people: [], plans: [], assignments: [], government: [],
    action_metrics: [], extensions: [], obligations: [
      { id: 1, kind: 'pat', year, quarter: 0, owner: 10, owner_name: 'Trabajador', supervisor: 20,
        department: 'Biblioteca', label: `PAT ${year}`, state: 'draft', state_label: 'Borrador',
        can_edit: false, can_review: true, overdue: false, late: false },
      { id: 2, kind: 'pat', year, quarter: 0, owner: 20, owner_name: 'Director', supervisor: 30,
        department: 'Servicios Escolares', label: `PAT ${year}`, state: 'draft', state_label: 'Borrador',
        can_edit: true, can_review: false, overdue: false, late: false },
    ],
  } }));
  await page.goto('/seguimiento');
  await expect(page.getByRole('heading', { name: 'Equipo a cargo' })).toBeVisible();
  await expect(page.locator('.control-totals strong').first()).toHaveText('1');
  await expect(page.locator('.records-table tbody tr')).toHaveCount(2);
});
