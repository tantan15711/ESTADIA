import { test, expect } from '@playwright/test';

// Pruebas del contrato visual con fixtures SOLO en el navegador: no escribe en
// la BD local. Permisos/persistencia reales se prueban en oversight/tests.py.
function fixture() {
  const year = new Date().getFullYear();
  const admin = { id: 90, username: 'titular-prueba', role: 'superadmin', role_label: 'Superadministrador', is_superuser: true, department_name: 'Planeación' };
  const person = { id: 1, username: 'ana-prueba', first_name: 'Ana', last_name: 'Prueba', role: 'trabajador', role_label: 'Trabajador', department_name: 'Administración', report_submission_enabled: true, report_access_version: 1 };
  const entries = [{ id: 'feature-1', action: null, description: 'Resultado institucional de prueba', unit: 'Eventos', realized: '2.00', performed_on: `${year}-03-15`, explanation: 'Resultado de prueba visual', government_candidate: true }];
  const states = ['accepted', 'boss', 'correction', 'draft'];
  const obligations = states.map((state, i) => ({ id: i + 1, owner: 1, owner_name: 'Ana Prueba', department: 'Administración', supervisor_name: 'Jefe de prueba', label: `Informe Trimestral ${year} / T${i + 1}`, kind: 'report', year, quarter: i + 1, state, state_label: state, version: 2,
    submitted_at: i < 3 ? `${year}-09-20T14:30:00Z` : null, first_submitted_at: i < 3 ? `${year}-09-19T13:00:00Z` : null, late: i === 2, overdue: i === 2, deadline: `${year}-09-30T23:00:00Z`,
    can_edit: false, can_review: state === 'boss', can_submit: false, government_candidate: i === 0, entries: i === 0 ? entries : [], history: [],
    submissions: i < 3 ? [{ name: 'Ana Prueba', username: 'ana-prueba', at: `${year}-09-19T13:00:00Z`, version: 1 }, { name: 'Ana Prueba', username: 'ana-prueba', at: `${year}-09-20T14:30:00Z`, version: 2 }] : [],
  }));
  const government = [{ ...entries[0], obligation: 1, version: 2, entry_id: entries[0].id, owner: person.username, department: 'Administración', year, quarter: 1, state: 'accepted', state_label: 'Aceptado', submitted_at: obligations[0].submitted_at, decision: null, decision_note: '', can_decide: true }];
  return { admin, data: { obligations, people: [admin, person, { ...person, id: 2, username: 'sin-asignaciones', first_name: 'Beatriz' }], government,
    windows: [{ id: 1, kind: 'report', year, quarter: 1, label: `Informe ${year}` }], plans: [], action_metrics: [], extensions: [], blocked: false } };
}

async function mock(page) {
  const { admin, data } = fixture();
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: admin }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'fixture-only' } }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: data }));
  await page.goto('/');
  return data;
}

