# Control de Planeacion

Actualizado: 7 de octubre de 2026. Esta guia describe codigo implementado,
no solo requisitos. Complementa y actualiza el estado de ALCANCE_INSTITUCIONAL.md.

## Acceso y preparacion

El Superadmin entra al frontend con una cuenta Django que tenga is_superuser=True.
Sus credenciales permanecen fuera de Git. Cambiar solamente role a superadmin
no concede privilegios. El inicio de esa
cuenta abre Control de Planeacion. Un auxiliar con planning_access tambien puede
monitorear, pero no gestionar cuentas, permisos de envio ni dictamenes finales.

1. Crear cuentas y asignar perfiles y departamentos desde Usuarios > Administrar cuentas.
   En Usuarios, seleccionar un director y guardar el grupo de trabajadores de
   su departamento. El jefe predeterminado se aplica a entregas futuras.
2. Configurar los periodos en Calendario: apertura, cierre, evaluacion y plazo
   entre realizacion de actividad y reporte. T4 permite elegir corte de diciembre.
3. Al habilitar el periodo PAT se crean las entregas de todos los trabajadores
   activos con departamento y jefe inmediato predeterminado. Si alguno carece
   de esa relacion, el servidor rechaza la habilitacion e indica su nombre;
   puede guardarse primero el periodo deshabilitado. Guardarlo otra vez incorpora
   trabajadores nuevos sin duplicar entregas ni cambiar jefes ya registrados.
   Los informes trimestrales siguen asignandose individualmente. Estas
   obligaciones, no la lista de archivos recibidos, forman el denominador.
4. Aceptar primero el PAT del ejercicio: trabajador, jefe y Superadmin.
   Después asignar la entrega trimestral. El trabajador entra a Informe
   Trimestral > Entregas y revisiones, elige su PAT aceptado y captura todas
   las actividades programadas para ese trimestre, incluso las no realizadas.

El formulario trimestral parcial en `/informe-trimestral` guarda otro borrador
con periodo, área y descripción de actividades. **No se envía directamente**:
el botón Preparar envío institucional lleva a la entrega oficial. Los demás
campos y adjuntos de aquel borrador aún no persisten en el servidor.

No se crean periodos ni entregas ficticias en la base local para llenar graficas.
Sin asignaciones, una persona aparece como Sin asignaciones, no 0% ni 100%.

## Grupos y cuatro perfiles

El Superadmin crea cuentas y cambia nombres o contraseñas en Administración.
Solo él configura el calendario, asigna entregas y acepta o devuelve la
revisión final. El director revisa entregas de sus trabajadores asignados;
puede dar visto bueno o devolver con motivo. El auxiliar con acceso a
Planeación puede monitorear, pero no aprobar ni crear cuentas. El trabajador
elabora, guarda, envía y corrige sus documentos.

En Seguimiento > Usuarios, **Trabajadores por jefe inmediato** muestra los
directores y los trabajadores activos del mismo departamento. Marcar y guardar
un grupo asigna ese director como jefe predeterminado; desmarcar a alguien que
ya dependía de él retira esa relación. El Superadmin puede trasladar un
trabajador desde otro director del área. Se registra el cambio y el servidor
rechaza una lista desactualizada (409). Las entregas ya asignadas conservan
el jefe que tenían; solo las nuevas toman la relación actual.

## Enviar el PAT desde su captura

El trabajador guarda el PAT y utiliza **Enviar al jefe inmediato**, junto a
**Guardar PAT**. La confirmación envía exclusivamente la versión guardada; los
cambios pendientes deben guardarse primero. El servidor utiliza el jefe de la
entrega asignada en Calendario, no el nombre libre escrito en la plantilla.

`POST /api/v1/annual-plans/{id}/submit/` recibe `{ "version": 3 }` y devuelve el
PAT actualizado con su estado de revisión y permiso de edición. Reutiliza
`oversight.services.transition`: no introduce un segundo flujo de aprobación.
La vinculación y el envío son atómicos, con bloqueos de periodo, entrega y PAT.
No crea asignaciones ni reemplaza otro PAT previamente vinculado a la entrega.

El jefe da el visto bueno y la entrega pasa directamente a Planeación. No hace
falta que el trabajador reciba una autorización para reenviar el mismo archivo.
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
La marca de retraso se conserva cuando algun envio fue tardio por plazo o por
antiguedad de la actividad; reabrir el calendario no borra esa evidencia.

La grafica HTML tiene escala fija 0-100, etiquetas numericas, accesibilidad meter
y tabla equivalente. No calcula un promedio ponderado de metas institucionales.
El resumen se calcula sobre las obligaciones autorizadas por Django, no sobre
cuentas o documentos ajenos. Usuarios desactivados con obligaciones conservan su
registro historico; trabajadores activos sin obligaciones siguen apareciendo.

Avance anual por actividad conserva otro indicador: realizado aceptado / meta
anual del PAT * 100. Solo suma cantidades incrementales de informes aceptados;
no suma unidades incompatibles. Meta cero devuelve No calculable. Este apartado
se muestra en la vista anual, no como un porcentaje trimestral inventado.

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

Solo el Superadmin puede emitir un dictamen sobre un informe aceptado, indicando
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

403: no Superadmin. 400: motivo vacio/campos ajenos/cuenta Superadmin como destino.
409: version obsoleta. No hay reintentos automaticos de escrituras.
Consultar docs/openapi.yaml para los demas comandos del flujo.

## Verificacion y limites

- 70 pruebas Django, incluyendo permisos, pausa/reanudacion, calendario deshabilitado,
  correcciones, version obsoleta, remitente/fechas y destacados antes de aceptacion.
- 9 pruebas unitarias frontend: adaptadores PAT y formulas/denominadores del resumen.
- Pruebas Playwright de pantallas en escritorio y movil con datos sinteticos
  interceptados solo en navegador; comprueban barras, filtros, CSV, fechas y checkbox.
- Pruebas de acceso/navegacion con cuentas locales reales, sin generar documentos.
- Las migraciones agregan campos con envio habilitado por defecto y no borran datos.

No se declara listo para produccion: faltan validacion institucional del indicador
global de actividades, politica definitiva para actividades posteriores al corte
de diciembre, exportacion trimestral fiel al Word y pruebas de carga/concurrencia
con multiples procesos. La captura trimestral operativa no reproduce aun todo el
formato documental DP-RG.02. Las firmas electronicas siguen excluidas.
