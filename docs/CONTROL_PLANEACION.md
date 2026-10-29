# Control de Planeacion

Actualizado: 20 de octubre de 2026. Esta guia describe codigo implementado,
no solo requisitos. Complementa y actualiza el estado de ALCANCE_INSTITUCIONAL.md.

## Acceso y preparacion

El Titular de Planeación entra al frontend con una cuenta Django que tenga is_superuser=True.
Sus credenciales permanecen fuera de Git. Cambiar solamente `role='superadmin'`
no concede privilegios. El inicio de esa
cuenta abre Control de Planeacion. Un auxiliar con planning_access puede
monitorear y aceptar o devolver entregas en la etapa final de Planeacion,
pero no gestionar cuentas, permisos de envio ni dictamenes de cumplimiento o gobierno.

1. Crear cuentas y asignar perfiles desde Usuarios > Administrar cuentas. Elegir
   **Área de adscripción** del catálogo para permisos y jefaturas; escribir
   **Departamento** como dato institucional que aparecerá en los formularios.
   En Usuarios, seleccionar un director y guardar el grupo de trabajadores de
   su área. El jefe predeterminado se aplica a entregas futuras.
2. Configurar los periodos en Calendario: apertura y cierre para ambos formatos.
   Solo el PAT pide una fecha prevista de evaluación anual como referencia; los
   informes trimestrales no la usan. Además, crear un periodo independiente
   **Evaluación del PAT** con apertura, cierre y captura habilitada. Planeación
   lo abre manualmente; no se asigna como entrega. El responsable podrá evaluar
   su PAT aceptado más reciente dentro de ese plazo, después de que Planeación
   acepte su informe T4. T4 permite elegir corte de diciembre.
3. Guardar el periodo no asigna entregas. En Calendario > Habilitar entregas,
   elegir el periodo y marcar uno, varios o todos los trabajadores y directores
   elegibles. El servidor valida todo el grupo y crea las entregas en una sola
   operacion; toma el jefe inmediato predeterminado de cada cuenta. Si el
   periodo estaba deshabilitado, esta accion habilita tambien su captura.
   Se pueden agregar personas mas tarde sin duplicar entregas ni cambiar
   jefes ya registrados. Las entregas existentes no se eliminan al desmarcar.
   Estas obligaciones, no la lista de archivos recibidos, forman el denominador.
4. Aceptar primero el PAT del ejercicio: trabajador, jefaturas y Titular de Planeación o auxiliar autorizado.
   Después habilitar la entrega trimestral para quienes deban informar. El trabajador entra a Informe
   Trimestral > Entregas y revisiones, elige su PAT aceptado y captura todas
   las actividades programadas para ese trimestre, incluso las no realizadas.

El formulario DP-RG.02 en `/informe-trimestral` guarda un borrador versionado
con sus acciones, avances y PAT de origen. **No se envía directamente**: al
pulsar Preparar envío institucional, el servidor copia la versión guardada a
la entrega asignada y abre su detalle para que el trabajador confirme el envío
al jefe. No copia cambios pendientes de guardar ni permite editar la entrega
por separado de su borrador. La evidencia se conserva solo como enlace HTTPS a
Google Drive; no se suben imágenes ni otros archivos al servidor.

El vínculo entre ambos registros es estable. Mientras la entrega esté en
revisión o aceptada, el borrador queda en solo lectura. Si el jefe o
Planeación devuelve la entrega, el trabajador ve el motivo y las observaciones
por acción en el mismo editor DP-RG.02, corrige, guarda y vuelve a preparar el
envío. Cada envío conserva una instantánea de la versión recibida, incluso si
el trabajador la corrige después. Las observaciones también aparecen junto a
la acción correspondiente del PAT devuelto.

El año del borrador trimestral se fija al crearlo (hora de Ciudad de México) y
no se puede cambiar después. El trabajador elige explícitamente entre sus PAT
del mismo año; el sistema nunca toma por defecto el último editado. El backend
rechaza PAT ajenos, de otra área o de otro ejercicio, y acciones que no
pertenecen al PAT elegido. Los informes guardados conservan su año y vínculo.

No se crean periodos ni entregas ficticias en la base local para llenar graficas.
Sin asignaciones, una persona aparece como Sin asignaciones, no 0% ni 100%.

## Grupos y cinco perfiles

