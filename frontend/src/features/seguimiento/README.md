# Seguimiento institucional

Modulo compartido por Planeacion y las bandejas personales. ControlPage es el
inicio de los perfiles que no capturan formatos. Para ellos, /seguimiento
redirige a Inicio conservando la consulta de entrega; los perfiles que capturan
mantienen Entregas como apartado independiente. Quienes no capturan usan la misma
vista en /pat y /informe-trimestral, filtrada por tipo de entrega. Ambas muestran
Entregas, Documentos guardados y Prórrogas. Los documentos guardados se consultan
por la API propia de cada formato, incluso si aún no tienen entrega asignada.
En /seguimiento, Entregas reúne PAT e Informes Trimestrales asignados y permite
filtrarlos por formato. Sin periodos y asignaciones de Planeación, la bandeja
permanece vacía; los borradores no equivalen a entregas solicitadas.

| Archivo | Responsabilidad |
| --- | --- |
| ControlPage.jsx | Datos, filtros, secciones y seleccion de entrega |
| SavedDocumentsPanel.jsx | Archivo paginado del formato seleccionado |
| ReportSummary.jsx | Grafica accesible y tabla de informes por persona |
| ActionAssessmentPanel.jsx | Acciones anuales de PAT aceptados, filtrables por rol y persona |
| summary.js | Conteos puros, filtros y porcentajes sin duplicar reenvios |
| summary.test.js | Denominadores, ausencia de asignaciones e identidad por ID |
| PeoplePanel.jsx | Permiso individual de envio con motivo y version |
| CalendarPanel.jsx | Periodos y selección múltiple de destinatarios |
| DeliveryPanel.jsx | Captura/revision, acuse e historial de envios |
| api.js | Llamadas REST, zona horaria institucional y exportacion CSV |
| control.css | Estilos exclusivos, barras y tablas responsive |

No guardar estados ni permisos en localStorage. can_submit solo orienta el boton:
Django vuelve a comprobar permisos, versiones y calendario. Un error conserva el
contenido capturado; el usuario debe resolver un conflicto 409 antes de reenviar.

Reglas, formulas, contratos y limites: [Control de Planeacion](../../../../docs/CONTROL_PLANEACION.md).
No confundir avance de actividades con porcentaje de informes enviados.

El jefe puede devolver con un motivo general o con observaciones sobre acciones
concretas del PAT (debajo de cada acción en la hoja de revisión) y renglones del
informe. Las marcas quedan en el evento de devolución y se muestran al
responsable mientras corrige y al revisor que las pidió hasta su visto bueno.
Los revisores posteriores reciben la hoja limpia; el historial las conserva.
El auxiliar con **Monitoreo de Planeación** puede devolver o aceptar la entrega
final cuando ya llegó a Planeación. La tabla distingue «Aceptado por Auxiliar de Planeación» de
«Aceptado por Titular de Planeación»; el evento conserva actor y hora exactos. Los
informes asignados se presentan en orden trimestral dentro del mismo ejercicio;
uno anterior sin enviar o en corrección bloquea el envío del posterior.

La exención justificada y la reapertura histórica individual son decisiones del
Titular de Planeación en el detalle de una entrega. Una exención no cuenta en el denominador
de informes esperados y puede revocarse con motivo. La reapertura tiene vencimiento
y permite presentar un informe de un ejercicio anterior sin abrir todo el periodo;
no equivale a una prórroga ordinaria. El historial conserva ambas decisiones.
Los cambios de jefatura también exigen fecha de vigencia y motivo en Usuarios.
