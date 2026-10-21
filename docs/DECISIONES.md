# Decisiones y trabajo pendiente

## Alcance vigente del 24 de septiembre de 2026

Consultar [ALCANCE_INSTITUCIONAL.md](ALCANCE_INSTITUCIONAL.md). Solo PAT e Informe
Trimestral son formularios vigentes. El Titular de Planeación controlará fechas y prórrogas;
el bloqueo por pendientes permitira consultar, entregar el pendiente, corregir y
solicitar prorroga. El flujo de aprobaciones ahora forma parte del objetivo.
Estas reglas estan documentadas, pero su implementacion completa sigue pendiente.
Las secciones anteriores en el tiempo que siguen son contexto historico y no
amplian el alcance actual a tres formularios.

## Alcance actualizado el 22 de septiembre de 2026

El usuario entrego DP-RG.01, DP-RG.02 y guia 2026. Se implementa primero PAT y se
prepara su relacion con informes trimestrales. No se incluye firma electronica.
Autorizaciones se posponen: el flujo futuro confirmado es quien elabora -> jefe
inmediato -> Planeacion, que puede marcar errores/devolver para correccion.
En esa etapa se contemplaban Titular de Planeación, Director, Auxiliar y Trabajador.
El perfil Jefe superior se incorporó después; véase `CONTROL_PLANEACION.md`.
Formula global de cumplimiento y plazos quedan pendientes de confirmacion.

La captura, alcance y decisiones tecnicas actuales estan en [PAT.md](PAT.md).
La referencia del Word a (R/P)*100 por accion no resuelve la evaluacion anual completa.
No se migra automaticamente el borrador de Capacitacion Anual a PAT ni se borran
formatos anteriores. Las observaciones historicas siguientes no amplian esta entrega.

## Lo observado en el legado

El proyecto proporcionado es React con Create React App. Existen componentes repetidos entre `src/components` y `src/components/forms`, rutas duplicadas y conflicto Git sin resolver en README. El formulario React revisado muestra envio exitoso mediante alert/console.log; la exportacion PDF revisada es simulada. El JavaScript de public guarda borradores en localStorage. No se encontro un backend Django en esa carpeta.

El legado tiene PAT (Programa Anual de Trabajo); el anteproyecto menciona Capacitacion para el Trabajo Anual. No son equivalentes por nombre. La base inicial dejo PAT fuera hasta aclarar alcance; la entrega del 22 de septiembre lo incorpora como modulo propio. No copiar automaticamente sus campos al modulo de capacitacion.

El Informe Trimestral usa cuatro trimestres en la base, acorde con su nombre y la captura historica. Debe confirmarse con el responsable antes de finalizar reglas institucionales. Las firmas quedan fuera.

## Orden de trabajo

1. Acordar las tres plantillas vigentes, campos, periodos y roles. Cotejar PAT frente a Capacitacion Anual.
2. Equipo backend: modelar entidades, catalogos, reglas, calculos y migraciones por formato. Migrar el JSON provisional a modelos normalizados donde existan relaciones y reportes reales.
3. Equipo frontend: desarrollar cada componente existente con el contrato acordado. No cambiar claves ni derivar permisos solo de la interfaz.
4. Integrar exportacion Word contra plantilla oficial y pruebas de fidelidad. Acordar PDF, adjuntos, ciclo de revision y autoguardado antes de implementarlos.
5. Probar PostgreSQL, restauracion, carga y sesiones con el equipo de TI. Resolver servidor y posible SSO/API de SIIUP.

## Colaboracion

Una rama por cambio, migraciones versionadas y revision de API antes de integrar. No subir bases SQLite, archivos .env, node_modules, entornos virtuales ni accesos locales. Mantener `pnpm-lock.yaml` junto con package.json. Ejecutar pruebas backend, validar OpenAPI y compilar frontend antes de integrar.

El comando seed_catalogs es idempotente y no sobreescribe definiciones existentes. Para cambiar schemas, agregar una migracion explicita que transforme borradores afectados y eleve la version del contrato. Editar solo registry.py NO migra una base existente.

## Infraestructura

Propuesta: servicio SGOE separado con origen comun para React y `/api`, alojado en infraestructura institucional y enlazado desde SIIUP. SSO y sincronizacion son trabajos distintos del alojamiento. No hay acceso ni cambios en servidores universitarios en esta entrega.

Pendientes antes de produccion: PostgreSQL real probado, secretos y HTTPS, proxy con confianza limitada, cache compartida para limitacion de acceso, politicas de sesion, respaldo/restauracion, revision de permisos y seguimiento de errores. No almacenar datos institucionales en un despliegue de pruebas no autorizado.
