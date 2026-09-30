# Codigo y arquitectura de SGOE

## Actualizacion PAT del 22 de septiembre de 2026

Se agrego la aplicacion `backend/planning` y la captura PAT en `frontend/src/features/pat`
y sus paginas. El detalle completo de modelos, funciones, componentes, reglas y
contratos nuevos esta en [PAT DP-RG.01](PAT.md). El panel inicial, la descarga PDF y
la pantalla reservada del Informe Trimestral se detallan en [Inicio y PDF](INICIO_Y_PDF.md).
El listado PAT ahora esta en `/pat`; el catalogo anterior permanece en `/formatos`.

Las secciones siguientes describen la base comun y los borradores genericos anteriores.
El PAT nuevo es relacional y no se guarda como un Record generico. Los permisos se
mantienen conservadores; autorizaciones, plazos y formulas globales siguen pendientes.

Esta guia describe la implementacion actual, no una especificacion institucional aprobada.
Complementa el [inicio local](../README.md), el [contrato API](API.md) y las [decisiones pendientes](DECISIONES.md).
Los comentarios y docstrings del codigo explican las reglas cerca de su implementacion.

## Alcance real

Implementado: sesiones reales, usuarios y departamentos, tres definiciones de formato,
creacion/consulta/edicion de borradores, filtros, paginacion, control de version,
auditoria basica y administrador de Django.

No implementado: formularios institucionales completos, exportacion Word/PDF, archivos
adjuntos, firmas, CAPTCHA, aprobaciones, autoguardado, SSO o integracion con SIIUP.
No hay eliminacion de borradores por API ni registro publico de usuarios.

## Nombres de usuario

El campo `User.username` admite espacios normales entre palabras, por ejemplo
`Servicios Escolares`, ademas de los caracteres anteriores (letras Unicode,
numeros y @/./+/-/_). `SpacedUsernameValidator` en `accounts/validators.py`
rechaza tabulaciones, saltos de linea y nombres formados solo por espacios.
El alta y la edicion del admin conservan el limite de 150 caracteres y la unicidad.
Los formularios recortan espacios exteriores; no se colapsan espacios internos
ni se cambia automaticamente el uso de mayusculas. Se inicia sesion con el nombre
guardado completo. No se renombran usuarios existentes ni se cambian sus claves.
Las pruebas de formularios y login estan en `accounts/test_usernames.py`.

## Validacion de contrasenas

`backend/config/settings.py` configura `AUTH_PASSWORD_VALIDATORS`: minimo 6
caracteres y, mediante `backend/accounts/validators.py`, al menos una letra
(mayuscula o minuscula) y un numero. Se permiten simbolos sin exigirlos.
Se conservan los validadores de contrasenas comunes y similitud con el usuario.

Los formularios de alta y cambio de clave del administrador usan esta politica,
al igual que `create_dev_user` y las claves generadas por `create_local_admin`.
`createsuperuser` tambien consulta los validadores, aunque Django permite omitir
sus advertencias por confirmacion explicita en la terminal. Las llamadas directas
al ORM (`create_user`, `set_password`) no validan la politica automaticamente:
un nuevo flujo de alta debe llamar a `validate_password` antes de guardar.
Las cuentas existentes no cambian y el login no revalida la composicion de claves.
No requiere migraciones. Las pruebas estan en `backend/accounts/test_password_validation.py`.

## Tecnologias

| Tecnologia | Uso concreto |
| --- | --- |
| Python y Django 5.2 | Modelos, ORM, migraciones, sesiones, validacion de cuentas y admin |
| Django REST Framework | Serializers, vistas JSON, permisos, paginacion y limitacion de login |
| drf-spectacular | Genera OpenAPI desde vistas/serializers y publica Swagger |
| django-environ | Lee configuracion de entorno y DATABASE_URL |
| jsonschema | Valida `Record.data` con JSON Schema Draft 2020-12 |
| SQLite / PostgreSQL | SQLite local por defecto; PostgreSQL configurable con psycopg |
| WhiteNoise / Waitress | Middleware de estaticos y servidor WSGI instalado; no despliegue automatico |
| React 19 y JavaScript/JSX | Interfaz basada en componentes y estado; no se usa TypeScript |
| React Router 7 | Rutas de la SPA y bloqueo de navegacion con cambios pendientes |
| Vite 7 | Servidor de desarrollo, proxy API y compilacion del frontend |
| Lucide React / CSS | Iconos y estilos propios; no hay framework CSS adicional |
| pnpm / Playwright | Dependencias frontend y escenario E2E en escritorio/movil |
| PowerShell / Docker Compose | Arranque local y PostgreSQL opcional, respectivamente |

