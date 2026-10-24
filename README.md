# SGOE

## Carpetas

```text
backend/          Django REST, modelos, migraciones y pruebas
frontend/         React + Vite, componentes editables por el equipo
docs/             Contrato API, reparto de trabajo y decisiones
scripts/          Ayudas para iniciar en Windows
compose.yaml      PostgreSQL opcional para desarrollo
```

## Inicio en Windows

Requisitos: Python 3.12 o superior compatible con Django 5.2, Node.js 22.12 o superior y pnpm 11. Se recomienda Python 3.12 y Node 22 LTS para mantener el mismo entorno del equipo. Instalar pnpm si hace falta: `npm install -g pnpm@11`.

Base elegida: PostgreSQL (esta copia usa PostgreSQL 18 local). pgAdmin 4 permite
administrarla. Configurar `DATABASE_URL` en `backend/.env` antes de ejecutar
migraciones en un equipo nuevo; no sobrescribir el `.env` de una instalacion existente.

Primera terminal:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Configurar DATABASE_URL antes de continuar (ver Base de datos).
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_catalogs
.\.venv\Scripts\python.exe manage.py seed_pat_catalogs
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Segunda terminal, desde la raiz del remake:

```powershell
cd frontend
pnpm install --frozen-lockfile
pnpm dev
```

Abrir `http://127.0.0.1:5173`. Administracion: `http://127.0.0.1:8000/admin/`. Entrar al admin con el superusuario y asignarle un departamento antes de crear borradores. Crear las cuentas del equipo desde Usuarios, asignando perfil y departamento; no marcar staff/superuser para usuarios operativos. Los usuarios no se registran publicamente.

Los scripts `scripts/backend.ps1` y `scripts/frontend.ps1` arrancan entornos ya instalados. No recrear el entorno virtual si ya existe.

## PAT

El inicio presenta un panel para crear PAT, abrir Informe Trimestral y continuar borradores. El informe tiene pantalla propia con navegacion funcional; su formulario se deja vacio por acuerdo del 23/09/2026. El PAT respeta el orden de DP-RG.01 y permite descargar su version guardada en PDF. En una instalacion existente instalar `requirements.txt`, ejecutar `migrate` y `seed_pat_catalogs`. Los catalogos PIDE/CACEI/SEAES se administran en Django; el seed solo carga N/A y N/E. No incluye autorizaciones, firma electronica ni calculo global de cumplimiento. Detalles en [Inicio y PDF](docs/INICIO_Y_PDF.md).

Documentacion de campos, API, codigo y pendientes: [PAT](docs/PAT.md). Indice general: [docs](docs/README.md).

Para publicar frontend y backend en Vercel conservando PostgreSQL local, seguir
[la guia de despliegue](docs/VERCEL.md); no subir la base ni secretos a GitHub.

## Cuenta de desarrollo

No hay contrasenas fijas en el repositorio. Para crear un trabajador local:

```powershell
# Elegir una contrasena de al menos 6 caracteres, con una letra y un numero.
$env:SGOE_DEV_PASSWORD = Read-Host 'Contrasena temporal' -MaskInput
.\.venv\Scripts\python.exe manage.py create_dev_user --username desarrollo
Remove-Item Env:SGOE_DEV_PASSWORD
```

En esta copia local puede existir `.local-access.json`, ignorado por Git, con un acceso generado para las pruebas. No compartir ese archivo con el repositorio. Crear cuentas propias en cada equipo.

## Base de datos

La base de datos elegida para el proyecto es PostgreSQL; pgAdmin 4 es la herramienta
para administrarla, no el motor de base de datos. Django se conecta directamente
a PostgreSQL mediante `DATABASE_URL` y psycopg, sin pasar por pgAdmin.

Desde el 23/09/2026 esta copia usa PostgreSQL 18 en `127.0.0.1:5432`, base `sgoe`,
usuario de aplicacion `sgoe_app` sin privilegios administrativos. La clave generada
esta solo en configuracion local ignorada por Git. Las cuentas, PAT, registros,
catalogos y auditoria se transfirieron y verificaron; SQLite original queda como
respaldo, no como base activa. Detalles en [PostgreSQL local](docs/POSTGRESQL.md).

Para un servidor PostgreSQL ya instalado (administrado desde pgAdmin 4), configurar
`DATABASE_URL=postgres://USUARIO:CLAVE@HOST:PUERTO/BASE` en `backend/.env` sin subir
credenciales a Git. No iniciar el contenedor si se usara ese servidor existente.
Antes de cambiar, respaldar y decidir que datos locales se conservaran; luego aplicar
`migrate`, `seed_catalogs` y `seed_pat_catalogs` en la base de destino y verificarla.

Como alternativa al servicio instalado, Docker permite definir `POSTGRES_PASSWORD`, ejecutar `docker compose up -d db` y establecer `DATABASE_URL=postgres://sgoe:CLAVE@127.0.0.1:5432/sgoe` en `backend/.env` (codificar caracteres especiales de la clave en la URL). No ejecutar ambos servidores en el mismo puerto. Ejecutar `migrate`, `seed_catalogs` y `seed_pat_catalogs` sobre una base nueva. El volumen persiste entre reinicios; nunca ejecutar `down -v` sobre datos que deban conservarse.

## Verificacion

```powershell
cd backend
# test_sgoe ya esta preparada en esta maquina; ver docs/POSTGRESQL.md para otros equipos.
.\.venv\Scripts\python.exe manage.py test --keepdb
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py spectacular --file ../docs/openapi.yaml --validate --fail-on-warn
cd ../frontend
pnpm test:unit
pnpm build
pnpm exec playwright install chromium
# Backend y frontend deben estar ejecutandose. Utilizar una cuenta de pruebas.
$env:E2E_USERNAME = 'desarrollo'
$env:E2E_PASSWORD = Read-Host 'Contrasena de pruebas' -MaskInput
pnpm test:e2e
Remove-Item Env:E2E_PASSWORD
```
