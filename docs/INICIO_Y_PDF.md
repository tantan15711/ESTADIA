# Panel de inicio y exportacion PAT

Revision de alcance: 23 de septiembre de 2026. El usuario solicita dejar vacio el
Informe Trimestral, con accesos y navegacion funcionales. No simular guardado ni
implementar sus campos institucionales todavia.

## Alcance

El inicio autenticado (`/`) es un panel de trabajo, no el listado de PAT. Presenta
identidad y departamento, acceso a crear PAT, acceso al Informe Trimestral,
borradores recientes. Solo PAT e Informe Trimestral se ofrecen como formularios
vigentes desde el 24 de septiembre. No muestra indicadores inventados.
El logo institucional y el cierre de sesion siguen en la cabecera compartida.

`/pat` conserva el listado, filtros y paginacion de PAT. `/registros` conserva
los borradores de informes y formatos anteriores. No se eliminaron datos existentes,
incluidos los sinteticos de pruebas. Para pruebas posteriores usar una cuenta separada
de las cuentas operativas; no ocultar filas por un prefijo de nombre como medida de seguridad.

El acceso del inicio, la navegacion y el catalogo abren `/informe-trimestral`.
Esa pantalla contiene solamente encabezado, estado Pendiente y regreso al inicio:
el formulario queda vacio. La ruta antigua `/formatos/informe-trimestral/nuevo`
redirige alli. No se envian escrituras ni se presentan botones de guardado falsos.
Los borradores genericos trimestrales anteriores permanecen accesibles desde
`/registros/:id`; no se borraron ni migraron. Su API conserva compatibilidad.

## Archivos y flujo de pantalla

| Archivo | Responsabilidad |
| --- | --- |
| `frontend/src/features/otros/DashboardPage.jsx` | Carga PAT y registros con Promise.allSettled; conserva fuentes disponibles si otra falla; combina las primeras paginas y muestra cinco documentos recientes |
| `frontend/src/features/otros/dashboard.css` | Panel operativo responsive con dos documentos principales y lista de trabajo reciente |
| `frontend/src/features/informe-trimestral/QuarterlyReportPage.jsx` | Pantalla vacia de Informe Trimestral, sin datos simulados ni escritura; punto de entrada del futuro modulo |
| `frontend/src/features/otros/LoginPage.jsx` | Al completar login navega al panel; la sesion se sigue gestionando en AuthContext |
| `frontend/src/components/AppLayout.jsx` | Inicio, PAT, Informe Trimestral, Mis documentos, identidad y cierre de sesion |
| `frontend/src/features/pat/PatSheet.jsx` | Cabecera, datos generales, tabla de 19 columnas y nombres/cargos; mismo orden de DP-RG.01 |
| `frontend/src/features/pat/PatEvaluation.jsx` | Segunda hoja: logros, causas y decisiones, en ese orden; cada logro admite 100 palabras |
| `frontend/src/features/pat/sheet.css` | Hoja de captura con desplazamiento horizontal local en pantallas pequenas; no reorganiza las columnas |
| `frontend/src/features/pat/PatEditorPage.jsx` | Mantiene guardado atomico, versiones, avisos de salida; descarga solo cuando la version visible esta guardada |
| `frontend/src/api/client.js` | Descarga binaria autenticada, maneja errores JSON y libera la URL temporal del navegador |

El PAT completo se presenta seguido, sin pestanas. Los datos generales se repiten
en la segunda hoja como solo lectura para evitar capturar dos valores contradictorios.
El ejercicio Y sigue evaluando Y-1. Las columnas realizado y cumplimiento se muestran
sin dato, NO como cero; al exportar se dejan en blanco hasta disponer de seguimiento.

Los nuevos campos `responsible_position`, `supervisor_name`, `supervisor_position`
y `planning_director_name` son texto documental de hasta 150 caracteres. La migracion
`planning/0002` los agrega con valor vacio; no cambia permisos ni aprueba documentos.
El nombre del responsable procede del mismo campo de datos generales.

## PDF

`GET /api/v1/annual-plans/{id}/pdf/?version=N`

- Requiere sesion y los mismos permisos de lectura del detalle. No publica archivos.
- Falta de version o valor invalido: 400; version distinta: 409; documento ajeno: 404.
- Exito: `application/pdf`, Content-Disposition attachment, Cache-Control private/no-store.
- `planning/renderers.py` acepta `Accept: application/pdf`; errores siguen siendo JSON.
- El boton se deshabilita mientras hay cambios locales: primero Guardar PAT y luego Descargar PDF.
- Se comprueba version antes y despues del render para no entregar silenciosamente otra edicion.

`backend/planning/pdf.py` construye el documento con ReportLab: carta horizontal,
cabecera institucional, datos generales, encabezados agrupados, doce meses,
meta/avance, convenciones N/A y N/E, nombres al pie y evaluacion en hoja separada.
No usa captura de pantalla, ventana de impresion ni Word instalado. El texto es
seleccionable. Las imagenes provienen del Word suministrado; el logo UTP del EMF
usa los porcentajes de recorte definidos en el XML del documento original.

La maquetacion reproduce la distribucion de la plantilla, pero NO usa el motor
tipografico de Word: puede diferir en saltos de linea y espaciados. Se conservaron
encabezados, orden, logos, codigo, revision y pie. Los textos se escapan antes de
convertirse a Paragraph: `<b>` escrito por el usuario es texto, no formato ejecutable.

El ejemplo habitual cabe en dos paginas. Con muchas acciones o narrativas largas,
las tablas continuan en hojas adicionales; no se recorta contenido ni se reduce a
una tipografia ilegible para forzar dos paginas. El encabezado de acciones se repite
y el pie se numera en una segunda pasada. Un PDF descargado es una copia del borrador,
no un documento autorizado o firmado, y no se almacena en una ruta publica.

## Administracion local

Se puede crear una cuenta separada mediante:

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py create_local_admin --username adminlocal --department UUID_DEL_DEPARTAMENTO
```

Solo funciona con DEBUG=True. Crea una clave aleatoria y un superusuario asociado a
un departamento existente. El comando no cambia usuarios existentes ni sobrescribe
el archivo `.local-admin-access.json`, que esta excluido de Git. No publicar ni
reutilizar esa clave en produccion. Para produccion usar `createsuperuser` y la
politica institucional de cuentas. La cuenta operativa `desarrollo` no se eleva.

## Verificacion

- Pruebas Django de permisos PDF, encabezados HTTP, version, persistencia de nombres,
  escape de marcado, textos largos y paginacion, ademas de las regresiones anteriores.
- Playwright verifica inicio, pantalla vacia del informe, regreso y redireccion antigua,
  persistencia de otro formato, PAT, descarga real
  del PDF y conflictos de version en escritorio y movil.
- `scripts/verify_pat_pdf.py` genera ejemplos sinteticos sin modificar la BD, comprueba
  dos hojas y texto final de contenido extenso, y renderiza paginas para inspeccion.
  Requiere ReportLab, pypdf y pypdfium2 solo en el entorno de QA documental.
- Dependencias de exportacion instalables desde `backend/requirements.txt`.

Pendientes: completar Informe Trimestral institucional, reglas globales de cumplimiento,
autorizaciones, catalogos institucionales completos e integracion SIIUP. Firma electronica
permanece expresamente excluida.
