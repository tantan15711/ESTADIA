import { expect, test } from '@playwright/test';

test('el informe espera la elección del PAT propio y mantiene fijo el año', async ({ page }) => {
  const today = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Mexico_City', year: 'numeric', month: 'numeric' }).formatToParts(new Date());
  const year = Number(today.find((part) => part.type === 'year').value);
  const quarter = Math.floor((Number(today.find((part) => part.type === 'month').value) - 1) / 3) + 1;
  const first = '11111111-1111-4111-8111-111111111111';
  const latest = '22222222-2222-4222-8222-222222222222';
  const other = '33333333-3333-4333-8333-333333333333';
  const action = '44444444-4444-4444-8444-444444444444';
  const plans = [
    { id: first, owner: 1, year, responsible_name: 'Servicios Escolares', workflow_state: 'Aceptado', created_at: `${year}-09-01T15:30:00Z`, updated_at: `${year}-09-01T15:30:00Z` },
    { id: latest, owner: 1, year, responsible_name: 'Otro borrador', workflow_state: 'Borrador', created_at: `${year}-10-01T17:00:00Z`, updated_at: `${year}-10-01T17:00:00Z` },
    { id: other, owner: 2, year, responsible_name: 'Otra persona', workflow_state: 'Aceptado', updated_at: '2026-10-02T00:00:00Z' },
  ];
  const viewed = [];
  const requestedPages = [];
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: { id: 1, username: 'Wendy Marroquín', role: 'trabajador', department_name: 'Servicios Escolares' } }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'fixture-only' } }));
  await page.route('**/api/v1/alignments/', (route) => route.fulfill({ json: [] }));
  await page.route(/\/api\/v1\/annual-plans\/\?.*/, (route) => {
    const pageNumber = Number(new URL(route.request().url()).searchParams.get('page'));
    requestedPages.push(pageNumber);
    return route.fulfill({ json: pageNumber === 1
      ? { results: [plans[2]], next: '/api/v1/annual-plans/?page=2' }
      : { results: plans.slice(0, 2), next: null } });
  });
  await page.route(/\/api\/v1\/annual-plans\/[0-9a-f-]+\/$/, (route) => {
    const id = route.request().url().split('/').at(-2);
    viewed.push(id);
    return route.fulfill({ json: { id, year, actions: [{ id: action, number: 1, description: id === first ? 'Atención escolar' : 'Acción ajena', planned_quantity: '10', months: [quarter * 3 - 2], is_active: true }] } });
  });
  await page.goto('/informe-trimestral/nuevo');
  await expect(page.getByLabel('Año del informe:')).toHaveValue(String(year));
  await expect(page.getByLabel('Año del informe:')).toHaveAttribute('readonly', '');
  await expect(page.locator('input[name="quarter"]:checked')).toHaveValue(String(quarter));
  await expect(page.locator('input[name="quarter"]:checked')).toBeDisabled();
  await expect(page.getByLabel('PAT de este informe')).toBeVisible();
  await expect(page.getByLabel('PAT de este informe')).toHaveValue('');
  await expect(page.locator(`select option[value="${first}"]`)).toContainText(`Creado 01/09/${year}, 09:30 (CDMX)`);
  await expect(page.locator(`select option[value="${latest}"]`)).not.toContainText(latest.slice(0, 8));
  await expect(page.getByText(/No se cargarán acciones hasta que lo confirmes/)).toBeVisible();
  expect(viewed).toEqual([]);
  await expect(page.getByRole('option', { name: /Otra persona/ })).toHaveCount(0);
  expect(requestedPages).toEqual([1, 2]);
  await page.getByLabel('PAT de este informe').selectOption(first);
  await expect(page.getByRole('textbox', { name: 'Acción especificada en el PAT' })).toHaveValue('Atención escolar');
  expect(viewed).toEqual([first]);
});