El Titular de Planeación crea cuentas y cambia nombres o contraseñas en Administración.
Solo él configura el calendario y asigna entregas. El director revisa entregas de sus trabajadores asignados y
entrega sus propios formatos a su jefe. El jefe superior solo valida entregas;
ambos pueden dar visto bueno o devolver con motivo. El auxiliar con acceso a
Planeación puede monitorear, devolver y aprobar entregas finales, pero no crear
cuentas ni resolver decisiones reservadas al titular. La etiqueta «Aceptado por
Auxiliar de Planeación» o «Aceptado por Titular de Planeación» distingue la autoridad en la tabla; el
historial registra la cuenta y la hora. El trabajador
elabora, guarda, envía y corrige sus documentos.

En Seguimiento > Usuarios, **Trabajadores por jefe inmediato** muestra los
directores y los trabajadores activos del mismo departamento. Marcar y guardar
un grupo asigna ese director como jefe predeterminado; desmarcar a alguien que
ya dependía de él retira esa relación. El Titular de Planeación puede trasladar un
trabajador desde otro director del área. Se registra el cambio y el servidor
rechaza una lista desactualizada (409). Las entregas ya asignadas conservan
la ruta de revisión que tenían; solo las nuevas toman la relación actual.
Las jefaturas entre áreas dependientes y el jefe del propio director se
configuran en Administración. Véase `docs/JEFES_INMEDIATOS.md`.

Cada cambio de área o jefe exige fecha de vigencia y motivo. Usuarios muestra
el historial de vigencias al Titular de Planeación; los datos heredados se registran con
inicio desconocido en vez de asignarles una fecha ficticia. El campo Inicio de
funciones se registra en la cuenta, separado de la fecha de cambio de jefatura.

## Exenciones y ejercicios anteriores

El Titular de Planeación puede eximir, con motivo auditado, un informe asignado que aún
no se ha enviado. El estado Exento conserva la asignación pero la excluye de
informes esperados, vencidos y del porcentaje de cumplimiento. Revocar la
exención exige un nuevo motivo y devuelve la entrega a Sin enviar. No se puede
eximir un informe ya enviado ni un PAT.

Un informe pendiente de un ejercicio anterior requiere una **reapertura
individual** con fecha límite futura y motivo. Se concede o revoca desde el
detalle de la entrega; no cambia las fechas para otros trabajadores. La
corrección de una devolución sigue permitida según las demás reglas. La
reapertura no suspende el permiso individual de envíos ni omite la obligación
de presentar los trimestres anteriores asignados. Una prórroga ordinaria y una
reapertura histórica son decisiones distintas, registradas por separado.

## Enviar el PAT desde su captura

El trabajador guarda el PAT y utiliza **Enviar al jefe inmediato**, junto a
**Guardar PAT**. La confirmación envía exclusivamente la versión guardada; los
cambios pendientes deben guardarse primero. El servidor utiliza el jefe de la
entrega asignada en Calendario; los nombres y cargos impresos provienen de
los perfiles, no de campos libres en la plantilla.

`POST /api/v1/annual-plans/{id}/submit/` recibe `{ "version": 3 }` y devuelve el
PAT actualizado con su estado de revisión y permiso de edición. Reutiliza
`oversight.services.transition`: no introduce un segundo flujo de aprobación.
La vinculación y el envío son atómicos, con bloqueos de periodo, entrega y PAT.
No crea asignaciones ni reemplaza otro PAT previamente vinculado a la entrega.

Cada jefe da el visto bueno y la entrega pasa al siguiente revisor de la ruta;
el último la envía a Planeación. No hace falta que el trabajador reciba una
autorización para reenviar el mismo archivo.
Si el jefe o Planeación lo devuelve, el trabajador corrige, guarda y vuelve a
enviarlo al jefe. Mientras está en revisión o aceptado no se puede editar.

Los errores de asignación o contenido no cambian el estado. El servidor conserva
los controles de fechas, prórrogas, pausas manuales e informes pendientes. Una
versión obsoleta devuelve 409; no se reintenta automáticamente con otra versión.
El historial registra remitente, fecha y una copia de la versión enviada.

## Indicadores y grafica

Cumplimiento abre el resumen por trabajador, con filtros de ejercicio, trimestre
y persona/area. Cada informe asignado cuenta una vez aunque se reenvie varias veces.
PAT no se mezcla con el conteo de informes trimestrales.

