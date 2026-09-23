import { test, expect } from '@playwright/test';

/**
 * Flujo real del PAT en ambos viewports. Solo cuenta/base de desarrollo.
 * Conserva borradores sinteticos para inspeccion; no toca registros institucionales.
 */
test('PAT persistent actions, previous year, archive and version conflict', async ({ page }, testInfo) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/');
  await page.getByLabel('Usuario', { exact: true }).fill(process.env.E2E_USERNAME || 'desarrollo');
  await page.getByLabel('Contrasena', { exact: true }).fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Ingresar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Crear un documento' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Abrir Informe Trimestral', exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('inicio.png'), fullPage: true });
  await page.getByRole('link', { name: 'Nuevo PAT', exact: true }).click();
  const name = `E2E PAT ${testInfo.project.name} ${Date.now()}`;
  await page.getByLabel('Responsable', { exact: true }).fill(name);
  await page.getByLabel('Ejercicio del PAT').fill('2027');
  await expect(page.getByRole('heading', { name: 'EVALUACION DEL PAT 2026' })).toBeVisible();
  await page.getByRole('button', { name: 'Agregar accion', exact: true }).click();
  const action = page.getByRole('row', { name: 'Accion 1', exact: true });
  await action.getByLabel('Accion', { exact: true }).fill('Actividad sintetica de verificacion');
  await action.getByLabel('Unidad de medida').fill('Eventos');
  await action.getByLabel('Meta anual programada').fill('2.50');
  await action.getByLabel('Ene', { exact: true }).check();
  await action.getByLabel('Mar', { exact: true }).check();
  await action.getByLabel('Abr', { exact: true }).check();
  page.once('dialog', (dialog) => dialog.dismiss());
  await page.getByRole('navigation').getByRole('link', { name: 'PAT', exact: true }).click();
  await expect(page.getByLabel('Responsable', { exact: true })).toHaveValue(name);
  await page.getByRole('button', { name: 'Guardar PAT' }).click();
  await expect(page).toHaveURL(/\/pat\/[0-9a-f-]+$/);
  const id = page.url().split('/').at(-1);
  await page.reload();
  await expect(page.getByLabel('Responsable', { exact: true })).toHaveValue(name);
  await expect(page.getByLabel('Meta anual programada')).toHaveValue('2.50');
  await expect(page.getByLabel('Abr', { exact: true })).toBeChecked();
  await page.screenshot({ path: testInfo.outputPath('pat-acciones.png'), fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  const first = await (await page.request.get(`/api/v1/annual-plans/${id}/`)).json();
  const source = await (await page.request.get(`/api/v1/annual-plans/${id}/quarterly-source/?quarter=1`)).json();
  expect(source.actions).toHaveLength(1);
  expect(source.actions[0].id).toBe(first.actions[0].id);
  await expect(page.getByRole('heading', { name: 'EVALUACION DEL PAT 2026', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Agregar logro' }).click();
  await page.getByLabel('Logro 1', { exact: true }).fill('Logro sintetico del ano anterior.');
  await page.getByLabel('Causas de metas no logradas en 2026').fill('Narrativa de prueba.');
  await page.getByRole('button', { name: 'Guardar PAT' }).click();
  await expect(page.getByText('Guardado', { exact: true })).toBeVisible();
  const downloading = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Descargar PDF', exact: true }).click();
  const pdf = await downloading;
  await pdf.saveAs(testInfo.outputPath('pat.pdf'));
  expect(pdf.suggestedFilename()).toBe('PAT-2027.pdf');
  expect(await pdf.failure()).toBeNull();
  await page.screenshot({ path: testInfo.outputPath('pat-evaluacion.png'), fullPage: true });
  await page.getByRole('button', { name: 'Archivar accion', exact: true }).click();
  await page.getByRole('button', { name: 'Guardar PAT' }).click();
  await expect(page.getByText('Guardado', { exact: true })).toBeVisible();
  await page.getByText('Acciones archivadas (1)', { exact: true }).click();
  await page.getByRole('button', { name: 'Restaurar accion', exact: true }).click();
  await page.getByRole('button', { name: 'Guardar PAT' }).click();
  await expect(page.getByText('Guardado', { exact: true })).toBeVisible();
  const current = await (await page.request.get(`/api/v1/annual-plans/${id}/`)).json();
  expect(current.actions[0].id).toBe(first.actions[0].id);
  // Otra sesion escribe la misma raiz; el siguiente guardado de la pantalla queda obsoleto.
  const { csrf_token } = await (await page.request.get('/api/v1/auth/csrf/')).json();
  const other = await page.request.patch(`/api/v1/annual-plans/${id}/`, {
    headers: { 'X-CSRFToken': csrf_token }, data: { version: current.version, affiliation: 'Cambio concurrente' },
  });
  expect(other.status()).toBe(200);
  await page.getByRole('textbox', { name: 'Accion', exact: true }).fill('Captura local que debe conservarse');
  await page.getByRole('button', { name: 'Guardar PAT' }).click();
  await expect(page.getByRole('alert')).toContainText('Otra sesion');
  await expect(page.getByRole('textbox', { name: 'Accion', exact: true })).toHaveValue('Captura local que debe conservarse');
  await expect(page.getByRole('button', { name: 'Guardar PAT' })).toBeDisabled();
  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Recargar version' }).click();
  await expect(page.getByLabel('Area de adscripcion')).toHaveValue('Cambio concurrente');
  expect(errors).toEqual([]);
});
