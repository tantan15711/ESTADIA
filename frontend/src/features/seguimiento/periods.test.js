import test from 'node:test';
import assert from 'node:assert/strict';
import { nextAssignedPeriod, nextWindowPeriod } from './periods.js';

test('el calendario inicia en PAT y T4 de 2026, después sigue T1-T4 cada año', () => {
  assert.deepEqual(nextWindowPeriod([]), { kind: 'pat', year: 2026, quarter: 0 });
  const windows = [{ kind: 'pat', year: 2026, quarter: 0 }, { kind: 'report', year: 2026, quarter: 4 },
    { kind: 'evaluation', year: 2026, quarter: 0 }];
  assert.deepEqual(nextWindowPeriod(windows.slice(0, 1)), { kind: 'report', year: 2026, quarter: 4 });
  assert.deepEqual(nextWindowPeriod(windows.slice(0, 2)), { kind: 'evaluation', year: 2026, quarter: 0 });
  assert.deepEqual(nextWindowPeriod(windows), { kind: 'pat', year: 2027, quarter: 0 });
  assert.deepEqual(nextWindowPeriod([...windows, { kind: 'pat', year: 2027, quarter: 0 }]),
    { kind: 'report', year: 2027, quarter: 1 });
});

test('la captura usa la primera obligación pendiente propia sin documento', () => {
  const rows = [
    { kind: 'report', owner: 1, year: 2026, quarter: 1, state: 'exempt' },
    { kind: 'report', owner: 1, year: 2026, quarter: 2, state: 'draft', source_record: 'guardado' },
    { kind: 'report', owner: 2, year: 2026, quarter: 2, state: 'draft' },
    { kind: 'report', owner: 1, year: 2026, quarter: 3, state: 'draft' },
    { kind: 'report', owner: 1, year: 2026, quarter: 4, state: 'draft' },
    { kind: 'report', owner: 1, year: 2027, quarter: 1, state: 'draft' },
  ];
  assert.equal(nextAssignedPeriod(rows, 1, 'report').quarter, 3);
});

test('un T1 aceptado permite abrir el T2 de 2026 que Planeación asignó', () => {
  const rows = [
    { kind: 'report', owner: 9, year: 2026, quarter: 1, state: 'accepted', source_record: 'enviado' },
    { kind: 'report', owner: 9, year: 2026, quarter: 2, state: 'draft', source_record: null },
  ];
  assert.equal(nextAssignedPeriod(rows, 9, 'report').quarter, 2);
});