Las versiones exactas del backend estan en [requirements.txt](../backend/requirements.txt).
El frontend declara rangos en [package.json](../frontend/package.json) y fija la resolucion
en [pnpm-lock.yaml](../frontend/pnpm-lock.yaml). No cambiar versiones al documentar codigo.

## Recorrido de una solicitud

```text
Navegador: React en 127.0.0.1:5173
  -> src/api/client.js: JSON + cookies + CSRF si escribe
  -> proxy /api de Vite (solo desarrollo)
  -> Django config/urls.py
  -> sesion y permisos -> vista -> serializer
  -> ORM -> SQLite o PostgreSQL
  <- JSON con datos/version o error
  <- React actualiza la pantalla
```

La API es la autoridad sobre permisos y persistencia. Ocultar un boton no concede
ni elimina permisos del servidor. Los componentes de formulario no acceden a la BD.
React llama rutas relativas `/api/v1/`; no conoce claves de base de datos.

## Mapa del backend

Rutas relativas a `backend/`:

| Archivo | Responsabilidad y punto de cambio |
| --- | --- |
| [manage.py](../backend/manage.py) | Entrada de CLI: runserver, migrate, test y comandos propios |
| [config/settings.py](../backend/config/settings.py) | Entorno, BD, aplicaciones, middleware, sesiones, DRF y OpenAPI |
| [config/urls.py](../backend/config/urls.py) | Prefijo `/api/v1/`, router de recursos, autenticacion y admin |
| [config/wsgi.py](../backend/config/wsgi.py), [config/asgi.py](../backend/config/asgi.py) | Exportan `application` para servidores; no los inician |
| [accounts/models.py](../backend/accounts/models.py) | Department, User y manager que alinea el rol del superusuario |
| [accounts/admin.py](../backend/accounts/admin.py) | Alta/edicion de usuarios con rol y departamento |
| [accounts/serializers.py](../backend/accounts/serializers.py) | Entrada de login, identidad publica y contratos de respuesta |
| [accounts/views.py](../backend/accounts/views.py) | Salud, CSRF, login, logout y usuario actual |
| [accounts/tests.py](../backend/accounts/tests.py) | Ocho pruebas de autenticacion, sesion, CSRF y throttle |
| [forms_app/models.py](../backend/forms_app/models.py) | FormDefinition, Record y AuditEvent |
| [forms_app/registry.py](../backend/forms_app/registry.py) | Schemas iniciales usados solo al sembrar formatos ausentes |
| [forms_app/permissions.py](../backend/forms_app/permissions.py) | Filtrado de registros visibles y permiso de escritura |
| [forms_app/serializers.py](../backend/forms_app/serializers.py) | Validacion del contrato, calendario y contenido JSON |
| [forms_app/views.py](../backend/forms_app/views.py) | Listado/detalle, filtros y escrituras atomicas con auditoria |
| [forms_app/admin.py](../backend/forms_app/admin.py) | Consulta administrativa de formatos, borradores y eventos, sin edicion |
| [forms_app/tests.py](../backend/forms_app/tests.py) | Diecinueve pruebas de negocio, aislamiento y versionado |
| [seed_catalogs.py](../backend/forms_app/management/commands/seed_catalogs.py) | Crea Planeacion Educativa y formatos faltantes; no sobreescribe |
| [create_dev_user.py](../backend/forms_app/management/commands/create_dev_user.py) | Crea un trabajador solo con DEBUG y clave validada desde el entorno |

Los `__init__.py` vacios marcan paquetes de Python: no contienen reglas de negocio.
Los de `management/commands/` permiten descubrir los comandos de `manage.py`.
Las migraciones `accounts/migrations/0001_initial.py` y
`forms_app/migrations/0001_initial.py` son el historial inicial del esquema,
incluidas relaciones, indices y restricciones. No reescribir migraciones aplicadas
para cambiar una base existente: crear migraciones nuevas y revisarlas.

## Modelos y persistencia

```text
Department <- User.department
Department <- Record.department
User       <- Record.owner
FormDefinition <- Record.form
Record     <- AuditEvent.record
User       <- AuditEvent.actor
```

