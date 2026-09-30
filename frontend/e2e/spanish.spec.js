import { test, expect } from '@playwright/test';

// Solo consulta páginas: no crea usuarios ni documentos en la base local.
test('administración y acceso muestran español con acentos', async ({ page }, testInfo) => {
  test.skip(!process.env.E2E_ADMIN_USERNAME || !process.env.E2E_ADMIN_PASSWORD, 'Requiere acceso de pruebas al administrador.');
  const adminBase = process.env.E2E_ADMIN_BASE_URL || 'http://127.0.0.1:8000';
  await page.goto('/');
  await expect(page.getByLabel('Contraseña', { exact: true })).toBeVisible();
  await expect(page.getByText('Universidad Politécnica de Tapachula', { exact: true })).toBeVisible();
  await expect(page).toHaveTitle('SGOE | Planeación Educativa');
  await page.screenshot({ path: testInfo.outputPath('acceso-espanol.png'), fullPage: true });

  await page.goto(`${adminBase}/admin/login/`);
  await page.locator('#id_username').fill(process.env.E2E_ADMIN_USERNAME);
  await page.locator('#id_password').fill(process.env.E2E_ADMIN_PASSWORD);
  await page.locator('input[type="submit"]').click();
  await expect(page.locator('#site-name')).toHaveText('Administración SGOE');
  await expect(page.locator('#content-main')).toContainText('Departamentos');
  await expect(page.locator('#content-main')).toContainText('Eventos de auditoría');
  await expect(page.locator('#content-main')).toContainText('Prórrogas');
  await expect(page.locator('#content-main')).toContainText('Dictámenes para gobierno');
  await expect(page.locator('#content-main')).not.toContainText('Departments');
  await page.screenshot({ path: testInfo.outputPath('administracion-espanol.png'), fullPage: true });

  await page.goto(`${adminBase}/admin/accounts/user/add/`);
  await expect(page.locator('label[for="id_role"]')).toHaveText('Perfil:');
  await expect(page.locator('label[for="id_department"]')).toHaveText('Departamento:');
  await expect(page.getByLabel('Monitoreo de Planeación', { exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('usuario-espanol.png'), fullPage: true });
});
