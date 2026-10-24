import { test, expect } from '@playwright/test';

// Pruebas del contrato visual con fixtures SOLO en el navegador: no escribe en
// la BD local. Permisos/persistencia reales se prueban en oversight/tests.py.
function fixture() {
  const year = new Date().getFullYear();
  const admin = { id: 90, username: 'titular-prueba', role: 'superadmin', role_label: 'Titular de Planeación', is_superuser: true, department_name: 'Planeación' };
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

test('las aceptaciones identifican al auxiliar y al titular de Planeación', async ({ page }) => {
  const data = await mock(page);
  data.obligations[0].approved_by_role = 'Auxiliar de Planeación';
  data.obligations[1].state = 'accepted';
  data.obligations[1].state_label = 'Aceptado';
  data.obligations[1].approved_by_role = 'Titular de Planeación';
  await page.reload();
  await page.getByRole('tab', { name: 'Entregas', exact: true }).click();
  await expect(page.getByText('Aceptado por Auxiliar de Planeación', { exact: true })).toBeVisible();
  await expect(page.getByText('Aceptado por Titular de Planeación', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Consultar', exact: true }).first().click();
  await expect(page.getByText('Aceptado por Auxiliar de Planeación', { exact: true })).toHaveCount(2);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('gráfica y tabla coinciden, filtros trimestrales y exportacion', async ({ page }, testInfo) => {
  await mock(page);
  await expect(page.getByRole('meter', { name: 'Enviados de Ana Prueba', exact: true })).toHaveAttribute('aria-valuenow', '75');
  await expect(page.getByRole('meter', { name: 'Aceptados de Ana Prueba', exact: true })).toHaveAttribute('aria-valuenow', '25');
  const cells = page.locator('.report-summary-table tbody tr').first().locator('td');
  await expect(cells.nth(1)).toHaveText('4');
  await expect(cells.nth(2)).toHaveText('0');
  await expect(cells.nth(3)).toHaveText('3');
  await expect(cells.nth(9)).toHaveText('75%');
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

test('Planeación dictamina el cumplimiento anual sin inferirlo del porcentaje', async ({ page }, testInfo) => {
  const data = await mock(page);
  const action = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
  data.action_metrics.push({ action, owner: 'ana-prueba', department: 'Administración', year: new Date().getFullYear(),
    description: 'Atención institucional', unit: 'Eventos', planned: '10', realized: '10', percentage: 100,
    assessment: null, can_assess: true });
  await page.route(`**/api/v1/control/action-assessments/${action}/`, (route) => {
    const body = route.request().postDataJSON();
    expect(body).toEqual({ version: 0, fulfilled: false, reason: 'La evidencia no acredita la meta' });
    data.action_metrics[0].assessment = { version: 1, fulfilled: false, reason: body.reason,
      actor: 'titular-prueba', updated_at: new Date().toISOString(), stale: false };
    return route.fulfill({ json: { action, ...data.action_metrics[0].assessment } });
  });
  await page.reload();
  await expect(page.getByText('0 de 1')).toBeVisible();
  await page.getByRole('button', { name: 'Dictaminar' }).click();
  await page.getByRole('combobox', { name: '¿Se cumplió la acción?' }).selectOption('false');
  await page.getByRole('textbox', { name: 'Fundamento' }).fill('La evidencia no acredita la meta');
  await page.getByRole('button', { name: 'Guardar dictamen' }).click();
  await expect(page.getByRole('status')).toHaveText('Cambios guardados.');
  await expect(page.getByRole('cell', { name: /No cumplida/ })).toBeVisible();
  await expect(page.getByText('0 de 1')).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('dictamen-anual.png'), fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('cumplimiento anual filtra rol y persona, también en el resumen', async ({ page }, testInfo) => {
  const data = await mock(page);
  const year = new Date().getFullYear();
  data.people.push({ id: 3, username: 'director-prueba', first_name: 'Luis', last_name: 'Director', role: 'director' });
  data.action_metrics.push(
    { action: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', owner_id: 1, owner_role: 'trabajador', owner: 'ana-prueba', owner_name: 'Ana Prueba', department: 'Administración', year, description: 'Acción de Ana 1', unit: 'Eventos', planned: '2', realized: '2', percentage: 100, assessment: { fulfilled: true, stale: false, reason: 'Cumplida', actor: 'titular', updated_at: new Date().toISOString() } },
    { action: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', owner_id: 1, owner_role: 'trabajador', owner: 'ana-prueba', owner_name: 'Ana Prueba', department: 'Administración', year, description: 'Acción de Ana 2', unit: 'Eventos', planned: '2', realized: '0', percentage: 0, assessment: null },
    { action: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc', owner_id: 2, owner_role: 'trabajador', owner: 'bea-prueba', owner_name: 'Beatriz Prueba', department: 'Biblioteca', year, description: 'Acción de Beatriz', unit: 'Eventos', planned: '1', realized: '0', percentage: 0, assessment: null },
    { action: 'dddddddd-dddd-4ddd-8ddd-dddddddddddd', owner: 'director-prueba', department: 'Vinculación', year, description: 'Acción del director', unit: 'Eventos', planned: '1', realized: '0', percentage: 0, assessment: null },
  );
  await page.reload();
  const section = page.locator('[aria-labelledby="annual-actions-title"]');
  await expect(section).toContainText('1 de 4');
  await section.getByRole('combobox', { name: 'Perfil a mostrar' }).selectOption('trabajador');
  await expect(section).toContainText('1 de 3');
  await expect(section.getByRole('row')).toHaveCount(4);
  const person = section.getByRole('combobox', { name: 'Selecciona trabajador' });
  await expect(person.getByRole('option')).toHaveCount(3);
  await person.selectOption('1');
  await expect(section).toContainText('1 de 2');
  await expect(section.getByRole('row')).toHaveCount(3);
  await section.getByRole('button', { name: 'Revisar' }).click();
  await expect(section.getByRole('heading', { name: /Dictamen:/ })).toBeVisible();
  await section.getByRole('combobox', { name: 'Perfil a mostrar' }).selectOption('director');
  await expect(section.getByRole('heading', { name: /Dictamen:/ })).toHaveCount(0);
  await expect(section).toContainText('0 de 1');
  await expect(section.getByRole('row')).toHaveCount(2);
  await expect(section.getByRole('combobox', { name: 'Selecciona director' }).getByRole('option')).toHaveCount(2);
  await expect(section.getByRole('option', { name: 'Luis Director (director-prueba)' })).toBeAttached();
  await expect(section.getByText('Acción de Ana 1')).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await section.screenshot({ path: testInfo.outputPath('cumplimiento-director-filtrado.png') });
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

test('el titular habilita entregas para un grupo sin elegir jefes por formulario', async ({ page }, testInfo) => {
  const data = await mock(page);
  Object.assign(data.people[1], { department: 'area-fixture', immediate_supervisor: 20, immediate_supervisor_name: 'Director de prueba', can_assign: true });
  Object.assign(data.people[2], { department: 'area-fixture', immediate_supervisor: null, can_assign: false });
  data.people.push({ id: 3, username: 'carlos-prueba', first_name: 'Carlos', last_name: 'Prueba',
    role: 'trabajador', role_label: 'Trabajador', department: 'area-fixture', department_name: 'Administración',
    immediate_supervisor: 20, immediate_supervisor_name: 'Director de prueba', can_assign: true });
  data.people.push({ id: 20, username: 'jefe-prueba', role: 'director', role_label: 'Director',
     department: 'area-fixture', department_name: 'Administración', can_assign: false });
  data.windows[0].version = 1;
  data.windows.push({ id: 2, kind: 'pat', year: data.windows[0].year, quarter: 0, version: 1, label: 'PAT de prueba' });
  await page.reload();
  await page.getByRole('tab', { name: 'Calendario', exact: true }).click();
  const assignment = page.locator('form').filter({ has: page.getByRole('heading', { name: 'Habilitar entregas' }) });
  await assignment.getByRole('combobox', { name: 'Periodo', exact: true }).selectOption('1');
  const ana = assignment.getByRole('checkbox', { name: /Ana Prueba/ });
  const beatriz = assignment.getByRole('checkbox', { name: /Beatriz Prueba/ });
  const carlos = assignment.getByRole('checkbox', { name: /Carlos Prueba/ });
  await expect(beatriz).toBeDisabled();
  await assignment.getByRole('button', { name: 'Seleccionar todos' }).click();
  await expect(ana).toBeChecked();
  await expect(carlos).toBeChecked();
  await ana.uncheck();
  const payloads = [];
  await page.route('**/api/v1/control/assign-bulk/', async (route) => {
    const payload = route.request().postDataJSON();
    payloads.push(payload);
    data.obligations.push({ id: 100 + payloads.length, window: payload.window, owner: payload.owners[0],
      kind: payload.window === 1 ? 'report' : 'pat', year: data.windows[0].year, quarter: payload.window === 1 ? 1 : 0,
      owner_name: 'Persona de prueba', department: 'Administración', state: 'draft' });
    await route.fulfill({ json: { created: 1, already_assigned: 0 } });
  });
  await assignment.getByRole('button', { name: /Habilitar periodo de entrega del Informe Trimestral/ }).click();
  await expect(page.getByRole('status')).toHaveText('Cambios guardados.');
  await expect(carlos).toBeDisabled();
  await expect(carlos).toBeChecked();
  await assignment.getByRole('combobox', { name: 'Periodo', exact: true }).selectOption('2');
  await assignment.getByRole('checkbox', { name: /Ana Prueba/ }).check();
  await assignment.getByRole('button', { name: /Habilitar periodo de entrega del PAT/ }).click();
  expect(payloads).toEqual([
    { window: 1, version: 1, owners: [3] },
    { window: 2, version: 1, owners: [1] },
  ]);
  await page.screenshot({ path: testInfo.outputPath('habilitar-entregas.png'), fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('un director con jefe superior válido aparece disponible para entregar PAT', async ({ page }) => {
  const data = await mock(page);
  data.people.push({ id: 30, username: 'director-prueba', first_name: 'Luis', last_name: 'Prueba',
    role: 'director', role_label: 'Director', department: 'area-dependiente', department_name: 'Área dependiente',
    immediate_supervisor: 31, immediate_supervisor_name: 'Jefe superior de prueba', can_assign: true });
  data.people.push({ id: 31, username: 'superior-prueba', role: 'jefe_superior',
    department: 'area-superior', department_name: 'Área superior', can_assign: false });
  data.windows.push({ id: 2, kind: 'pat', year: data.windows[0].year, quarter: 0, version: 1, label: 'PAT de prueba' });
  await page.reload();
  await page.getByRole('tab', { name: 'Calendario', exact: true }).click();
  const assignment = page.locator('form').filter({ has: page.getByRole('heading', { name: 'Habilitar entregas' }) });
  await assignment.getByRole('combobox', { name: 'Periodo', exact: true }).selectOption('2');
  const director = assignment.getByRole('checkbox', { name: /Luis Prueba/ });
  await expect(director).toBeEnabled();
  await director.check();
  await expect(assignment.getByRole('button', { name: /Habilitar periodo de entrega del PAT \(1\)/ })).toBeEnabled();
});

test('el titular asigna un grupo desde Usuarios y ve el jefe actualizado', async ({ page }) => {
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
  await page.getByLabel('Vigente desde').fill(new Date().toISOString().slice(0, 10));
  await page.getByLabel('Motivo del cambio').fill('Reorganización de Secretaría Académica');
  await page.getByRole('button', { name: 'Guardar grupo' }).click();
  await expect(page.getByRole('status')).toHaveText('Cambios guardados.');
  expect(requests).toEqual([{ director: 20, workers: [1], expected: { 1: null },
    effective_from: new Date().toISOString().slice(0, 10),
    reason: 'Reorganización de Secretaría Académica' }]);
  await expect(page.getByRole('checkbox', { name: /Wendy Marroquín/ })).toBeChecked();
});

test('Planeación abre la bandeja trimestral sin formulario de captura', async ({ page }) => {
  await mock(page);
  await page.goto('/informe-trimestral');
  await expect(page.getByRole('heading', { name: 'Informe Trimestral', exact: true })).toBeVisible();
  await expect(page.getByRole('tab', { name: 'Entregas', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Nuevo informe' })).toHaveCount(0);
});
