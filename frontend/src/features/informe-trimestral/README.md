# Informe Trimestral

`QuarterlyReportPage.jsx` controla el borrador DP-RG.02 y `InformeSheet.jsx`
presenta sus campos. `model.js` convierte la respuesta de la API, combina
acciones del PAT con avances capturados y valida el formulario. El PDF se genera
en `generarInformeTrimestralPdf.js`; `QuarterlyReportListPage.jsx` recupera
borradores guardados. Los estilos del módulo están en `informe-sheet.css`.

El área de adscripción viene del catálogo del perfil y determina permisos y
jefaturas. El departamento se escribe manualmente en la cuenta y queda copiado
en `Record.department_text` al crear el borrador; la hoja muestra esa copia.

Desde **Informes guardados**, la papelera permite eliminar únicamente un
borrador propio que nunca se envió. Se confirma antes de llamar a
`DELETE /api/v1/records/{id}/` con la versión actual. Si ya estaba preparado
para una entrega, esta sigue asignada pero vuelve a quedar sin informe. Una
versión desactualizada responde 409; un informe enviado o aceptado no ofrece
esta opción.

## PAT de origen y ejercicio

El año de un informe nuevo se fija con la fecha institucional de Ciudad de
México; al abrir uno guardado se toma el año persistido. No hay control para
cambiarlo. El campo Mes y año solo admite meses de ese mismo ejercicio.

Al elegir el trimestre, el editor consulta todos los PAT visibles de ese año,
incluso si la lista tiene varias páginas, y conserva solo los propios. Ninguno
se escoge automáticamente por fecha de actualización. La persona elige el PAT
correcto en **PAT de este informe**; entonces se cargan únicamente sus acciones
programadas para ese trimestre. La elección `pat_plan_id` queda en el borrador
y se recupera al volver a abrirlo. Cambiar de trimestre elimina las acciones
vinculadas al PAT anterior; cambiar de PAT conserva avances solo en acciones
que tengan el mismo identificador. Si había captura en otras acciones, se
solicita confirmación antes de reemplazarlas.

El backend verifica que el PAT corresponda al mismo responsable, departamento
y año, y que las acciones vinculadas sigan activas en él. Rechaza también un
cambio de año de un borrador existente. Sin PAT no se puede guardar desde esta
pantalla; se debe registrar el PAT correspondiente primero.

## Persistencia y envío

`recordsApi` guarda el formulario, las acciones y el identificador del PAT como
borrador versionado. Cada acción tiene un `entry_id` estable para asociar las
observaciones de revisión aunque se cambie su contenido. **Preparar envío
institucional** exige guardar primero y llama a
`POST /api/v1/control/prepare-record/{id}/`. Django comprueba la entrega
asignada, el PAT aceptado, las acciones y la versión del borrador; luego copia
la captura a la entrega y vincula ambos registros. La pantalla abre el detalle
de esa entrega, donde el trabajador confirma el envío al jefe inmediato.

En revisión, el borrador es de solo lectura. Tras una devolución, sus campos
vuelven a ser editables y las observaciones de cada acción se muestran junto a
ella. Se guarda la corrección y se repite Preparar envío institucional antes de
reenviar. El historial conserva la instantánea de cada envío. La evidencia se
registra exclusivamente como enlace HTTPS a Google Drive; no se suben archivos.

`generarInformeTrimestralPdf.js` genera una vista imprimible del informe,
incluidas sus acciones y enlaces. Todavía requiere cotejo y aprobación de
Planeación frente a la plantilla Word DP-RG.02 antes de considerarse oficial.

Las reglas de calendario, permisos y cumplimiento viven en
`docs/CONTROL_PLANEACION.md`. No se deben inferir metas trimestrales dividiendo
la meta anual del PAT; Programado (P) se captura para el trimestre.
