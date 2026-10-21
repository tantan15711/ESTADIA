import { test, expect } from '@playwright/test';

// Fixtures de interfaz aisladas: no crean cuentas ni entregas en la base local.
// La persistencia, el flujo y los permisos se prueban en planning/test_submission.py.
async function editor(page, { status = 200, owner = 1, fresh = false } = {}) {
  const user = { id: 1, username: 'Trabajador prueba', role: 'trabajador', department_name: 'Área de prueba' };
  let plan = { id: '11111111-1111-4111-8111-111111111111', owner, year: 2026, version: 3,
    responsible_name: 'Trabajador prueba', department_name: 'Área de prueba', affiliation: '',
    responsible_position: '', supervisor_name: '', supervisor_position: '', planning_director_name: '',
    evaluation_achievements: [], evaluation_causes: '', next_year_decisions: '', actions: [],
    can_edit: true, workflow_state: 'Borrador' };
  const sends = [];
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: user }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'test-only' } }));
  await page.route('**/api/v1/alignments/', (route) => route.fulfill({ json: [] }));
  await page.route(`**/api/v1/annual-plans/${plan.id}/`, (route) => {
    if (route.request().method() === 'PATCH') plan = { ...plan, ...route.request().postDataJSON(), version: plan.version + 1 };
    return route.fulfill({ json: plan });
  });
  await page.route('**/api/v1/annual-plans/*/submit/', async (route) => {
    sends.push(route.request().postDataJSON());
    // Dar tiempo a un segundo clic: debe seguir existiendo una sola petición.
    await new Promise((resolve) => setTimeout(resolve, 100));
    if (status === 200) {
      plan = { ...plan, can_edit: false, workflow_state: 'Revisión del jefe' };
      await route.fulfill({ json: plan });
    } else {
      await route.fulfill({ status, json: { detail: status === 409 ? 'Otra sesión modificó el PAT.' : 'Planeación debe asignarte una entrega de PAT y un jefe inmediato.' } });
    }
  });
  await page.goto(fresh ? '/pat/nuevo' : `/pat/${plan.id}`);
  await expect(page.getByRole('heading', { name: 'Programa Anual de Trabajo', exact: true })).toBeVisible();
  return sends;
}

test('envío confirmado junto a Guardar PAT y bloqueo posterior', async ({ page }, testInfo) => {
  const sends = await editor(page);
  const button = page.getByRole('button', { name: 'Enviar al jefe inmediato', exact: true });
  await expect(button).toBeEnabled();
  await expect(page.locator('.pat-save button').nth(0)).toHaveText('Guardar PAT');
  await expect(page.locator('.pat-save button').nth(1)).toHaveText('Enviar al jefe inmediato');
  await button.scrollIntoViewIfNeeded();
  await page.screenshot({ path: testInfo.outputPath('pat-envio.png'), fullPage: true });
  await page.locator('.pat-save').screenshot({ path: testInfo.outputPath('botones-envio.png') });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  page.once('dialog', (dialog) => dialog.dismiss());
  await button.click();
  expect(sends).toHaveLength(0);
  page.once('dialog', (dialog) => dialog.accept());
  await button.click();
  await expect(page.getByText('PAT enviado al jefe inmediato.', { exact: true })).toBeVisible();
  await expect(page.getByText('Revisión del jefe', { exact: true })).toBeVisible();
  await expect(page.getByLabel('Responsable', { exact: true })).toBeDisabled();
  await expect(button).toHaveCount(0);
  expect(sends).toEqual([{ version: 3 }]);
});

test('requiere guardar cambios y envía la nueva versión', async ({ page }) => {
  const sends = await editor(page);
  await expect(page.getByLabel('Responsable', { exact: true })).toHaveAttribute('readonly', '');
  await expect(page.getByLabel('Ejercicio del PAT')).toHaveAttribute('readonly', '');
  await expect(page.locator('#pat-affiliation')).toHaveAttribute('readonly', '');
  await page.getByRole('button', { name: 'Agregar acción' }).click();
  await page.getByLabel('Acción', { exact: true }).fill('Actividad nueva');
  const button = page.getByRole('button', { name: 'Enviar al jefe inmediato', exact: true });
  await expect(button).toBeDisabled();
  await page.getByRole('button', { name: 'Guardar PAT', exact: true }).click();
  await expect(page.getByText('Guardado', { exact: true })).toBeVisible();
  await expect(button).toBeEnabled();
  page.once('dialog', (dialog) => dialog.accept());
  await button.click();
  await expect(page.getByText('PAT enviado al jefe inmediato.', { exact: true })).toBeVisible();
  expect(sends).toEqual([{ version: 4 }]);
});

for (const status of [400, 409]) {
  test(`error ${status} conserva la captura y no simula éxito`, async ({ page }) => {
    const sends = await editor(page, { status });
    page.once('dialog', (dialog) => dialog.accept());
    await page.getByRole('button', { name: 'Enviar al jefe inmediato', exact: true }).click();
    await expect(page.getByRole('alert')).toBeVisible();
    await expect(page.getByLabel('Responsable', { exact: true })).toHaveValue('Trabajador prueba');
    await expect(page.getByText('PAT enviado al jefe inmediato.', { exact: true })).toHaveCount(0);
    expect(sends).toHaveLength(1);
    if (status === 409) await expect(page.getByRole('button', { name: 'Enviar al jefe inmediato', exact: true })).toBeDisabled();
  });
}

test('PAT nuevo no se envía y un PAT ajeno no muestra el botón', async ({ page }) => {
  await editor(page, { fresh: true });
  const currentYear = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Mexico_City', year: 'numeric' }).format(new Date());
  await expect(page.getByLabel('Ejercicio del PAT')).toHaveValue(currentYear);
  await expect(page.getByLabel('Ejercicio del PAT')).toHaveAttribute('readonly', '');
  await expect(page.getByRole('button', { name: 'Enviar al jefe inmediato', exact: true })).toBeDisabled();
  await page.unrouteAll({ behavior: 'wait' });
  await editor(page, { owner: 2 });
  await expect(page.getByRole('button', { name: 'Enviar al jefe inmediato', exact: true })).toHaveCount(0);
});
