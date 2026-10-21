import { expect, test } from '@playwright/test';

test('la unidad de medida sigue la columna vertical del Word', async ({ page }, testInfo) => {
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: {
    id: 1, username: 'Prueba', first_name: 'Prueba', role: 'trabajador', role_label: 'Trabajador',
    department_name: 'Servicios Escolares',
  } }));
  await page.route('**/api/v1/alignments/', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/v1/annual-plans/example/', (route) => route.fulfill({ json: {
    id: 'example', owner: 1, year: 2026, version: 1, can_edit: true, can_evaluate: false,
    responsible_name: 'Prueba', department_text: 'Servicios Escolares', affiliation: 'Servicios Escolares',
    evaluation_achievements: [], evaluation_causes: '', next_year_decisions: '',
    actions: [{ id: 'action', number: 1, description: 'Actividad de prueba', unit: '3434444',
      planned_quantity: '1.00', pide: null, cacei: null, seaes: null, months: [], is_active: true }],
  } }));

  await page.goto('/pat/example');
  const unit = page.getByRole('textbox', { name: 'Unidad de medida' });
  await expect(unit).toHaveValue('3434444');
  const dimensions = await unit.evaluate((element) => {
    const { width, height } = element.getBoundingClientRect();
    return { width, height, tag: element.tagName, writingMode: getComputedStyle(element).writingMode };
  });
  expect(dimensions.tag).toBe('TEXTAREA');
  expect(dimensions.writingMode).toBe('vertical-rl');
  expect(dimensions.height).toBeGreaterThan(dimensions.width);
  const action = page.getByRole('row', { name: 'Acción 1' });
  await expect(action.locator('.quantity-stack > div').nth(1)).toHaveText('0');
  await expect(action.getByRole('cell', { name: '0%', exact: true })).toBeVisible();
  await expect(page.getByRole('columnheader', { name: 'Cumplimiento', exact: true })).toHaveCount(0);
  await expect(page.getByLabel('Ejercicio del PAT')).toHaveValue('2026');
  await expect(page.getByLabel('Ejercicio del PAT')).toHaveAttribute('readonly', '');
  await expect(page.getByText('El texto deberá hacer referencia a los logros o resultados alcanzados durante 2026.', { exact: false })).toBeVisible();
  await unit.screenshot({ path: testInfo.outputPath('pat-unidad-vertical.png') });
  await action.screenshot({ path: testInfo.outputPath('pat-accion-word.png') });
});
