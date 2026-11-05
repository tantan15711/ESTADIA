"""Pruebas de negocio en base aislada: permisos, plazos, flujo y denominadores."""
from datetime import date, timedelta
from decimal import Decimal
from importlib import import_module
from unittest.mock import patch
from uuid import uuid4
from django.test import TestCase
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import Department, User
from forms_app.models import AuditEvent, FormDefinition, Record
from forms_app.registry import FORM_DEFINITIONS
from planning.models import AnnualPlan, PlannedAction, ActionMonth
from .models import ReportingWindow, EvaluationAssignment, Obligation, ObligationReviewStep, Extension, ExemptionRequest, WorkflowEvent
from .services import overdue, reviewer_chain, create_review_steps, required_monthly_occurrences, validate_report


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

    def test_delete_assigned_period_annuls_pending_and_allows_recreation(self):
        payload = {'version': self.window.version}
        denied = self.post(f'windows/{self.window.pk}/delete', payload, self.admin)
        self.assertEqual(denied.status_code, 400)
        self.assertEqual(self.post(f'windows/{self.window.pk}/delete',
                                   {**payload, 'confirm_assigned': True}, self.worker).status_code, 403)
        removed = self.post(f'windows/{self.window.pk}/delete',
                            {**payload, 'confirm_assigned': True}, self.admin)
        self.assertEqual(removed.status_code, 200, removed.data)
        self.assertEqual(removed.data['annulled_obligations'], 1)
        self.assertFalse(ReportingWindow.objects.filter(pk=self.window.pk).exists())
        self.assertFalse(Obligation.objects.filter(pk=self.item.pk).exists())
        self.assertTrue(Obligation.all_objects.filter(pk=self.item.pk).exists())
        self.assertEqual(self.post(f'transitions/{self.item.pk}',
            {'version': self.item.version, 'action': 'submit', 'note': ''}).status_code, 404)
        self.client.force_authenticate(self.admin)
        control = self.client.get('/api/v1/control/')
        self.assertEqual(control.status_code, 200)
        self.assertEqual(control.data['obligations'], [])
        self.assertEqual(control.data['windows'], [])
        self.assertTrue(WorkflowEvent.objects.filter(action='window_deleted').exists())
        replacement = self.post('windows', {'kind': 'pat', 'year': self.year, 'quarter': 0,
            'opens_at': (self.now-timedelta(days=2)).isoformat(),
            'closes_at': (self.now+timedelta(days=2)).isoformat(), 'enabled': False}, self.admin)
        self.assertEqual(replacement.status_code, 200, replacement.data)
        self.assertTrue(replacement.data['enabled'])
        self.assertNotEqual(replacement.data['id'], self.window.pk)

    def test_deleted_prior_quarter_does_not_block_next_quarter(self):
        from .services import prior_report_block_reason
        window = ReportingWindow.objects.create(kind='report', year=2027, quarter=1,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2))
        Obligation.objects.create(window=window, owner=self.worker,
            department=self.area, supervisor=self.boss)
        self.assertTrue(prior_report_block_reason(self.worker, 2027, 2))
        removed = self.post(f'windows/{window.pk}/delete',
            {'version': window.version, 'confirm_assigned': True}, self.admin)
        self.assertEqual(removed.status_code, 200, removed.data)
        self.assertFalse(prior_report_block_reason(self.worker, 2027, 2))
        ReportingWindow.objects.create(kind='report', year=2027, quarter=1,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2))
        self.assertTrue(prior_report_block_reason(self.worker, 2027, 2))

    def test_delete_evaluation_period_hides_assignments(self):
        window = ReportingWindow.objects.create(kind='evaluation', year=2027, quarter=0,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2))
        EvaluationAssignment.objects.create(window=window, owner=self.worker, assigned_by=self.admin)
        removed = self.post(f'windows/{window.pk}/delete',
            {'version': window.version, 'confirm_assigned': True}, self.admin)
        self.assertEqual(removed.status_code, 200, removed.data)
        self.assertEqual(removed.data['annulled_evaluations'], 1)
        self.assertFalse(EvaluationAssignment.objects.filter(window_id=window.pk).exists())
        self.assertTrue(EvaluationAssignment.all_objects.filter(window_id=window.pk).exists())

    def test_delete_unassigned_period_needs_no_assignment_confirmation(self):
        window = ReportingWindow.objects.create(kind='evaluation', year=2028, quarter=0,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2))
        removed = self.post(f'windows/{window.pk}/delete', {'version': window.version}, self.admin)
        self.assertEqual(removed.status_code, 200, removed.data)
        self.assertEqual(removed.data['annulled_obligations'], 0)
        self.assertFalse(ReportingWindow.objects.filter(pk=window.pk).exists())

    def test_exemption_request_needs_titular_and_keeps_blank_record(self):
        application = self.post('exemption-requests', {'obligation': self.item.pk, 'reason': 'Relevo de personal'})
        self.assertEqual(application.status_code, 201, application.data)
        request_id = application.data['id']
        self.assertEqual(self.post(f'exemption-requests/{request_id}/decide',
                                   {'granted': True, 'note': 'Procede'}, self.boss).status_code, 403)
        self.assertEqual(self.post(f'exemption-requests/{request_id}/decide',
                                   {'granted': False, 'note': 'Faltan pruebas'}, self.admin).status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual(self.item.state, 'draft')
        self.assertEqual(ExemptionRequest.objects.get(pk=request_id).status, 'denied')
        extension = self.post('extensions', {'obligation': self.item.pk,
            'reason': 'Regularizar la entrega',
            'requested_until': (self.now + timedelta(days=4)).isoformat()})
        self.assertEqual(extension.status_code, 201, extension.data)
        second = self.post('exemption-requests', {'obligation': self.item.pk, 'reason': 'Se adjuntó justificación'})
        approved = self.post(f'exemption-requests/{second.data["id"]}/decide',
                             {'granted': True, 'note': 'Cambio de responsable comprobado'}, self.admin)
        self.assertEqual(approved.status_code, 200, approved.data)
        self.item.refresh_from_db()
        self.assertEqual(self.item.state, 'exempt')
        self.assertEqual(self.item.exemption_snapshot['title'], 'PAT exento')
        self.assertEqual(self.item.entries, [])
        self.client.force_authenticate(self.worker)
        blank_pat = self.client.get(f'/api/v1/annual-plans/{self.plan.pk}/')
        self.assertEqual(blank_pat.status_code, 200)
        self.assertEqual(blank_pat.data['actions'], [])
        self.assertFalse(blank_pat.data['can_edit'])
        self.assertEqual(self.post('exemption-requests', {'obligation': self.item.pk, 'reason': 'Otra'}, self.worker).status_code, 403)

    def test_exempt_report_unblocks_next_assigned_quarter(self):
        year = 2027
        previous_window = ReportingWindow.objects.create(kind='report', year=year, quarter=1,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2))
        previous = Obligation.objects.create(window=previous_window, owner=self.worker,
            department=self.area, supervisor=self.boss)
        ReportingWindow.objects.create(kind='report', year=year, quarter=2,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2))
        from .services import prior_report_block_reason
        self.assertTrue(prior_report_block_reason(self.worker, year, 2))
        application = self.post('exemption-requests', {'obligation': previous.pk, 'reason': 'Sin documentación anterior'})
        self.assertEqual(application.status_code, 201, application.data)
        approved = self.post(f'exemption-requests/{application.data["id"]}/decide',
                             {'granted': True, 'note': 'Aprobado'}, self.admin)
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertFalse(prior_report_block_reason(self.worker, year, 2))

    def test_exempt_report_removes_its_months_from_pat_denominator(self):
        from planning.services import effective_planned_months
        self.item.state = 'accepted'
        self.item.save(update_fields=['state'])
        report = self.report()
        self.assertEqual(effective_planned_months(self.plan, self.activity), 1)
        application = self.post('exemption-requests', {'obligation': report.pk, 'reason': 'Cambio de responsable'})
        self.assertEqual(application.status_code, 201, application.data)
        self.assertEqual(self.post(f'exemption-requests/{application.data["id"]}/decide',
                                   {'granted': True, 'note': 'Procede'}, self.admin).status_code, 200)
        self.assertEqual(effective_planned_months(self.plan, self.activity), 0)

    def test_exempt_pat_allows_new_report_with_independent_activity(self):
        self.worker.first_name = 'Ana'
        self.worker.save(update_fields=['first_name'])
        self.boss.first_name = 'Luis'
        self.boss.save(update_fields=['first_name'])
        window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=self.quarter,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=2))
        report = Obligation.objects.create(window=window, owner=self.worker,
            department=self.area, supervisor=self.boss)
        form = FormDefinition.objects.create(**next(data for data in FORM_DEFINITIONS
            if data['code'] == 'informe-trimestral'))
        record = Record.objects.create(form=form, owner=self.worker, department=self.area,
            year=self.year, period=self.quarter, schema_version=form.schema_version,
            data={'reporting_mode': 'monthly', 'pat_plan_id': '', 'actions': [{
                'entry_id': str(uuid4()), 'in_pat': 'no', 'pat_action': 'Actividad del trimestre',
                'unit': 'Eventos', 'completion': 'si', 'done_date': str(timezone.localdate()),
                'description': 'Actividad realizada', 'shortfall_reason': ''}],
                'prepared_by': 'Ana', 'report_date': str(timezone.localdate()), 'approved_by': 'Luis'})
        payload = {'record_version': record.version, 'obligation_version': report.version}
        self.assertEqual(self.post(f'prepare-record/{record.pk}', payload).status_code, 400)
        application = self.post('exemption-requests', {'obligation': self.item.pk,
            'reason': 'Relevo de personal sin PAT anterior'})
        self.assertEqual(application.status_code, 201, application.data)
        self.assertEqual(self.post(f'exemption-requests/{application.data["id"]}/decide',
            {'granted': True, 'note': 'Procede'}, self.admin).status_code, 200)
        prepared = self.post(f'prepare-record/{record.pk}', payload)
        self.assertEqual(prepared.status_code, 200, prepared.data)
        self.assertIsNone(prepared.data['plan'])
        self.assertEqual(self.change('submit', item=report).status_code, 200)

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

    def test_annual_action_fulfillment_is_a_manual_audited_decision(self):
        self.item.state = 'accepted'
        self.item.save(update_fields=['state'])
        path = f'action-assessments/{self.activity.pk}'
        data = {'version': 0, 'fulfilled': True, 'reason': 'Evidencia revisada por Planeación'}
        self.assertEqual(self.post(path, data, self.worker).status_code, 403)
        self.assertEqual(self.post(path, data, self.aux).status_code, 403)
        self.assertEqual(self.post(path, {**data, 'reason': '   '}, self.admin).status_code, 400)
        first = self.post(path, data, self.admin)
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(first.data['realized'], 0)
        self.assertEqual(self.post(path, data, self.admin).status_code, 409)

        self.client.force_authenticate(self.admin)
        metric = self.client.get('/api/v1/control/').data['action_metrics'][0]
        self.assertEqual(metric['owner_id'], self.worker.pk)
        self.assertEqual(metric['owner_role'], 'trabajador')
        self.assertEqual(metric['owner_name'], self.worker.username)
        self.assertTrue(metric['assessment']['fulfilled'])
        self.assertFalse(metric['assessment']['stale'])
        report = self.report()
        report.state = 'accepted'
        report.submitted_at = self.now
        report.entries = self.entries()
        report.save()
        # La aceptación del informe actualiza el avance, sin marcas del dueño en el PAT.
        metric = self.client.get('/api/v1/control/').data['action_metrics'][0]
        self.assertTrue(metric['assessment']['stale'])
        second = self.post(path, {'version': 1, 'fulfilled': False, 'reason': 'Resultado insuficiente'}, self.admin)
        self.assertEqual(second.status_code, 200, second.data)
        metric = self.client.get('/api/v1/control/').data['action_metrics'][0]
        self.assertFalse(metric['assessment']['fulfilled'])
        self.assertFalse(metric['assessment']['stale'])
        self.assertEqual(WorkflowEvent.objects.filter(action='action_assessed').count(), 2)

    def test_annual_metrics_include_director_identity_for_person_filter(self):
        self.item.state = 'accepted'
        self.item.save(update_fields=['state'])
        plan = AnnualPlan.objects.create(owner=self.boss, department=self.area, year=self.year)
        action = PlannedAction.objects.create(plan=plan, number=1, description='Acción directiva', unit='Eventos', planned_quantity=1)
        Obligation.objects.create(window=self.window, owner=self.boss, department=self.area,
                                  supervisor=self.admin, plan=plan, state='accepted')
        self.client.force_authenticate(self.admin)
        metrics = self.client.get('/api/v1/control/').data['action_metrics']
        director = next(metric for metric in metrics if metric['action'] == action.pk)
        self.assertEqual(director['owner_id'], self.boss.pk)
        self.assertEqual(director['owner_role'], 'director')
        self.assertEqual(director['owner_name'], self.boss.username)

    def test_annual_evaluation_opens_only_after_accepted_fourth_report(self):
        self.item.state = 'accepted'
        self.item.save()
        url = f'/api/v1/annual-plans/{self.plan.pk}/evaluation/'
        payload = {'version': self.plan.version, 'evaluation_achievements': ['Meta cumplida'],
                   'evaluation_causes': '', 'next_year_decisions': 'Continuar'}
        self.client.force_authenticate(self.worker)
        self.assertEqual(self.client.post(url, payload, format='json').status_code, 403)
        self.window.evaluation_date = timezone.localdate() + timedelta(days=30)
        self.window.save(update_fields=['evaluation_date'])
        self.assertEqual(self.client.post(url, payload, format='json').status_code, 403)
        final_window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=4,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2),
            evaluation_date=timezone.localdate())
        report = Obligation.objects.create(window=final_window, owner=self.worker, department=self.area,
            supervisor=self.boss, plan=self.plan, state='accepted', entries=[{
                'action': str(self.activity.pk), 'realized': '2.00', 'performed_on': str(timezone.localdate())}])
        evaluation_window = ReportingWindow.objects.create(kind='evaluation', year=self.year, quarter=0,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=2), enabled=True)
        EvaluationAssignment.objects.create(window=evaluation_window, owner=self.worker, assigned_by=self.admin)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(url, payload, format='json').status_code, 403)
        self.client.force_authenticate(self.worker)
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['evaluation_year'], self.year)
        self.assertEqual(response.data['evaluation_progress'][0]['percentage'], 100)
        self.assertEqual(response.data['actions'][0]['realized_months'], [timezone.localdate().month])
        self.assertEqual(self.client.post(url, payload, format='json').status_code, 409)
        self.assertEqual(AnnualPlan.objects.get(pk=self.plan.pk).evaluation_causes, '')
        self.assertEqual(report.state, 'accepted')

    def test_pat_month_evaluation_uses_accepted_reports_and_ignores_old_unit_goal(self):
        self.item.state = 'accepted'
        self.item.save(update_fields=['state'])
        self.window.evaluation_open = True
        self.window.save(update_fields=['evaluation_open'])
        self.activity.planned_quantity = 52
        self.activity.save(update_fields=['planned_quantity'])
        self.activity.schedule.all().delete()
        for month in [1, 2, 5, 7]:
            ActionMonth.objects.create(action=self.activity, month=month)
        for month in [1, 5, 7]:
            quarter = (month - 1) // 3 + 1
            window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=quarter,
                opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=1))
            Obligation.objects.create(window=window, owner=self.worker, department=self.area,
                supervisor=self.boss, plan=self.plan, state='accepted', entries=[{
                    'action': str(self.activity.pk), 'scheduled_month': month,
                    'realized': '1', 'performed_on': f'{self.year}-{month:02d}-01'}])
        ReportingWindow.objects.create(kind='report', year=self.year, quarter=4,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=1),
            evaluation_date=timezone.localdate()).obligations.create(
                owner=self.worker, department=self.area, supervisor=self.boss,
                plan=self.plan, state='accepted', entries=[])
        evaluation_window = ReportingWindow.objects.create(kind='evaluation', year=self.year, quarter=0,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=1), enabled=True)
        EvaluationAssignment.objects.create(window=evaluation_window, owner=self.worker, assigned_by=self.admin)
        self.client.force_authenticate(self.worker)
        url = f'/api/v1/annual-plans/{self.plan.pk}/evaluation/'
        payload = {'version': self.plan.version, 'evaluation_achievements': [],
                   'evaluation_causes': '', 'next_year_decisions': ''}
        self.assertEqual(self.client.post(url, {**payload, 'realized_months': []}, format='json').status_code, 400)
        self.assertEqual(self.plan.version, AnnualPlan.objects.get(pk=self.plan.pk).version)
        saved = self.client.post(url, payload, format='json')
        self.assertEqual(saved.status_code, 200, saved.data)
        self.assertEqual(saved.data['actions'][0]['planned_quantity'], '4')
        self.assertEqual(saved.data['actions'][0]['realized_months'], [1, 5, 7])
        self.assertEqual(saved.data['evaluation_progress'][0]['percentage'], 75)
        metric = self.client.get('/api/v1/control/', format='json').data['action_metrics'][0]
        self.assertEqual(metric['planned'], 4)
        self.assertEqual(metric['realized'], 3)
        self.assertEqual(metric['percentage'], 75)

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
        sent = self.change('submit')
        self.assertEqual(sent.status_code, 200)
        self.assertTrue(sent.data['late'])
        self.assertEqual(WorkflowEvent.objects.filter(action='extension_decided').count(), 1)

    def test_early_quarter_activity_does_not_make_on_time_report_late(self):
        self.item.state = 'accepted'
        self.item.save(update_fields=['state'])
        ActionMonth.objects.get_or_create(action=self.activity, month=1)
        window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=1,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=2),
            evaluation_date=timezone.localdate())
        report = Obligation.objects.create(window=window, owner=self.worker, department=self.area,
            supervisor=self.boss, plan=self.plan)
        old_activity = date(self.year, 1, 1)
        with patch('oversight.services.timezone.localdate', return_value=date(self.year, 4, 2)):
            saved = self.save_report(report, self.entries(performed_on=old_activity.isoformat()))
            self.assertEqual(saved.status_code, 200, saved.data)
            sent = self.change('submit', item=report)
        self.assertEqual(sent.status_code, 200, sent.data)
        self.assertFalse(sent.data['late'])

    def test_correction_after_close_keeps_first_on_time_submission(self):
        report = self.report()
        self.assertEqual(self.save_report(report).status_code, 200)
        self.assertFalse(self.change('submit', item=report).data['late'])
        self.assertEqual(self.change('return', self.boss, 'Corregir', report).status_code, 200)
        with patch('oversight.services.timezone.now', return_value=self.now+timedelta(days=3)):
            corrected = self.change('submit', item=report)
        self.assertEqual(corrected.status_code, 200, corrected.data)
        self.assertFalse(corrected.data['late'])

    def test_migration_reclassifies_old_activity_delay_using_first_submission(self):
        first_send = self.now - timedelta(days=1)
        self.item.submitted_at = self.now + timedelta(days=3)
        self.item.late = True
        self.item.save(update_fields=['submitted_at', 'late'])
        WorkflowEvent.objects.create(actor=self.worker, obligation=self.item, action='submit',
                                     snapshot={'submitted_at': first_send.isoformat()})
        migration = import_module('oversight.migrations.0009_remove_activity_deadline')
        from django.apps import apps
        migration.reclassify_submissions(apps, None)
        self.item.refresh_from_db()
        self.assertFalse(self.item.late)

    def test_exemption_is_admin_only_and_excluded_from_overdue(self):
        item = self.report(closed=True)
        payload = {'version': item.version, 'reason': 'Contratación posterior al trimestre'}
        self.assertEqual(self.post(f'exemptions/{item.pk}', payload, self.worker).status_code, 403)
        exempted = self.post(f'exemptions/{item.pk}', payload, self.admin)
        self.assertEqual(exempted.status_code, 200, exempted.data)
        self.assertEqual(exempted.data['state'], 'exempt')
        self.assertFalse(exempted.data['overdue'])
        self.assertFalse(exempted.data['can_submit'])
        self.assertFalse(any(o.pk == item.pk for o in overdue(self.worker)))
        self.assertEqual(self.post(f'exemptions/{item.pk}', payload, self.admin).status_code, 409)
        revoked = self.post(f'exemptions/{item.pk}', {'version': exempted.data['version'],
            'reason': 'Resolución corregida', 'revoke': True}, self.admin)
        self.assertEqual(revoked.data['state'], 'draft')
        self.assertTrue(revoked.data['overdue'])
        self.assertEqual(WorkflowEvent.objects.filter(obligation=item, action='exempted').count(), 1)

    def test_old_report_needs_individual_historical_permission(self):
        old_year = self.year - 1
        old_plan = AnnualPlan.objects.create(owner=self.worker, department=self.area, year=old_year)
        old_action = PlannedAction.objects.create(plan=old_plan, number=1, description='Actividad anterior',
            unit='Eventos', planned_quantity=1)
        ActionMonth.objects.create(action=old_action, month=1)
        old_pat_window = ReportingWindow.objects.create(kind='pat', year=old_year, quarter=0,
            opens_at=self.now-timedelta(days=3), closes_at=self.now-timedelta(days=1),
            evaluation_date=timezone.localdate())
        Obligation.objects.create(window=old_pat_window, owner=self.worker, department=self.area,
            supervisor=self.boss, plan=old_plan, state='accepted')
        old_report_window = ReportingWindow.objects.create(kind='report', year=old_year, quarter=1,
            opens_at=self.now-timedelta(days=3), closes_at=self.now-timedelta(days=1),
            evaluation_date=timezone.localdate())
        report = Obligation.objects.create(window=old_report_window, owner=self.worker, department=self.area,
            supervisor=self.boss, plan=old_plan, entries=[{
                'id': str(uuid4()), 'action': str(old_action.pk), 'description': 'Actividad anterior',
                'unit': 'Eventos', 'realized': '1.00', 'performed_on': f'{old_year}-02-01',
                'explanation': '', 'government_candidate': False,
            }])
        self.assertEqual(self.change('submit', item=report).status_code, 403)
        grant = {'version': report.version, 'until': (self.now+timedelta(days=2)).isoformat(),
                 'reason': 'Autorización de regularización'}
        self.assertEqual(self.post(f'historical-access/{report.pk}', grant, self.boss).status_code, 403)
        allowed = self.post(f'historical-access/{report.pk}', grant, self.admin)
        self.assertEqual(allowed.status_code, 200, allowed.data)
        self.assertEqual(allowed.data['submission_block_reason'], '')
        sent = self.change('submit', item=report)
        self.assertEqual(sent.status_code, 200, sent.data)
        self.assertTrue(sent.data['late'])
        self.assertEqual(self.post(f'historical-access/{report.pk}', {
            'version': sent.data['version'], 'until': None, 'reason': 'Cerrar acceso'}, self.admin).status_code, 400)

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

    def test_later_quarter_waits_for_earlier_assigned_report(self):
        self.item.state = 'accepted'
        self.item.save()
        first_window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=1,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2),
            evaluation_date=timezone.localdate())
        later_window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=2,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2),
            evaluation_date=timezone.localdate())
        first = Obligation.objects.create(window=first_window, owner=self.worker, department=self.area,
            supervisor=self.boss, plan=self.plan)
        later = Obligation.objects.create(window=later_window, owner=self.worker, department=self.area,
            supervisor=self.boss, plan=self.plan, entries=[{'id': str(uuid4())}])
        response = self.change('submit', item=later)
        self.assertEqual(response.status_code, 403)
        self.assertIn('T1', str(response.data))
        first.state = 'boss'
        first.submitted_at = self.now
        first.save(update_fields=['state', 'submitted_at'])
        # Ya presentado, aunque siga en revisión, no bloquea el siguiente.
        from .services import submission_block_reason
        self.assertEqual(submission_block_reason(later), '')

    def test_future_quarters_require_every_prior_submission_or_exemption(self):
        from .services import submission_block_reason
        year = 2027
        windows = [ReportingWindow.objects.create(kind='report', year=year, quarter=quarter,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2)) for quarter in range(1, 5)]
        later = Obligation.objects.create(window=windows[3], owner=self.worker, department=self.area,
                                          supervisor=self.boss, plan=self.plan)
        self.assertIn('T1', submission_block_reason(later))
        first = Obligation.objects.create(window=windows[0], owner=self.worker, department=self.area,
                                          supervisor=self.boss, plan=self.plan, state='boss')
        self.assertIn('T1', submission_block_reason(later))  # El estado solo no acredita un envío.
        first.submitted_at = self.now
        first.save(update_fields=['submitted_at'])
        self.assertIn('T2', submission_block_reason(later))
        second = Obligation.objects.create(window=windows[1], owner=self.worker, department=self.area,
                                           supervisor=self.boss, plan=self.plan, state='exempt')
        self.assertIn('T3', submission_block_reason(later))
        Obligation.objects.create(window=windows[2], owner=self.worker, department=self.area,
                                  supervisor=self.boss, plan=self.plan, state='correction', submitted_at=self.now)
        self.assertEqual(submission_block_reason(later), '')
        second.state = 'draft'
        second.save(update_fields=['state'])
        self.assertIn('T2', submission_block_reason(later))

    def test_initial_2026_fourth_quarter_needs_no_earlier_reports(self):
        from .services import submission_block_reason
        window = ReportingWindow.objects.create(kind='report', year=2026, quarter=4,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2))
        item = Obligation.objects.create(window=window, owner=self.worker, department=self.area,
                                         supervisor=self.boss, plan=self.plan)
        self.assertEqual(submission_block_reason(item), '')

    def test_future_pat_evaluation_needs_prior_quarters_even_with_t4_accepted(self):
        from planning.services import evaluation_status
        year = 2027
        plan = AnnualPlan.objects.create(owner=self.worker, department=self.area, year=year)
        pat_window = ReportingWindow.objects.create(kind='pat', year=year, quarter=0,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2),
            evaluation_date=timezone.localdate(), evaluation_open=True)
        Obligation.objects.create(window=pat_window, owner=self.worker, department=self.area,
                                  supervisor=self.boss, plan=plan, state='accepted')
        windows = [ReportingWindow.objects.create(kind='report', year=year, quarter=quarter,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2)) for quarter in range(1, 5)]
        Obligation.objects.create(window=windows[3], owner=self.worker, department=self.area,
                                  supervisor=self.boss, plan=plan, state='accepted', submitted_at=self.now)
        evaluation_window = ReportingWindow.objects.create(kind='evaluation', year=year, quarter=0,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=1), enabled=True)
        EvaluationAssignment.objects.create(window=evaluation_window, owner=self.worker, assigned_by=self.admin)
        self.assertFalse(evaluation_status(plan, self.worker)[0])
        for window in windows[:3]:
            Obligation.objects.create(window=window, owner=self.worker, department=self.area,
                                      supervisor=self.boss, plan=plan, state='boss', submitted_at=self.now)
        self.assertTrue(evaluation_status(plan, self.worker)[0])

    def test_evaluation_period_is_manual_and_only_latest_accepted_pat_is_editable(self):
        from planning.services import evaluation_status
        self.item.state = 'accepted'
        self.item.save(update_fields=['state'])
        final = ReportingWindow.objects.create(kind='report', year=self.year, quarter=4,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=1))
        Obligation.objects.create(window=final, owner=self.worker, department=self.area,
                                  supervisor=self.boss, plan=self.plan, state='accepted')
        self.assertFalse(evaluation_status(self.plan, self.worker)[0])
        period = ReportingWindow.objects.create(kind='evaluation', year=self.year, quarter=0,
            opens_at=self.now+timedelta(days=1), closes_at=self.now+timedelta(days=3), enabled=True)
        self.assertFalse(evaluation_status(self.plan, self.worker)[0])
        period.opens_at = self.now-timedelta(days=1)
        period.enabled = False
        period.save(update_fields=['opens_at', 'enabled'])
        self.assertFalse(evaluation_status(self.plan, self.worker)[0])
        period.enabled = True
        period.closes_at = self.now-timedelta(seconds=1)
        period.save(update_fields=['enabled', 'closes_at'])
        self.assertFalse(evaluation_status(self.plan, self.worker)[0])
        period.closes_at = self.now+timedelta(days=1)
        period.save(update_fields=['closes_at'])
        self.assertIn('no te ha habilitado', evaluation_status(self.plan, self.worker)[1])
        EvaluationAssignment.objects.create(window=period, owner=self.worker, assigned_by=self.admin)
        self.assertTrue(evaluation_status(self.plan, self.worker)[0])
        newer = AnnualPlan.objects.create(owner=self.worker, department=self.area, year=self.year+1)
        newer_window = ReportingWindow.objects.create(kind='pat', year=self.year+1, quarter=0,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=1),
            evaluation_date=timezone.localdate())
        Obligation.objects.create(window=newer_window, owner=self.worker, department=self.area,
                                  supervisor=self.boss, plan=newer, state='accepted')
        self.assertIn('más reciente', evaluation_status(self.plan, self.worker)[1])

    def test_only_planning_assigns_evaluation_without_creating_regular_obligations(self):
        data = {'kind': 'evaluation', 'year': self.year, 'quarter': 0,
                'opens_at': (self.now-timedelta(days=1)).isoformat(),
                'closes_at': (self.now+timedelta(days=1)).isoformat(), 'enabled': True}
        self.assertEqual(self.post('windows', data, self.worker).status_code, 403)
        created = self.post('windows', data, self.admin)
        self.assertEqual(created.status_code, 200, created.data)
        self.assertIsNone(created.data['evaluation_date'])
        payload = {'window': created.data['id'], 'version': created.data['version'], 'owners': [self.worker.pk]}
        self.worker.immediate_supervisor = self.boss
        self.worker.save(update_fields=['immediate_supervisor'])
        self.boss.immediate_supervisor = self.admin
        self.boss.save(update_fields=['immediate_supervisor'])
        self.assertEqual(self.post('assign-bulk', payload, self.worker).status_code, 403)
        assigned = self.post('assign-bulk', payload, self.admin)
        self.assertEqual(assigned.status_code, 200, assigned.data)
        self.assertEqual(assigned.data['created'], 1)
        self.assertTrue(EvaluationAssignment.objects.filter(window_id=created.data['id'], owner=self.worker).exists())
        self.assertFalse(Obligation.objects.filter(window_id=created.data['id']).exists())
        self.client.force_authenticate(self.admin)
        self.assertIn({'window_id': created.data['id'], 'owner_id': self.worker.pk},
                      self.client.get('/api/v1/control/').data['evaluation_assignments'])
        again = self.post('assign-bulk', payload, self.admin)
        self.assertEqual(again.status_code, 200, again.data)
        self.assertEqual(again.data['created'], 0)
        self.assertEqual(again.data['already_assigned'], 1)

    def test_conflict_does_not_overwrite(self):
        response = self.post(f'transitions/{self.item.id}', {'version': 99, 'action': 'submit'})
        self.assertEqual(response.status_code, 409)
        self.item.refresh_from_db()
        self.assertEqual(self.item.state, 'draft')

    def test_auxiliary_monitors_but_cannot_approve_before_planning_or_configure(self):
        self.client.force_authenticate(self.aux)
        self.assertEqual(len(self.client.get('/api/v1/control/').data['obligations']), 1)
        self.assertEqual(self.change('approve', self.aux).status_code, 403)
        blocked = self.post('windows', {}, self.aux)
        self.assertEqual(blocked.status_code, 403)
        self.assertIn('Titular de Planeación', str(blocked.data))

    def test_monitored_auxiliary_can_accept_pat_but_unmonitored_cannot(self):
        unmonitored = User.objects.create_user('aux-sin-monitoreo', role='auxiliar', department=self.area)
        self.assertEqual(self.change('submit').status_code, 200)
        self.assertEqual(self.change('approve', self.boss).data['state'], 'planning')
        self.assertEqual(self.change('approve', unmonitored).status_code, 404)
        self.client.force_authenticate(self.aux)
        pending = self.client.get('/api/v1/control/').data['obligations'][0]
        self.assertTrue(pending['can_approve'])
        accepted = self.change('approve', self.aux)
        self.assertEqual(accepted.status_code, 200, accepted.data)
        self.assertEqual(accepted.data['state'], 'accepted')
        self.assertEqual(accepted.data['approved_by_role'], 'Auxiliar de Planeación')
        event = WorkflowEvent.objects.filter(obligation=self.item, action='approve').first()
        self.assertEqual(event.actor_id, self.aux.pk)
        self.assertEqual(event.snapshot['approved_as'], 'auxiliar')
        self.assertEqual(self.change('approve', self.admin).status_code, 403)
        self.aux.role = 'trabajador'
        self.aux.planning_access = False
        self.aux.save(update_fields=['role', 'planning_access'])
        self.client.force_authenticate(self.admin)
        retained = self.client.get('/api/v1/control/').data['obligations'][0]
        self.assertEqual(retained['approved_by_role'], 'Auxiliar de Planeación')

    def test_planning_is_not_a_second_boss_approval(self):
        self.worker.immediate_supervisor = self.boss
        self.worker.save(update_fields=['immediate_supervisor'])
        self.boss.immediate_supervisor = self.admin
        self.boss.save(update_fields=['immediate_supervisor'])
        create_review_steps(self.item, reviewer_chain(self.worker))
        self.assertEqual([person.pk for person in self.item.reviewers()], [self.boss.pk])
        self.assertEqual(self.change('submit').data['state'], 'boss')
        self.assertEqual(self.change('approve', self.boss).data['state'], 'planning')
        self.client.force_authenticate(self.aux)
        pending = self.client.get('/api/v1/control/').data['obligations'][0]
        self.assertTrue(pending['can_approve'])
        self.assertEqual(self.change('approve', self.aux).data['state'], 'accepted')

    def test_direct_planning_supervisor_skips_boss_stage(self):
        self.worker.immediate_supervisor = self.admin
        self.worker.save(update_fields=['immediate_supervisor'])
        self.item.supervisor = self.admin
        self.item.save(update_fields=['supervisor'])
        self.assertEqual(reviewer_chain(self.worker), [])
        self.assertEqual(self.change('submit').data['state'], 'planning')
        self.assertEqual(self.change('approve', self.aux).data['state'], 'accepted')

    def test_migration_unblocks_legacy_planning_stage(self):
        ObligationReviewStep.objects.create(obligation=self.item, reviewer=self.boss, position=0)
        ObligationReviewStep.objects.create(obligation=self.item, reviewer=self.admin, position=1)
        self.item.state = 'boss'
        self.item.review_index = 1
        self.item.save(update_fields=['state', 'review_index'])
        original_version = self.item.version
        migration = import_module('oversight.migrations.0011_planning_is_final_review')
        migration.advance_completed_boss_reviews(import_module('django.apps').apps,
            type('Editor', (), {'connection': connection})())
        self.item.refresh_from_db()
        self.assertEqual(self.item.state, 'planning')
        self.assertEqual(self.item.version, original_version + 1)
        self.assertEqual([person.pk for person in self.item.reviewers()], [self.boss.pk])
        self.assertEqual(self.change('approve', self.aux).data['state'], 'accepted')

    def test_action_feedback_and_auxiliary_return(self):
        self.assertEqual(self.change('submit').status_code, 200)
        self.assertEqual(self.change('approve', self.boss).status_code, 200)
        self.item.refresh_from_db()
        url = f'transitions/{self.item.pk}'
        invalid = self.post(url, {'version': self.item.version, 'action': 'return',
            'issues': [{'target_id': str(uuid4()), 'comment': 'Corregir'}]}, self.aux)
        self.assertEqual(invalid.status_code, 400)
        unmonitored = User.objects.create_user('aux-sin-acceso', role='auxiliar', department=self.area)
        self.assertEqual(self.change('approve', unmonitored).status_code, 404)
        response = self.post(url, {'version': self.item.version, 'action': 'return',
            'issues': [{'target_id': str(self.activity.pk), 'comment': 'Revisar la meta'}]}, self.aux)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['state'], 'correction')
        self.assertEqual(response.data['history'][0]['snapshot']['issues'][0]['comment'], 'Revisar la meta')
        self.assertEqual(response.data['history'][0]['actor__username'], self.aux.username)
        self.assertEqual(self.change('submit').status_code, 200)
        self.assertEqual(self.change('approve', self.boss).status_code, 200)
        accepted = self.change('approve', self.admin)
        self.assertEqual(accepted.data['state'], 'accepted')
        self.assertEqual(accepted.data['approved_by_role'], 'Titular de Planeación')

    def test_pat_action_feedback_reaches_its_editor(self):
        self.assertEqual(self.change('submit').status_code, 200)
        self.item.refresh_from_db()
        response = self.post(f'transitions/{self.item.pk}', {'version': self.item.version, 'action': 'return',
            'issues': [{'target_id': str(self.activity.pk), 'comment': 'Ajusta la meta anual'}]}, self.boss)
        self.assertEqual(response.status_code, 200, response.data)
        self.client.force_authenticate(self.worker)
        plan = self.client.get(f'/api/v1/annual-plans/{self.plan.pk}/').data
        self.assertEqual(plan['review_feedback']['issues'][0]['comment'], 'Ajusta la meta anual')
        self.assertTrue(plan['can_edit'])

    def test_saved_quarterly_form_prepares_one_official_delivery_and_keeps_received_version(self):
        item = self.report()
        self.worker.first_name, self.worker.last_name = 'Ana', 'Pérez'
        self.worker.save(update_fields=['first_name', 'last_name'])
        self.boss.first_name, self.boss.last_name = 'Luis', 'Torres'
        self.boss.save(update_fields=['first_name', 'last_name'])
        definition = next(data for data in FORM_DEFINITIONS if data['code'] == 'informe-trimestral')
        form = FormDefinition.objects.create(**definition)
        entry_id = str(uuid4())
        action = {'entry_id': entry_id, 'in_pat': 'si', 'pat_action_id': str(self.activity.pk),
                  'pat_action': 'Actividad', 'unit': 'Eventos', 'planned': '2', 'done': '2',
                  'done_date': str(timezone.localdate()), 'description': 'Dos eventos realizados',
                  'shortfall_reason': '', 'impact': 'Mejor atención', 'highlight': 'si',
                  'evidence_url': 'https://drive.google.com/file/d/ejemplo'}
        record = Record.objects.create(form=form, owner=self.worker, department=self.area,
            year=self.year, period=self.quarter, title='Informe de prueba', schema_version=form.schema_version,
            data={'pat_plan_id': str(self.plan.pk), 'actions': [action],
                  'prepared_by': 'Ana Pérez', 'report_date': timezone.localdate().isoformat(),
                  'approved_by': 'Luis Torres'})
        url = f'prepare-record/{record.pk}'
        payload = {'record_version': record.version, 'obligation_version': item.version}
        self.assertEqual(self.post(url, payload, self.other).status_code, 404)
        self.assertEqual(self.post(url, {**payload, 'record_version': 9}).status_code, 409)
        record.data = {**record.data, 'approved_by': ''}
        record.save(update_fields=['data'])
        self.assertEqual(self.post(url, payload).status_code, 400)
        record.data = {**record.data, 'approved_by': 'Luis Torres'}
        record.save(update_fields=['data'])
        prepared = self.post(url, payload)
        self.assertEqual(prepared.status_code, 200, prepared.data)
        self.assertEqual(str(prepared.data['source_record']), str(record.pk))
        self.assertEqual(prepared.data['entries'][0]['id'], entry_id)
        self.assertEqual(prepared.data['entries'][0]['impact'], 'Mejor atención')
        item.refresh_from_db()
        self.assertEqual(self.post(f'deliveries/{item.pk}', {'version': item.version, 'plan': str(self.plan.pk),
            'plan_version': self.plan.version, 'entries': self.entries()}).status_code, 400)
        self.assertEqual(self.change('submit', item=item).status_code, 200)
        sent = WorkflowEvent.objects.filter(obligation=item, action='submit').first()
        self.assertEqual(sent.snapshot['record']['data']['actions'][0]['description'], 'Dos eventos realizados')
        self.client.force_authenticate(self.worker)
        self.assertFalse(self.client.get(f'/api/v1/records/{record.pk}/').data['can_edit'])
        self.assertEqual(self.client.patch(f'/api/v1/records/{record.pk}/', {'title': 'Cambio',
            'version': record.version}, format='json').status_code, 403)
        item.refresh_from_db()
        returned = self.post(f'transitions/{item.pk}', {'version': item.version, 'action': 'return',
            'issues': [{'target_id': entry_id, 'comment': 'Corrige la descripción'}]}, self.boss)
        self.assertEqual(returned.status_code, 200, returned.data)
        self.client.force_authenticate(self.worker)
        detail = self.client.get(f'/api/v1/records/{record.pk}/').data
        self.assertTrue(detail['can_edit'])
        self.assertEqual(detail['review_issues'][0]['target_id'], entry_id)
        updated_data = {**record.data, 'actions': [{**action, 'description': 'Dos eventos corregidos'}]}
        self.assertEqual(self.client.patch(f'/api/v1/records/{record.pk}/', {'data': updated_data,
            'version': record.version}, format='json').status_code, 200)
        item.refresh_from_db(); record.refresh_from_db()
        again = self.post(url, {'record_version': record.version, 'obligation_version': item.version})
        self.assertEqual(again.status_code, 200, again.data)
        self.assertEqual(again.data['entries'][0]['id'], entry_id)
        self.assertEqual(sent.snapshot['record']['data']['actions'][0]['description'], 'Dos eventos realizados')

    def test_monthly_report_two_months_updates_pat_only_after_planning_accepts(self):
        item = self.report()
        start = (self.quarter - 1) * 3 + 1
        self.activity.schedule.all().delete()
        for month in [start, start + 1]:
            ActionMonth.objects.create(action=self.activity, month=month)
        self.worker.first_name = 'Ana'; self.worker.save(update_fields=['first_name'])
        self.boss.first_name = 'Luis'; self.boss.save(update_fields=['first_name'])
        form = FormDefinition.objects.create(**next(data for data in FORM_DEFINITIONS if data['code'] == 'informe-trimestral'))
        def row(month, completion):
            return {'entry_id': str(uuid4()), 'in_pat': 'si', 'pat_action_id': str(self.activity.pk),
                'pat_action': 'Actividad', 'unit': 'Eventos', 'scheduled_month': str(month),
                'completion': completion, 'description': 'Actividad realizada' if completion == 'si' else '',
                'shortfall_reason': 'No fue posible' if completion == 'no' else '',
                'done_date': str(timezone.localdate()) if completion == 'si' else ''}
        record = Record.objects.create(form=form, owner=self.worker, department=self.area,
            year=self.year, period=self.quarter, schema_version=form.schema_version,
            data={'reporting_mode': 'monthly', 'pat_plan_id': str(self.plan.pk),
                  'actions': [row(start, 'si'), row(start + 1, 'no')],
                  'prepared_by': 'Ana', 'report_date': str(timezone.localdate()), 'approved_by': 'Luis'})
        prepared = self.post(f'prepare-record/{record.pk}',
            {'record_version': record.version, 'obligation_version': item.version})
        self.assertEqual(prepared.status_code, 200, prepared.data)
        self.assertEqual(len(prepared.data['entries']), 2)
        self.client.force_authenticate(self.worker)
        before = self.client.get(f'/api/v1/annual-plans/{self.plan.pk}/').data
        self.assertEqual(before['actions'][0]['realized_count'], 0)
        self.assertEqual(self.change('submit', item=item).status_code, 200)
        self.assertEqual(self.change('approve', self.boss, item=item).status_code, 200)
        self.assertEqual(self.change('approve', self.aux, item=item).status_code, 200)
        self.client.force_authenticate(self.worker)
        after = self.client.get(f'/api/v1/annual-plans/{self.plan.pk}/').data
        self.assertEqual(after['actions'][0]['realized_count'], 1)
        self.assertEqual(after['actions'][0]['realized_months'], [timezone.localdate().month])
        self.assertEqual(after['evaluation_progress'][0]['percentage'], 50)

    def test_unfulfilled_month_is_required_again_in_next_quarter(self):
        self.item.state = 'accepted'; self.item.save(update_fields=['state'])
        self.activity.schedule.all().delete()
        for month in [1, 4]:
            ActionMonth.objects.create(action=self.activity, month=month)
        first_window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=1,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=1))
        Obligation.objects.create(window=first_window, owner=self.worker, department=self.area,
            supervisor=self.boss, plan=self.plan, state='planning', submitted_at=self.now, entries=[{
                'action': str(self.activity.pk), 'scheduled_month': 1, 'realized': '0'}])
        second_window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=2,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=1))
        second = Obligation.objects.create(window=second_window, owner=self.worker, department=self.area,
            supervisor=self.boss, plan=self.plan)
        self.assertEqual(required_monthly_occurrences(second, self.plan),
            {(str(self.activity.pk), 1), (str(self.activity.pk), 4)})
        row = {'id': str(uuid4()), 'action': str(self.activity.pk), 'scheduled_month': 4,
               'realized': Decimal(0), 'performed_on': None,
               'explanation': 'Actividad pendiente'}
        with self.assertRaisesMessage(Exception, 'Debes informar cada mes programado'):
            validate_report(second, self.plan, [row], monthly=True)

    def test_pat_marks_actual_month_without_penalizing_late_activity(self):
        self.activity.schedule.all().delete()
        ActionMonth.objects.create(action=self.activity, month=1)
        window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=1,
            opens_at=self.now-timedelta(days=1), closes_at=self.now+timedelta(days=1))
        Obligation.objects.create(window=window, owner=self.worker, department=self.area,
            supervisor=self.boss, plan=self.plan, state='accepted', submitted_at=self.now,
            entries=[{'action': str(self.activity.pk), 'scheduled_month': 1, 'realized': '1',
                      'performed_on': f'{self.year}-03-20'}])
        self.client.force_authenticate(self.worker)
        plan = self.client.get(f'/api/v1/annual-plans/{self.plan.pk}/').data
        self.assertEqual(plan['actions'][0]['realized_months'], [3])
        self.assertEqual(plan['evaluation_progress'][0]['realized'], 1)
        self.assertEqual(plan['evaluation_progress'][0]['percentage'], 100)

    def assert_reception_follows_planning_approval(self, planner):
        item = self.report()
        definition = next(data for data in FORM_DEFINITIONS if data['code'] == 'informe-trimestral')
        FormDefinition.objects.create(**definition)
        record = Record.objects.create(form_id='informe-trimestral', owner=self.worker,
            department=self.area, year=self.year, period=self.quarter, title='Informe de prueba',
            data={'received_date': ''})
        item.source_record = record
        item.entries = self.entries()
        item.save(update_fields=['source_record', 'entries'])
        self.assertEqual(self.change('submit', item=item).status_code, 200)
        self.assertEqual(self.change('approve', self.boss, item=item).data['state'], 'planning')
        record.refresh_from_db()
        self.assertEqual(record.data['received_date'], '')
        accepted = self.change('approve', planner, item=item)
        self.assertEqual(accepted.status_code, 200, accepted.data)
        self.assertEqual(accepted.data['state'], 'accepted')
        approval = WorkflowEvent.objects.filter(obligation=item, action='approve').first()
        record.refresh_from_db()
        self.assertEqual(record.data['received_date'], timezone.localdate(approval.created_at).isoformat())
        self.assertEqual(record.version, 2)
        self.assertTrue(AuditEvent.objects.filter(record=record, actor=planner, version=2).exists())
        self.client.force_authenticate(self.worker)
        self.assertEqual(self.client.get(f'/api/v1/records/{record.pk}/').data['data']['received_date'],
                         record.data['received_date'])
        reopened = self.change('reopen', self.admin, 'Revisar nuevamente', item=item)
        self.assertEqual(reopened.status_code, 200, reopened.data)
        record.refresh_from_db()
        self.assertEqual(record.data['received_date'], '')
        self.assertEqual(record.version, 3)
        self.assertEqual(self.change('submit', item=item).status_code, 200)
        self.assertEqual(self.change('approve', self.boss, item=item).data['state'], 'planning')
        self.assertEqual(self.change('approve', planner, item=item).data['state'], 'accepted')
        record.refresh_from_db()
        self.assertEqual(record.version, 4)
        latest_approval = WorkflowEvent.objects.filter(obligation=item, action='approve').first()
        self.assertEqual(record.data['received_date'], timezone.localdate(latest_approval.created_at).isoformat())

    def test_titular_sets_reception_date_only_on_final_approval(self):
        self.assert_reception_follows_planning_approval(self.admin)

    def test_auxiliary_sets_reception_date_only_on_final_approval(self):
        self.assert_reception_follows_planning_approval(self.aux)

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
        self.assertEqual(data['action_metrics'][0]['percentage'], 100)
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
                'closes_at': f'{self.year+1}-12-04T18:00:00-06:00', 'enabled': True}
        r = self.post('windows', data, self.admin)
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.data['evaluation_date'])
        self.assertEqual(self.post('windows', data, self.admin).status_code, 400)
        self.assertEqual(self.post('windows', {**data, 'id': r.data['id'], 'version': 99}, self.admin).status_code, 409)
        edited = self.post('windows', {**data, 'id': r.data['id'], 'version': 1,
                                       'evaluation_date': f'{self.year+1}-12-05', 'enabled': False}, self.admin)
        self.assertEqual(edited.status_code, 200)
        self.assertIsNone(edited.data['evaluation_date'])
        self.assertNotIn('report_max_days', r.data)

    def test_migration_clears_only_quarterly_evaluation_dates(self):
        report = self.report()
        from django.apps import apps
        migration = import_module('oversight.migrations.0010_pat_evaluation_date_only')
        migration.clear_report_dates(apps, None)
        report.window.refresh_from_db()
        self.window.refresh_from_db()
        self.assertIsNone(report.window.evaluation_date)
        self.assertEqual(self.window.evaluation_date, timezone.localdate())

    def test_pat_period_and_bulk_recipients_are_independent(self):
        data = {'kind': 'pat', 'year': self.year + 1, 'quarter': 0,
                'opens_at': (self.now - timedelta(days=1)).isoformat(),
                'closes_at': (self.now + timedelta(days=2)).isoformat(),
                'enabled': True}
        window = self.post('windows', data, self.admin)
        self.assertEqual(window.status_code, 200, window.data)
        self.assertIsNone(window.data['evaluation_date'])
        self.assertFalse(Obligation.objects.filter(window_id=window.data['id']).exists())
        edited = self.post('windows', {**data, 'id': window.data['id'], 'version': 1,
                                       'closes_at': (self.now + timedelta(days=3)).isoformat()}, self.admin)
        self.assertEqual(edited.status_code, 200, edited.data)
        self.assertFalse(Obligation.objects.filter(window_id=window.data['id']).exists())
        payload = {'window': window.data['id'], 'version': 2, 'owners': [self.worker.pk, self.other.pk]}
        self.worker.immediate_supervisor = self.boss
        self.worker.save(update_fields=['immediate_supervisor'])
        self.assertEqual(self.post('assign-bulk', payload, self.admin).status_code, 400)
        self.assertFalse(Obligation.objects.filter(window_id=window.data['id']).exists())
        first = self.post('assign-bulk', {**payload, 'owners': [self.worker.pk]}, self.admin)
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(first.data['created'], 1)
        self.assertEqual(set(Obligation.objects.filter(window_id=window.data['id']).values_list('owner_id', flat=True)), {self.worker.pk})

        self.other.immediate_supervisor = self.boss
        self.other.save(update_fields=['immediate_supervisor'])
        second = self.post('assign-bulk', payload, self.admin)
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(second.data['created'], 1)
        self.assertEqual(second.data['already_assigned'], 1)
        items = Obligation.objects.filter(window_id=window.data['id'])
        self.assertEqual(set(items.values_list('owner_id', flat=True)), {self.worker.pk, self.other.pk})
        self.assertTrue(all(item.supervisor_id == self.boss.pk for item in items))

        # Repetir la operación no duplica ni cambia el jefe registrado.
        self.worker.immediate_supervisor = self.admin
        self.worker.save(update_fields=['immediate_supervisor'])
        repeated = self.post('assign-bulk', payload, self.admin)
        self.assertEqual(repeated.status_code, 200, repeated.data)
        self.assertEqual(repeated.data['created'], 0)
        self.assertEqual(items.count(), 2)
        self.assertEqual(items.get(owner=self.worker).supervisor_id, self.boss.pk)

    def test_director_with_senior_supervisor_in_parent_area_can_receive_pat(self):
        parent = Department.objects.create(name='Área superior')
        child = Department.objects.create(name='Área dependiente', parent=parent)
        senior = User.objects.create_user('senior', role='jefe_superior', department=parent)
        director = User.objects.create_user('director-child', role='director', department=child,
                                            immediate_supervisor=senior)
        self.client.force_authenticate(self.admin)
        people = self.client.get('/api/v1/control/').data['people']
        by_id = {person['id']: person for person in people}
        self.assertTrue(by_id[director.pk]['can_assign'])
        self.assertFalse(by_id[senior.pk]['can_assign'])
        self.assertFalse(by_id[self.boss.pk]['can_assign'])

        response = self.post('assign-bulk', {
            'window': self.window.pk, 'version': self.window.version, 'owners': [director.pk],
        }, self.admin)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Obligation.objects.get(window=self.window, owner=director).supervisor_id, senior.pk)

    def test_bulk_assignment_validates_roles_version_and_reopens_period(self):
        window = ReportingWindow.objects.create(kind='report', year=self.year + 1, quarter=1,
            opens_at=self.now - timedelta(days=1), closes_at=self.now + timedelta(days=2),
            evaluation_date=timezone.localdate(), enabled=False)
        payload = {'window': window.pk, 'version': 1, 'owners': [self.worker.pk]}
        self.assertEqual(self.post('assign-bulk', payload, self.admin).status_code, 400)
        window.refresh_from_db()
        self.assertFalse(window.enabled)
        self.worker.immediate_supervisor = self.boss
        self.worker.save(update_fields=['immediate_supervisor'])
        self.assertEqual(self.post('assign-bulk', payload, self.boss).status_code, 403)
        self.assertEqual(self.post('assign-bulk', {**payload, 'owners': [self.worker.pk, self.worker.pk]}, self.admin).status_code, 400)
        self.assertEqual(self.post('assign-bulk', {**payload, 'owners': [self.worker.pk, self.aux.pk]}, self.admin).status_code, 400)
        self.assertEqual(self.post('assign-bulk', {**payload, 'owners': [self.worker.pk, 999999]}, self.admin).status_code, 400)
        self.assertEqual(self.post('assign-bulk', {**payload, 'supervisor': self.boss.pk}, self.admin).status_code, 400)
        self.assertFalse(Obligation.objects.filter(window=window).exists())
        window.refresh_from_db()
        self.assertFalse(window.enabled)

        self.boss.immediate_supervisor = self.admin
        self.boss.save(update_fields=['immediate_supervisor'])
        opened = self.post('assign-bulk', {**payload, 'owners': [self.worker.pk, self.boss.pk]}, self.admin)
        self.assertEqual(opened.status_code, 200, opened.data)
        self.assertEqual(opened.data['created'], 2)
        window.refresh_from_db()
        self.assertTrue(window.enabled)
        self.assertEqual(window.version, 2)
        self.assertEqual(Obligation.objects.get(window=window, owner=self.boss).supervisor_id, self.admin.pk)
        self.assertEqual(self.post('assign-bulk', payload, self.admin).status_code, 409)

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
            'enabled': True,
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
        accepted = self.change('approve', self.aux, item=report)
        self.assertEqual(accepted.data['state'], 'accepted')
        self.assertEqual(accepted.data['approved_by_role'], 'Auxiliar de Planeación')
        self.assertEqual(self.change('approve', self.admin, item=report).status_code, 403)

        self.client.force_authenticate(self.admin)
        data = self.client.get('/api/v1/control/').data
        row = next(item for item in data['obligations'] if item['id'] == report.pk)
        self.assertEqual(row['approved_by_role'], 'Auxiliar de Planeación')
        self.assertEqual(len(row['submissions']), 2)
        self.assertEqual(data['action_metrics'][0]['percentage'], 100)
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
