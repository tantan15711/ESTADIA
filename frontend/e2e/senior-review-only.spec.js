import { test, expect } from '@playwright/test';

const senior = {
  id: 99, username: 'Jefe de prueba', first_name: 'Jefe', role: 'jefe_superior',
  role_label: 'Jefe superior', is_superuser: false, planning_access: false,
  department_name: 'Secretaría Administrativa',
};

test('el jefe superior llega a revisiones y no puede abrir capturas', async ({ page }) => {
  await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: senior }));
  await page.route('**/api/v1/control/', (route) => route.fulfill({ json: {
    obligations: [], windows: [], people: [], plans: [], extensions: [], assignments: [],
    government: [], action_metrics: [], blocked: false,
  } }));
  await page.route('**/api/v1/annual-plans/**', (route) => route.fulfill({ json: {
    count: 0, results: [], next: null, previous: null,
  } }));

  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Mis entregas y revisiones' })).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Entregas' })).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Nuevo PAT' })).toHaveCount(0);
  await page.goto('/pat');
  await expect(page.getByRole('heading', { name: 'Programa Anual de Trabajo (PAT)' })).toBeVisible();
  await expect(page.getByRole('tab', { name: 'Documentos guardados' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Nuevo PAT' })).toHaveCount(0);

  await page.goto('/pat/nuevo');
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole('heading', { name: 'Mis entregas y revisiones' })).toBeVisible();
  await page.goto('/seguimiento?delivery=42');
  await expect(page).toHaveURL(/\/\?delivery=42$/);
  await page.goto('/informe-trimestral');
  await expect(page.getByRole('heading', { name: 'Informe Trimestral' })).toBeVisible();
  await expect(page.getByRole('tab', { name: 'Documentos guardados' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Guardar informe' })).toHaveCount(0);
  await page.goto('/informe-trimestral/nuevo');
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole('heading', { name: 'Mis entregas y revisiones' })).toBeVisible();
  await page.goto('/formatos');
  await expect(page).toHaveURL(/\/$/);
});

for (const user of [
  { ...senior, id: 100, username: 'titular-prueba', role: 'superadmin', role_label: 'Titular de Planeación', is_superuser: true },
  { ...senior, id: 101, username: 'auxiliar-prueba', role: 'auxiliar', role_label: 'Auxiliar', planning_access: true },
  { ...senior, id: 102, username: 'auxiliar-sin-monitoreo', role: 'auxiliar', role_label: 'Auxiliar', planning_access: false },
]) {
  test(`${user.username} consulta entregas sin pestaña duplicada ni captura`, async ({ page }) => {
    await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: user }));
    await page.route('**/api/v1/control/', (route) => route.fulfill({ json: {
      obligations: [], windows: [], people: [], plans: [], extensions: [], assignments: [],
      government: [], action_metrics: [], blocked: false,
    } }));
    await page.route('**/api/v1/annual-plans/**', (route) => route.fulfill({ json: {
      count: 0, results: [], next: null, previous: null,
    } }));
    await page.route('**/api/v1/records/**', (route) => route.fulfill({ json: {
      count: 0, results: [], next: null, previous: null,
    } }));

    await page.goto('/');
    await expect(page.getByRole('heading', { name: user.is_superuser || user.planning_access ? 'Control de Planeación' : 'Mis entregas y revisiones' })).toBeVisible();
    const navigation = page.getByRole('navigation', { name: 'Navegación principal' });
    await expect(navigation.getByRole('link', { name: 'Planeación' })).toHaveCount(0);
    await expect(navigation.getByRole('link', { name: 'Entregas' })).toHaveCount(0);
    await page.goto('/seguimiento');
    await expect(page).toHaveURL(/\/$/);
    await page.goto('/pat');
    await expect(page.getByRole('heading', { name: 'Programa Anual de Trabajo (PAT)' })).toBeVisible();
    await expect(page.getByRole('tab', { name: 'Documentos guardados' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Nuevo PAT' })).toHaveCount(0);
    await page.goto('/informe-trimestral/guardados');
    await expect(page).toHaveURL(/\/informe-trimestral\?tab=documents$/);
    await expect(page.getByRole('tab', { name: 'Documentos guardados', selected: true })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Nuevo informe' })).toHaveCount(0);
    await page.goto('/informe-trimestral/nuevo');
    await expect(page).toHaveURL(/\/$/);
    await page.goto('/pat/nuevo');
    await expect(page).toHaveURL(/\/$/);
    await page.goto('/informe-trimestral');
    await expect(page.getByRole('heading', { name: 'Informe Trimestral' })).toBeVisible();
  });
}

for (const role of ['trabajador', 'director']) {
  test(`${role} conserva Entregas porque Inicio es su escritorio de captura`, async ({ page }) => {
    await page.route('**/api/v1/auth/me/', (route) => route.fulfill({ json: {
      id: 200, username: 'captura-prueba', first_name: 'Ana', role, role_label: role,
      is_superuser: false, department_name: 'Área de prueba',
    } }));
    await page.route('**/api/v1/annual-plans/**', (route) => route.fulfill({ json: { count: 0, results: [] } }));
    await page.route('**/api/v1/records/**', (route) => route.fulfill({ json: { count: 0, results: [] } }));
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Crear un documento' })).toBeVisible();
    await expect(page.getByRole('navigation', { name: 'Navegación principal' }).getByRole('link', { name: 'Entregas' })).toBeVisible();
  });
}
