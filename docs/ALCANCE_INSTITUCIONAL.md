# Alcance institucional vigente

Estado tecnico actualizado el 28 de septiembre: consultar [CONTROL_PLANEACION.md](CONTROL_PLANEACION.md).
El seguimiento, flujo operativo, periodos, prorrogas y bandeja gubernamental ya
tienen implementacion. Se agregaron graficas de entregas, permiso individual y
acuses. El estado de entrega descrito mas abajo corresponde al corte anterior.

Actualizado: 24 de septiembre de 2026. Fuente: requisitos y aclaraciones del
responsable del proyecto. Este documento sustituye las decisiones de alcance
anteriores cuando exista contradiccion; no implica que todo este implementado.

## Objetivo y formularios

Planeacion debe monitorear la planeacion, entrega, revision y cumplimiento de
personas y areas administrativas. Solo hay dos formularios vigentes: Programa
Anual de Trabajo (PAT, DP-RG.01) e Informe Trimestral (DP-RG.02).
No hay firma electronica. Los formatos historicos no se borran ni se convierten
automaticamente; sus rutas/API siguen disponibles por compatibilidad.

## Roles y administracion

En este corte se contemplaban Titular de Planeación, Director, Auxiliar y Trabajador.
El Dr. Castillo opera como Titular de Planeación y tiene control completo, incluida
la configuración de fechas. La implementación actual también incluye Jefe superior.
El Director representa la revision del jefe inmediato. Planeacion cuenta con
su titular y auxiliar. En la implementación actual, el auxiliar con Monitoreo de
Planeación puede aprobar la entrega final; esto no le concede las demás decisiones
reservadas al titular. No identificar privilegios por nombre.

Solo el Titular de Planeación debe dar de alta usuarios y atender cambios de nombre,
usuario y contrasena. No habra registro publico ni autoservicio de esos cambios.
Las claves iniciales deben ser individuales, no una clave fija compartida o
incluida en Git. Los cambios se auditan; nunca se recuperan claves en texto plano.

## Revision y correcciones

Flujo requerido: quien elabora -> jefe inmediato -> titular de Planeacion.
Cada revision registra actor, fecha y observacion. El rechazo debe incluir motivo
y permitir editar y reenviar la correccion, conservando historial de versiones.
Una propuesta de estados para implementar es: borrador, revision_jefe,
revision_planeacion, correccion y aceptado. Estos estados NO existen aun como
flujo completo en la aplicacion. Debe definirse si toda correccion vuelve al jefe.
El servidor validara cada transicion, sus permisos y conflictos concurrentes.

## Fechas y bloqueo confirmados

El Titular de Planeación configurará apertura, cierre y prórrogas para PAT e informes,
incluido el corte anticipado de diciembre. No se fijaran fechas en React.
Las excepciones deben identificar beneficiario, periodo, motivo, autorizador y
vigencia, sin reabrir indiscriminadamente el sistema para todas las personas.

Fuera del plazo de planeacion, no se permite entregar sin autorizacion de
Planeacion. Los informes deberan guardar la fecha real de actividad y la fecha
de entrega para comprobar oportunidad contra una ventana configurable.

Confirmado: ante un informe vencido se bloquean nuevas capturas y envios, pero
se permite consultar, entregar ese pendiente, corregir devoluciones y solicitar
prorroga. No bloquear login ni las acciones necesarias para regularizarse.
La politica debe aplicarse en la API, no solo mediante botones deshabilitados.

Cada trimestre se evalua el anterior al inicio del siguiente; octubre-diciembre
se evalua a inicios de diciembre. El dia exacto lo configura el Titular de Planeación.
Pendiente: acordar el tratamiento de actividades de diciembre posteriores al corte,
para no contarlas como incumplidas antes de su fecha ni omitirlas definitivamente.

## Cumplimiento basado en el PAT

El usuario solicita guiarse por el Word del PAT. La base por accion es
porcentaje = (cantidad realizada / cantidad programada) * 100, con la misma
unidad de medida para ambas cantidades. El PAT contiene Programado/Realizado y
Porcentaje de cumplimiento; esto no define por si solo una formula global.

No se debe dividir entre cero, sumar cantidades de unidades incompatibles ni
inventar pesos. Falta validar tratamiento de programado cero, sobrecumplimiento,
redondeo y ponderacion del indicador global por persona/area. Hasta acordarlo,
mostrar cantidades y porcentajes por accion sin presentar un global como oficial.
Cumplimiento de actividades, entrega de informes y puntualidad son indicadores
distintos; un informe entregado no demuestra por si mismo una actividad cumplida.

El Informe Trimestral debe recuperar acciones del PAT programadas en ese periodo
y exigir reportar cada una, aunque no se haya cumplido. Tambien admite acciones
no planeadas. Una accion pendiente puede completarse en otro trimestre, conservando
su programacion original y evitando contar dos veces el mismo logro.
La evaluacion del PAT del ano N compara lo planeado y realizado en N-1, no un
ano fijo. Su automatizacion depende de implementar el informe y sus relaciones.

## Panel de Planeacion y reporte gubernamental

El panel requerido debe filtrar por persona, area, trimestre y ano: actividades
planeadas y realizadas, informes esperados/entregados, pendientes, retrasos y
porcentajes. Los denominadores deben incluir a quienes no entregaron; una lista
de documentos recibidos no basta para medir cumplimiento institucional.

El area puede proponer una actividad como apta para reportar al gobierno. Esa
marca no equivale a aprobacion. El Titular de Planeación necesita una bandeja para revisar,
aceptar o descartar cada propuesta con motivo e historial antes del reporte general.
No decidir idoneidad automaticamente por palabras como inventario.

## Estado real de esta entrega

Implementado: captura y edicion del PAT, acciones y meses, evaluacion narrativa,
PDF, sesiones, permisos existentes de acceso, PostgreSQL y navegacion inicial.
Frontend separado en pat/, informe-trimestral/ y otros/, con guias por modulo.
Inicio y Formatos ofrecen solo los dos formularios vigentes.

Pendiente de programacion: captura trimestral completa, revision jefe/Planeacion,
devoluciones, fechas/prorrogas, bloqueo por pendientes, panel institucional de
cumplimiento y seleccion gubernamental. El Informe Trimestral sigue como pantalla
vacia navegable; no debe anunciarse como terminado ni listo para produccion.

## Siguiente implementacion y criterios de aceptacion

1. Modelar asignaciones de jefe, periodos, ventanas y excepciones; migraciones y
   pruebas de limites de fecha, zona horaria y permisos del Titular de Planeación.
2. Implementar flujo de revision con historial: trabajador no puede aprobar,
   jefe no puede revisar otra area y rechazo sin motivo no se acepta.
3. Implementar informe vinculado al PAT: cobertura de acciones del trimestre,
   actividades extraordinarias y cumplimiento tardio sin duplicados.
4. Aplicar bloqueo en servidor: impedir nuevos envios y permitir explicitamente
   consulta, regularizacion, correcciones y solicitud de prorroga.
5. Implementar panel y bandeja gubernamental con datos reales, considerando
   personas sin entregas, distincion entre entrega/cumplimiento y permisos por area.
6. Acordar indicador global y cierre anticipado; probar restauracion de respaldos,
   trazabilidad, concurrencia y exportaciones antes de usar datos institucionales.
