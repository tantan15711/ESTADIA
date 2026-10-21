import { test, expect } from '@playwright/test';

test('PAT e informe comparten vista sin mezclar entregas, documentos ni prórrogas', async ({ page }, testInfo) => {
  const year = new Date().getFullYear();
  const user = { id: 90, username: 'titular-prueba', role: 'superadmin', role_label: 'Titular de Planeación', is_superuser: true, department_name: 'Planeación' };
  const delivery = (id, kind) => ({ id, kind, owner: 1, owner_name: 'Ana Prueba', department: 'Servicios Escolares', year, quarter: kind === 'pat' ? 0 : 1, label: kind === 'pat' ? `PAT ${year} de Ana` : `Informe T1 ${year} de Ana`, state: 'draft', state_label: 'Borrador', submitted_at: null, deadline: null, overdue: false, late: false, can_review: false, can_edit: false });
  const data = {
    obligations: [delivery(1, 'pat'), delivery(2, 'report')],
    extensions: [
      { id: 1, obligation: 1, reason: 'Prórroga del PAT', status: 'granted', requested_until: `${year}-11-01T12:00:00Z` },
      { id: 2, obligation: 2, reason: 'Prórroga del informe', status: 'granted', requested_until: `${year}-11-01T12:00:00Z` },
    ],
    windows: [{ id: 1, kind: 'pat', year }, { id: 2, kind: 'report', year, quarter: 1 }],
    people: [], plans: [], assignments: [], government: [], action_metrics: [], blocked: false,
  };
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: user }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: data }));
  await page.route('**/api/v1/annual-plans/**', (route) => route.fulfill({ json: {
    count: 1, next: null, previous: null,
    results: [{ id: 'pat-prueba', year, responsible_name: 'Ana Prueba', owner_name: 'Ana', department_name: 'Servicios Escolares', actions: [{ is_active: true }], workflow_state: 'Borrador', updated_at: `${year}-10-21T12:00:00Z`, can_delete: false }],
  } }));
  await page.route('**/api/v1/records/**', (route) => route.fulfill({ json: {
    count: 1, next: null, previous: null,
    results: [{ id: 'informe-prueba', form: 'informe-trimestral', title: 'Informe de Ana', year, period: 1, owner_name: 'Ana', department_name: 'Servicios Escolares', workflow_state: 'Borrador', updated_at: `${year}-10-21T12:00:00Z`, can_delete: false }],
  } }));

  await page.goto('/pat');
  await expect(page.getByRole('row', { name: /PAT .* de Ana/ })).toBeVisible();
  await expect(page.getByRole('row', { name: /Informe T1 .* de Ana/ })).toHaveCount(0);
  const [patDownload] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Exportar seguimiento' }).click()]);
  expect(patDownload.suggestedFilename()).toBe('seguimiento-pat.csv');
  await page.getByRole('tab', { name: 'Documentos guardados' }).click();
  await expect(page.getByRole('link', { name: `PAT ${year}` })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Informe de Ana' })).toHaveCount(0);
  await page.screenshot({ path: testInfo.outputPath('pat-documentos.png'), fullPage: true });
  await page.getByRole('tab', { name: 'Prórrogas' }).click();
  await expect(page.getByText('Prórroga del PAT')).toBeVisible();
  await expect(page.getByText('Prórroga del informe')).toHaveCount(0);

  await page.goto('/informe-trimestral');
  await expect(page.getByRole('row', { name: /Informe T1 .* de Ana/ })).toBeVisible();
  await expect(page.getByRole('row', { name: /PAT .* de Ana/ })).toHaveCount(0);
  const [reportDownload] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Exportar seguimiento' }).click()]);
  expect(reportDownload.suggestedFilename()).toBe('seguimiento-informe-trimestral.csv');
  await page.getByRole('tab', { name: 'Documentos guardados' }).click();
  await expect(page.getByRole('link', { name: 'Informe de Ana' })).toBeVisible();
  await expect(page.getByRole('link', { name: `PAT ${year}` })).toHaveCount(0);
  await page.screenshot({ path: testInfo.outputPath('informe-documentos.png'), fullPage: true });
  await page.getByRole('tab', { name: 'Prórrogas' }).click();
  await expect(page.getByText('Prórroga del informe')).toBeVisible();
  await expect(page.getByText('Prórroga del PAT')).toHaveCount(0);
});
