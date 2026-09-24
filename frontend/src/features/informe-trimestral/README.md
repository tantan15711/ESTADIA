# Informe Trimestral

**Empieza por QuarterlyReportPage.jsx.** Es la pantalla actual, conectada a
/informe-trimestral desde el inicio y el menu. No es necesario cambiar App.jsx
para agregar contenido a esta pantalla.

- QuarterlyReportPage.jsx: construir aqui la nueva captura DP-RG.02.
- informe-trimestral.css: estilos exclusivos del formulario; ya esta importado.
- legacy/InformeTrimestralForm.jsx: solo compatibilidad con borradores antiguos.
  NO es la pantalla actual y no debe usarse como plantilla institucional completa.

Por ahora la pantalla sigue vacia, como se acordo. La especificacion del flujo,
permisos y seguimiento esta en ../../../../docs/ALCANCE_INSTITUCIONAL.md.
No simular guardado, aprobaciones ni porcentajes con datos locales. Coordinar
contratos de backend antes de enviar campos; transporte compartido: ../../api/client.js.

No modificar archivos de pat/ para trabajar en el informe. Los controles realmente
compartidos pueden ir en ../../components/, pero no las pantallas completas.