test('gráfica y tabla coinciden, filtros trimestrales y exportacion', async ({ page }, testInfo) => {
  await mock(page);
  await expect(page.getByRole('meter', { name: 'Enviados de Ana Prueba', exact: true })).toHaveAttribute('aria-valuenow', '75');
  await expect(page.getByRole('meter', { name: 'Aceptados de Ana Prueba', exact: true })).toHaveAttribute('aria-valuenow', '25');
  const cells = page.locator('.report-summary-table tbody tr').first().locator('td');
  await expect(cells.nth(1)).toHaveText('4');
  await expect(cells.nth(2)).toHaveText('3');
  await expect(cells.nth(8)).toHaveText('75%');
  // La barra no esta vacia y su ancho real equivale a la escala porcentual.
  const ratio = await page.getByRole('meter', { name: 'Enviados de Ana Prueba', exact: true }).evaluate((el) => el.firstElementChild.getBoundingClientRect().width / el.getBoundingClientRect().width);
  expect(ratio).toBeCloseTo(.75, 2);
  await page.screenshot({ path: testInfo.outputPath('cumplimiento.png'), fullPage: true });
  await page.getByRole('combobox', { name: 'Trimestre', exact: true }).selectOption('4');
  await expect(page.getByRole('meter', { name: 'Enviados de Ana Prueba', exact: true })).toHaveAttribute('aria-valuenow', '0');
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Exportar resumen', exact: true }).click();
  expect((await download).suggestedFilename()).toBe('cumplimiento-informes.csv');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('destacados separados, remitente y reenvíos visibles', async ({ page }, testInfo) => {
  await mock(page);
  await page.getByRole('tab', { name: 'Gobierno', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Resultado institucional de prueba' })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('destacados.png'), fullPage: true });
  await page.getByRole('combobox', { name: 'Dictamen', exact: true }).selectOption('unsuitable');
  await expect(page.getByRole('heading', { name: 'Resultado institucional de prueba' })).toHaveCount(0);
  await page.getByRole('tab', { name: 'Entregas', exact: true }).click();
  await page.getByRole('combobox', { name: 'Clasificación', exact: true }).selectOption('featured');
  await expect(page.locator('.records-table tbody tr')).toHaveCount(1);
  await expect(page.locator('.records-table thead')).toContainText('Último envío (CDMX)');
  await page.getByRole('button', { name: 'Consultar', exact: true }).click();
  await expect(page.getByText('Enviado por Ana Prueba', { exact: true })).toBeVisible();
  await expect(page.locator('.submission-timeline li')).toHaveCount(2);
  await expect(page.locator('.submission-timeline')).toContainText('Reenvío 1 / Ana Prueba (ana-prueba)');
  await page.screenshot({ path: testInfo.outputPath('acuse.png'), fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('interruptor individual guarda motivo y versión, luego permite rehabilitar', async ({ page }, testInfo) => {
  const data = await mock(page);
  const requests = [];
  await page.route('**/api/v1/control/report-access/1/', async (route) => {
    const body = route.request().postDataJSON();
    requests.push(body);
    const p = data.people.find((p) => p.id === 1);
    expect(body.version).toBe(p.report_access_version);
    p.report_submission_enabled = body.enabled;
    p.report_access_version += 1;
    p.report_access_reason = body.reason;
    p.report_access_changed_at = new Date().toISOString();
    await route.fulfill({ json: p });
  });
  await page.getByRole('tab', { name: 'Usuarios', exact: true }).click();
  const toggle = page.getByRole('checkbox', { name: 'Envíos habilitados para ana-prueba', exact: true });
  await expect(toggle).toBeChecked();
  await toggle.uncheck();
  await page.getByLabel('Motivo para ana-prueba', { exact: true }).fill('Pausa de prueba');
  await page.getByRole('button', { name: 'Guardar permiso de ana-prueba', exact: true }).click();
  await expect(page.getByText('Envíos actualmente deshabilitados', { exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('permiso-individual.png'), fullPage: true });
  await toggle.check();
  await page.getByLabel('Motivo para ana-prueba', { exact: true }).fill('Rehabilitacion de prueba');
  await page.getByRole('button', { name: 'Guardar permiso de ana-prueba', exact: true }).click();
  await expect(toggle).toBeChecked();
  await expect(page.getByRole('status')).toHaveText('Cambios guardados.');
  expect(requests).toEqual([{ version: 1, enabled: false, reason: 'Pausa de prueba' }, { version: 2, enabled: true, reason: 'Rehabilitacion de prueba' }]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('la entrega usa el jefe de la cuenta sin volver a seleccionarlo', async ({ page }, testInfo) => {
  const data = await mock(page);
  Object.assign(data.people[1], { department: 'area-fixture', immediate_supervisor: 20, immediate_supervisor_name: 'Director de prueba' });
  Object.assign(data.people[2], { department: 'area-fixture', immediate_supervisor: null });
  await page.reload();
  await page.getByRole('tab', { name: 'Calendario', exact: true }).click();
  const assignment = page.locator('form').filter({ has: page.getByRole('heading', { name: 'Asignar entrega' }) });
  await assignment.getByRole('combobox', { name: 'Periodo', exact: true }).selectOption('1');
  await assignment.getByRole('combobox', { name: 'Responsable', exact: true }).selectOption('2');
  await expect(assignment.getByRole('button', { name: 'Asignar', exact: true })).toBeDisabled();
  await assignment.getByRole('combobox', { name: 'Responsable', exact: true }).selectOption('1');
  const boss = assignment.getByLabel('Jefe inmediato predeterminado');
  await expect(boss).toHaveValue('Director de prueba');
  await expect(boss).toHaveAttribute('readonly', '');
  let payload;
  await page.route('**/api/v1/control/assign/', async (route) => {
    payload = route.request().postDataJSON();
    await route.fulfill({ status: 201, json: { id: 99 } });
  });
  await assignment.getByRole('button', { name: 'Asignar', exact: true }).click();
  await expect(page.getByRole('status')).toHaveText('Cambios guardados.');
  expect(payload).toEqual({ window: 1, owner: 1 });
  await page.screenshot({ path: testInfo.outputPath('jefe-predeterminado.png'), fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('el superadmin asigna un grupo desde Usuarios y ve el jefe actualizado', async ({ page }) => {
  const data = await mock(page);
  data.people.push({ id: 20, username: 'Secretaría Académica', first_name: 'Liz', last_name: 'Alvarado',
    role: 'director', role_label: 'Director', department: 'academica', department_name: 'Secretaría Académica' });
  Object.assign(data.people[1], { username: 'Servicios Escolares', first_name: 'Wendy', last_name: 'Marroquín',
    department: 'academica', department_name: 'Secretaría Académica', immediate_supervisor: null });
  await page.reload();
  const requests = [];
  await page.route('**/api/v1/control/supervisor-group/', (route) => {
    const body = route.request().postDataJSON();
    requests.push(body);
    data.people[1].immediate_supervisor = 20;
    data.people[1].immediate_supervisor_name = 'Secretaría Académica';
    return route.fulfill({ json: { director: 20, workers: [1], changed: 1 } });
  });
  await page.getByRole('tab', { name: 'Usuarios', exact: true }).click();
  await page.getByRole('combobox', { name: 'Director', exact: true }).selectOption('20');
  await page.getByRole('checkbox', { name: /Wendy Marroquín/ }).check();
  await page.getByRole('button', { name: 'Guardar grupo' }).click();
  await expect(page.getByRole('status')).toHaveText('Cambios guardados.');
  expect(requests).toEqual([{ director: 20, workers: [1], expected: { 1: null } }]);
  await expect(page.getByRole('checkbox', { name: /Wendy Marroquín/ })).toBeChecked();
});

test('el formulario trimestral abre la bandeja real de entregas', async ({ page }) => {
  await mock(page);
  await page.goto('/informe-trimestral');
  await page.getByRole('link', { name: 'Preparar envío institucional' }).click();
  await expect(page).toHaveURL(/\/informe-trimestral\/entregas$/);
  await expect(page.getByRole('heading', { name: 'Informe Trimestral', exact: true })).toBeVisible();
  await expect(page.getByRole('tab', { name: 'Entregas', exact: true })).toBeVisible();
});
