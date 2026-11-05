# Despliegue de SGOE en Vercel

Dos proyectos Vercel apuntan al mismo repositorio: `backend/` para Django y
`frontend/` para Vite. Importar primero el backend. Vercel detecta `manage.py`,
instala `requirements.txt` y ejecuta `collectstatic` usando `STATIC_ROOT`.

## Antes de publicar datos

Obtener autorizacion institucional para alojar los datos y confirmar el proveedor
de PostgreSQL, la region, los respaldos y la politica de acceso. No conectar una
vista previa a la base de produccion. La base local no debe modificarse al migrar.
Crear y verificar un volcado `pg_dump --format=custom` de la base local; conservarlo
fuera de Git. Restaurar solo en una base remota nueva/vacia, usando `pg_restore`,
y comparar tablas y registros antes de cambiar el trafico a ella. Un volcado de
PostgreSQL incluye hashes de contrasenas y otros datos sensibles.

## Proyecto backend

Root Directory: `backend`. Fijar en Production, mediante variables privadas de
Vercel (no en Git):

- `DATABASE_URL`: URL PostgreSQL remota, preferiblemente con conexion agrupada
  para el trafico de funciones. Para la restauracion/migraciones usar la URL directa
  si el proveedor lo requiere.
- `DJANGO_DEBUG=False`.
- `DJANGO_SECRET_KEY`: secreto aleatorio nuevo, de al menos 50 caracteres.
- `DJANGO_ALLOWED_HOSTS`: nombre del proyecto backend y cualquier otro host
  que efectivamente llegue a Django; nunca `*`.
- `DJANGO_CSRF_TRUSTED_ORIGINS`: origen HTTPS exacto del frontend publico.
- `DJANGO_TRUST_PROXY_SSL_HEADER=True` solo despues de confirmar que Vercel
  establece `X-Forwarded-Proto` y no acepta un valor suplantado.

Usar HTTPS. Probar `manage.py check --deploy` con esas variables y verificar el
conteo de registros. `backend/vercel.json` ejecuta `manage.py migrate --noinput`
durante cada build de produccion, antes de `collectstatic`; las previews no
migran la base. Las migraciones no se ejecutan en cada solicitud de la funcion. La
base remota debe incluir los datos locales *o* partir de cero; no importar un
volcado sobre una base con datos sin un plan de combinacion previo.

## Proyecto frontend

Root Directory: `frontend`; Vite construye `dist`. `vercel.json` declara
reescrituras para `/api/*`, `/admin/*` y `/static/*`, ademas del fallback a
`index.html` para las rutas de React. En el despliegue de octubre de 2026,
las rutas de API con barra final cayeron en ese fallback. Se creo una regla
prioritaria en CDN > Routing Rules, publicada despues de comprobar el draft:
`Request Path` con sintaxis `Regex` igual a `^/api/(.*)$`, accion `Rewrite`
hacia `https://sgoe-backend.vercel.app/api/$1`. Verificar que
`https://sgoe-frontend.vercel.app/api/v1/health/` devuelve JSON, no HTML.
Para que `Administrar cuentas` abra Django en el mismo origen y conserve la
sesion, se publico otra regla `Regex` con `^/(admin|static)/(.*)$` y destino
`https://sgoe-backend.vercel.app/$1/$2`. Probar `/admin/accounts/user/` y
`/static/admin/css/base.css` bajo el dominio frontend. El administrador tambien
esta disponible en el dominio directo del backend, pero alli la sesion es
independiente y puede pedir otro inicio de sesion.

Este proyecto tiene `Ignored Build Step` en `Only build production` y
`Vercel Authentication` para previews. Mantener ambos controles: las
reescrituras y la regla del CDN apuntan al backend desde una preview.
Actualizar los destinos al cambiar los nombres de proyecto.
No configurar `VITE_BACKEND_TARGET` para produccion: solo afecta al servidor de
desarrollo. No usar las previews para editar datos de produccion.

## Verificacion antes de uso real

1. Abrir `/api/v1/health/` bajo el dominio frontend y una ruta interna de React.
2. Iniciar sesion, guardar un PAT y un informe, recargar y volver a abrirlos.
3. Probar CSRF, cierre de sesion, administrador y descarga PDF.
4. Confirmar que los conteos del respaldo y de PostgreSQL remoto coincidan.
5. Confirmar restauracion de respaldo, logs/alertas, limites de funciones y
   proteccion de vistas previas. El throttle actual de login usa cache local;
   antes del uso institucional se necesita un control compartido o en el borde.

No subir `.env`, el volcado de datos ni credenciales al repositorio.
