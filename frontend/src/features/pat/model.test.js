/** Pruebas puras sin navegador ni cuenta; ejecutar con node --test. */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fromServer, toPayload, newPlan, newAction, wordCount, inQuarter, monthProgress, institutionalDate, institutionalYear, achievementGuidance } from './model.js';

test('el ejercicio institucional respeta la fecha de Ciudad de México', () => {
  assert.equal(institutionalYear(new Date('2027-01-01T03:00:00Z')), 2026);
  assert.equal(institutionalYear(new Date('2027-01-01T07:00:00Z')), 2027);
  assert.equal(institutionalDate(new Date('2027-01-01T03:00:00Z')), '2026-12-31');
  assert.equal(institutionalDate(new Date('2027-01-01T07:00:00Z')), '2027-01-01');
  assert.equal(newPlan({}).year, 2026);
  assert.equal(newPlan({}, { year: 2026 }).year, 2026);
});

test('la guía de logros usa el mismo ejercicio del PAT y conserva el texto de Word', () => {
  const text = achievementGuidance(2027);
  assert.match(text, /resultados alcanzados durante 2027/);
  assert.match(text, /párrafos de máximo 100 palabras/);
  assert.match(text, /tablas, gráficas, notas a pie de página, anexos/);
  assert.match(text, /figuras y anexos no se contabilizará/);
  assert.doesNotMatch(text, /2025|2026/);
});

test('el cargo institucional no se confunde con el área de adscripción', () => {
  const draft = newPlan({ first_name: 'Ana', affiliation: 'Servicios Escolares',
    department_text: 'Departamento de Biblioteca',
    position: 'Coordinadora', immediate_supervisor_name: 'Liz',
    immediate_supervisor_position: 'Secretaria Académica' });
  assert.equal(draft.affiliation, 'Servicios Escolares');
  assert.equal(draft.department_text, 'Departamento de Biblioteca');
  assert.equal(draft.responsible_position, 'Coordinadora');
  assert.equal(draft.supervisor_position, 'Secretaria Académica');
});

test('payload excludes protected fields and keeps persisted UUIDs', () => {
  const draft = newPlan({ username: 'worker' });
  draft.owner = 99; draft.status = 'approved';
  draft.actions = [{ ...newAction(), id: 'persisted-uuid', number: 42, planned_quantity: '2.50', months: [12, 1] }];
  const payload = toPayload(draft);
  assert.equal(payload.owner, undefined);
  assert.equal(payload.status, undefined);
  for (const key of ['responsible_name', 'affiliation', 'department_text', 'responsible_position', 'supervisor_name', 'supervisor_position', 'planning_director_name']) {
    assert.equal(payload[key], undefined);
  }
  assert.equal(payload.actions[0].number, undefined);
  assert.equal(payload.actions[0].key, undefined);
  assert.equal(payload.actions[0].id, 'persisted-uuid');
  assert.equal(payload.actions[0].planned_quantity, undefined);
  assert.equal(payload.actions[0].realized_months, undefined);
  assert.deepEqual(payload.actions[0].months, [1, 12]);
});
test('unsaved actions do not send temporary IDs or derived month counts', () => {
  const draft = newPlan({ username: 'worker' }); draft.actions = [newAction()];
  assert.equal(toPayload(draft).actions[0].id, undefined);
  assert.equal(toPayload(draft).actions[0].planned_quantity, undefined);
});
test('server month lists and archives remain usable', () => {
  const plan = fromServer({ actions: [{ id: 'one', is_active: false, planned_quantity: null }] });
  assert.deepEqual(plan.actions[0].realized_months, []);
  assert.equal(plan.actions[0].key, 'one');
  assert.equal(plan.actions[0].is_active, false);
});
test('PAT month percentage follows programmed and manually realized months', () => {
  assert.deepEqual(monthProgress({ months: [1, 2, 5, 7], realized_months: [2, 5, 7] }),
    { planned: 4, realized: 3, percentage: 75 });
  assert.equal(monthProgress({ months: [], realized_months: [] }).percentage, null);
  assert.deepEqual(monthProgress({ months: [1, 2, 3], exempt_months: [2], realized_count: 1 }),
    { planned: 2, realized: 1, percentage: 50 });
});
test('quarter membership does not multiply activities or split targets', () => {
  const action = { months: [1, 2, 3, 4, 12] };
  assert.equal(inQuarter(action, 1), true);
  assert.equal(inQuarter(action, 2), true);
  assert.equal(inQuarter(action, 3), false);
  assert.equal(inQuarter(action, 4), true);
});
test('word count follows paragraph whitespace, including empty values', () => {
  assert.equal(wordCount('  '), 0);
  assert.equal(wordCount('Uno\n dos\t tres'), 3);
  assert.equal(wordCount('palabra '.repeat(100)), 100);
});
