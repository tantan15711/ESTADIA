/** El jefe superior revisa entregas, pero no captura documentos propios. */
export function canCaptureDocuments(user) {
  return Boolean(user) && (user.is_superuser || user.role !== 'jefe_superior');
}
