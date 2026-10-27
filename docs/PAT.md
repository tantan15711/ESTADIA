# PAT DP-RG.01

La revision visual y exportacion posteriores se documentan en [Inicio y PDF](INICIO_Y_PDF.md).
Ahora `/` es el panel, `/pat` el listado; la captura muestra dos hojas seguidas y
descarga PDF. El documento exportado no equivale a una autorizacion.

## Regla vigente de programado y realizado (octubre de 2026)

En cada acción, **Programado** es el número de meses marcados en la mitad
superior morada del calendario. Durante la evaluación anual, quien elaboró el
PAT marca manualmente los meses **Realizados** en la mitad inferior azul, una
vez que Planeación abre la evaluación y se acepta el informe del cuarto
trimestre. El porcentaje es `(100 / meses programados) × meses realizados`;
si no hay meses programados, se deja sin porcentaje. La página, el PDF y el
panel de dictamen de Planeación usan el mismo conteo. Los informes
trimestrales aceptados no marcan automáticamente meses realizados.

Las metas decimales capturadas anteriormente permanecen en los datos
históricos, pero ya no determinan el avance del PAT ni se editan en la hoja.
Los apartados siguientes documentan decisiones de la primera etapa y pueden
describir reglas históricas sustituidas por esta actualización.

## Alcance confirmado el 22 de septiembre de 2026

Primera entrega: captura y persistencia del Programa Anual de Trabajo, con acciones,
alineaciones, meses, metas anuales y evaluacion narrativa del ano anterior. Se deja
un contrato de consulta para que el futuro Informe Trimestral recupere acciones del PAT.

En esta primera etapa se contemplaban cuatro roles: **Titular de Planeación,
Director, Auxiliar y Trabajador**. El perfil Jefe superior se añadió después;
véase `CONTROL_PLANEACION.md` para el flujo actual.
Jefe inmediato y Planeacion son responsabilidades/ambitos del flujo futuro, no dos
roles nuevos agregados automaticamente.

El usuario confirmo el orden futuro: quien elabora -> jefe inmediato -> Planeacion.
Planeacion marca errores/devuelve para que se corrija y se vuelva a revisar. Las
autorizaciones se posponen expresamente. No hay firma electronica ni endpoints de
enviar, aprobar, devolver, firmar o generar un documento final autorizado en esta fase.

Siguen pendientes la regla de cumplimiento global/parciales y los plazos de entrega.
No se asignaron porcentajes, fechas limite ni semaforos arbitrarios.

## Fuentes y diferencias detectadas

- `DP-RG.01 Programa Anual de Trabajo (PAT).docx`: datos generales, PIDE/CACEI/SEAES, acciones, calendario mensual, unidad, meta y evaluacion narrativa.
- `DP-RG.02 Informe Trimestral.docx`: futuro enlace a la accion, trimestre, programado/realizado, justificacion, impacto, destacado para gobierno y evidencias.
- `Guia de Elaboracion de Informes Trimestrales 2026.pdf`: precarga de lo planeado, alineacion y ejemplos de seguimiento. Pagina 8 muestra (R/P)*100 por accion; no define toda la agregacion anual, casos P=0 o actividades parciales.
- Capturas de aclaracion: PAT del ano Y evalua Y-1; actividades incumplidas pueden realizarse despues y deben conservar identidad para la evaluacion anual.
- Aclaracion directa del usuario: comenzar solo PAT y diferir autorizaciones, sin firma electronica.

La plantilla contiene referencias mezcladas a 2023, 2025 y 2026. No se copiaron esos
anos como constantes. `evaluation_year = year - 1` es derivado en backend y pantalla.
Las filas de ejemplo del Word no se insertan como actividades de todos los usuarios.
Los documentos y capturas originales permanecen fuera del repositorio; no son secretos
de configuracion ni instrucciones para ejecutar operaciones automaticamente.

## Que funciona

