import test from 'node:test';
import assert from 'node:assert/strict';
import { nextAssignedPeriod, nextWindowPeriod } from './periods.js';

test('el calendario comienza con PAT 2026 y avanza por sus cuatro trimestres', () => {
  assert.deepEqual(nextWindowPeriod([]), { kind: 'pat', year: 2026, quarter: 0 });
  const windows = [{ kind: 'pat', year: 2026, quarter: 0 },
    ...[1, 2, 3, 4].map((quarter) => ({ kind: 'report', year: 2026, quarter }))];
  assert.deepEqual(nextWindowPeriod(windows.slice(0, 1)), { kind: 'report', year: 2026, quarter: 1 });
  assert.deepEqual(nextWindowPeriod(windows), { kind: 'pat', year: 2027, quarter: 0 });
});

test('la captura usa la primera obligación pendiente propia sin documento', () => {
  const rows = [
    { kind: 'report', owner: 1, year: 2026, quarter: 1, state: 'exempt' },
    { kind: 'report', owner: 1, year: 2026, quarter: 2, state: 'draft', source_record: 'guardado' },
    { kind: 'report', owner: 2, year: 2026, quarter: 2, state: 'draft' },
    { kind: 'report', owner: 1, year: 2026, quarter: 3, state: 'draft' },
    { kind: 'report', owner: 1, year: 2027, quarter: 1, state: 'draft' },
  ];
  assert.equal(nextAssignedPeriod(rows, 1, 'report').quarter, 3);
});
