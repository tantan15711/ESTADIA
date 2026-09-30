# Informe Trimestral

**Empieza por QuarterlyReportPage.jsx.** Es la pantalla actual, conectada a
/informe-trimestral desde el inicio y el menu. No es necesario cambiar App.jsx
para agregar contenido a esta pantalla.

- QuarterlyReportPage.jsx: entrada al seguimiento filtrado a informes trimestrales.
- ../seguimiento/DeliveryPanel.jsx: captura operativa, avances y envio a revision.
- informe-trimestral.css: estilos exclusivos del formulario; ya esta importado.
- legacy/InformeTrimestralForm.jsx: solo compatibilidad con borradores antiguos.
  NO es la pantalla actual y no debe usarse como plantilla institucional completa.

La pantalla ya no esta vacia: muestra obligaciones asignadas y permite capturar
avances contra el PAT aceptado. No equivale aun a una exportacion fiel del Word.
Flujo, permisos y limites estan en ../../../../docs/CONTROL_PLANEACION.md.
No simular guardado, aprobaciones ni porcentajes con datos locales. Coordinar
contratos de backend antes de enviar campos; transporte compartido: ../../api/client.js.

No modificar archivos de pat/ para trabajar en el informe. Los controles realmente
compartidos pueden ir en ../../components/, pero no las pantallas completas.