- Listado de PAT autorizado, filtro por responsable/ejercicio y paginacion.
- Crear y editar borradores con datos generales y ejercicio entre 2000 y 2100.
- Agregar acciones, conservar numero/UUID, archivar y restaurar sin borrado fisico.
- Programar varios meses (enero-diciembre), unidad y meta anual decimal opcional.
- Seleccionar PIDE, CACEI y SEAES desde referencias administrables en Django admin.
- Capturar logros (maximo 100 palabras por parrafo), causas y decisiones para el ano del nuevo PAT.
- Consultar PAT previos del mismo propietario/area, separados por borrador, sin inventar porcentajes.
- Guardado atomico con auditoria, proteccion de version, errores y avisos de cambios pendientes.
- Consulta de acciones activas por trimestre para el futuro Informe Trimestral.

La captura parcial es valida porque aun es un borrador. No equivale a un PAT aprobado
ni verifica todos los campos que eventualmente se exigiran para envio oficial.
El area/departamento procede de la cuenta; el nombre de responsable y adscripcion
son texto documental, no mecanismos para cambiar propietario o conceder acceso.

## Modelo de datos

```text
User + Department -> AnnualPlan -> PlannedAction -> ActionMonth
                            |           |
                            |           +-> AlignmentReference (PIDE/CACEI/SEAES)
                            +-> PlanEvent
```

| Entidad | Responsabilidad |
| --- | --- |
| AnnualPlan | Propietario/area asignados por servidor; ejercicio, responsable, adscripcion, evaluacion narrativa, version y fechas |
| PlannedAction | UUID estable, numero dentro del PAT, descripcion, unidad, meta ANUAL y referencias; is_active permite archivo/restauracion |
| ActionMonth | Mes 1..12 por accion; unicidad accion/mes y consulta trimestral sin duplicados |
| AlignmentReference | Marco, codigo compuesto, etiqueta, edicion y vigencia; FK protegida |
| PlanEvent | Actor, creacion/actualizacion, version y fecha; no firma ni copia historica completa del contenido |

El contador `AnnualPlan.version` protege todo el agregado. No escribir acciones
desde una nueva ruta sin actualizar ese contador dentro de la misma transaccion.
Numeros archivados no se reutilizan: archivar la accion 1 y crear otra produce 2.
Los informes futuros deben referenciar UUID, no posicion en un arreglo ni texto.

Los meses indican CUANDO se programa, no CUANTO corresponde a cada mes. Una meta
anual de 12 con cuatro meses seleccionados no se transforma automaticamente en
3 por mes. La distribucion y el tratamiento de cumplimiento tardio siguen pendientes.

Se permiten varios borradores de un mismo responsable/area/ejercicio; aun no se ha
definido cual sera el PAT oficial. `prior-year` no los suma ni elige uno silenciosamente.
Al cambiar de ejercicio, la etiqueta de evaluacion cambia, pero la narrativa capturada
se conserva: el autor debe revisarla. Nunca se sustituye por texto generado sin pedirlo.

## Catalogos

Ejecutar `python manage.py seed_pat_catalogs` tras las migraciones. El comando es
idempotente y crea solamente N/A (No aplica) y N/E (No especificado) para los tres
marcos, convenciones presentes en la plantilla. No carga un catalogo institucional
completo porque ese listado oficial no se ha recibido.

El administrador agrega los codigos reales, etiquetas y edicion desde
`/admin/planning/alignmentreference/`. La edicion identifica la fuente/vigencia,
no una regla automatica de fechas. La API de referencias es solo lectura.

Cuando una entrada ya esta usada, `clean()` impide que el admin cambie su significado.
Para actualizarla se desactiva y crea otra version. Los PAT existentes pueden conservar
su referencia inactiva, pero una accion nueva no puede seleccionarla. Las FK PROTECT
impiden borrar referencias usadas. Como en Django en general, `QuerySet.update()`
directo no llama `clean()`: no usarlo para eludir esa regla en nuevos comandos.

## Permisos en esta fase

Se reutiliza la politica conservadora ya probada: trabajador/auxiliar ven y editan lo
propio; director tambien puede leer su departamento, sin editar lo ajeno; superusuario
Django tiene acceso global. El texto de rol superadmin no equivale a is_superuser.

