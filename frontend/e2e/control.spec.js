import { test, expect } from '@playwright/test';

// Cuenta local del Titular de Planeación suministrada por entorno. No modifica calendario ni datos.
test('titular de Planeación ve panel institucional y secciones operativas', async ({ page }, testInfo) => {
  test.skip(!process.env.E2E_ADMIN_PASSWORD, 'Requiere una cuenta del Titular de Planeación de pruebas.');
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/');
  await page.getByLabel('Usuario', { exact: true }).fill(process.env.E2E_ADMIN_USERNAME || 'adminlocal');
  await page.getByLabel('Contraseña', { exact: true }).fill(process.env.E2E_ADMIN_PASSWORD);
  await page.getByRole('button', { name: 'Ingresar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Control de Planeación', exact: true })).toBeVisible();
  await expect(page.getByRole('tab', { name: 'Calendario', exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('titular-planeacion.png'), fullPage: true });
  await page.getByRole('tab', { name: 'Calendario', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Guardar periodo', exact: true })).toBeVisible();
  await expect(page.getByRole('combobox', { name: 'Formato', exact: true }).getByRole('option', { name: 'Evaluación del PAT' })).toHaveCount(1);
  await expect(page.getByLabel('Fecha de evaluación del PAT', { exact: true })).toHaveCount(0);
  await page.getByRole('combobox', { name: 'Formato', exact: true }).selectOption('report');
  await page.getByRole('combobox', { name: 'Trimestre', exact: true }).selectOption('4');
  await expect(page.getByLabel('Fecha de evaluación del PAT', { exact: true })).toHaveCount(0);
  await page.screenshot({ path: testInfo.outputPath('calendario.png'), fullPage: true });
  for (const name of ['Cumplimiento', 'Gobierno', 'Prórrogas', 'Usuarios']) {
    await page.getByRole('tab', { name, exact: true }).click();
    await expect(page.getByRole('tab', { name, exact: true })).toHaveAttribute('aria-selected', 'true');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  }
  await expect(page.getByRole('link', { name: 'Administrar cuentas', exact: true })).toHaveAttribute('href', /\/admin\/accounts\/user\//);
  await page.getByRole('navigation').getByRole('link', { name: 'Informe Trimestral', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Informe Trimestral', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Cerrar sesión', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Ingresar', exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});
