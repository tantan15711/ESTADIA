# PAT

Todo el frontend del PAT vive en esta carpeta.

| Archivo | Editar para |
| --- | --- |
| PatEditorPage.jsx | Captura, guardar, descargar PDF y manejar conflictos |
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
