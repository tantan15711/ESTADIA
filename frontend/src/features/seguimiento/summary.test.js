import test from 'node:test';
import assert from 'node:assert/strict';
import { summarizeReports, deliveryTotals } from './summary.js';

const people = [
  { id: 1, username: 'ana', role: 'trabajador', department_name: 'Finanzas' },
  { id: 2, username: 'bea', role: 'trabajador', department_name: 'Biblioteca' },
  { id: 3, username: 'root', role: 'superadmin' },
];
const row = (id, fields = {}) => ({ id, kind: 'report', owner: 1, owner_name: 'ana', department: 'Finanzas', year: 2026, quarter: id, state: 'draft', submitted_at: null, late: false, overdue: false, ...fields });

test('cuenta informes unicos, no reenvíos, y separa recibido de aceptado', () => {
  const sent = row(1, { state: 'accepted', submitted_at: '2026-04-01T12:00:00Z', submissions: [{}, {}] });
  const correction = row(2, { state: 'correction', submitted_at: '2026-07-15T12:00:00Z', late: true, overdue: true });
  const [a, b] = summarizeReports([sent, sent, correction, row(3), row(4, { kind: 'pat' })], people);
  assert.equal(a.assigned, 3);
  assert.equal(a.submitted, 2);
  assert.equal(a.accepted, 1);
  assert.equal(a.not_sent, 1);
  assert.equal(a.corrections, 1);
  assert.equal(a.late, 1);
  assert.equal(a.overdue, 1);
  assert.equal(a.submission_percentage, 66.67);
  assert.equal(a.acceptance_percentage, 33.33);
  assert.equal(a.timely_percentage, 33.33);
  assert.equal(a.latest_submission, correction.submitted_at);
  assert.equal(b.submission_percentage, null);
});

test('filtra numerador y denominador por ejercicio y trimestre', () => {
  const rows = [row(1, { submitted_at: '2026-04-01T12:00:00Z' }), row(2), row(3, { year: 2025 })];
  const [a] = summarizeReports(rows, people, { year: '2026', quarter: '2', search: 'Finanzas' });
  assert.equal(a.assigned, 1);
  assert.equal(a.submitted, 0);
  assert.equal(a.submission_percentage, 0);
});

test('sin asignaciones no significa cero de cumplimiento y no omite trabajadores', () => {
  const result = summarizeReports([], people);
  assert.equal(result.length, 2);
  assert.equal(result[0].submission_percentage, null);
  assert.equal(result[1].assigned, 0);
});

test('conserva personas históricas e identifica por id, no por nombres iguales', () => {
  const rows = [row(1), row(2, { owner: 9, owner_name: 'ana', department: 'Archivo' })];
  const result = summarizeReports(rows, people);
  assert.equal(result.filter((p) => p.name === 'ana').length, 2);
  assert.equal(result.find((p) => p.id === 9).assigned, 1);
  assert.equal(summarizeReports(rows, people, { search: 'Archivo' }).length, 1);
});

test('una exención no cuenta como incumplimiento ni como entrega esperada', () => {
  const [person] = summarizeReports([row(1, { state: 'exempt' }), row(2, { state: 'accepted', submitted_at: '2026-07-01T12:00:00Z' })], people);
  assert.equal(person.exempt, 1);
  assert.equal(person.assigned, 1);
  assert.equal(person.not_sent, 0);
  assert.equal(person.submission_percentage, 100);
});

test('el director cuenta solo entregas de subordinados directos, sin la suya', () => {
  const rows = [
    row(1, { owner: 10, supervisor: 20, state: 'accepted', submitted_at: '2026-04-01T12:00:00Z' }),
    row(2, { owner: 20, supervisor: 30, state: 'accepted', submitted_at: '2026-04-01T12:00:00Z' }),
    row(3, { owner: 40, supervisor: 30, state: 'draft' }),
  ];
  assert.deepEqual(deliveryTotals(rows, { id: 20, role: 'director', is_superuser: false }), {
    expected: 1, exempt: 0, accepted: 1, reviewing: 0, overdue: 0, late: 0,
  });
  assert.equal(deliveryTotals(rows, { id: 30, role: 'jefe_superior' }).expected, 2);
});

test('planeación y auxiliar con monitoreo ven todo; trabajador ve sus entregas', () => {
  const rows = [row(1, { owner: 10, supervisor: 20 }), row(2, { owner: 20, supervisor: 30 })];
  assert.equal(deliveryTotals(rows, { id: 30, role: 'superadmin', is_superuser: true }).expected, 2);
  assert.equal(deliveryTotals(rows, { id: 31, role: 'auxiliar', planning_access: true }).expected, 2);
  assert.equal(deliveryTotals(rows.slice(0, 1), { id: 10, role: 'trabajador' }).expected, 1);
});
