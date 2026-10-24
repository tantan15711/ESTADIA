import { test, expect } from '@playwright/test';

// Regresion de la separacion de modulos: no crea, cambia ni elimina documentos.
test('navegación de módulos y catálogo institucional', async ({ page }, testInfo) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/');
  await page.getByLabel('Usuario', { exact: true }).fill(process.env.E2E_USERNAME || 'desarrollo');
  await page.getByLabel('Contraseña', { exact: true }).fill(process.env.E2E_PASSWORD);
  await page.getByRole('button', { name: 'Ingresar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Crear un documento' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Nuevo PAT', exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Otros formatos' })).toHaveCount(0);
  await page.screenshot({ path: testInfo.outputPath('inicio.png'), fullPage: true });
  await page.getByRole('link', { name: 'Abrir Informe Trimestral', exact: true }).click();
  await expect(page).toHaveURL(/\/informe-trimestral$/);
  await expect(page.getByRole('heading', { name: 'Informes trimestrales' })).toBeVisible();
  await page.getByRole('link', { name: 'Nuevo informe' }).click();
  await expect(page).toHaveURL(/\/informe-trimestral\/nuevo$/);
  await expect(page.getByRole('heading', { name: 'Informe Trimestral', exact: true })).toBeVisible();
  await page.goto('/formatos');
  await expect(page.locator('.format-row')).toHaveCount(2);
  await page.locator('.format-row[href="/pat/nuevo"]').click();
  await expect(page).toHaveURL(/\/pat\/nuevo$/);
  await expect(page.getByRole('button', { name: 'Guardar PAT', exact: true })).toBeVisible();
  await page.goto('/formatos/informe-trimestral/nuevo');
  await expect(page).toHaveURL(/\/informe-trimestral\/nuevo$/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.getByRole('button', { name: 'Cerrar sesión' }).click();
  await expect(page.getByRole('button', { name: 'Ingresar', exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});
