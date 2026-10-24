import test from 'node:test';
import assert from 'node:assert/strict';
import { visibleReviewIssues } from './reviewIssues.js';

const issue = { target_id: 'action-1', comment: 'Ajustar la meta anual' };
const owner = { id: 1, username: 'responsable' };
const boss = { id: 2, username: 'jefe' };
const planning = { id: 3, username: 'planeacion' };
const returned = { action: 'return', actor__username: boss.username, snapshot: { issues: [issue] } };

test('el responsable y quien pidió la corrección ven la observación pendiente', () => {
  assert.deepEqual(visibleReviewIssues({ state: 'correction', owner: owner.id, history: [returned] }, owner), [issue]);
  assert.deepEqual(visibleReviewIssues({ state: 'boss', owner: owner.id, can_review: true, history: [returned] }, boss), [issue]);
});

test('la siguiente revisión recibe el documento limpio, sin borrar el historial', () => {
  const item = { state: 'planning', owner: owner.id, can_review: true, history: [returned] };
  assert.deepEqual(visibleReviewIssues(item, planning), []);
  item.history.unshift({ action: 'approve', actor__username: boss.username, snapshot: {} });
  assert.deepEqual(visibleReviewIssues(item, boss), []);
  assert.deepEqual(visibleReviewIssues(item, planning), []);
  assert.deepEqual(item.history[1].snapshot.issues, [issue]);
});

test('una nueva devolución inicia su propia revisión', () => {
  const nextIssue = { target_id: 'action-2', comment: 'Precisar el indicador' };
  const item = { state: 'boss', owner: owner.id, can_review: true, history: [
    { action: 'return', actor__username: planning.username, snapshot: { issues: [nextIssue] } },
    { action: 'approve', actor__username: boss.username, snapshot: {} }, returned,
  ] };
  assert.deepEqual(visibleReviewIssues(item, planning), [nextIssue]);
  assert.deepEqual(visibleReviewIssues(item, boss), []);
});