La reunion requiere un ambito ejecutivo de Planeacion y revisores designados, pero
ese circuito se pospone. No se concedieron nuevos privilegios de revision a todos
los auxiliares/directores ni se asumio que el superusuario sea quien aprueba documentos.

## API

Base `/api/v1/`, JSON, sesion y CSRF como el resto de SGOE:

| Metodo | Ruta | Resultado |
| --- | --- | --- |
| GET | `/alignments/` | Referencias activas e inactivas, sin paginacion, para interpretar historicos |
| GET | `/annual-plans/?year=2027&search=nombre&page=1` | Listado de PAT visibles, 25 por pagina |
| POST | `/annual-plans/` | Nuevo borrador y acciones, respuesta 201 |
| GET | `/annual-plans/{uuid}/` | PAT con acciones activas y archivadas |
| PATCH | `/annual-plans/{uuid}/` | Escritura con version; 200 o 409 |
| GET | `/annual-plans/{uuid}/quarterly-source/?quarter=1` | Acciones activas con meses del trimestre, sin duplicar |
| GET | `/annual-plans/prior-year/?year=2027&plan={uuid}` | PAT del ano anterior del propietario/area del PAT autorizado |

En `prior-year`, plan es opcional: sin el se usa la cuenta actual. year es el ano
del PAT NUEVO, no el evaluado. Pasar un plan ajeno fuera del ambito devuelve 404.
Se permite consultar ano previo antes de guardar el nuevo borrador.

Ejemplo de alta parcial:

```json
{
  "year": 2027,
  "responsible_name": "Responsable de ejemplo",
  "affiliation": "Adscripcion de ejemplo",
  "actions": [
    {"description": "Actividad de ejemplo", "unit": "Eventos", "planned_quantity": "2.00", "months": [1, 3, 4]}
  ]
}
```

Ejemplo de PATCH de metadatos:

```json
{"version": 1, "affiliation": "Adscripcion corregida"}
```

Omitir `actions` conserva acciones/calendario. Enviar `actions` significa sincronizar
la lista completa: ausentes quedan archivadas. En cada entrada, incluir id solo para
una accion existente del MISMO PAT; no incluir numero. Una entrada sin id crea otra
accion con numero nuevo. `is_active:true` permite restaurar una existente.
Omitir months en una accion existente conserva su calendario; enviarlo lo reemplaza.

El limite tecnico por solicitud es 200 acciones (incluidas las archivadas enviadas),
100 logros y 10000000000 menos 0.01 como maximo de meta, con dos decimales. No son
reglas institucionales aprobadas. Descripcion: 5000 caracteres; unidad: 150;
responsable/adscripcion: 150; causas/decisiones: 10000.

Los campos de servidor, desconocidos o de avance no implementado se rechazan.
400 indica entrada invalida; 403 sesion/CSRF/permiso/departamento; 404 inexistente o
fuera de ambito; 409 version obsoleta; 405 operacion no disponible. Un 409 no cambia
metadatos, acciones, meses ni auditoria. No reintentar automaticamente incrementando version.

`quarterly-source` devuelve `tracking_available:false` y `quarterly_target:null`.
`prior-year` devuelve `tracking_available:false` y `fulfillment_percentage:null`.
Null expresa que no existe aun ese calculo; NO representa cero cumplimiento.

## Archivos del backend

| Archivo dentro de backend/planning | Donde trabajar |
| --- | --- |
| `models.py` | Estructura, relaciones, restricciones, propiedad evaluation_year y conservacion de referencias usadas |
| `serializers.py` | Lista blanca de entradas, tipos/limites, UUID de acciones, marco correcto y descripciones OpenAPI |
| `services.py` | Sincronizacion de hijos, archivo/restauracion, transacciones y compare-and-swap de version |
| `views.py` | Ambito, filtros, endpoints, seleccion por trimestre y consulta del ano anterior |
| `admin.py` | Catalogos editables, planes/acciones/eventos de solo lectura |
| `management/commands/seed_pat_catalogs.py` | Carga repetible de convenciones N/A y N/E |
| `migrations/0001_initial.py` | Esquema generado, nuevo y aditivo; no convierte borradores del sistema anterior |
| `tests.py` | Seguridad, persistencia, validacion, precarga, archivo, rollback y versiones |

