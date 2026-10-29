# PAT

Todo el frontend del PAT vive en esta carpeta.

| Archivo | Editar para |
| --- | --- |
| PatEditorPage.jsx | Captura, guardar, enviar al jefe, descargar PDF y manejar conflictos |
| PatListPage.jsx | Listado, filtros y eliminación de borradores propios sin enviar |
| PatSheet.jsx | Tabla, calendario, datos generales y nombres impresos |
| PatEvaluation.jsx | Logros, causas y decisiones de la segunda hoja |
| sheet.css | Apariencia de las hojas de captura |
| pat.css | Estilos auxiliares del modulo |
| model.js | Transformar controles al contrato de la API |
| model.test.js | Probar esas transformaciones |

No editar Informe Trimestral desde aqui. API compartida: ../../api/client.js.
Backend PAT y exportacion PDF: ../../../../backend/planning/.
Cambiar CSS o JSX no modifica el PDF: su maquetacion esta en planning/pdf.py.

La unidad de medida conserva la columna estrecha y el texto vertical de la
plantilla Word, tanto en la captura como en el PDF. Programado y Realizado
ocupan mitades separadas de la celda; el avance numérico usa solo informes
aceptados y no reemplaza la decisión final de Planeación. La indicación de
logros de la segunda hoja reproduce el texto de la plantilla Word y toma el
ejercicio del mismo PAT, sin un año fijo en el contenido.

El ejercicio de un PAT nuevo se obtiene de la fecha institucional de Ciudad de
México y no puede editarse en la hoja. Al abrir un PAT guardado se muestra su
año persistido, incluso si ya cambió el calendario; Django rechaza cambiarlo
al actualizarlo. Los filtros del listado sí permiten consultar otros años.

## Eliminar un borrador

La papelera aparece en el listado solo si `can_delete` es verdadero. Pide
confirmación y envía `DELETE /api/v1/annual-plans/{id}/` con la versión actual.
Solo quien creó el PAT puede retirarlo, con independencia de su rol. Si se
preparó una entrega pero nunca se envió, la entrega sigue pendiente y puede
prepararse otro PAT. Una entrega enviada, corregida o aceptada, o un PAT citado
por un informe, no se elimina. El servidor vuelve a comprobarlo al recibir el
DELETE; una versión desactualizada responde 409.

## Envío desde el PAT

El botón **Enviar al jefe inmediato** está junto a **Guardar PAT**. Solo el
propietario puede enviar; debe guardar antes los cambios y confirmar el envío.
El botón no guarda ni elige un jefe a partir del nombre impreso en la plantilla.

`patApi.submit(id, version)` llama a `POST /api/v1/annual-plans/{id}/submit/`.
Django busca la entrega de PAT que Planeación asignó a esa persona y ejercicio,
comprueba la versión y vincula/envía el documento en una única transacción.
Si la entrega ya tiene otro PAT, no lo sustituye. Sin asignación, con plazo cerrado
o contenido incompleto, muestra el error del servidor sin perder la captura.
Un conflicto 409 requiere recargar; no se repite automáticamente el envío.

Después de enviar, la captura pasa a solo lectura. Cada visto bueno pasa al
siguiente jefe de la ruta registrada; el último llega a Planeación sin que el
trabajador tenga que reenviar entre jefes.
Una devolución permite corregir, guardar y enviar nuevamente al jefe.
No se generan firmas electrónicas.

Los nombres y cargos impresos provienen de las cuentas configuradas por el
Titular de Planeación y son de solo lectura. El cargo se toma de **Cargo institucional**;
el área de adscripción se elige del catálogo y determina permisos; el departamento se escribe en la cuenta y aparece en la hoja. Un dato faltante aparece como **Campo no definido** y el servidor
impide enviar hasta corregir la configuración. La identidad de una entrega
se conserva aunque cambie la jefatura predeterminada después.

## Evaluación anual

La segunda hoja evalúa el mismo ejercicio del PAT aceptado más reciente, después
de que Planeación acepta su informe del cuarto trimestre. En 2026 basta T4;
desde 2027 también deben haberse enviado los tres informes anteriores o contar
con exención vigente. Planeación debe abrir un periodo independiente de
**Evaluación del PAT**; solo se puede guardar durante su plazo. La fecha prevista
del periodo PAT es una referencia y no bloquea la captura. Antes de la apertura la hoja
es de solo lectura; el borrador y el envío del PAT no reciben narrativas de
evaluación. `POST /api/v1/annual-plans/{id}/evaluation/` guarda exclusivamente
logros, causas y decisiones con control de versión. La columna de avance de
la primera hoja suma lo realizado en informes aceptados para cada acción, sin
promediar unidades distintas.
Las evaluaciones escritas bajo la regla antigua se conservan en un apartado
histórico de solo lectura; una migración las retira de la hoja del año nuevo.
