import { expect, test } from '@playwright/test';

const id = '11111111-1111-4111-8111-111111111111';
const planId = '22222222-2222-4222-8222-222222222222';
const actionId = '33333333-3333-4333-8333-333333333333';
const entryId = '44444444-4444-4444-8444-444444444444';

async function mockReports(page, canEdit = true) {
  const user = { id: 1, username: 'Servicios Escolares', role: 'trabajador', department_name: 'Secretaría Académica' };
  let report = {
    id, form: 'informe-trimestral', title: 'Informe de Servicios Escolares',
    owner_name: 'Servicios Escolares', department_name: 'Secretaría Académica',
    year: 2026, period: 2, version: 3, status: 'draft', can_edit: canEdit,
    updated_at: '2026-10-07T12:00:00Z',
    data: { area_trabajo: 'Servicios Escolares', work_area: 'Servicios Escolares', pat_plan_id: planId,
      descripcion_actividades: 'Atención a estudiantes', observaciones: 'Nota previa', actions: [{
        entry_id: entryId, in_pat: 'si', pat_action_id: actionId, pat_action: 'Atención escolar',
        number: '1', unit: 'Eventos', planned: '2', done: '1', done_date: '2026-05-10',
        description: 'Atención a estudiantes', highlight: 'no',
      }] },
  };
  const writes = [];
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: user }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'test-only' } }));
  await page.route('**/api/v1/alignments/', (route) => route.fulfill({ json: [] }));
  await page.route(/\/api\/v1\/annual-plans\/\?.*/, (route) => route.fulfill({ json: { results: [
    { id: planId, owner: 1, year: 2026, responsible_name: 'Servicios Escolares' },
  ], next: null } }));
  await page.route(/\/api\/v1\/records\/\?.*/, (route) => {
    const params = new URL(route.request().url()).searchParams;
    expect(params.get('form')).toBe('informe-trimestral');
    return route.fulfill({ json: { results: [report], count: 1, next: null, previous: null } });
  });
  await page.route(`**/api/v1/records/${id}/`, (route) => {
    if (route.request().method() === 'PATCH') {
      const body = route.request().postDataJSON();
      writes.push(body);
      report = { ...report, ...body, version: report.version + 1 };
    }
    return route.fulfill({ json: report });
  });
  await page.route('**/api/v1/forms/', (route) => route.fulfill({ json: [{ code: 'informe-trimestral', name: 'Informe Trimestral' }] }));
  return writes;
}

test('los informes guardados se listan, recuperan y actualizan sin perder datos previos', async ({ page }, testInfo) => {
  const writes = await mockReports(page);
  await page.goto('/informe-trimestral/guardados');
  await expect(page).toHaveURL(/\/informe-trimestral$/);
  await expect(page.getByRole('heading', { name: 'Informes trimestrales' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Nuevo informe' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.screenshot({ path: testInfo.outputPath('informes-listado.png'), fullPage: true });
  await page.getByRole('link', { name: 'Informe de Servicios Escolares' }).click();
  await expect(page).toHaveURL(new RegExp(`/informe-trimestral/${id}$`));
  await expect(page.locator('#inf-year')).toHaveValue('2026');
  await expect(page.locator('#inf-year')).toHaveAttribute('readonly', '');
  await expect(page.getByLabel('Área de trabajo:')).toHaveValue('Servicios Escolares');
  await expect(page.getByLabel('Descripción de actividades desarrolladas')).toHaveValue('Atención a estudiantes');
  await page.reload();
  await expect(page.getByLabel('Descripción de actividades desarrolladas')).toHaveValue('Atención a estudiantes');
  await page.getByLabel('Descripción de actividades desarrolladas').fill('Atención y seguimiento');
  await page.getByRole('button', { name: 'Guardar informe' }).click();
  await expect.poll(() => writes.length).toBe(1);
  expect(writes[0].version).toBe(3);
  expect(writes[0].data.observaciones).toBe('Nota previa');
  expect(writes[0].data.descripcion_actividades).toBe('Atención y seguimiento');
  expect(writes[0].data.actions[0].entry_id).toBe(entryId);
});

test('un informe ajeno autorizado puede consultarse sin editarlo', async ({ page }) => {
  await mockReports(page, false);
  await page.goto(`/informe-trimestral/${id}`);
  await expect(page.getByText('Solo lectura')).toBeVisible();
  await expect(page.getByLabel('Área de trabajo:')).toHaveValue('Servicios Escolares');
  await expect(page.getByLabel('Área de trabajo:')).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Guardar informe' })).toHaveCount(0);
});

test('informe nuevo muestra el año institucional sin permitir cambios', async ({ page }) => {
  await mockReports(page);
  await page.goto('/informe-trimestral');
  await expect(page.getByRole('heading', { name: 'Informes trimestrales' })).toBeVisible();
  await page.getByRole('link', { name: 'Nuevo informe' }).click();
  await expect(page).toHaveURL(/\/informe-trimestral\/nuevo$/);
  const currentYear = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Mexico_City', year: 'numeric' }).format(new Date());
  await expect(page.locator('#inf-year')).toHaveValue(currentYear);
  await expect(page.locator('#inf-year')).toHaveAttribute('readonly', '');
});
