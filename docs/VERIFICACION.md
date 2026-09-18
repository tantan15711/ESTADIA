# Verificacion de la base

Fecha: 9 septiembre 2026. Entorno: Windows, Python 3.12, Django 5.2, React 19 y Vite 7.

- 27 pruebas Django: sesiones, CSRF, cuentas inactivas, limite de login, aislamiento por usuario/departamento, permisos, payloads invalidos, persistencia, auditoria y conflicto de version.
- OpenAPI generado y validado sin advertencias.
- Migraciones aplicadas; sin cambios de modelos pendientes.
- Compilacion del frontend con Vite.
- Prueba de navegador en escritorio 1440x1000 y movil 390x844: login, creacion, recuperacion tras recarga, edicion, filtro, logout y rechazo posterior de acceso.
- Inspeccion visual de catalogo y editor en ambos tamanos; imagen institucional disponible y sin desbordamiento horizontal de la pagina.

La base local usa SQLite. PostgreSQL se dejo configurable, pero no se ejecuto aqui porque no se encontro Docker ni un servidor PostgreSQL disponible. Las pruebas de navegador crean datos sinteticos E2E en desarrollo. No se probo infraestructura universitaria, exportacion documental ni formularios institucionales completos.
