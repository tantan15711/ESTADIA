# Verificacion de la base

## PostgreSQL: 23 septiembre 2026

- Transferidos 157 objetos de SQLite a PostgreSQL 18 con comparacion de campos
  y relaciones naturales. Cuentas, 11 PAT y 14 registros conservados.
- Respaldo SQLite consistente y configuracion anterior conservados fuera de Git.
- 52 pruebas Django aprobadas sobre PostgreSQL en base aislada.
- Rol sgoe_app verificado sin SUPERUSER, CREATEDB, CREATEROLE ni BYPASSRLS.
- Smoke test de navegador: login trabajador, menu PAT, datos migrados, PDF,
  pantalla trimestral vacia y acceso administrativo. Sin nuevos borradores de prueba.
- Detalles operativos y limites en [PostgreSQL local](POSTGRESQL.md).

## Panel y PDF: 22-23 septiembre 2026

- 52 pruebas Django aprobadas; nueva cobertura de exportacion autenticada,
  version, Accept application/pdf, errores JSON, nombres impresos y textos extensos.
- 5 pruebas unitarias de adaptadores frontend aprobadas. Compilacion Vite correcta.
- OpenAPI regenerado y validado sin advertencias; migracion planning/0002 aplicada,
  sin cambios de modelos pendientes.
- Pruebas de navegador de panel, PAT, archivo/restauracion, conflicto y descarga
  PDF real en escritorio y movil. La revision del 23/09 comprueba tambien la
  pantalla vacia de Informe Trimestral, regreso y redireccion de la ruta antigua.
- Dos hojas PDF de ejemplo renderizadas e inspeccionadas; logos del Word, tabla,
  orden de campos, pie y evaluacion. Caso extenso: 14 hojas y texto final conservado.
- Cuenta adminlocal creada por peticion del usuario: login Django comprobado y
  acceso a /admin/ HTTP 200. Archivo de acceso confirmado como ignorado por Git.
- Frontend y backend locales reiniciados y comprobados por HTTP.

La exportacion recrea la distribucion con ReportLab; no promete identidad tipografica
pixel por pixel con Word. Las casillas de seguimiento pendientes no inventan ceros.
No se valido despliegue institucional ni PostgreSQL. Informe Trimestral permanece
vacio por acuerdo; no es un modulo institucional completado.

## PAT inicial: 22 septiembre 2026

- 49 pruebas Django aprobadas, incluyendo 22 del PAT: permisos, calendarios,
  metas anuales, catalogos, evaluacion del ano anterior, archivado, identidad
  de acciones, transacciones y conflictos de version.
- 5 pruebas unitarias del frontend aprobadas.
- 4 pruebas Playwright aprobadas: flujos anteriores y PAT, en escritorio y movil.
  El PAT cubre persistencia tras recargar, ano de evaluacion dinamico, aviso de
  cambios sin guardar, archivado/restauracion y edicion simultanea sin sobrescritura.
- Capturas del editor de acciones y evaluacion inspeccionadas; sin desbordamiento
  horizontal en los tamanos comprobados.
- Frontend compilado con Vite; OpenAPI generado y validado sin advertencias.
- Migracion inicial de planning aplicada y seis referencias N/A y N/E creadas.
  No hay migraciones de modelos pendientes.
- Backend y frontend locales verificados por HTTP en los puertos 8000 y 5173.

Las pruebas usan SQLite y crean borradores sinteticos con una cuenta de desarrollo.
No se verificaron PostgreSQL, infraestructura universitaria ni concurrencia bajo
carga. Los catalogos institucionales completos, informes trimestrales, calculo
global, autorizaciones y exportacion documental siguen fuera de esta entrega.
Consultar [PAT.md](PAT.md) para alcance, arquitectura y decisiones pendientes.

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
