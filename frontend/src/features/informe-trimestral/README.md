# Informe Trimestral

`QuarterlyReportPage.jsx` controla el borrador DP-RG.02 y `InformeSheet.jsx`
presenta sus campos. `model.js` convierte la respuesta de la API, combina
acciones del PAT con avances capturados y valida el formulario. El PDF se genera
en `generarInformeTrimestralPdf.js`. La ruta `/informe-trimestral` muestra el
listado y **Nuevo informe** abre `/informe-trimestral/nuevo`; los documentos
guardados se abren por su identificador. Los estilos del módulo están en
`informe-sheet.css`.

El área de adscripción viene del catálogo del perfil y determina permisos y
jefaturas. El departamento se escribe manualmente en la cuenta y queda copiado
en `Record.department_text` al crear el borrador; la hoja muestra esa copia.
**Área de trabajo** se fija con el área de adscripción del borrador. **Mes y año**
se fija al mes de su elaboración, incluso cuando el trimestre reportado es otro.
En informes nuevos, el trimestre y ejercicio se fijan por la primera entrega asignada
sin informe, comenzando por 2026; si aún no existe asignación, se muestra
2026/T1 como punto de partida. El servidor conserva el periodo elegido y no lo sustituye por la fecha
de creación. Los informes ya existentes conservan su periodo histórico al reabrirse.
**Elaboró**, la fecha de elaboración y **Vo.Bo.** son de solo lectura. El
servidor toma los nombres del perfil y del jefe inmediato asignado a la
entrega (o del perfil si aún no hay asignación), y fija la fecha al crear el
borrador según la zona horaria de Ciudad de México. Los tres valores se
revalidan al guardar. La fecha de recepción también es de solo lectura: queda
vacía hasta que el Titular o Auxiliar de Planeación acepta la entrega, y toma
la fecha de ese visto bueno en la zona horaria institucional. Si Planeación
reabre el informe, vuelve a quedar vacía hasta la siguiente aceptación.

Desde **Informes trimestrales**, la papelera permite eliminar únicamente un
borrador propio que nunca se envió. Se confirma antes de llamar a
`DELETE /api/v1/records/{id}/` con la versión actual. Si ya estaba preparado
para una entrega, esta sigue asignada pero vuelve a quedar sin informe. Una
versión desactualizada responde 409; un informe enviado o aceptado no ofrece
esta opción.

## PAT de origen y ejercicio

El año de un informe nuevo se toma del periodo asignado; al abrir uno guardado
se toma el año persistido. No hay control para cambiarlo. Mes y año aparece en
lectura como el mes de elaboración, con inicial mayúscula.

Para el trimestre asignado, el editor consulta todos los PAT visibles de ese año,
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
cambio de año de un borrador existente. Se puede guardar un borrador incompleto,
pero para enviarlo debe seleccionarse y guardarse el PAT correspondiente.

## Persistencia y envío

`recordsApi` guarda el formulario, las acciones y el identificador del PAT como
borrador versionado. Cada acción tiene un `entry_id` estable para asociar las
observaciones de revisión aunque se cambie su contenido. **Enviar al jefe
inmediato** exige guardar primero y pide confirmación. Llama a
`POST /api/v1/control/prepare-record/{id}/`, que valida la asignación, el PAT,
las acciones y las versiones; después llama a `POST /api/v1/control/transitions/{id}/`
con `action: submit`. Solo muestra éxito tras la confirmación del servidor.
El PDF se descarga de la versión guardada, no de cambios pendientes.

En revisión, el borrador es de solo lectura. Tras una devolución, sus campos
vuelven a ser editables y las observaciones de cada acción se muestran junto a
ella. Se guarda la corrección y se vuelve a enviar. El historial conserva la
instantánea de cada envío. La evidencia se
registra exclusivamente como enlace HTTPS a Google Drive; no se suben archivos.

`generarInformeTrimestralPdf.js` genera una vista imprimible del informe,
incluidas sus acciones y enlaces. Todavía requiere cotejo y aprobación de
Planeación frente a la plantilla Word DP-RG.02 antes de considerarse oficial.

Las reglas de calendario, permisos y cumplimiento viven en
`docs/CONTROL_PLANEACION.md`. No se deben inferir metas trimestrales dividiendo
la meta anual del PAT; Programado (P) se captura para el trimestre.
