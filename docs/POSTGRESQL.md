# PostgreSQL local

## Estado verificado el 23/09/2026

| Elemento | Valor |
| --- | --- |
| Motor | PostgreSQL 18, servicio Windows postgresql-x64-18 |
| Host y puerto | 127.0.0.1:5432 |
| Base de la aplicacion | sgoe |
| Rol de Django | sgoe_app |
| Base de pruebas | test_sgoe |
| Configuracion | DATABASE_URL en backend/.env, ignorado por Git |
| Administracion visual | pgAdmin 4 |

Django conecta directamente al servidor usando psycopg. pgAdmin no es un motor
de base de datos ni un servicio que Django necesite para funcionar. Puede cerrarse
pgAdmin mientras la aplicacion esta en uso; el servicio PostgreSQL debe seguir activo.

El rol sgoe_app tiene LOGIN y es propietario de sgoe. No tiene SUPERUSER, CREATEDB,
CREATEROLE, REPLICATION ni BYPASSRLS. Es adecuado para desarrollo y migraciones;
para produccion conviene separar el rol de migraciones del rol de ejecucion.
La clave de postgres se utilizo solo para preparar las bases y el rol. No se guardo
en codigo ni .env; Django usa una clave distinta generada aleatoriamente.

## Ver la base en pgAdmin 4

Abrir el servidor local existente, actualizar Databases y seleccionar sgoe.
Si falta registrar el servidor, usar host 127.0.0.1, puerto 5432, maintenance
database postgres y el usuario postgres con su clave local. No es la cuenta
adminlocal del sitio web: las cuentas PostgreSQL y las de SGOE son independientes.

Tablas: Databases > sgoe > Schemas > public > Tables. Algunos nombres:
accounts_user, accounts_department, planning_annualplan, planning_plannedaction,
planning_actionmonth, forms_app_record y las tablas de auditoria.
No editar registros directamente para operaciones normales: eso evita los controles
de version, permisos y auditoria de Django. Usar SGOE o los catalogos de Django admin.

## Traslado de SQLite

Se conservo backend/db.sqlite3 y se genero una copia consistente con sqlite3.backup.
El material de recuperacion esta en tmp/postgres-migration/20260923T222717Z/:

- db.sqlite3: copia consistente del origen.
- backend.env.before: configuracion anterior al cambio.
- records.json: fixture con datos, relaciones naturales y hashes de contrasena.
- connection.env: acceso generado al destino; sensible, no compartir.
- verification.json: cantidades, comparacion completa y resultado de pruebas.

Todos estos archivos estan ignorados por Git. No publicarlos: incluso un hash de
contrasena y un respaldo de desarrollo son datos sensibles. Las cuentas mantienen
sus contrasenas anteriores. No se transfirieron sesiones: volver a iniciar sesion.

Antes de activar la conexion se compararon todos los objetos y campos exportados,
no solo cantidades. Datos transferidos:

| Modelo | Cantidad |
| --- | ---: |
| Departamentos | 1 |
| Usuarios | 2 |
| Definiciones de formatos | 3 |
| Registros | 14 |
| Eventos de registros | 28 |
| PAT | 11 |
| Acciones PAT | 11 |
| Meses programados | 36 |
| Referencias PIDE/CACEI/SEAES | 6 |
| Eventos PAT | 45 |

Permisos y tipos de contenido se regeneran mediante migrate; sus relaciones usan
claves naturales. No se eliminaron ni filtraron borradores sinteticos ya existentes.

## Codigo de migracion

scripts/migrate_local_postgres.py documenta y automatiza la copia inicial:

1. Exige DEBUG y una conexion SQLite; el operador confirma que detuvo Django.
2. Autentica al administrador local sin guardar su clave.
3. Rechaza bases o roles de destino existentes para no sobrescribir datos.
4. Respalda SQLite y .env, exporta datos, crea rol limitado y base nueva.
5. Aplica migraciones, importa y compara el contenido completo.
6. Ejecuta las pruebas en una base PostgreSQL efimera unica y luego la elimina.
7. Comprueba que el origen y .env no cambiaron antes de activar DATABASE_URL.

No volver a ejecutarlo en esta copia: la migracion ya se completo. Si falla a mitad
en otro entorno, conserva respaldos y el acceso generado; no borra automaticamente
la base de destino ni cambia contrasenas existentes. Revisar el fallo antes de reintentar.

Restaurar .env no copia de vuelta cambios hechos posteriormente en PostgreSQL.
Para una recuperacion, detener Django, respaldar tambien el estado actual y decidir
conscientemente que version de los datos usar. No borrar ninguna base por rutina.

## Pruebas

Las 52 pruebas Django pasaron con PostgreSQL, primero en una base efimera separada.
Se dejo ademas test_sgoe vacia de datos operativos y propiedad de sgoe_app, para
ejecutar las siguientes pruebas sin conceder CREATEDB al rol de la aplicacion:

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py test --keepdb
```

En otro equipo, un administrador debe crear una base de pruebas separada con ese
propietario. Nunca configurar TEST.NAME=sgoe ni usar datos reales en test_sgoe.
--keepdb permite reutilizar el esquema, no mezclarlo con la base operativa.

La verificacion en navegador probo login trabajador y administrador, listado de
los 11 PAT, descarga PDF autenticada y pantalla vacia del Informe Trimestral.
No creo mas borradores de prueba en la base operativa.

## Alcance

Es una instalacion local, no un despliegue institucional. SIIUP, acceso remoto,
certificados, politicas de respaldos y alta disponibilidad no quedan resueltos
por cambiar de motor. El frontend sigue usando la API: no conoce la clave de BD.
