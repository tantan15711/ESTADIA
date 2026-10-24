import { test, expect } from '@playwright/test';

test('el revisor anota y devuelve cada acción desde la hoja del PAT', async ({ page }, testInfo) => {
  const planId = '11111111-1111-4111-8111-111111111111';
  const actionIds = ['22222222-2222-4222-8222-222222222222', '33333333-3333-4333-8333-333333333333'];
  const reviewer = { id: 4, username: 'jefe-prueba', first_name: 'Jefe', last_name: 'Prueba',
    role: 'jefe_superior', department_name: 'Área de prueba', is_superuser: false };
  const actions = actionIds.map((id, index) => ({ id, number: index + 1, description: `Acción ${index + 1}`,
    unit: 'Eventos', planned_quantity: '1.00', pide: null, cacei: null, seaes: null,
    months: [1], is_active: true }));
  const plan = { id: planId, owner: 8, department_name: 'Área de prueba', year: new Date().getFullYear(),
    responsible_name: 'Responsable de prueba', affiliation: 'Área de prueba', department_text: 'Departamento de prueba',
    responsible_position: 'Responsable', supervisor_name: 'Jefe Prueba', supervisor_position: 'Jefatura',
    planning_director_name: 'Titular de prueba', evaluation_achievements: [], evaluation_causes: '',
    next_year_decisions: '', actions, can_edit: false, can_evaluate: false,
    evaluation_block_reason: 'Evaluación no disponible.', workflow_state: 'En revisión', version: 1 };
  const item = { id: 7, window: 1, plan: planId, kind: 'pat', year: plan.year, quarter: 0,
    label: `PAT ${plan.year}`, owner: 8, owner_name: 'Responsable de prueba', department: 'Área de prueba',
    supervisor_name: 'Jefe Prueba', state: 'boss', state_label: 'En revisión', version: 1,
    can_review: true, can_approve: true, can_edit: false, entries: [], history: [], reviewers: [], submissions: [] };
  const data = { windows: [{ id: 1, kind: 'pat', year: plan.year, quarter: 0 }], obligations: [item],
    people: [reviewer], plans: [], assignments: [], extensions: [], government: [], action_metrics: [], blocked: false };
  const payloads = [];
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: reviewer }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'fixture-only' } }));
  await page.route('**/api/v1/alignments/', (route) => route.fulfill({ json: [] }));
  await page.route(`**/api/v1/annual-plans/${planId}/`, (route) => route.fulfill({ json: plan }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: data }));
  await page.route('**/api/v1/control/transitions/7/', async (route) => {
    payloads.push(route.request().postDataJSON());
    item.can_review = false;
    item.state = 'correction';
    item.state_label = 'Corrección requerida';
    await route.fulfill({ json: item });
  });

  await page.goto('/');
  await page.getByRole('button', { name: 'Revisar', exact: true }).click();
  await page.getByRole('link', { name: 'Revisar acciones y anotar observaciones en el PAT' }).click();
  await expect(page).toHaveURL(new RegExp(`/pat/${planId}\\?review=7$`));
  const first = page.getByRole('row', { name: 'Acción 1', exact: true });
  const second = page.getByRole('row', { name: 'Acción 2', exact: true });
  await expect(first).toBeVisible();
  await expect(second).toBeVisible();
  const firstObservation = page.getByRole('textbox', { name: 'Observación para la acción 1' });
  const secondObservation = page.getByRole('textbox', { name: 'Observación para la acción 2' });
  await expect(firstObservation).toBeVisible();
  await expect(secondObservation).toBeVisible();
  expect(await first.evaluate((row, field) => row.compareDocumentPosition(field) & Node.DOCUMENT_POSITION_FOLLOWING,
    await firstObservation.elementHandle())).toBeTruthy();
  expect(await firstObservation.evaluate((field, row) => field.compareDocumentPosition(row) & Node.DOCUMENT_POSITION_FOLLOWING,
    await second.elementHandle())).toBeTruthy();
  await firstObservation.fill('Ajustar la meta anual.');
  await secondObservation.fill('Precisar la unidad de medida.');
  await page.screenshot({ path: testInfo.outputPath('pat-observaciones.png'), fullPage: true });
  await expect(page.getByRole('button', { name: 'Dar visto bueno' })).toBeDisabled();
  await page.getByRole('button', { name: 'Devolver para corregir' }).click();
  expect(payloads).toEqual([{ version: 1, action: 'return', note: '', issues: [
    { target_id: actionIds[0], comment: 'Ajustar la meta anual.' },
    { target_id: actionIds[1], comment: 'Precisar la unidad de medida.' },
  ] }]);
  await expect(page).toHaveURL(/\?delivery=7$/);
  plan.review_feedback = { actor: 'Jefe Prueba', note: '', issues: payloads[0].issues };
  await page.goto(`/pat/${planId}`);
  await expect(page.getByText('Corrección solicitada para la acción 1: Ajustar la meta anual.')).toBeVisible();
  await expect(page.getByText('Corrección solicitada para la acción 2: Precisar la unidad de medida.')).toBeVisible();
  await expect(page.getByRole('textbox', { name: 'Observación para la acción 1' })).toHaveCount(0);

  plan.review_feedback = null;
  item.state = 'boss';
  item.can_review = true;
  item.history = [{ action: 'return', actor__username: 'jefe-prueba', snapshot: { issues: payloads[0].issues } }];
  await page.goto(`/pat/${planId}?review=7`);
  await expect(page.getByText('Corrección solicitada para la acción 1: Ajustar la meta anual.')).toBeVisible();

  Object.assign(reviewer, { id: 99, username: 'titular-prueba', role: 'superadmin', is_superuser: true });
  await page.reload();
  await expect(page.getByRole('textbox', { name: 'Observación para la acción 1' })).toBeVisible();
  await expect(page.getByText('Corrección solicitada para la acción 1: Ajustar la meta anual.')).toHaveCount(0);

  item.state = 'planning';
  item.history.unshift({ action: 'approve', actor__username: 'jefe-prueba', snapshot: {} });
  await page.reload();
  await expect(page.getByRole('textbox', { name: 'Observación para la acción 1' })).toBeVisible();
  await expect(page.getByText('Corrección solicitada para la acción 1: Ajustar la meta anual.')).toHaveCount(0);
});