| Modelo | Datos y reglas relevantes |
| --- | --- |
| Department | UUID y nombre unico de hasta 150 caracteres |
| User | Hereda identidad/contrasena de AbstractUser; role y department opcional |
| FormDefinition | Codigo slug como PK, nombre, periodos, schema_version, data_schema e is_active |
| Record | UUID, formato, propietario, departamento, titulo, ejercicio, periodo, data JSON y estado draft |
| AuditEvent | Registro, actor, accion created/updated, version resultante y fecha; no guarda el contenido anterior |

`Record.title` admite 180 caracteres, `year` va de 2000 a 2100 y `period` de 1 a 4.
Ademas, el periodo no puede superar `FormDefinition.periods_per_year`.
La BD impone ejercicio, periodo general y estado draft; el serializer aplica el
calendario especifico, el JSON Schema y la validacion de solicitudes.
Las relaciones usan PROTECT para impedir eliminar objetos referenciados.

El propietario y departamento del registro se asignan al crearlo. Cambiar despues
el departamento de una cuenta no traslada automaticamente sus registros.
El listado ordena por actualizacion descendente y UUID como desempate; usa indices
de propietario/formato/ejercicio y departamento/ejercicio.

### Dos versiones distintas

- `schema_version`: estructura de datos con la que se creo el borrador. Debe coincidir con el catalogo para editarlo.
- `version`: contador de escrituras. Empieza en 1 y aumenta en cada PATCH exitoso, aunque los valores enviados no cambien.

La auditoria comparte transaccion con la escritura. Un fallo revierte ambas.
No es un historial restaurable ni una bitacora inmutable frente a acceso directo a BD.

## Permisos

Politica inicial pendiente de validacion institucional:

| Identidad | Lectura | Edicion |
| --- | --- | --- |
| Trabajador | Registros propios | Registros propios |
| Auxiliar | Registros propios | Registros propios |
| Director | Propios y del departamento asignado | Solo propios |
| Superusuario Django (`is_superuser`) | Todos | Todos |

Toda creacion exige departamento asignado, incluso para superusuarios.
`role='superadmin'` no equivale a `is_superuser=True`. `is_staff` controla acceso
al admin y tampoco se deduce del rol. Las cuentas operativas no necesitan esas banderas.

`visible_records()` restringe el queryset antes de buscar el UUID: fuera de alcance
se responde 404. `RecordPermission` deja pasar lecturas de ese queryset y comprueba
`can_edit()` para escrituras. No reutilizar ese permiso sin el filtro de visibilidad.
El campo `can_edit` de la respuesta ayuda a React, pero no reemplaza estas comprobaciones.

## Sesion y seguridad

1. `AuthProvider` consulta `/auth/me/`. Un 403/401 significa que no hay sesion utilizable; otros fallos se muestran como error.
2. Antes de escribir, `client.js` obtiene `/auth/csrf/` si no tiene token en memoria.
3. El login envia usuario/contrasena y `X-CSRFToken`. El servidor exige CSRF incluso para visitantes anonimos.
4. Django autentica, crea/rota la sesion y devuelve usuario y token CSRF renovado.
5. Las llamadas siguientes incluyen cookies del mismo origen. La clave de sesion no se expone a React.
6. El logout valida sesion/CSRF, invalida la sesion en servidor y devuelve 204. Solo entonces React elimina su usuario.

Cookies de sesion y CSRF: HttpOnly, SameSite=Lax y Secure cuando DEBUG=False.
El plazo configurado de la cookie de sesion es ocho horas; no se implementa renovacion
periodica de identidad desde React. No se usan JWT ni localStorage para autenticacion.
Ante 403, el cliente descarta el token CSRF para obtener otro en el siguiente intento;
no repite automaticamente la escritura fallida.

El limite de login es 10/minuto mediante el throttle de DRF. La cache predeterminada
es local al proceso: no equivale a una proteccion distribuida o a un bloqueo permanente
de cuentas. `/health/` solo prueba el proceso HTTP, no conectividad a BD.

## Creacion, validacion y conflictos

1. El editor carga catalogo y, si existe `:id`, el registro autorizado.
2. Un componente de formato entrega el nuevo objeto `data`; el editor marca cambios pendientes.
3. Al crear, React envia formato, titulo, ejercicio, periodo y data. El servidor rechaza owner, department, status y schema_version enviados por el cliente.
4. El serializer valida campos comunes, formato activo, calendario y schema JSON. Acepta contenido parcial de borrador, no entrega final.
5. La vista asigna propietario/departamento/version de contrato y guarda registro y auditoria en una transaccion.
6. Al editar, React agrega la `version` recibida. La vista hace UPDATE con condiciones UUID y version esperada, e incrementa version en la misma operacion.
7. Si ninguna fila coincide, responde 409 sin guardar ni crear auditoria. React conserva el contenido en pantalla y ofrece recargar, avisando que lo descartara.

