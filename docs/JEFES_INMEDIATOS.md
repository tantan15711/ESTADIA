# Asignación permanente de jefes inmediatos

## Configuración por el Dr. Castillo

1. Iniciar sesión con su cuenta de superadministrador.
2. Abrir **Administración → Usuarios** (`/admin/accounts/user/`). También se puede llegar desde **Administrar cuentas** en el panel de control.
3. Abrir la cuenta del trabajador y, en **SGOE**, seleccionar su **Departamento** y su **Jefe inmediato predeterminado**.
4. Guardar. Repetir una sola vez para cada trabajador. El mismo campo está disponible al crear una cuenta.

El jefe debe ser un director activo del mismo departamento o un superadministrador activo. Una cuenta no puede ser su propio jefe. Para cambiar de director, solo el superadministrador edita este campo nuevamente; trabajadores, directores y auxiliares no pueden modificar cuentas, aunque tengan acceso de personal al administrador de Django.

## Entregas y conservación del historial

En **Asignar entrega** solo se eligen el periodo y el responsable; el jefe aparece como dato de consulta. El servidor toma la relación guardada en la cuenta para nuevas entregas de PAT y de informes trimestrales. No se vuelve a seleccionar por cada PAT. La configuración de los periodos y de quién debe entregar sigue siendo explícita para conservar el cálculo de cumplimiento.

Cambiar el jefe predeterminado no reasigna entregas que ya existen, incluso si están en borrador: conservan su revisor original y su historial. Las cuentas existentes empiezan sin jefe predeterminado; no se infiere a partir de entregas antiguas. El Dr. Castillo debe configurarlo una vez antes de asignar nuevas entregas. Si falta jefe o dejó de ser elegible, la API no permite crear la entrega.

## Implementación

- `backend/accounts/models.py`: relación `User.immediate_supervisor`, protección contra eliminación del jefe referenciado y validación común.
- `backend/accounts/admin.py`: campo en alta y edición, lista de jefes activos y permisos exclusivos de `is_superuser`. Django registra los cambios de cuenta en **Historial** con el administrador responsable.
- `backend/accounts/serializers.py`: identificador y nombre del jefe, de solo lectura para React.
- `backend/oversight/views.py`: valida otra vez al asignar y copia el jefe en `Obligation.supervisor`. No modifica entregas anteriores.
- `frontend/src/features/seguimiento/CalendarPanel.jsx`: muestra el jefe de la persona seleccionada sin un selector por entrega.

`POST /api/v1/control/assign/` recibe únicamente `window` y `owner`. Enviar `supervisor` se rechaza: para cambiar de jefe se edita la cuenta en Administración. El texto del perfil `superadmin` por sí solo no concede autoridad; se requiere el privilegio real de superusuario.

Las pruebas en `backend/accounts/test_supervisors.py` comprueban permisos, persistencia entre periodos, validaciones, auditoría y conservación de revisores anteriores.
