import { expect, test } from '@playwright/test';

const reportId = '55555555-5555-4555-8555-555555555555';
const planId = '77777777-7777-4777-8777-777777777777';

async function editor(page, { prepareStatus = 200, transitionStatus = 200 } = {}) {
  const year = Number(new Intl.DateTimeFormat('en-US', { timeZone: 'America/Mexico_City', year: 'numeric' }).format(new Date()));
  const user = { id: 1, username: 'Ana', role: 'trabajador', department_name: 'Biblioteca' };
  const requests = { prepared: 0, submitted: 0 };
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: user }));
  await page.route('**/api/v1/auth/csrf/', (route) => route.fulfill({ json: { csrf_token: 'fixture-only' } }));
  await page.route('**/api/v1/alignments/', (route) => route.fulfill({ json: [] }));
  await page.route(/\/api\/v1\/annual-plans\/\?.*/, (route) => route.fulfill({ json: { results: [
    { id: planId, owner: 1, year, responsible_name: 'Ana', workflow_state: 'Aceptado' },
  ], next: null } }));
  await page.route(`**/api/v1/records/${reportId}/`, (route) => route.fulfill({ json: {
    id: reportId, owner: 1, form: 'informe-trimestral', year, period: 1, version: 3,
    can_edit: true, workflow_state: 'Borrador', data: { pat_plan_id: planId, work_area: 'Biblioteca',
      prepared_by: 'Ana', report_date: `${year}-04-01`, approved_by: 'Luis Torres',
      actions: [{ entry_id: '99999999-9999-4999-8999-999999999999', in_pat: 'no',
        pat_action: 'Actividad', unit: 'Eventos', planned: '0', done: '1',
        done_date: `${year}-03-01`, description: 'Trabajo realizado' }] },
  } }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: { obligations: [
    { id: 9, owner: 1, kind: 'report', year, quarter: 1, version: 2 },
  ] } }));
  await page.route(`**/api/v1/control/prepare-record/${reportId}/`, (route) => {
    requests.prepared += 1;
    return prepareStatus === 200
      ? route.fulfill({ json: { id: 9, version: 3 } })
      : route.fulfill({ status: prepareStatus, json: { detail: 'No hay entrega asignada para este trimestre.' } });
  });
  await page.route('**/api/v1/control/transitions/9/', (route) => {
    requests.submitted += 1;
    return transitionStatus === 200
      ? route.fulfill({ json: { id: 9, version: 4, state_label: 'Revisión del jefe' } })
      : route.fulfill({ status: transitionStatus, json: { detail: 'Otra sesión modificó la entrega.' } });
  });
  await page.goto(`/informe-trimestral/${reportId}`);
  return requests;
}

for (const [step, status] of [['preparación', 400], ['envío', 409]]) {
  test(`error ${status} en ${step} conserva el informe y no anuncia éxito`, async ({ page }) => {
    const requests = await editor(page, step === 'preparación' ? { prepareStatus: status } : { transitionStatus: status });
    page.once('dialog', (dialog) => dialog.accept());
    await page.getByRole('button', { name: 'Enviar al jefe inmediato' }).click();
    await expect(page.getByRole('alert')).toContainText(step === 'preparación'
      ? 'No hay entrega asignada para este trimestre.' : 'Otra sesión modificó la entrega.');
    await expect(page.getByText('Informe enviado al jefe inmediato.', { exact: true })).toHaveCount(0);
    await expect(page.getByLabel('Elaboró', { exact: true })).not.toBeDisabled();
    expect(requests.prepared).toBe(1);
    expect(requests.submitted).toBe(step === 'preparación' ? 0 : 1);
    if (status === 409) await expect(page.getByRole('button', { name: 'Enviar al jefe inmediato' })).toBeDisabled();
  });
}

test('descarga y envío requieren la versión guardada; no aparece la franja de informe completo', async ({ page }) => {
  await editor(page);
  await expect(page.getByText(/Informe completo: ya puedes descargarlo/)).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Descargar PDF' })).toBeEnabled();
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Descargar PDF' }).click();
  expect((await download).suggestedFilename()).toMatch(/\.pdf$/);
  await expect(page.getByRole('alert')).toHaveCount(0);
  await page.getByRole('button', { name: 'Agregar acción que no estaba en el PAT' }).click();
  await expect(page.getByRole('button', { name: 'Enviar al jefe inmediato' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Descargar PDF' })).toBeDisabled();
});
