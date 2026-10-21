/** Solo trabajadores y directores presentan formatos propios. */
export function canCaptureDocuments(user) {
  return Boolean(user) && !user.is_superuser && ['trabajador', 'director'].includes(user.role);
}