`config/settings.py` registra planning; `config/urls.py` registra los dos recursos.
Se reutilizan `forms_app.permissions` y su error Conflict. Los servicios reciben
datos YA validados y un usuario autorizado por la vista; no son una API publica.

## Archivos del frontend

| Archivo dentro de frontend/src | Responsabilidad |
| --- | --- |
| `features/pat/PatListPage.jsx` | Listado de PAT, filtros y paginacion; el inicio general esta en otros/DashboardPage.jsx |
| `features/pat/PatEditorPage.jsx` | Contenedor, hojas, guardado, PDF y proteccion de salida/409 |
| `features/pat/PatSheet.jsx` | Datos generales, acciones, calendario y nombres en orden Word |
| `features/pat/PatEvaluation.jsx` | Narrativa del ano anterior sin inventar indicadores |
| `features/pat/model.js` | Adaptadores puros, lista blanca de payload, meses, conteo de palabras |
| `features/pat/model.test.js` | Pruebas unitarias sin cuenta ni navegador |
| `features/pat/pat.css` | Estilos PAT responsivos que reutilizan tokens existentes |
| `api/client.js` | patApi reutiliza transporte, cookies, CSRF y errores existentes |

Rutas: `/` panel; `/pat` listado PAT; `/pat/nuevo` alta; `/pat/:id` captura/consulta. Los prototipos
anteriores siguen en `/formatos` y `/registros`; no se borraron registros ni se hizo
una conversion automatica de Capacitacion Anual a PAT.

Los hijos reciben datos/onChange/disabled; no hacen guardados independientes.
Las claves temporales de acciones solo sirven para React y no viajan como IDs de BD.
Los importes decimales se envian como texto para evitar redondeos de JavaScript.
Ante cambios sin guardar se solicita confirmacion para navegacion, cierre y logout;
son advertencias, no autoguardado ni recuperacion tras cerrar el navegador.

## Pruebas y mantenimiento

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py spectacular --file ../docs/openapi.yaml --validate --fail-on-warn
cd ../frontend
pnpm test:unit
pnpm build
# Cuenta/base de pruebas y ambos servidores activos; ver README para las variables.
pnpm test:e2e
```

`e2e/pat.spec.js` verifica captura, persistencia, ano previo, archivo/restauracion,
UUID estable, conflicto con otra escritura y conservacion de la captura en pantalla.
Corre en escritorio y movil. Crea borradores sinteticos persistentes; no ejecutar
contra produccion. Las pruebas Django usan BD temporal; no prueban carga PostgreSQL.

## Bases del Informe Trimestral y pendientes

El futuro informe debe relacionar cada avance con PlannedAction, identificar su
trimestre y separar las actividades adicionales. La realizacion tardia debe seguir
la misma identidad sin contar dos veces el cumplimiento anual. Falta acordar como
representar cantidades parciales, distribucion de metas, versiones oficiales y cierre.

La guia pide descripcion, justificacion, fecha tentativa, impacto/beneficiarios,
destacado para gobierno, fecha de realizacion y evidencia (hasta dos fotos en el
documento y enlace de carpeta, con documentos PDF posibles). Esos campos se documentan
para la etapa de informes, no se habilitan anticipadamente en la captura del PAT.

Antes de autorizaciones se requiere el organigrama, asignacion de jefes/revisores,
ambito de Planeacion y permisos por etapa. Antes de calculos se debe confirmar la
regla global y sus casos limite; antes de plazos, el calendario y las prorrogas.
La exportacion PDF DP-RG.01 se incorporo en la revision visual. Exportacion DP-RG.02,
integracion SIIUP e IA siguen pendientes. Firma electronica esta excluida, no meramente activada a futuro.
