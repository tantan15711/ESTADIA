# Informe Trimestral

**Empieza por QuarterlyReportPage.jsx.** Es la pantalla actual, conectada a
/informe-trimestral desde el inicio y el menu. No es necesario cambiar App.jsx
para agregar contenido a esta pantalla.

- QuarterlyReportPage.jsx: formulario aportado por el equipo, integrado el 7 de octubre de 2026.
- ../seguimiento/DeliveryPanel.jsx: captura operativa y envío a revisión del panel de Planeación; no se modifica con esta integración.
- informe-trimestral.css: estilos exclusivos del formulario; ya esta importado.
- legacy/InformeTrimestralForm.jsx: solo compatibilidad con borradores antiguos.
  NO es la pantalla actual y no debe usarse como plantilla institucional completa.

## Alcance del código integrado

La pantalla contiene ocho secciones: periodo, planeación, avance, información
cuantitativa, actividad destacada, fecha, evidencias y revisión. El CSS está
limitado a `.informe-trimestral`; sus reglas duplicadas se consolidaron sin cambiar
los valores finales del diseño entregado.

**Guardar borrador** usa la API real de registros: busca `informe-trimestral`
en `formsApi.list()`, crea el registro y navega a `/informe-trimestral/:id`.
La ruta de detalle recupera el registro desde `recordsApi.get`, incluso después
de recargar la página. Los cambios posteriores usan su versión para actualizar
el mismo borrador. Los datos previos de `data` se conservan al actualizarlo.
Solo persiste el título, año, trimestre, área y descripción de actividades.
Los demás campos y archivos seleccionados todavía no se guardan; la pantalla
lo indica antes de la captura. Los registros ajenos autorizados son de solo lectura.

`/informe-trimestral/guardados` lista exclusivamente informes trimestrales
autorizados por la API, con búsqueda, año y paginación. PAT tiene su propio
listado en `/pat`. Los accesos desde inicio y Mis documentos llevan al editor
correspondiente a cada registro.

**Preparar envío institucional** abre `/informe-trimestral/entregas`, donde se
capturan las actividades vinculadas al PAT y se realizan los envíos y revisiones
reales del módulo de seguimiento. El borrador parcial de esta pantalla no se
transfiere automáticamente a esa entrega: son registros separados hasta que
se acuerde un contrato completo de datos para el formulario trimestral.
La selección de fotografías limita a dos archivos, pero no los sube al servidor.

Esta integración reemplaza la entrada trimestral al panel de seguimiento por el
formulario recibido. El flujo institucional sigue en el módulo de seguimiento;
este formulario aún no está conectado a sus obligaciones, revisores o destacados
para gobierno. No equivale a una exportación fiel del Word.

Flujo, permisos y limites estan en ../../../../docs/CONTROL_PLANEACION.md.
No simular guardado, aprobaciones ni porcentajes con datos locales. Coordinar
contratos de backend antes de enviar campos; transporte compartido: ../../api/client.js.

No modificar archivos de pat/ para trabajar en el informe. Los controles realmente
compartidos pueden ir en ../../components/, pero no las pantallas completas.
