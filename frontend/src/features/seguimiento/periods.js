export const FIRST_EXERCISE_YEAR = 2026;

/** El ejercicio inicial empieza con PAT 2026 e Informe Trimestral 2026/T4. */
export function nextWindowPeriod(windows = []) {
  const existing = new Set(windows.map(({ kind, year, quarter }) => `${kind}:${year}:${quarter}`));
  for (let year = FIRST_EXERCISE_YEAR; year <= 2100; year += 1) {
    const periods = year === FIRST_EXERCISE_YEAR ? [['pat', 0], ['report', 4], ['evaluation', 0]]
      : [['pat', 0], ['report', 1], ['report', 2], ['report', 3], ['report', 4], ['evaluation', 0]];
    for (const [kind, quarter] of periods) {
      if (!existing.has(`${kind}:${year}:${quarter}`)) return { kind, year, quarter };
    }
  }
  return { kind: 'pat', year: FIRST_EXERCISE_YEAR, quarter: 0 };
}

/** La primera entrega personal pendiente determina el ejercicio de una captura nueva. */
export function nextAssignedPeriod(obligations = [], ownerId, kind) {
  return obligations.filter((item) => item.kind === kind && String(item.owner) === String(ownerId)
    && item.year >= FIRST_EXERCISE_YEAR && item.state === 'draft'
    && (kind !== 'report' || item.year > FIRST_EXERCISE_YEAR || item.quarter === 4)
    && (kind === 'pat' ? !item.plan : !item.source_record))
    .sort((a, b) => a.year - b.year || a.quarter - b.quarter)[0] || null;
}
