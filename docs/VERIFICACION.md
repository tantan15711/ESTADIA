# Verificacion de la base

## Revision de documentacion: 21 septiembre 2026

- 27 pruebas Django aprobadas; comprobacion del sistema sin incidencias.
- `makemigrations --check --dry-run`: sin cambios pendientes.
- OpenAPI regenerado y validado con `--validate --fail-on-warn`; solo cambiaron descripciones, no el contrato estructural.
- Frontend compilado con Vite. esbuild requirio ejecucion fuera del sandbox por permisos de lectura de Windows.
- Comparacion AST contra HEAD: misma logica en 19 archivos Python (ignorando docstrings) y 17 archivos JavaScript/JSX (ignorando comentarios).
- 59 enlaces locales de la documentacion revisada apuntan a archivos existentes.

Esta revision anade documentacion y actualiza el README. No se volvieron a ejecutar
las pruebas de navegador ni se probo PostgreSQL o un despliegue institucional.
Las pruebas E2E descritas a continuacion corresponden a la comprobacion original.

## Verificacion original

Fecha: 9 septiembre 2026. Entorno: Windows, Python 3.12, Django 5.2, React 19 y Vite 7.

- 27 pruebas Django: sesiones, CSRF, cuentas inactivas, limite de login, aislamiento por usuario/departamento, permisos, payloads invalidos, persistencia, auditoria y conflicto de version.
- OpenAPI generado y validado sin advertencias.
- Migraciones aplicadas; sin cambios de modelos pendientes.
- Compilacion del frontend con Vite.
- Prueba de navegador en escritorio 1440x1000 y movil 390x844: login, creacion, recuperacion tras recarga, edicion, filtro, logout y rechazo posterior de acceso.
- Inspeccion visual de catalogo y editor en ambos tamanos; imagen institucional disponible y sin desbordamiento horizontal de la pagina.

La base local usa SQLite. PostgreSQL se dejo configurable, pero no se ejecuto aqui porque no se encontro Docker ni un servidor PostgreSQL disponible. Las pruebas de navegador crean datos sinteticos E2E en desarrollo. No se probo infraestructura universitaria, exportacion documental ni formularios institucionales completos.
