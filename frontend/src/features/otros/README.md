# Inicio, acceso y documentos compartidos

Esta carpeta contiene el resto del frontend, no los formularios nuevos PAT/Trimestral.

- DashboardPage.jsx y dashboard.css: panel inicial y accesos.
- LoginPage.jsx: acceso al sistema.
- RecordsPage.jsx: consulta y busqueda de documentos genericos anteriores.
- RecordEditorPage.jsx: contenedor de edicion de esos documentos.
- FormsPage.jsx: accesos al PAT y al Informe Trimestral vigentes.
- formComponents.js: mapa de componentes para registros anteriores.
- CapacitacionAnualForm.jsx y PlaneacionCuatrimestralForm.jsx: prototipos anteriores,
  fuera del nuevo alcance institucional de dos formularios. Se conservan para
  compatibilidad con datos existentes, no como formularios nuevos a implementar.

El encabezado y menu compartidos estan en ../../components/AppLayout.jsx.
La sesion esta en ../../auth/ y las llamadas al servidor en ../../api/.
