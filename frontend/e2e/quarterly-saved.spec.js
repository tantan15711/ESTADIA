import { expect, test } from '@playwright/test';

const id = '11111111-1111-4111-8111-111111111111';

async function mockReports(page, canEdit = true) {
  const user = { id: 1, username: 'Planeación', role: 'auxiliar', department_name: 'Planeación', planning_access: true };
  let report = {
    id, form: 'informe-trimestral', title: 'Informe de Servicios Escolares',
    owner_name: 'Servicios Escolares', department_name: 'Secretaría Académica',
    year: 2026, period: 2, version: 3, status: 'draft', can_edit: canEdit,
    updated_at: '2026-10-07T12:00:00Z',
    data: { area_trabajo: 'Servicios Escolares', descripcion_actividades: 'Atención a estudiantes', observaciones: 'Nota previa' },
  };
  const writes = [];
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: user }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'test-only' } }));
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

test('los informes guardados se listan, recuperan y actualizan sin perder datos previos', async ({ page }) => {
  const writes = await mockReports(page);
  await page.goto('/informe-trimestral/guardados');
  await expect(page.getByRole('heading', { name: 'Informes guardados' })).toBeVisible();
  await page.getByRole('link', { name: 'Informe de Servicios Escolares' }).click();
  await expect(page).toHaveURL(new RegExp(`/informe-trimestral/${id}$`));
  await expect(page.getByLabel('Área', { exact: true })).toHaveValue('Servicios Escolares');
  await expect(page.getByLabel('Actividades realizadas')).toHaveValue('Atención a estudiantes');
  await page.reload();
  await expect(page.getByLabel('Actividades realizadas')).toHaveValue('Atención a estudiantes');
  await page.getByLabel('Actividades realizadas').fill('Atención y seguimiento');
  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Guardar borrador' }).click();
  await expect.poll(() => writes.length).toBe(1);
  expect(writes[0].version).toBe(3);
  expect(writes[0].data).toEqual({
    area_trabajo: 'Servicios Escolares',
    descripcion_actividades: 'Atención y seguimiento',
    observaciones: 'Nota previa',
  });
});

test('un informe ajeno autorizado puede consultarse sin editarlo', async ({ page }) => {
  await mockReports(page, false);
  await page.goto(`/informe-trimestral/${id}`);
  await expect(page.getByText('Solo lectura')).toBeVisible();
  await expect(page.getByLabel('Área', { exact: true })).toHaveValue('Servicios Escolares');
  await expect(page.getByLabel('Área', { exact: true })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Guardar borrador' })).toBeDisabled();
});
