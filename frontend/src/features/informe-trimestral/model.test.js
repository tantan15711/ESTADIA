import test from 'node:test';
import assert from 'node:assert/strict';
import { actionsFromPat, mergeActions, monthYearLabel, newAction, newReport, pendingIssues, toPayload } from './model.js';
import { institutionalDate } from '../pat/model.js';

test('la cabecera y firmas nuevas vienen del perfil y la fecha institucional', () => {
  const report = newReport({ first_name: 'Ana', last_name: 'Pérez', department_name: 'Biblioteca', immediate_supervisor_name: 'Luis Torres' });
  assert.equal(report.prepared_by, 'Ana Pérez');
  assert.equal(report.approved_by, 'Luis Torres');
  assert.equal(report.report_date, institutionalDate());
  assert.equal(report.work_area, 'Biblioteca');
  assert.equal(report.month_year, report.report_date.slice(0, 7));
  assert.equal(report.year, '2026');
  assert.equal(report.quarter, '1');
});

test('el periodo asignado gobierna año y trimestre, no la fecha de elaboración', () => {
  const report = newReport({ first_name: 'Ana' }, { year: 2026, quarter: 1 });
  assert.equal(report.year, '2026');
  assert.equal(report.quarter, '1');
  assert.equal(report.month_year, institutionalDate().slice(0, 7));
});

test('sin nombre de jefe configurado el informe señala el dato faltante', () => {
  const report = newReport({ first_name: 'Ana', last_name: 'Pérez' });
  assert.match(pendingIssues(report).join(' '), /jefe inmediato no configurado/);
});

test('mes y año se muestran con inicial mayúscula', () => {
  assert.equal(monthYearLabel('2026-10'), 'Octubre de 2026');
  assert.equal(monthYearLabel(''), '');
});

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

test('cada mes programado tiene bloque propio y el incumplido reaparece después', () => {
  const plan = { id: 'pat-2026', year: 2026, actions: [{ id: 'accion-1', number: 1,
    description: 'Inventario', unit: 'Documento', months: [8, 9, 10], is_active: true }] };
  assert.deepEqual(actionsFromPat(plan, 3).map((a) => a.scheduled_month), ['8', '9']);
  const previous = [{ kind: 'report', state: 'planning', submitted_at: '2026-10-01T12:00:00Z',
    plan: 'pat-2026', year: 2026, quarter: 3,
    entries: [{ action: 'accion-1', scheduled_month: 8, realized: '0' },
      { action: 'accion-1', scheduled_month: 9, realized: '1' }] }];
  assert.deepEqual(actionsFromPat(plan, 4, [], previous).map((a) => a.scheduled_month), ['8', '10']);
});

test('antes de preparar exige estado, fecha si cumplió y justificación si incumplió', () => {
  const report = { quarter: '1', pat_plan_id: 'pat', work_area: 'Área', prepared_by: 'Ana', report_date: '2026-04-01', approved_by: 'Luis', actions: [{ ...newAction(), in_pat: 'no',
    pat_action: 'Extra', unit: 'Eventos', description: 'Resultado', done_date: '', shortfall_reason: '' }] };
  assert.match(pendingIssues(report).join(' '), /cumplió o incumplió/);
  report.actions[0].completion = 'si';
  assert.match(pendingIssues(report).join(' '), /fecha de realización/);
  report.actions[0].completion = 'no';
  assert.match(pendingIssues(report).join(' '), /justifica el incumplimiento/);
  report.actions[0].shortfall_reason = 'Se pospuso';
  assert.deepEqual(pendingIssues(report), []);
});

test('un PAT exento permite informar actividades nuevas sin elegir un PAT aceptado', () => {
  const report = { year: '2026', quarter: '1', pat_plan_id: '', work_area: 'Área',
    prepared_by: 'Ana', report_date: '2026-01-10', approved_by: 'Luis',
    actions: [{ ...newAction(), in_pat: 'no', pat_action: 'Actividad nueva', unit: 'Eventos',
      description: 'Se realizó la actividad', completion: 'si', done_date: '2026-01-10' }] };
  assert.match(pendingIssues(report).join(' '), /PAT de origen/);
  assert.deepEqual(pendingIssues(report, true), []);
});

test('evidencia solo por Drive y fecha dentro del trimestre', () => {
  const report = { year: '2026', quarter: '1', pat_plan_id: 'pat', work_area: 'Área', prepared_by: 'Ana', report_date: '2026-04-01', approved_by: 'Luis', actions: [{ ...newAction(), in_pat: 'no',
    pat_action: 'Extra', unit: 'Eventos', description: 'Resultado', completion: 'si', done_date: '2026-04-01',
    evidence_url: 'https://example.org/foto' }] };
  assert.match(pendingIssues(report).join(' '), /fecha debe corresponder/);
  assert.match(pendingIssues(report).join(' '), /Google Drive/);
  report.actions[0].done_date = '2026-03-31';
  report.actions[0].evidence_url = 'https://drive.google.com/file/d/123/view';
  assert.deepEqual(pendingIssues(report), []);
});