El serializer limita `data` a 100000 bytes de JSON UTF-8 y devuelve como maximo diez
errores del schema. Los campos desconocidos se rechazan. PATCH no fusiona `data`:
si se envia, reemplaza todo ese objeto; si se omite, lo conserva.
No se puede cambiar de formato un registro existente.

Ejemplo: dos pestanas leen version 1. La primera guarda y recibe version 2.
La segunda intenta guardar version 1 y recibe 409. No debe reenviar incrementando
el numero a ciegas; primero hay que recuperar y comparar el contenido vigente.
La interfaz actual permite recargar descartando lo local, no una fusion asistida.

## Mapa del frontend

Rutas relativas a `frontend/`:

| Archivo | Responsabilidad |
| --- | --- |
| [index.html](../frontend/index.html) | Contenedor root, idioma y entrada del modulo React |
| [src/main.jsx](../frontend/src/main.jsx) | Monta StrictMode, data router y AuthProvider; importa CSS |
| [src/App.jsx](../frontend/src/App.jsx) | Espera sesion, muestra login o rutas autenticadas |
| [src/api/client.js](../frontend/src/api/client.js) | request, ApiError, authApi, formsApi y recordsApi |
| [src/auth/AuthContext.jsx](../frontend/src/auth/AuthContext.jsx) | Identidad, carga/error, login/logout y marca de cambios pendientes |
| [src/components/AppLayout.jsx](../frontend/src/components/AppLayout.jsx) | Navegacion, identidad, confirmacion de logout y Outlet |
| [src/features/otros/LoginPage.jsx](../frontend/src/features/otros/LoginPage.jsx) | Credenciales, mostrar/ocultar clave, estado ocupado y errores |
| [src/features/otros/FormsPage.jsx](../frontend/src/features/otros/FormsPage.jsx) | Consulta catalogo, carga/error/reintento y enlaces de nueva captura |
| [src/features/otros/RecordsPage.jsx](../frontend/src/features/otros/RecordsPage.jsx) | Filtros al enviar, paginacion de 25, recarga y listado autorizado |
| [src/features/otros/RecordEditorPage.jsx](../frontend/src/features/otros/RecordEditorPage.jsx) | Metadatos, contenido, guardado, conflictos y advertencias de salida |
| [src/features/otros/formComponents.js](../frontend/src/features/otros/formComponents.js) | Mapea codigo de catalogo a componente; no genera UI desde JSON Schema |
| [PlaneacionCuatrimestralForm.jsx](../frontend/src/features/otros/PlaneacionCuatrimestralForm.jsx) | Esqueleto de planeacion con observaciones |
| [CapacitacionAnualForm.jsx](../frontend/src/features/otros/CapacitacionAnualForm.jsx) | Esqueleto anual con observaciones; no asumir que es PAT |
| [InformeTrimestralForm.jsx](../frontend/src/features/informe-trimestral/legacy/InformeTrimestralForm.jsx) | Area de trabajo, descripcion de actividades y observaciones |
| [ObservacionesField.jsx](../frontend/src/components/ObservacionesField.jsx) | Textarea compartido de hasta 5000 caracteres |
| [src/styles.css](../frontend/src/styles.css) | Estilos globales, controles, navegacion, catalogo, tabla, editor, login y ajustes a 700px |
| `public/uptap-logo.png` | Imagen institucional copiada a la salida, referenciada como `/uptap-logo.png` |
| [vite.config.js](../frontend/vite.config.js) | Plugin React, puerto estricto y proxy `/api` a Django |
| [playwright.config.js](../frontend/playwright.config.js) | Un worker, dos viewports, baseURL y trazas en fallo |
| [e2e/drafts.spec.js](../frontend/e2e/drafts.spec.js) | Flujo real de sesion, borrador, persistencia, filtro, logout y bloqueo de salida |

Rutas: `/` catalogo, `/registros` listado, `/formatos/:code/nuevo` alta y
`/registros/:id` edicion/consulta. Una ruta desconocida redirige a `/` tras autenticar.
El servidor de produccion debe devolver `index.html` al abrir rutas de la SPA,
sin interceptar rutas API, admin o estaticos.

### Contrato de componentes

Los tres formularios reciben `{data, onChange, disabled}`. No mantienen otra copia
persistente ni guardan por su cuenta. Para cambiar un campo:

