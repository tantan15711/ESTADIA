# Textos de la interfaz

La interfaz utiliza español de México (`es-mx`) y archivos UTF-8. Los acentos,
la ñ y los signos de apertura forman parte del texto, también en mayúsculas.

## Administrador de Django

- `apps.py` de cada aplicación define su título con `verbose_name`.
- `models.py` define etiquetas de campos, nombres singulares y plurales, y las
  etiquetas de estados. Los códigos internos se mantienen sin traducir.
- `accounts/admin.py` configura el encabezado y traduce los nombres visibles
  de permisos tanto en usuarios como en grupos, sin cambiar sus códigos.
- `accounts/forms.py` adapta las ayudas de autenticación sin anunciar métodos
  no implementados. `SpanishMinimumLengthValidator` conserva la validación
  estándar, pero describe el mínimo de caracteres sin presentar un error anticipado.
- Los objetos tienen representaciones legibles para evitar nombres como
  `Obligation object (1)` en enlaces y registros recientes.
- Las migraciones `spanish_labels` actualizan los metadatos. La migración
  `forms_app/0003_translate_seeded_labels.py` corrige únicamente nombres iniciales
  conocidos del catálogo; conserva identificadores, relaciones y nombres personalizados.
  No fusiona departamentos si ya existe otro con el nombre acentuado.

## Frontend y mensajes

Los componentes incluyen texto, etiquetas accesibles, ayudas y confirmaciones
en español. `frontend/src/i18n/es.js` contiene etiquetas para campos de error y
eventos del historial. La traducción de instantáneas es solo de presentación:
no modifica el objeto original ni el contenido libre capturado por una persona.
No traducir claves JSON, nombres de variables, rutas, códigos de permisos o estados
persistidos. Los mensajes propios del backend también deben llevar acentos.
Los errores del esquema de formatos se presentan en español, no con el mensaje
inglés de la biblioteca `jsonschema`.

Los nombres de usuarios y el texto libre previamente guardado se muestran tal
como fueron capturados. No se corrigen automáticamente documentos ni cuentas.

## Verificación

- `accounts/test_localization.py`: administrador, permisos, etiquetas y catálogos.
- `frontend/src/i18n/es.test.js`: traducción sin mutar datos ni texto libre.
- `frontend/e2e/spanish.spec.js`: acceso, inicio del administrador y alta de usuario
  en escritorio y móvil. Solo consulta; no crea cuentas de prueba en la base local.
  `E2E_ADMIN_BASE_URL` permite apuntarlo a un servidor con una base aislada.
- Los selectores de las pruebas E2E deben utilizar los nombres visibles acentuados.

Después de actualizar, ejecutar `manage.py migrate` y reiniciar Django si se
inició con `--noreload`. En React, Vite actualiza el contenido automáticamente.
