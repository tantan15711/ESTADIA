# Organigrama y revisión escalonada

## Configuración por el Dr. Castillo

1. Iniciar sesión con su cuenta del Titular de Planeación.
2. Abrir **Administración → Usuarios** (`/admin/accounts/user/`). También se puede llegar desde **Administrar cuentas** en el panel de control.
3. En **Áreas de adscripción**, crear cada área y su **Área superior** cuando corresponda. No se permiten ciclos.
4. En **Usuarios**, elegir el **Área de adscripción** del catálogo y escribir el **Departamento** tal como debe aparecer en los formularios. Completar nombre, apellido y jefe inmediato.
5. Usar **Director** para quien valida y entrega sus propios formatos; **Jefe superior** para quien solo valida.
6. Indicar **Vigente desde** y **Motivo del cambio**, y guardar.

También se puede asignar un grupo completo desde **Control de Planeación → Usuarios**. Allí se indica una fecha de vigencia no futura y un motivo para el movimiento; el cambio queda asociado al Titular de Planeación que lo realizó. El campo **Inicio de funciones** de la cuenta es informativo y no sustituye la fecha de la relación con el jefe.

El área seleccionada determina permisos, grupos y cadena de jefaturas; el departamento escrito es solo el dato institucional impreso en PAT e informes. Puede tener el mismo nombre que el área. El jefe debe ser un director o jefe superior activo del área propia o de un área superior, o el Titular de Planeación. No se permiten ciclos de jefatura. Solo el Titular de Planeación cambia estas relaciones.

Ejemplo: **Secretaría Académica** → **Servicios Escolares** → **Biblioteca** son áreas de mayor a menor nivel. Liz Alvarado es Jefe superior en Secretaría Académica; Wendy Marroquín es Directora en Servicios Escolares, con Liz como jefa; una persona de Biblioteca es Trabajadora con Wendy como jefa. La entrega de Biblioteca recorre Wendy → Liz → Planeación. La entrega propia de Wendy recorre Liz → Planeación. El jefe superior no crea PAT ni informes propios.

Al iniciar sesión, el jefe superior entra directamente a **Mis entregas y revisiones**. Puede consultar los documentos asignados, pero no ve botones de nueva captura y las rutas de creación lo devuelven a la bandeja. Django rechaza igualmente las altas de PAT e informes hechas directamente contra la API.

## Entregas y conservación del historial

Guardar un periodo PAT o Informe Trimestral no crea entregas automáticamente. En **Habilitar entregas**, el Titular de Planeación selecciona el periodo y marca uno, varios o todos los trabajadores y directores elegibles. El servidor copia el jefe inmediato predeterminado de cada cuenta en cada entrega nueva; no se elige de nuevo por formulario.

Al habilitar una entrega nueva se copia toda la cadena de revisores. Cambiar el organigrama después no reasigna entregas existentes. Las entregas anteriores a esta función conservan su único jefe registrado. Si falta departamento o jefe válido, se rechaza el grupo completo. Repetir la operación incorpora personas nuevas sin duplicar las anteriores. Cada aprobación pasa al siguiente jefe; el último visto bueno llega a Planeación. Una devolución permite corregir y el reenvío reinicia la ruta desde el primer jefe.

## Datos fijos del PAT

El servidor determina nombre completo del responsable, área de adscripción, departamento impreso, cargo del responsable, nombre y cargo del jefe inmediato y nombre del titular de Planeación. En la plantilla, **cargo** se toma de **Cargo institucional** de cada perfil. El jefe del PAT es el registrado al habilitar esa entrega. La pantalla muestra **Campo no definido** si falta un dato. Se puede guardar un borrador, pero no enviarlo hasta que el Titular de Planeación configure los nombres, cargos y áreas faltantes. El servidor ignora cualquier intento de sustituir estos datos desde la API. El departamento de documentos existentes queda guardado como instantánea; cambiar el perfil no reescribe un PAT aceptado.

Cada movimiento nuevo cierra la vigencia anterior y abre otra en el **Historial de adscripción y jefaturas**, visible al Titular de Planeación. La migración inicial conserva la relación que ya estaba registrada, pero muestra **Inicio no documentado**: no inventa una fecha histórica.

## Implementación

- `backend/accounts/models.py`: relación `User.immediate_supervisor`, protección contra eliminación del jefe referenciado y validación común.
- `backend/accounts/admin.py`: campo en alta y edición, lista de jefes activos y permisos exclusivos de `is_superuser`. Django registra los cambios de cuenta en **Historial** con el administrador responsable.
- `backend/accounts/assignment.py`: cierre y apertura transaccional de vigencias con actor y motivo.
- `backend/accounts/serializers.py`: identificador y nombre del jefe, de solo lectura para React.
- `backend/oversight/views.py`: valida el grupo y crea las etapas inmutables de cada obligación.
- `backend/oversight/services.py`: comprueba el revisor de turno y avanza o reinicia la cadena.
- `backend/planning/services.py`: obtiene la identidad fija desde los perfiles y la jefatura de la entrega.
- `frontend/src/features/seguimiento/CalendarPanel.jsx`: separa la configuración del calendario de la selección múltiple de destinatarios.

`POST /api/v1/control/windows/` solo configura fechas y captura. `POST /api/v1/control/assign-bulk/` recibe `window`, `version` y `owners` (identificadores únicos); es atómico, habilita la captura si estaba desactivada y devuelve cuántas entregas creó. `POST /api/v1/control/assign/` permanece disponible para clientes anteriores. Enviar `supervisor` se rechaza: para cambiar de jefe se edita la cuenta en Administración. El valor técnico del perfil `superadmin` por sí solo no concede autoridad; se requiere el privilegio real de superusuario.

Las pruebas en `backend/accounts/test_supervisors.py` comprueban permisos, persistencia entre periodos, validaciones, auditoría y conservación de revisores anteriores.
