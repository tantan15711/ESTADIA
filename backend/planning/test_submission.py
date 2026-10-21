"""Envío real de PAT en la base aislada del runner, nunca en datos del usuario."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Department, User
from oversight.models import Extension, Obligation, ReportingWindow, WorkflowEvent
from .models import ActionMonth, AnnualPlan, PlannedAction


class SubmitPlanTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.area = Department.objects.create(name='Departamento de prueba')
        self.worker = User.objects.create_user('Trabajador prueba', first_name='Ana', last_name='Pérez',
                                               affiliation='Servicios Escolares', department_text='Servicios Escolares',
                                               position='Coordinadora de Servicios Escolares', department=self.area)
        self.boss = User.objects.create_user('Director prueba', first_name='Liz', last_name='Alvarado',
                                             affiliation='Secretaría Académica', position='Secretaria Académica', role='director', department=self.area)
        self.admin = User.objects.create_superuser('Titular prueba', first_name='Alfredo',
                                                   last_name='Castillo', department=self.area)
        self.other = User.objects.create_user('Otra persona', department=self.area)
        self.now = timezone.now()
        self.year = timezone.localdate().year
        self.window = ReportingWindow.objects.create(kind='pat', year=self.year, quarter=0,
            opens_at=self.now-timedelta(days=2), closes_at=self.now+timedelta(days=2),
            evaluation_date=timezone.localdate())
        self.plan = AnnualPlan.objects.create(owner=self.worker, department=self.area, year=self.year)
        self.activity = PlannedAction.objects.create(plan=self.plan, number=1,
            description='Actividad completa', unit='Eventos', planned_quantity=2)
        ActionMonth.objects.create(action=self.activity, month=1)
        self.item = Obligation.objects.create(window=self.window, owner=self.worker,
            department=self.area, supervisor=self.boss)
        self.url = f'/api/v1/annual-plans/{self.plan.pk}/submit/'

    def submit(self, user=None, data=None):
        self.client.force_authenticate(user or self.worker)
        return self.client.post(self.url, {'version': self.plan.version} if data is None else data, format='json')

    def review(self, user, action, note=''):
        self.item.refresh_from_db()
        self.client.force_authenticate(user)
        return self.client.post(f'/api/v1/control/transitions/{self.item.pk}/',
            {'version': self.item.version, 'action': action, 'note': note}, format='json')

    def test_links_and_submits_saved_version_with_audit(self):
        result = self.submit()
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data['workflow_state'], 'Revisión del jefe')
        self.assertFalse(result.data['can_edit'])
        self.item.refresh_from_db()
        self.assertEqual(self.item.plan_id, self.plan.pk)
        self.assertEqual(self.item.state, 'boss')
        self.assertEqual(self.item.supervisor_id, self.boss.pk)
        self.assertIsNotNone(self.item.submitted_at)
        event = WorkflowEvent.objects.get(obligation=self.item, action='submit')
        self.plan.refresh_from_db()
        self.assertEqual(event.actor_id, self.worker.pk)
        self.assertEqual(event.snapshot['plan_version'], self.plan.version)
        self.assertEqual(event.snapshot['submitted_by'], self.worker.pk)
        self.assertEqual(len(event.snapshot['plan']['actions']), 1)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.responsible_name, 'Ana Pérez')
        self.assertEqual(self.plan.affiliation, self.area.name)
        self.assertEqual(self.plan.department_text, 'Servicios Escolares')
        self.assertEqual(self.plan.responsible_position, 'Coordinadora de Servicios Escolares')
        self.assertEqual(self.plan.supervisor_name, 'Liz Alvarado')
        self.assertEqual(self.plan.supervisor_position, 'Secretaria Académica')
        self.assertEqual(self.submit().status_code, 403)
        self.assertEqual(WorkflowEvent.objects.filter(action='submit').count(), 1)

    def test_missing_profile_field_blocks_submission(self):
        self.worker.department = None
        self.worker.save(update_fields=['department'])
        result = self.submit()
        self.assertEqual(result.status_code, 400)
        self.assertIn('Titular de Planeación', str(result.data))
        self.assertFalse(WorkflowEvent.objects.filter(action='submit').exists())

    def test_missing_institutional_position_blocks_submission(self):
        self.worker.position = ''
        self.worker.save(update_fields=['position'])
        result = self.submit()
        self.assertEqual(result.status_code, 400)
        self.assertIn('cargo del responsable', str(result.data))
        self.worker.position = 'Coordinadora de Servicios Escolares'
        self.worker.save(update_fields=['position'])
        self.boss.position = ''
        self.boss.save(update_fields=['position'])
        result = self.submit()
        self.assertEqual(result.status_code, 400)
        self.assertIn('cargo del jefe inmediato', str(result.data))
        self.assertFalse(WorkflowEvent.objects.filter(action='submit').exists())

    def test_already_linked_pat_uses_same_flow(self):
        self.item.plan = self.plan
        self.item.save()
        self.assertEqual(self.submit().status_code, 200)
        self.assertEqual(self.review(self.boss, 'approve').data['state'], 'planning')
        self.assertEqual(self.review(self.admin, 'approve').data['state'], 'accepted')

    def test_no_assignment_does_not_create_one(self):
        self.item.delete()
        result = self.submit()
        self.assertEqual(result.status_code, 400)
        self.assertIn('No tienes una entrega PAT', str(result.data))
        self.assertEqual(Obligation.objects.count(), 0)

    def test_other_linked_pat_is_not_replaced(self):
        other_plan = AnnualPlan.objects.create(owner=self.worker, department=self.area, year=self.year)
        self.item.plan = other_plan
        self.item.save()
        self.assertEqual(self.submit().status_code, 400)
        self.item.refresh_from_db()
        self.assertEqual(self.item.plan_id, other_plan.pk)
        self.assertFalse(WorkflowEvent.objects.exists())

    def test_stale_version_cannot_send_newer_content(self):
        AnnualPlan.objects.filter(pk=self.plan.pk).update(version=2)
        self.assertEqual(self.submit().status_code, 409)
        self.item.refresh_from_db()
        self.assertIsNone(self.item.plan_id)
        self.assertEqual(self.item.state, 'draft')

    def test_only_owner_can_send_even_if_admin_can_edit(self):
        for user, status in ((self.other, 404), (self.boss, 404), (self.admin, 403)):
            with self.subTest(user=user.username):
                self.assertEqual(self.submit(user).status_code, status)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(self.url, {'version': 1}, format='json').status_code, 403)

    def test_version_required_and_extra_fields_rejected(self):
        for data in ({}, {'version': 0}, {'version': 1, 'supervisor': self.admin.pk}):
            with self.subTest(data=data):
                self.assertEqual(self.submit(data=data).status_code, 400)

    def test_closed_window_needs_granted_extension(self):
        self.window.closes_at = self.now-timedelta(days=1)
        self.window.save()
        self.assertEqual(self.submit().status_code, 403)
        Extension.objects.create(obligation=self.item, reason='Extensión de prueba',
            requested_until=self.now+timedelta(days=1), status='granted',
            granted_until=self.now+timedelta(days=1), decided_by=self.admin)
        self.assertEqual(self.submit().status_code, 200)

    def test_manual_pause_still_blocks_correction(self):
        self.item.state = 'correction'
        self.item.save()
        self.window.enabled = False
        self.window.save()
        self.assertEqual(self.submit().status_code, 403)
        self.item.refresh_from_db()
        self.assertEqual(self.item.state, 'correction')

    def test_invalid_content_rolls_back_link_and_audit(self):
        self.activity.unit = ''
        self.activity.save()
        self.assertEqual(self.submit().status_code, 400)
        self.item.refresh_from_db()
        self.assertIsNone(self.item.plan_id)
        self.assertEqual(self.item.version, 1)
        self.assertFalse(WorkflowEvent.objects.exists())

    def test_mismatched_department_or_inactive_supervisor_rejected(self):
        other_area = Department.objects.create(name='Otra área')
        self.item.department = other_area
        self.item.save()
        self.assertEqual(self.submit().status_code, 400)
        self.item.department = self.area
        self.item.save()
        self.boss.is_active = False
        self.boss.save()
        self.assertEqual(self.submit().status_code, 400)

    def test_overdue_report_blocks_new_pat_submission(self):
        window = ReportingWindow.objects.create(kind='report', year=self.year, quarter=1,
            opens_at=self.now-timedelta(days=3), closes_at=self.now-timedelta(days=1),
            evaluation_date=timezone.localdate())
        Obligation.objects.create(window=window, owner=self.worker, department=self.area, supervisor=self.boss)
        self.assertEqual(self.submit().status_code, 403)

    def test_returned_pat_can_be_corrected_and_resubmitted_after_deadline(self):
        self.assertEqual(self.submit().status_code, 200)
        self.plan.refresh_from_db()
        self.assertEqual(self.review(self.boss, 'return', 'Corregir la actividad').status_code, 200)
        self.window.closes_at = self.now-timedelta(days=1)
        self.window.save()
        self.client.force_authenticate(self.worker)
        update = self.client.patch(f'/api/v1/annual-plans/{self.plan.pk}/',
            {'version': self.plan.version, 'affiliation': 'Adscripción corregida'}, format='json')
        self.assertEqual(update.status_code, 200, update.data)
        self.plan.refresh_from_db()
        self.assertEqual(self.submit().status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual(self.item.state, 'boss')
        self.assertTrue(self.item.late)
        self.assertEqual(WorkflowEvent.objects.filter(action='submit').count(), 2)
