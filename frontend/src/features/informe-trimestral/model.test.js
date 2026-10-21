import test from 'node:test';
import assert from 'node:assert/strict';
import { actionsFromPat, mergeActions, newAction, pendingIssues, toPayload } from './model.js';

test('las acciones conservan su identificador al guardar y sincronizar el PAT', () => {
  const first = newAction();
  const plan = { actions: [{ id: 'pat-1', number: 1, description: 'Actividad', unit: 'Eventos',
    planned_quantity: '0', months: [1], is_active: true }] };
  const [fromPat] = actionsFromPat(plan, 1);
  assert.equal(fromPat.pat_action_id, 'pat-1');
  const captured = { ...fromPat, done: '1', description: 'Realizado' };
  const [resynced] = mergeActions([captured], actionsFromPat(plan, 1), { carry: true });
  assert.equal(resynced.entry_id, captured.entry_id);
  const payload = toPayload({ year: '2026', quarter: '1', work_area: 'Área', month_year: '',
    prepared_by: '', report_date: '', approved_by: '', received_date: '', pat_plan_id: 'pat', actions: [first] });
  assert.equal(payload.data.actions[0].entry_id, first.entry_id);
});

test('antes de preparar exige fecha y causa cuando corresponde', () => {
  const report = { quarter: '1', work_area: 'Área', actions: [{ ...newAction(), in_pat: 'no',
    pat_action: 'Extra', unit: 'Eventos', description: 'Resultado', done: '2', planned: '0', done_date: '', shortfall_reason: '' }] };
  assert.match(pendingIssues(report).join(' '), /fecha de realización/);
  report.actions[0].done = '0';
  assert.match(pendingIssues(report).join(' '), /explica por qué no se realizó/);
  report.actions[0].shortfall_reason = 'Se pospuso';
  assert.deepEqual(pendingIssues(report), []);
});

test('evidencia solo por Drive y fecha dentro del trimestre', () => {
  const report = { year: '2026', quarter: '1', work_area: 'Área', actions: [{ ...newAction(), in_pat: 'no',
    pat_action: 'Extra', unit: 'Eventos', description: 'Resultado', done: '2', done_date: '2026-04-01',
    evidence_url: 'https://example.org/foto' }] };
  assert.match(pendingIssues(report).join(' '), /fecha debe corresponder/);
  assert.match(pendingIssues(report).join(' '), /Google Drive/);
  report.actions[0].done_date = '2026-03-31';
  report.actions[0].evidence_url = 'https://drive.google.com/file/d/123/view';
  assert.deepEqual(pendingIssues(report), []);
});
