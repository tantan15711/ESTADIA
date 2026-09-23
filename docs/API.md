# Contrato API v1

La API relacional PAT (`annual-plans`, `alignments`, `prior-year`, `quarterly-source`)
se describe con ejemplos en [PAT DP-RG.01](PAT.md#api). Usa la misma sesion y CSRF.
Los recursos `forms` y `records` siguientes conservan sus contratos anteriores.

Exportacion: `GET /annual-plans/{id}/pdf/?version=N` devuelve PDF autenticado de
la version guardada. Detalles HTTP y limitaciones en [Inicio y PDF](INICIO_Y_PDF.md#pdf).
La pantalla reservada `/informe-trimestral` no realiza escrituras ni representa
un nuevo endpoint: el modelo institucional trimestral sigue pendiente.

Para entender la implementacion y donde editar, consultar [Documentacion del codigo](CODIGO.md).

Base: `/api/v1`. JSON, sesion Django y CSRF. Todas las rutas conservan slash final. OpenAPI generado en `openapi.yaml`; Swagger en `/api/v1/docs/` requiere sesion. El cliente React centraliza cookies, CSRF y errores.

## Autenticacion

1. GET `/auth/csrf/` devuelve `{csrf_token}` y establece cookie CSRF HttpOnly.
2. POST `/auth/login/` con `{username,password}` y cabecera `X-CSRFToken` devuelve `{user,csrf_token}`. Usar el nuevo token por la rotacion de sesion.
3. GET `/auth/me/` devuelve usuario, rol y departamento. No expone contrasena.
4. POST `/auth/logout/` con CSRF invalida la sesion.

GET `/health/` es publico y verifica respuesta del proceso, no disponibilidad completa de la base de datos. La API devuelve 403 para ausencia de sesion con SessionAuthentication. Login invalido: 400; limite de login: 429.

## Catalogos y registros

| Metodo | Ruta | Resultado |
| --- | --- | --- |
| GET | `/forms/` | Lista no paginada de formatos activos y schema de datos |
| GET | `/forms/{code}/` | Definicion de formato |
| GET | `/records/?form=...&year=2026&search=...&page=1` | `{count,next,previous,results}`; 25 registros por pagina |
| POST | `/records/` | Crear borrador; 201 |
| GET | `/records/{uuid}/` | Recuperar borrador autorizado |
| PATCH | `/records/{uuid}/` | Modificar con version; 200 o 409 |

Creacion:

```json
{"form":"informe-trimestral","title":"Seguimiento de septiembre","year":2026,"period":3,"data":{"area_trabajo":"Planeacion","descripcion_actividades":"Borrador"}}
```

Actualizacion:

```json
{"version":1,"title":"Titulo corregido","data":{"area_trabajo":"Planeacion","observaciones":"Corregido"}}
```

`data` reemplaza el objeto completo cuando se envia. No se hace merge profundo. Omitir `data` en PATCH conserva los datos existentes. La respuesta devuelve version incrementada, metadatos y `can_edit`. En 409 el servidor NO guarda nada; conservar la captura, leer la version vigente y resolver diferencias antes de reenviar. No reintentar escrituras automaticamente.

El servidor asigna propietario, departamento, estado draft y version del schema. No admite cambiar de formato ni eliminar registros desde esta API. El periodo permitido depende del formato; ejercicio entre 2000 y 2100 es un limite tecnico inicial. Los borradores aceptan campos parciales, pero validan tipos y longitudes presentes mediante JSON Schema. No hay validacion de entrega final todavia.

## Politica inicial pendiente de aprobacion

Trabajador y Auxiliar: crear, consultar y editar lo propio. Director: lo propio y lectura del departamento asignado; no edita registros de terceros. Superusuario Django: acceso administrativo. El nombre de rol superadmin NO concede por si solo el privilegio `is_superuser`; se evita ampliar acceso accidentalmente al editar un rol.

No existe relacion real con SIIUP aun. Revisar esta politica con Planeacion antes de ampliar permisos. La API aplica el filtro antes de recuperar un registro: un UUID fuera del ambito produce 404 y no expone sus metadatos.

## Errores

400: errores por campo o datos no validos. 403: sesion, CSRF o permiso. 404: recurso inexistente o fuera de ambito. 405: operacion no implementada. 409: version desactualizada. 429: limite temporal. Un error de red no debe presentarse como guardado.