```jsx
onChange({ ...data, observaciones: nuevoValor });
```

Conservar las demas claves es importante porque PATCH reemplaza `data` completo.
Respetar `disabled` en cada control. No duplicar titulo, ejercicio, periodo, usuario,
estado ni version dentro del componente: pertenecen al editor comun.
`ObservacionesField` recibe `{value, onChange, disabled}` y emite solo el texto.

### Estado del editor y cliente

| Estado | Significado |
| --- | --- |
| loading | Se esperan catalogo/registro antes de mostrar la captura |
| busy / saveLock | Solicitud en curso; la referencia evita doble envio antes del render |
| dirty | Cambios locales pendientes; activa confirmaciones de salida y logout |
| saved | El ultimo guardado termino correctamente |
| conflict | Hubo 409; no reenviar hasta resolver/recargar |
| readonly | Registro recibido con can_edit=false; controles deshabilitados |

`useBlocker` cubre navegacion interna y `beforeunload` solicita advertencia para
cierre/recarga. Son advertencias, no recuperacion de borradores: cerrar descartando
cambios pierde la captura local. No hay guardado automatico.

`request()` devuelve JSON o null para 204; `ApiError` conserva status y details y
aplana errores por campo para mostrarlos. status 0 indica fallo de transporte.
AbortError se propaga sin convertirlo. Respuestas JSON malformadas pueden producir
errores de parseo nativos; no todo fallo es necesariamente ApiError.

### Estilos y scripts npm

En `styles.css`, `:root` define tipografia y variables de color. Las reglas base
normalizan controles, foco y elementos deshabilitados; las clases agrupadas por
pantalla definen la composicion. La media query de 700px reorganiza navegacion,
filtros y espaciados; la tabla usa desplazamiento horizontal dentro de su contenedor.
Mantener los estados de foco, error, solo lectura y carga al cambiar estilos.

`pnpm dev` inicia Vite local; `pnpm build` produce `dist/`; `pnpm preview` sirve ese
build para inspeccion, no es servidor de produccion ni tiene configurado el proxy
API de desarrollo. `pnpm test:e2e` ejecuta Playwright contra servidores ya activos.

## Configuracion y archivos auxiliares

| Variable | Uso / valor local |
| --- | --- |
| DJANGO_DEBUG | True por defecto; False activa restricciones de produccion |
| DJANGO_SECRET_KEY | Secreto de Django; en produccion debe ser no provisional y de al menos 50 caracteres |
| DJANGO_ALLOWED_HOSTS | localhost,127.0.0.1 por defecto; lista separada por comas |
| DJANGO_CSRF_TRUSTED_ORIGINS | Origenes completos localhost:5173 y 127.0.0.1:5173 por defecto |
| DJANGO_SECURE_SSL_REDIRECT | Por defecto se activa cuando DEBUG=False |
| DATABASE_URL | SQLite local si no se establece; PostgreSQL obligatorio cuando DEBUG=False |
| SGOE_DEV_PASSWORD | Entrada temporal para create_dev_user; no imprimir ni versionar |
| VITE_BACKEND_TARGET | Destino del proxy de Vite; por defecto http://127.0.0.1:8000 |
| POSTGRES_PASSWORD | Requerida por Compose para inicializar PostgreSQL; no se toma de backend/.env |
| E2E_BASE_URL | URL del frontend de pruebas, por defecto http://127.0.0.1:5173 |
| E2E_USERNAME / E2E_PASSWORD | Usuario (desarrollo por defecto) y clave obligatoria de pruebas de navegador |

[backend/.env.example](../backend/.env.example) es una plantilla, no secretos reales.
`settings.py` lee `backend/.env`; el entorno del proceso tiene prioridad.
[frontend/.env.example](../frontend/.env.example) permite cambiar el destino de Vite;
nunca colocar secretos en variables VITE_, que pueden exponerse al cliente.

[compose.yaml](../compose.yaml) inicia solo PostgreSQL 16, publicado en localhost:5432,
con healthcheck y volumen persistente. No arranca Django/React ni importa SQLite.
Cambiar POSTGRES_PASSWORD despues de inicializar el volumen no es un procedimiento
de rotacion de credenciales de esa base. No usar `down -v` con datos que conservar.

