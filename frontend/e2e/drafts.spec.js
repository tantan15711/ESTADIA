import { test, expect } from '@playwright/test';

// El mismo escenario corre en escritorio y movil. Crea borradores sinteticos que
// permanecen en la BD; usar exclusivamente una cuenta y una base de pruebas.
// E2E_PASSWORD es obligatorio; capturas/trazas pueden contener datos de esa cuenta.
test('session, persistent draft, filtering and logout', async ({ page }, testInfo) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/formatos');
  await expect(page.getByRole('heading', { name: 'SGOE', exact: true })).toBeVisible();
  await page.getByLabel('Usuario', { exact: true }).fill(process.env.E2E_USERNAME || 'desarrollo');
  await page.getByLabel('Contraseña', { exact: true }).fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Ingresar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Crear un documento', exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('formatos.png'), fullPage: true });
  await page.getByRole('link', { name: 'Abrir Informe Trimestral', exact: true }).click();
  await expect(page).toHaveURL(/\/informe-trimestral$/);
  await expect(page.getByRole('heading', { name: 'Informes trimestrales' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Nuevo informe' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Informes trimestrales' })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('informe-pendiente.png'), fullPage: true });
  await page.goto('/formatos/informe-trimestral/nuevo');
  await expect(page).toHaveURL(/\/informe-trimestral\/nuevo$/);
  await page.getByRole('navigation').getByRole('link', { name: 'Inicio', exact: true }).click();
  await expect(page.getByRole('link', { name: 'Capacitacion para el Trabajo Anual' })).toHaveCount(0);
  // Regresion del editor historico, fuera del catalogo vigente.
  await page.goto('/formatos/capacitacion-anual/nuevo');
  const title = `E2E ${testInfo.project.name} ${Date.now()}`;
  await page.getByLabel('Título', { exact: true }).fill(title);
  await page.getByLabel('Observaciones').fill('Borrador de prueba automatizada, sin datos institucionales.');
  page.once('dialog', (dialog) => dialog.dismiss());
  // Cancelar la salida debe conservar el contenido aun no guardado.
  await page.getByRole('navigation').getByRole('link', { name: 'Mis documentos', exact: true }).click();
  await expect(page.getByLabel('Título', { exact: true })).toHaveValue(title);
  await page.getByRole('button', { name: 'Guardar borrador' }).click();
  await expect(page).toHaveURL(/\/registros\/[0-9a-f-]+$/);
  await page.reload();
  // Recuperar tras recarga verifica persistencia, no solo estado local de React.
  await expect(page.getByLabel('Título', { exact: true })).toHaveValue(title);
  await expect(page.getByLabel('Observaciones')).toHaveValue('Borrador de prueba automatizada, sin datos institucionales.');
  await page.getByLabel('Observaciones').fill('Actualizacion persistente');
  await page.getByRole('button', { name: 'Guardar borrador' }).click();
  await expect(page.getByText('Guardado', { exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('editor.png'), fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.getByRole('navigation').getByRole('link', { name: 'Mis documentos', exact: true }).click();
  await page.getByLabel('Título', { exact: true }).fill(title);
  await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  await expect(page.getByRole('link', { name: title, exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Cerrar sesión' }).click();
  await expect(page.getByRole('button', { name: 'Ingresar', exact: true })).toBeVisible();
  const denied = await page.request.get('/api/v1/records/');
  expect(denied.status()).toBe(403);
  expect(errors).toEqual([]);
});
