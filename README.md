# SGOE Remake

Base de trabajo para Django y React. El proyecto anterior se conserva en su ubicacion original; no se importan sus credenciales, firmas ni datos del navegador.

## Alcance de esta base

Funciona: inicio y cierre de sesion real, cuatro perfiles declarados, catalogo de tres formatos, creacion/consulta/edicion de borradores en base de datos, filtros, paginacion, control de versiones, auditoria basica y panel administrativo de Django.

El frontend ya tiene paginas, estilos, cliente API y componentes por formato. Los formularios son esqueletos de captura, no los formatos institucionales completos. No hay exportacion Word/PDF, firmas, archivos, CAPTCHA, SIIUP, aprobaciones ni autoguardado automatico todavia. Guardar borrador es una operacion real y explicita. No se afirma que el remake este listo para produccion.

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

Primera terminal:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_catalogs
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

## Cuenta de desarrollo

No hay contrasenas fijas en el repositorio. Para crear un trabajador local:

```powershell
# Elegir una contrasena de desarrollo de al menos 12 caracteres.
$env:SGOE_DEV_PASSWORD = Read-Host 'Contrasena temporal' -MaskInput
.\.venv\Scripts\python.exe manage.py create_dev_user --username desarrollo
Remove-Item Env:SGOE_DEV_PASSWORD
```

En esta copia local puede existir `.local-access.json`, ignorado por Git, con un acceso generado para las pruebas. No compartir ese archivo con el repositorio. Crear cuentas propias en cada equipo.

## Base de datos

SQLite permite arrancar localmente sin instalar un servidor. Esta configuracion no migra datos automaticamente a PostgreSQL.

Para PostgreSQL local: definir `POSTGRES_PASSWORD`, ejecutar `docker compose up -d db` y establecer `DATABASE_URL=postgres://sgoe:CLAVE@127.0.0.1:5432/sgoe` en `backend/.env` (codificar caracteres especiales de la clave en la URL). Ejecutar `migrate` y `seed_catalogs` sobre esa base. El volumen persiste entre reinicios; nunca ejecutar `down -v` sobre datos que deban conservarse.

## Verificacion

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py spectacular --file ../docs/openapi.yaml --validate --fail-on-warn
cd ../frontend
pnpm build
pnpm exec playwright install chromium
# Backend y frontend deben estar ejecutandose. Utilizar una cuenta de pruebas.
$env:E2E_USERNAME = 'desarrollo'
$env:E2E_PASSWORD = Read-Host 'Contrasena de pruebas' -MaskInput
pnpm test:e2e
Remove-Item Env:E2E_PASSWORD
```

Las pruebas de navegador generan borradores identificados con E2E. Ejecutarlas exclusivamente en bases de desarrollo. Las pruebas de Django utilizan una base aislada y la eliminan al terminar.

## Produccion

Usar PostgreSQL, `DJANGO_DEBUG=False`, clave secreta aleatoria, hosts/origenes especificos, HTTPS, servidor WSGI/ASGI, proxy, logs y respaldos probados. `runserver` y Vite son servidores de desarrollo. Esta base no configura la infraestructura de SIIUP. El limitador de login usa cache local de Django: antes de multiples procesos o instancias se requiere cache compartida y proteccion de acceso acordada con TI.

La sesion usa cookies HttpOnly y CSRF. React accede a `/api/v1` por el mismo origen, mediante el proxy Vite en desarrollo. En produccion el proxy institucional debe servir frontend y API bajo el mismo origen o se debe disenar explicitamente la politica entre origenes. No habilitar CORS global ni confiar cabeceras de proxy que puedan llegar directamente desde Internet.

Referencias: [Django 5.2](https://docs.djangoproject.com/en/5.2/), [DRF y autenticacion](https://www.django-rest-framework.org/api-guide/authentication/), [Vite](https://vite.dev/guide/).
