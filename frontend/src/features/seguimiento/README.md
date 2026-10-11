# Seguimiento institucional

Modulo compartido por Planeacion y las bandejas personales. ControlPage es el
inicio del Superadmin/auxiliar autorizado; todos pueden abrir /seguimiento con
el alcance que Django les conceda. La ruta /informe-trimestral filtra este modulo.

| Archivo | Responsabilidad |
| --- | --- |
| ControlPage.jsx | Datos, filtros, secciones y seleccion de entrega |
| ReportSummary.jsx | Grafica accesible y tabla de informes por persona |
| summary.js | Conteos puros, filtros y porcentajes sin duplicar reenvios |
| summary.test.js | Denominadores, ausencia de asignaciones e identidad por ID |
| PeoplePanel.jsx | Permiso individual de envio con motivo y version |
| CalendarPanel.jsx | Periodos y asignaciones explicitas |
| DeliveryPanel.jsx | Captura/revision, acuse e historial de envios |
| api.js | Llamadas REST, zona horaria institucional y exportacion CSV |
| control.css | Estilos exclusivos, barras y tablas responsive |

No guardar estados ni permisos en localStorage. can_submit solo orienta el boton:
Django vuelve a comprobar permisos, versiones y calendario. Un error conserva el
contenido capturado; el usuario debe resolver un conflicto 409 antes de reenviar.

Reglas, formulas, contratos y limites: [Control de Planeacion](../../../../docs/CONTROL_PLANEACION.md).
No confundir avance de actividades con porcentaje de informes enviados.
