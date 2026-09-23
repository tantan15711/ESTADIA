# Frontend SGOE

Guia de arquitectura, flujos y mantenimiento: [Documentacion del codigo](../docs/CODIGO.md).

Abrir esta carpeta en VS Code. Ejecutar `pnpm install --frozen-lockfile` y `pnpm dev`. Django debe correr en `http://127.0.0.1:8000`; no se usa autenticacion simulada. El README de la raiz explica como instalar el backend y crear una cuenta.

## Donde editar

El PAT nuevo es la pantalla inicial. Editar `src/pages/PatListPage.jsx`,
`src/pages/PatEditorPage.jsx` y `src/features/pat/`; contrato y guia por archivo en
[docs/PAT.md](../docs/PAT.md). `pnpm test:unit` prueba sus adaptadores puros.
Los archivos de la tabla siguiente corresponden a la base y formatos anteriores.

| Trabajo | Archivo |
| --- | --- |
| Login | `src/pages/LoginPage.jsx` |
| Navegacion y encabezado | `src/components/AppLayout.jsx` |
| Catalogo de formatos | `src/pages/FormsPage.jsx` |
| Busqueda de registros | `src/pages/RecordsPage.jsx` |
| Guardado y metadatos comunes | `src/pages/RecordEditorPage.jsx` |
| Planeacion Cuatrimestral | `src/features/forms/PlaneacionCuatrimestralForm.jsx` |
| Capacitacion Anual | `src/features/forms/CapacitacionAnualForm.jsx` |
| Informe Trimestral | `src/features/forms/InformeTrimestralForm.jsx` |
| Estilos compartidos | `src/styles.css` |
| Contrato de llamadas | `src/api/client.js` |

Los componentes de formato reciben `{ data, onChange, disabled }`. Usar `onChange({ ...data, campo: valor })` y respetar `disabled`. El contenedor maneja titulo, ejercicio, periodo y version; no duplicar esas responsabilidades en cada formulario.

Antes de agregar un campo persistente, acordar su nombre, tipo y validacion con backend. El servidor rechaza claves no declaradas. Los campos de los esqueletos NO reemplazan los formatos oficiales. La referencia de la API es `../docs/openapi.yaml` y `../docs/API.md`.

Los estados de error, carga, vacio, solo lectura y conflicto de version ya existen. Mantenerlos al cambiar el diseno. No almacenar usuarios, contrasenas o tokens de sesion en localStorage. Toda llamada pasa por `src/api/client.js`.

`pnpm build` verifica la compilacion. `pnpm test:e2e` requiere los servidores activos y variables E2E_USERNAME/E2E_PASSWORD. No ejecutar pruebas de navegador contra produccion.
