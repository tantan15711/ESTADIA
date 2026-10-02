# PAT

Todo el frontend del PAT vive en esta carpeta.

| Archivo | Editar para |
| --- | --- |
| PatEditorPage.jsx | Captura, guardar, enviar al jefe, descargar PDF y manejar conflictos |
| PatListPage.jsx | Listado y filtros |
| PatSheet.jsx | Tabla, calendario, datos generales y nombres impresos |
| PatEvaluation.jsx | Logros, causas y decisiones de la segunda hoja |
| sheet.css | Apariencia de las hojas de captura |
| pat.css | Estilos auxiliares del modulo |
| model.js | Transformar controles al contrato de la API |
| model.test.js | Probar esas transformaciones |

No editar Informe Trimestral desde aqui. API compartida: ../../api/client.js.
Backend PAT y exportacion PDF: ../../../../backend/planning/.
Cambiar CSS o JSX no modifica el PDF: su maquetacion esta en planning/pdf.py.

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

Después de enviar, la captura pasa a solo lectura. El visto bueno del jefe pasa
directamente a revisión de Planeación; el trabajador no tiene que reenviarla.
Una devolución permite corregir, guardar y enviar nuevamente al jefe.
No se generan firmas electrónicas ni se cambia el flujo de aprobación existente.
