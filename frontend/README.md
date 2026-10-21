# Frontend SGOE

Abrir esta carpeta en VS Code. Ejecutar `pnpm install --frozen-lockfile` y `pnpm dev`.
Django debe correr en `http://127.0.0.1:8000`. Instalacion y cuentas:
[README principal](../README.md).

## Carpetas de trabajo

```text
src/features/pat/                 PAT: listado, captura, evaluacion y estilos
src/features/informe-trimestral/  Pantalla del Informe Trimestral y sus estilos
src/features/seguimiento/        Panel del Titular de Planeación, gráficas, entregas y permisos
src/features/otros/               Inicio, login, catalogo y documentos anteriores
src/components/                   Componentes compartidos, no formularios completos
src/api/client.js                 Conexion HTTP con Django
src/auth/                         Sesion y proteccion de rutas
src/App.jsx                       Rutas de navegacion
src/styles.css                    Estilos generales
```

## Donde editar

| Trabajo | Archivo desde esta carpeta |
| --- | --- |
| Informe Trimestral actual | `src/features/informe-trimestral/QuarterlyReportPage.jsx` |
| Estilos del Informe Trimestral | `src/features/informe-trimestral/informe-trimestral.css` |
| Editor PAT | `src/features/pat/PatEditorPage.jsx` |
| Tabla y meses PAT | `src/features/pat/PatSheet.jsx` |
| Evaluacion del PAT | `src/features/pat/PatEvaluation.jsx` |
| Listado PAT | `src/features/pat/PatListPage.jsx` |
| Inicio | `src/features/otros/DashboardPage.jsx` y `dashboard.css` |
| Inicio de sesion | `src/features/otros/LoginPage.jsx` |
| Menu y encabezado | `src/components/AppLayout.jsx` |

Cada modulo tiene su propio README. El Informe Trimestral ahora abre una bandeja
operativa de captura y revision, implementada en seguimiento/DeliveryPanel.jsx.
QuarterlyReportPage.jsx es su entrada; legacy/InformeTrimestralForm.jsx solo sirve
a documentos antiguos. El panel del Titular de Planeación vive en seguimiento/ControlPage.jsx;
graficas en ReportSummary.jsx y permisos individuales en PeoplePanel.jsx.
Consultar [Control de Planeacion](../docs/CONTROL_PLANEACION.md) para reglas y limites.

El PDF del PAT se genera en el backend: cambiar CSS no cambia la exportacion.
Consultar [PAT](../docs/PAT.md) e [Inicio y PDF](../docs/INICIO_Y_PDF.md).

## Contratos y responsabilidades

Toda llamada pasa por `src/api/client.js`. No almacenar contrasenas ni tokens en
localStorage. Mantener carga, errores, solo lectura y conflictos de version.
Antes de agregar campos persistentes, acordar tipos y validaciones con backend:
el servidor rechaza claves no declaradas. Los componentes antiguos reciben
`{ data, onChange, disabled }`; el contenedor guarda metadatos y version.

El [alcance institucional vigente](../docs/ALCANCE_INSTITUCIONAL.md) distingue
reglas confirmadas de funcionalidades pendientes. Permisos, plazos y bloqueos
deben validarse en Django, nunca solamente ocultando botones.

## Verificacion

`pnpm test:unit` prueba adaptadores del PAT y conteos de informes. `pnpm build` verifica compilacion.
`pnpm test:e2e` necesita ambos servidores y E2E_USERNAME/E2E_PASSWORD. Las pruebas
de captura crean datos: usar exclusivamente una cuenta y base de pruebas.
