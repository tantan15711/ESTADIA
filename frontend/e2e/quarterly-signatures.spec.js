import { expect, test } from '@playwright/test';

test('firmas estáticas y recepción pendiente no se editan', async ({ page }) => {
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: {
    id: 1, username: 'ana', first_name: 'Ana', last_name: 'Pérez', role: 'trabajador',
    immediate_supervisor_name: 'Luis Torres', department_name: 'Biblioteca', department_text: 'Servicios Escolares',
  } }));
  await page.route('**/api/v1/alignments/', (route) => route.fulfill({ json: [] }));
  await page.route(/\/api\/v1\/annual-plans\/\?.*/, (route) => route.fulfill({ json: { results: [], next: null } }));
  await page.goto('/informe-trimestral/nuevo');
  const prepared = page.getByLabel('Elaboró', { exact: true });
  const date = page.getByLabel('Tapachula, Chiapas, a', { exact: true });
  const boss = page.getByLabel('Vo.Bo.', { exact: true });
  await expect(prepared).toHaveValue('Ana Pérez');
  await expect(boss).toHaveValue('Luis Torres');
  await expect(date).toHaveValue(/\d{4}-\d{2}-\d{2}/);
  await expect(page.getByLabel('Área de trabajo:')).toHaveValue('Biblioteca');
  await expect(page.getByLabel('Área de trabajo:')).not.toBeEditable();
  await expect(page.getByLabel('Área/Departamento:')).toHaveValue('Servicios Escolares');
  const [year, month] = (await date.inputValue()).split('-');
  const monthName = new Intl.DateTimeFormat('es-MX', { month: 'long', timeZone: 'UTC' }).format(new Date(`${year}-${month}-01T12:00:00Z`));
  await expect(page.getByLabel('Mes y año:')).toHaveValue(`${monthName[0].toUpperCase()}${monthName.slice(1)} de ${year}`);
  await expect(page.getByLabel('Mes y año:')).not.toBeEditable();
  const quarter = Math.floor((Number((await date.inputValue()).slice(5, 7)) - 1) / 3) + 1;
  await expect(page.locator('input[name="quarter"]:checked')).toHaveValue(String(quarter));
  for (const radio of await page.locator('input[name="quarter"]').all()) await expect(radio).toBeDisabled();
  for (const field of [prepared, date, boss]) await expect(field).toHaveAttribute('readonly', '');
  const received = page.getByLabel('Fecha de recepción', { exact: true });
  await expect(received).toHaveValue('');
  await expect(received).toHaveAttribute('readonly', '');
  await expect(received).not.toBeEditable();
});
