/** Pruebas puras sin navegador ni cuenta; ejecutar con node --test. */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fromServer, toPayload, newPlan, newAction, wordCount, inQuarter } from './model.js';

test('payload excludes protected fields and keeps persisted UUIDs', () => {
  const draft = newPlan({ username: 'worker' });
  draft.owner = 99; draft.status = 'approved';
  draft.actions = [{ ...newAction(), id: 'persisted-uuid', number: 42, planned_quantity: '2.50', months: [12, 1] }];
  const payload = toPayload(draft);
  assert.equal(payload.owner, undefined);
  assert.equal(payload.status, undefined);
  assert.equal(payload.actions[0].number, undefined);
  assert.equal(payload.actions[0].key, undefined);
  assert.equal(payload.actions[0].id, 'persisted-uuid');
  assert.equal(payload.actions[0].planned_quantity, '2.50');
  assert.deepEqual(payload.actions[0].months, [1, 12]);
});
test('unsaved actions do not send temporary IDs and blank quantity stays null', () => {
  const draft = newPlan({ username: 'worker' }); draft.actions = [newAction()];
  assert.equal(toPayload(draft).actions[0].id, undefined);
  assert.equal(toPayload(draft).actions[0].planned_quantity, null);
});
test('server null values become controlled inputs, and archives remain', () => {
  const plan = fromServer({ actions: [{ id: 'one', is_active: false, planned_quantity: null }] });
  assert.equal(plan.actions[0].planned_quantity, '');
  assert.equal(plan.actions[0].key, 'one');
  assert.equal(plan.actions[0].is_active, false);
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