| Indicador | Calculo |
| --- | --- |
| Asignados | Obligaciones trimestrales en el filtro |
| Enviados | Asignados con fecha de envio registrada |
| Sin enviar | Asignados menos enviados |
| Aceptados | Asignados cuyo estado actual es accepted |
| Entrega % (barra azul) | Enviados / asignados * 100 |
| Aceptacion % (barra verde) | Aceptados / asignados * 100 |
| En plazo % | Enviados sin marca de retraso / asignados * 100 |

El denominador incluye todas las asignaciones del filtro, aunque un plazo futuro
aun no haya vencido. Pendientes vencidos es otro conteo, calculado con plazo y
prorrogas. Una devolucion sigue contando como enviada, pero no como aceptada.
La marca de retraso compara el primer envio con el cierre original del periodo.
Una prorroga permite enviar despues del cierre, pero la entrega queda tardia.
Una correccion posterior no vuelve tardia una entrega recibida a tiempo; la
antiguedad de las actividades no modifica la puntualidad del informe.

En la bandeja de Entregas, los indicadores de director y jefe superior cuentan
solo las obligaciones de sus subordinados directos, sin la entrega propia.
Planeacion y auxiliares con monitoreo ven los indicadores del sistema completo.
La tabla conserva los documentos propios para poder consultarlos y atenderlos.

La grafica HTML tiene escala fija 0-100, etiquetas numericas, accesibilidad meter
y tabla equivalente. No calcula un promedio ponderado de metas institucionales.
El resumen se calcula sobre las obligaciones autorizadas por Django, no sobre
cuentas o documentos ajenos. Usuarios desactivados con obligaciones conservan su
registro historico; trabajadores activos sin obligaciones siguen apareciendo.

Avance anual por actividad conserva otro indicador: realizado aceptado / meta
anual del PAT * 100. Solo suma cantidades incrementales de informes aceptados;
no suma unidades incompatibles. Meta cero devuelve No calculable. Este apartado
se muestra en la vista anual, no como un porcentaje trimestral inventado.
La cifra global de acciones cumplidas (por ejemplo, 26 de 30) no se infiere
de ese cociente. El titular de Planeación dictamina cada acción de un PAT
aceptado como cumplida o no cumplida y escribe el fundamento. El panel cuenta
únicamente los dictámenes afirmativos vigentes entre todas las acciones de
PAT aceptados del filtro; muestra por separado los pendientes. Si más tarde
cambia lo realizado mediante informes aceptados, el dictamen se marca para
revisión y deja de contarse hasta que el titular vuelva a confirmarlo. El
auxiliar puede consultarlo, pero no dictaminarlo. Cada decisión conserva actor,
fecha y evento de auditoría, con control de versión.

Exportar resumen y Exportar seguimiento descargan CSV de la vista correspondiente.
Se escapan comillas y se neutralizan valores que pudieran interpretarse como
formulas. Las fechas CSV mantienen ISO/UTC; en pantalla se usa America/Mexico_City.

## Destacados para gobierno

El trabajador marca actividades propuestas para gobierno dentro de su informe.
Desde el primer envio aparecen en Gobierno, separadas del resto; los borradores
no enviados no alimentan esta bandeja. La insignia cuenta informes distintos,
no actividades, y la bandeja muestra sus actividades propuestas individualmente.

Se filtra por ejercicio, trimestre, persona/area y dictamen: aun no aceptado,
pendiente de dictamen, apto o no apto. Entregas tambien permite seleccionar solo
informes ordinarios o destacados. La marca del trabajador nunca aprueba por si
misma un reporte gubernamental.

Solo el Titular de Planeación puede emitir un dictamen sobre un informe aceptado, indicando
motivo. Cada dictamen queda ligado a la version revisada. Una correccion guardada
pero no reenviada no reemplaza lo recibido: la bandeja usa la ultima instantanea
enviada hasta que llegue el reenvio.

## Control individual de envios

Usuarios contiene Envios habilitados por cada cuenta operativa. El checkbox
prepara el cambio; Guardar exige motivo. No modifica is_active, contrasena, rol,
calendario ni privilegios administrativos. No se aplica al PAT, que conserva su
calendario; se aplica a los envios y reenvios de informes trimestrales.

