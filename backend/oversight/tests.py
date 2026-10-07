"""Pruebas de negocio en base aislada: permisos, plazos, flujo y denominadores."""
from datetime import timedelta
from uuid import uuid4
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import Department, User
from planning.models import AnnualPlan, PlannedAction, ActionMonth
from .models import ReportingWindow, Obligation, Extension, WorkflowEvent


class ControlTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.area = Department.objects.create(name='Área prueba')
        self.worker = User.objects.create_user('worker', department=self.area)
        self.boss = User.objects.create_user('boss', role='director', department=self.area)
        self.admin = User.objects.create_superuser('control-admin', department=self.area)
        self.aux = User.objects.create_user('aux', role='auxiliar', planning_access=True, department=self.area)
        self.other = User.objects.create_user('other', department=self.area)
        self.now = timezone.now()
        self.year, self.quarter = timezone.localdate().year, (timezone.localdate().month - 1) // 3 + 1
        self.window = ReportingWindow.objects.create(kind='pat', year=self.year, quarter=0,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2), evaluation_date=timezone.localdate())
        self.plan = AnnualPlan.objects.create(owner=self.worker, department=self.area, year=self.year)
        self.activity = PlannedAction.objects.create(plan=self.plan, number=1, description='Actividad', unit='Eventos', planned_quantity=4)
        ActionMonth.objects.create(action=self.activity, month=timezone.localdate().month)
        self.item = Obligation.objects.create(window=self.window, owner=self.worker, department=self.area, supervisor=self.boss, plan=self.plan)

    def post(self, path, data, user=None):
        self.client.force_authenticate(user or self.worker)
        return self.client.post(f'/api/v1/control/{path}/', data, format='json')

    def change(self, action, user=None, note='', item=None):
        item = item or self.item
        item.refresh_from_db()
        return self.post(f'transitions/{item.id}', {'version': item.version, 'action': action, 'note': note}, user)

    def report(self, closed=False):
        self.item.state = 'accepted'
        self.item.save()
        window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=self.quarter,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=-1 if closed else 2), evaluation_date=timezone.localdate())
        return Obligation.objects.create(window=window, owner=self.worker, department=self.area, supervisor=self.boss, plan=self.plan)

    def entries(self, **changes):
        return [dict(id=str(uuid4()), action=str(self.activity.id), description='Actividad', unit='Eventos', realized='2.00',
                     performed_on=str(timezone.localdate()), explanation='', government_candidate=True, **changes)] if not changes else [
            {**self.entries()[0], **changes}]

    def save_report(self, item, entries=None):
        return self.post(f'deliveries/{item.id}', {'version': item.version, 'plan': str(self.plan.id),
                    'plan_version': self.plan.version, 'entries': entries if entries is not None else self.entries()})

    def test_flow_correction_and_snapshot(self):
        self.assertEqual(self.change('submit').status_code, 200)
        self.assertEqual(self.change('approve', self.worker).status_code, 403)
        self.assertEqual(self.change('approve', self.boss).data['state'], 'planning')
        self.assertEqual(self.change('return', self.admin).status_code, 400)
        self.assertEqual(self.change('return', self.admin, 'Corregir meta').data['state'], 'correction')
        self.assertEqual(self.change('submit').data['state'], 'boss')
        self.assertEqual(self.change('approve', self.boss).status_code, 200)
        self.assertEqual(self.change('approve', self.admin).data['state'], 'accepted')
        self.assertIn('actions', WorkflowEvent.objects.filter(action='submit').first().snapshot['plan'])

    def test_accepted_plan_cannot_be_edited_even_by_admin(self):
        self.item.state = 'accepted'
        self.item.save()
        for user in [self.worker, self.admin]:
            self.client.force_authenticate(user)
            response = self.client.patch(f'/api/v1/annual-plans/{self.plan.id}/', {'version': 1, 'year': self.year}, format='json')
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.change('reopen', self.admin, 'Corrección institucional').status_code, 200)

    def test_deadline_extension_and_audit(self):
        self.window.opens_at = self.now-timedelta(days=3)
        self.window.closes_at = self.now-timedelta(days=1)
        self.window.save()
        self.assertEqual(self.change('submit').status_code, 403)
        response = self.post('extensions', {'obligation': self.item.id, 'reason': 'Solicitud', 'requested_until': (self.now+timedelta(days=3)).isoformat()})
        self.assertEqual(response.status_code, 201)
        data = {'granted': True, 'until': (self.now+timedelta(days=3)).isoformat(), 'note': 'Autorizado'}
        self.assertEqual(self.post(f'extensions/{response.data["id"]}/decide', data, self.aux).status_code, 403)
        self.assertEqual(self.post(f'extensions/{response.data["id"]}/decide', data, self.admin).status_code, 200)
        self.assertEqual(self.change('submit').status_code, 200)
        self.assertEqual(WorkflowEvent.objects.filter(action='extension_decided').count(), 1)

    def test_overdue_block_allows_regularization(self):
        item = self.report(closed=True)
        self.client.force_authenticate(self.worker)
        self.assertEqual(self.client.post('/api/v1/annual-plans/', {'year': self.year+1}, format='json').status_code, 403)
        self.assertEqual(self.save_report(item).status_code, 200)
        response = self.change('submit', item=item)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['late'])
        self.assertEqual(self.client.post('/api/v1/annual-plans/', {'year': self.year+1}, format='json').status_code, 201)

    def test_report_coverage_dates_and_zero_reason(self):
        item = self.report()
        self.assertEqual(self.save_report(item, []).status_code, 400)
        self.assertEqual(self.save_report(item, self.entries(action=str(uuid4()))).status_code, 400)
        self.assertEqual(self.save_report(item, self.entries(realized='0', performed_on=None)).status_code, 400)
        self.assertEqual(self.save_report(item, self.entries(performed_on=str(timezone.localdate()+timedelta(days=1)))).status_code, 400)
        self.assertEqual(self.save_report(item, self.entries(realized='0', performed_on=None, explanation='No se logro')).status_code, 200)

    def test_report_requires_accepted_pat(self):
        item = self.report()
        self.item.state = 'draft'
        self.item.save()
        self.assertEqual(self.save_report(item).status_code, 400)

    def test_conflict_does_not_overwrite(self):
        response = self.post(f'transitions/{self.item.id}', {'version': 99, 'action': 'submit'})
        self.assertEqual(response.status_code, 409)
        self.item.refresh_from_db()
        self.assertEqual(self.item.state, 'draft')

    def test_auxiliary_monitors_but_cannot_approve_or_configure(self):
        self.client.force_authenticate(self.aux)
        self.assertEqual(len(self.client.get('/api/v1/control/').data['obligations']), 1)
        self.assertEqual(self.change('approve', self.aux).status_code, 403)
        self.assertEqual(self.post('windows', {}, self.aux).status_code, 403)

    def test_no_cross_owner_access_or_role_escalation(self):
        self.other.role = 'superadmin'
        self.other.save()
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/api/v1/control/').data['obligations'], [])
        self.assertEqual(self.change('submit', self.other).status_code, 404)
        self.assertEqual(self.post('windows', {}, self.other).status_code, 403)

    def test_government_decision_and_real_metrics(self):
        item = self.report()
        saved = self.save_report(item)
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(self.change('submit', item=item).status_code, 200)
        self.assertEqual(self.change('approve', self.boss, item=item).status_code, 200)
        self.assertEqual(self.change('approve', self.admin, item=item).status_code, 200)
        self.client.force_authenticate(self.admin)
        data = self.client.get('/api/v1/control/').data
        self.assertEqual(data['action_metrics'][0]['percentage'], 50)
        candidate = data['government'][0]
        self.assertIsNone(candidate['decision'])
        decision = {'obligation': item.id, 'version': candidate['version'], 'entry_id': candidate['entry_id'], 'suitable': False, 'reason': 'Actividad interna'}
        self.assertEqual(self.post('government', decision, self.worker).status_code, 403)
        self.assertEqual(self.post('government', decision, self.admin).status_code, 200)
        self.assertFalse(self.client.get('/api/v1/control/').data['government'][0]['decision'])

    def test_assign_requires_different_appropriate_boss(self):
        response = self.post('assign', {'window': self.window.id, 'owner': self.other.id, 'supervisor': self.other.id}, self.admin)
        self.assertEqual(response.status_code, 400)
        self.other.immediate_supervisor = self.boss
        self.other.save()
        response = self.post('assign', {'window': self.window.id, 'owner': self.other.id}, self.admin)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(self.client.get('/api/v1/control/').data['obligations']), 2)

    def test_dates_configurable_with_optimistic_version(self):
        data = {'kind': 'report', 'year': self.year+1, 'quarter': 4, 'opens_at': f'{self.year+1}-12-01T08:00:00-06:00',
                'closes_at': f'{self.year+1}-12-04T18:00:00-06:00', 'evaluation_date': f'{self.year+1}-12-05', 'enabled': True, 'report_max_days': 20}
        r = self.post('windows', data, self.admin)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.post('windows', data, self.admin).status_code, 400)
        self.assertEqual(self.post('windows', {**data, 'id': r.data['id'], 'version': 99}, self.admin).status_code, 409)
        self.assertEqual(self.post('windows', {**data, 'id': r.data['id'], 'version': 1, 'enabled': False}, self.admin).status_code, 200)

    def test_enabling_pat_assigns_active_workers_from_saved_supervisors(self):
        data = {'kind': 'pat', 'year': self.year + 1, 'quarter': 0,
                'opens_at': (self.now - timedelta(days=1)).isoformat(),
                'closes_at': (self.now + timedelta(days=2)).isoformat(),
                'evaluation_date': timezone.localdate().isoformat(),
                'report_max_days': 30, 'enabled': True}
        # No se abre parcialmente un periodo si un trabajador carece de jefe.
        response = self.post('windows', data, self.admin)
        self.assertEqual(response.status_code, 400)
        self.assertIn('worker', str(response.data))
        self.assertFalse(ReportingWindow.objects.filter(kind='pat', year=self.year + 1).exists())

        self.worker.immediate_supervisor = self.boss
        self.worker.save(update_fields=['immediate_supervisor'])
        draft = self.post('windows', {**data, 'enabled': False}, self.admin)
        self.assertEqual(draft.status_code, 200)
        self.assertFalse(Obligation.objects.filter(window_id=draft.data['id']).exists())

        self.other.immediate_supervisor = self.boss
        self.other.save(update_fields=['immediate_supervisor'])
        enabled = self.post('windows', {**data, 'id': draft.data['id'], 'version': 1}, self.admin)
        self.assertEqual(enabled.status_code, 200, enabled.data)
        items = Obligation.objects.filter(window_id=draft.data['id'])
        self.assertEqual(set(items.values_list('owner_id', flat=True)), {self.worker.pk, self.other.pk})
        self.assertTrue(all(item.supervisor_id == self.boss.pk for item in items))

        # Guardar de nuevo no duplica ni altera el jefe histórico.
        self.worker.immediate_supervisor = self.admin
        self.worker.save(update_fields=['immediate_supervisor'])
        repeated = self.post('windows', {**data, 'id': draft.data['id'], 'version': 2}, self.admin)
        self.assertEqual(repeated.status_code, 200, repeated.data)
        self.assertEqual(items.count(), 2)
        self.assertEqual(items.get(owner=self.worker).supervisor_id, self.boss.pk)

    def test_anonymous_denied(self):
        self.assertEqual(self.client.get('/api/v1/control/').status_code, 403)

    def test_individual_pause_blocks_only_sending_not_account_or_corrections(self):
        item = self.report(closed=True)
        payload = {'version': 1, 'enabled': False, 'reason': 'Revisión de calendario'}
        r = self.post(f'report-access/{self.worker.id}', payload, self.admin)
        self.assertEqual(r.status_code, 200, r.data)
        self.worker.refresh_from_db()
        self.assertTrue(self.worker.is_active)
        self.assertFalse(self.worker.report_submission_enabled)
        self.assertEqual(self.save_report(item).status_code, 200)
        self.assertEqual(self.change('submit', item=item).status_code, 403)
        item.refresh_from_db()
        item.state = 'correction'
        item.save()
        self.assertEqual(self.change('submit', item=item).status_code, 403)
        # Consultar y solicitar prorroga permanecen disponibles aun con pausa manual.
        self.client.force_authenticate(self.worker)
        row = next(o for o in self.client.get('/api/v1/control/').data['obligations'] if o['id'] == item.id)
        self.assertTrue(row['can_edit'])
        self.assertFalse(row['can_submit'])
        self.assertTrue(row['submission_block_reason'])
        extension = self.post('extensions', {'obligation': item.id, 'reason': 'Regularizacion', 'requested_until': (self.now+timedelta(days=3)).isoformat()})
        self.assertEqual(extension.status_code, 201)
        r = self.post(f'report-access/{self.worker.id}', {'version': 2, 'enabled': True, 'reason': 'Se permite corregir'}, self.admin)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.change('submit', item=item).status_code, 200)
        history = WorkflowEvent.objects.filter(action='report_access_changed').order_by('id')
        self.assertEqual(history.count(), 2)
        self.assertEqual(history[0].actor_id, self.admin.pk)
        self.assertEqual(history[0].snapshot['user'], self.worker.pk)
        self.assertFalse(history[0].snapshot['enabled'])
        self.assertTrue(history[1].snapshot['enabled'])

    def test_only_superadmin_can_change_submission_permission(self):
        payload = {'version': 1, 'enabled': False, 'reason': 'Pausa'}
        for user in [self.worker, self.boss, self.aux]:
            self.assertEqual(self.post(f'report-access/{self.worker.id}', payload, user).status_code, 403)
        self.assertEqual(self.post(f'report-access/{self.admin.id}', payload, self.admin).status_code, 400)
        self.assertEqual(self.post(f'report-access/{self.worker.id}', {**payload, 'reason': ' '}, self.admin).status_code, 400)
        self.assertEqual(self.post(f'report-access/{self.worker.id}', {**payload, 'is_active': False}, self.admin).status_code, 400)
        self.assertEqual(self.post(f'report-access/{self.worker.id}', {**payload, 'version': 99}, self.admin).status_code, 409)
        self.assertEqual(self.post(f'report-access/{self.worker.id}', payload, self.admin).status_code, 200)
        self.assertEqual(self.post(f'report-access/{self.worker.id}', payload, self.admin).status_code, 409)
        self.assertEqual(WorkflowEvent.objects.filter(action='report_access_changed').count(), 1)

    def test_reenabled_worker_does_not_override_period_manual_closure(self):
        item = self.report(closed=True)
        self.assertEqual(self.save_report(item).status_code, 200)
        item.window.enabled = False
        item.window.save()
        self.assertEqual(self.change('submit', item=item).status_code, 403)
        item.state = 'correction'
        item.save()
        self.assertEqual(self.change('submit', item=item).status_code, 403)
        item.window.enabled = True
        item.window.save()
        self.assertEqual(self.change('submit', item=item).status_code, 200)

    def test_sent_candidates_appear_before_acceptance_but_cannot_be_finalized(self):
        item = self.report()
        self.assertEqual(self.save_report(item).status_code, 200)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/v1/control/').data['government'], [])

        self.assertEqual(self.change('submit', item=item).status_code, 200)
        self.client.force_authenticate(self.admin)
        data = self.client.get('/api/v1/control/').data
        candidate = data['government'][0]
        self.assertEqual(candidate['state'], 'boss')
        self.assertFalse(candidate['can_decide'])
        self.assertIsNotNone(candidate['submitted_at'])
        self.assertEqual(data['action_metrics'][0]['realized'], 0)
        decision = {'obligation': item.id, 'version': candidate['version'], 'entry_id': candidate['entry_id'], 'suitable': True, 'reason': 'Propuesta'}
        self.assertEqual(self.post('government', decision, self.admin).status_code, 400)
        self.assertEqual(self.change('return', self.boss, 'Revisar resultados', item).status_code, 200)
        item.refresh_from_db()
        revised = [{**item.entries[0], 'government_candidate': False}]
        self.assertEqual(self.save_report(item, revised).status_code, 200)
        self.client.force_authenticate(self.admin)
        # La propuesta recibida no desaparece por una edicion local aun no reenviada.
        self.assertEqual(len(self.client.get('/api/v1/control/').data['government']), 1)
        self.assertEqual(self.change('submit', item=item).status_code, 200)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/v1/control/').data['government'], [])

    def test_full_report_journey_from_opening_to_government_review(self):
        """Integra calendario, jefatura predeterminada, corrección y métricas."""
        self.worker.immediate_supervisor = self.boss
        self.worker.save(update_fields=['immediate_supervisor'])
        self.assertEqual(self.change('submit').status_code, 200)
        self.assertEqual(self.change('approve', self.boss).status_code, 200)
        self.assertEqual(self.change('approve', self.admin).status_code, 200)

        window = self.post('windows', {
            'kind': 'report', 'year': self.year, 'quarter': self.quarter,
            'opens_at': (self.now-timedelta(days=1)).isoformat(),
            'closes_at': (self.now+timedelta(days=2)).isoformat(),
            'evaluation_date': timezone.localdate().isoformat(),
            'report_max_days': 30, 'enabled': True,
        }, self.admin)
        self.assertEqual(window.status_code, 200, window.data)
        assigned = self.post('assign', {'window': window.data['id'], 'owner': self.worker.pk}, self.admin)
        self.assertEqual(assigned.status_code, 201, assigned.data)
        self.assertEqual(assigned.data['supervisor'], self.boss.pk)
        report = Obligation.objects.get(pk=assigned.data['id'])
        self.assertEqual(self.save_report(report).status_code, 200)
        sent = self.change('submit', item=report)
        self.assertEqual(sent.status_code, 200, sent.data)
        self.assertEqual(sent.data['state'], 'boss')
        self.assertEqual(sent.data['submissions'][0]['username'], self.worker.username)
        self.assertEqual(self.change('return', self.boss, 'Aclarar el resultado', report).data['state'], 'correction')
        report.refresh_from_db()
        corrected = [{**report.entries[0], 'explanation': 'Resultado aclarado'}]
        self.assertEqual(self.save_report(report, corrected).status_code, 200)
        self.assertEqual(self.change('submit', item=report).data['state'], 'boss')
        self.assertEqual(self.change('approve', self.boss, item=report).data['state'], 'planning')
        self.assertEqual(self.change('approve', self.aux, item=report).status_code, 403)
        self.assertEqual(self.change('approve', self.admin, item=report).data['state'], 'accepted')

        self.client.force_authenticate(self.admin)
        data = self.client.get('/api/v1/control/').data
        row = next(item for item in data['obligations'] if item['id'] == report.pk)
        self.assertEqual(len(row['submissions']), 2)
        self.assertEqual(data['action_metrics'][0]['percentage'], 50)
        self.assertEqual(len(data['government']), 1)
        candidate = data['government'][0]
        self.assertTrue(candidate['can_decide'])
        decision = self.post('government', {
            'obligation': report.pk, 'version': candidate['version'],
            'entry_id': candidate['entry_id'], 'suitable': True,
            'reason': 'Resultado institucional verificable',
        }, self.admin)
        self.assertEqual(decision.status_code, 200, decision.data)

    def test_each_resubmission_keeps_sender_and_server_timestamp(self):
        from unittest.mock import patch
        from django.utils.dateparse import parse_datetime
        with patch('oversight.services.timezone.now', return_value=self.now):
            first = self.change('submit')
        self.assertEqual(first.status_code, 200)
        self.assertEqual(self.change('return', self.boss, 'Corregir').status_code, 200)
        later = self.now + timedelta(hours=1)
        with patch('oversight.services.timezone.now', return_value=later):
            second = self.change('submit')
        self.assertEqual(second.status_code, 200)
        sends = second.data['submissions']
        self.assertEqual(len(sends), 2)
        self.assertEqual(sends[0]['username'], self.worker.username)
        # DjangoJSONEncoder guarda milisegundos: tolerancia < 1 ms en instantaneas.
        self.assertLess(abs((parse_datetime(sends[0]['at']) - self.now).total_seconds()), .001)
        self.assertLess(abs((parse_datetime(sends[1]['at']) - later).total_seconds()), .001)
        self.assertEqual(second.data['first_submitted_at'], sends[0]['at'])
        self.assertEqual(second.data['submitted_at'], later)
        event = self.item.events.filter(action='submit').first()
        self.assertEqual(event.snapshot['submitted_by'], self.worker.id)
        self.assertIn('deadline_at_submission', event.snapshot)