[scripts/backend.ps1](../scripts/backend.ps1) y [scripts/frontend.ps1](../scripts/frontend.ps1)
aceptan `-Port`, resuelven carpetas respecto al propio script y restauran la carpeta
al terminar. El primero exige `.venv` ya creado; el segundo pnpm/dependencias instaladas.
Si cambia el puerto frontend, actualizar origenes CSRF y URL E2E. Si cambia backend,
actualizar VITE_BACKEND_TARGET. Reiniciar los procesos tras cambiar configuracion.

Los comandos `Read-Host -MaskInput` del README requieren PowerShell 7.1 o posterior,
no Windows PowerShell 5.1. Ejecutar la seccion de cuenta de desarrollo desde `backend/`
con el entorno ya instalado. No recrear ni borrar un entorno existente sin necesidad.

`.gitignore` excluye entornos, dependencias, builds, bases SQLite, .env, accesos locales,
trazas y resultados. `.local-access.json`, si existe, es privado; no compartirlo.
`pnpm-workspace.yaml` autoriza el script de instalacion de esbuild para Vite.
`pnpm-lock.yaml` es generado: actualizar mediante pnpm, no editar dependencias resueltas a mano.
`docs/openapi.yaml` tambien es generado: modificar vistas/serializers y regenerar con
el comando del README. Los docstrings pueden cambiar sus descripciones sin cambiar rutas.

## Como ampliar el sistema

1. Acordar campos, periodos, tipos y reglas con el responsable institucional. Confirmar PAT frente a Capacitacion Anual.
2. Para un formato nuevo, definir codigo estable y schema inicial en registry.py; para uno existente, preparar migracion explicita de catalogo y datos.
3. Si cambia la estructura de modelos Django, generar una migracion nueva con makemigrations y revisar su contenido antes de aplicarla.
4. Si cambia el contrato JSON, definir transformacion de borradores y schema_version. Editar registry.py o repetir seed_catalogs no migra formatos existentes.
5. Crear/ajustar el componente controlado y registrarlo en formComponents; agregar icono en FormsPage si corresponde. No inventar permisos en React.
6. Agregar pruebas positivas y negativas del backend, actualizar API.md y regenerar OpenAPI.
7. Compilar y probar el flujo de captura, recarga, permisos y conflictos. Coordinar el contrato antes de integrar ramas del equipo.

No escribir registros directamente por ORM desde una nueva vista saltandose el
serializer y los metodos de escritura: se perderian reglas, versionado o auditoria.
No modificar desde el admin los modelos de captura para sortear una migracion.

## Pruebas y limites

`accounts.tests` comprueba CSRF en login anonimo/logout, origen externo, sesion y
cookie HttpOnly, invalidacion al salir, cuenta inactiva, error generico, rol de
superusuario y limite de intentos. Usa cliente con CSRF habilitado y limpia cache.

`forms_app.tests` comprueba autorizacion por usuario/departamento, creacion y auditoria,
campos protegidos, ausencia de departamento, rol nominal sin privilegios, version
obsoleta/requerida, calendario, schema, borradores parciales, filtros, formato inactivo,
cambio de formato prohibido, seed repetible y rechazo ante schema_version incompatible.
Usa force_authenticate para aislar negocio; no prueba login nuevamente.

Las 27 pruebas Django usan una base temporal. La prueba de version obsoleta es
secuencial; no demuestra comportamiento bajo carga concurrente real de PostgreSQL.
Playwright ejecuta un escenario en escritorio y movil (dos casos), toma capturas,
verifica persistencia tras recarga, navegacion con cambios, filtro, logout, ausencia
de errores de pagina y ancho del documento. Crea registros sinteticos permanentes
en la base usada: ejecutar solo en desarrollo, nunca sobre produccion.

Los comandos estan en el README; resultados fechados en [VERIFICACION.md](VERIFICACION.md).
Compilar no sustituye pruebas de navegador. Esta base no incluye pruebas de exportacion,
SSO, formularios completos, respaldo/restauracion ni despliegue universitario.

## Antes de produccion

Preparar PostgreSQL probado, HTTPS, secreto aleatorio, hosts/origenes especificos,
servidor WSGI/ASGI, proxy, archivos estaticos, cache compartida, logs y respaldos
restaurables. `runserver` y Vite no son servidores de produccion.

Servir React y `/api` bajo el mismo origen es el contrato actual. Separarlos requiere
disenar cookies, CSRF y CORS, no activar CORS global. No confiar cabeceras de proxy
provenientes directamente de Internet. La instalacion de Waitress/WhiteNoise y las
comprobaciones de DEBUG=False no completan por si mismas el despliegue.
Integrar alojamiento, enlace desde SIIUP y autenticacion SSO son trabajos distintos.