- Deshabilitado: Django rechaza el envio, incluso si es correccion o regularizacion.
- Se permite seguir iniciando sesion, consultar, guardar correcciones y pedir prorroga
  segun las reglas normales de captura. El interruptor no desactiva la cuenta.
- Habilitado: se retira la pausa individual, pero no se reabre un periodo cerrado
  manualmente. El cierre manual del periodo tambien bloquea reenvios.
- Las reglas existentes permiten regularizar informes vencidos con marca tardia
  y corregir devoluciones, siempre que no haya una pausa manual individual o global.

Solo is_superuser puede cambiar este permiso. La API valida version y bloquea la
fila de usuario; un envio y una deshabilitacion simultaneos se serializan. Cada
cambio deja actor, fecha, motivo, valor anterior, nuevo valor y version en WorkflowEvent.
La pantalla muestra el estado vigente, la ultima fecha de cambio y su motivo.

## Remitente y fechas

La tabla de entregas muestra persona y ultimo envio. El detalle tiene acuse con
remitente, primer y ultimo envio, mas una lista de envios/reenvios con hora CDMX.
El jefe y Planeacion consultan el mismo historial autorizado.

Django fija la hora y la identidad; la entrada REST no permite falsificarlas.
Los eventos nuevos conservan ID, usuario y nombre del remitente, fecha y plazo
aplicable. En eventos antiguos sin submitted_at se usa su fecha de creacion;
no se inventa una fecha anterior. Un reenvio no sobrescribe el evento inicial.

## Archivos y API

- backend/accounts/models.py: permiso individual, version, motivo y fecha de cambio.
- backend/oversight/models.py: periodos, obligaciones, prorrogas, dictamenes y eventos.
- backend/oversight/services.py: validacion de permisos y transiciones, instantaneas.
- backend/oversight/views.py: datos autorizados del panel y comandos transaccionales.
- backend/oversight/serializers.py: entradas estrictas, sin campos de identidad/estado.
- frontend/src/features/seguimiento/ControlPage.jsx: filtros, bandejas y composicion.
- ReportSummary.jsx y summary.js: grafica/tabla y conteos puros por persona.
- ActionAssessmentPanel.jsx: dictamen humano anual por accion del PAT.
- PeoplePanel.jsx: controles individuales con confirmacion mediante Guardar.
- DeliveryPanel.jsx: captura, revision, acuse y reenvios.
- api.js: transporte por el cliente HTTP compartido, fechas y CSV.

GET /api/v1/control/ agrega submissions, first_submitted_at, government_candidate,
can_submit y submission_block_reason por obligacion. Los usuarios incluyen el
estado del permiso de enviar informes y report_access_version.

POST /api/v1/control/report-access/{user_id}/ recibe exclusivamente:

```json
{ "version": 1, "enabled": false, "reason": "Pausa solicitada por Planeacion" }
```

403: no Titular de Planeación. 400: motivo vacío/campos ajenos/cuenta del Titular de Planeación como destino.
409: version obsoleta. No hay reintentos automaticos de escrituras.
POST /api/v1/control/action-assessments/{action_id}/ recibe `version` (0 si no
existe dictamen), `fulfilled` y `reason`; solo el Titular de Planeación puede usarlo.
Consultar docs/openapi.yaml para los demas comandos del flujo.

## Verificacion y limites

- 126 pruebas Django, incluyendo permisos, pausa/reanudacion, calendario deshabilitado,
  correcciones, version obsoleta, remitente/fechas y destacados antes de aceptacion.
- 15 pruebas unitarias frontend: adaptadores PAT e informe y formulas del resumen.
- Pruebas Playwright de pantallas en escritorio y movil con datos sinteticos
  interceptados solo en navegador; comprueban barras, filtros, CSV, fechas y checkbox.
- Pruebas de acceso/navegacion con cuentas locales reales, sin generar documentos.
- Las migraciones agregan campos con envio habilitado por defecto y no borran datos.

No se declara listo para produccion: Planeación debe definir el criterio humano
para dictaminar cada acción; faltan la política para actividades posteriores
al corte de diciembre, homologar y aprobar el PDF trimestral contra la plantilla
Word original y pruebas de carga/concurrencia con multiples procesos. Las firmas
electronicas siguen excluidas.