test('un informe guardado conserva su ejercicio y señala un PAT antiguo equivocado', async ({ page }) => {
  const reportId = '55555555-5555-4555-8555-555555555555';
  const wrongPlan = '66666666-6666-4666-8666-666666666666';
  const correctPlan = '77777777-7777-4777-8777-777777777777';
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: { id: 1, username: 'Wendy Marroquín', role: 'trabajador', department_name: 'Servicios Escolares' } }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'fixture-only' } }));
  await page.route('**/api/v1/alignments/', (route) => route.fulfill({ json: [] }));
  await page.route(`**/api/v1/records/${reportId}/`, (route) => route.fulfill({ json: {
    id: reportId, form: 'informe-trimestral', year: 2025, period: 1, can_edit: true,
    data: { pat_plan_id: wrongPlan, work_area: 'Servicios Escolares', actions: [] },
  } }));
  await page.route(/\/api\/v1\/annual-plans\/\?.*/, (route) => route.fulfill({ json: { results: [
    { id: correctPlan, owner: 1, year: 2025, responsible_name: 'Servicios Escolares', updated_at: '2025-03-01T00:00:00Z' },
  ], next: null } }));
  await page.goto(`/informe-trimestral/${reportId}`);
  await expect(page.getByLabel('Año del informe:')).toHaveValue('2025');
  await expect(page.getByLabel('Año del informe:')).toHaveAttribute('readonly', '');
  await expect(page.getByText(/El PAT guardado no pertenece a este responsable y ejercicio/)).toBeVisible();
  await expect(page.getByLabel('PAT de este informe')).toHaveValue('');
});

test('enviar informe confirma, prepara y entrega al jefe sin redirigir', async ({ page }) => {
  const year = Number(new Intl.DateTimeFormat('en-US', { timeZone: 'America/Mexico_City', year: 'numeric' }).format(new Date()));
  const reportId = '55555555-5555-4555-8555-555555555555';
  const planId = '77777777-7777-4777-8777-777777777777';
  const actionId = '88888888-8888-4888-8888-888888888888';
  const entryId = '99999999-9999-4999-8999-999999999999';
  const user = { id: 1, username: 'Wendy Marroquín', role: 'trabajador', department_name: 'Servicios Escolares' };
  const delivery = { id: 9, owner: 1, kind: 'report', year, quarter: 1, version: 2, state: 'draft',
    entries: [], history: [], submissions: [], can_edit: true, can_submit: true };
  let payload;
  let transition;
  let submitted = false;
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: user }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'fixture-only' } }));
  await page.route('**/api/v1/alignments/', (route) => route.fulfill({ json: [] }));
  await page.route(`**/api/v1/records/${reportId}/`, (route) => route.fulfill({ json: {
    id: reportId, owner: 1, form: 'informe-trimestral', year, period: 1, version: 3, can_edit: !submitted,
    workflow_state: submitted ? 'Revisión del jefe' : 'Borrador',
    data: { pat_plan_id: planId, work_area: 'Servicios Escolares',
      prepared_by: 'Wendy Marroquín', report_date: `${year}-04-01`, approved_by: 'Luis Torres', actions: [{ entry_id: entryId,
      in_pat: 'si', pat_action_id: actionId, pat_action: 'Atención escolar', number: '1',
      unit: 'Eventos', planned: '2', done: '1', done_date: `${year}-02-10`,
      description: 'Se atendió a estudiantes', highlight: 'no' }] },
  } }));
  await page.route(/\/api\/v1\/annual-plans\/\?.*/, (route) => route.fulfill({ json: { results: [
    { id: planId, owner: 1, year, responsible_name: 'Servicios Escolares', workflow_state: 'Aceptado' },
  ], next: null } }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: { obligations: [delivery], people: [user],
    windows: [], plans: [], government: [], action_metrics: [], extensions: [], blocked: false } }));
  await page.route(`**/api/v1/control/prepare-record/${reportId}/`, (route) => {
    payload = route.request().postDataJSON();
    return route.fulfill({ json: { ...delivery, version: 3, entries: [{ id: entryId, description: 'Atención escolar' }], source_record: reportId } });
  });
  await page.route('**/api/v1/control/transitions/9/', (route) => {
    transition = route.request().postDataJSON();
    submitted = true;
    return route.fulfill({ json: { ...delivery, state: 'supervisor_review', state_label: 'Revisión del jefe', version: 4 } });
  });
  await page.goto(`/informe-trimestral/${reportId}`);
  const send = page.getByRole('button', { name: 'Enviar al jefe inmediato' });
  await expect(send).toBeEnabled();
  page.once('dialog', (dialog) => dialog.dismiss());
  await send.click();
  expect(payload).toBeUndefined();
  page.once('dialog', (dialog) => dialog.accept());
  await send.click();
  await expect(page.getByText('Informe enviado al jefe inmediato.', { exact: true })).toBeVisible();
  await expect(page.getByText('Revisión del jefe', { exact: true })).toBeVisible();
  await expect(send).toHaveCount(0);
  await expect(page).toHaveURL(new RegExp(`/informe-trimestral/${reportId}$`));
  expect(payload).toEqual({ record_version: 3, obligation_version: 2 });
  expect(transition).toEqual({ version: 3, action: 'submit' });
});
