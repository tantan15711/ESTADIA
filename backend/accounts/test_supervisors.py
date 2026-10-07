"""Jefatura persistente: permisos del admin, validaciones y entregas futuras."""
from datetime import timedelta

from django.contrib import admin
from django.contrib.admin.models import LogEntry
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from oversight.models import Obligation, ReportingWindow, WorkflowEvent
from .models import Department, User


class SupervisorTests(TestCase):
    def setUp(self):
        self.area = Department.objects.create(name='Área de prueba')
        self.boss = User.objects.create_user('Director prueba', role='director', department=self.area)
        self.worker = User.objects.create_user('Trabajador prueba', department=self.area)
        self.admin = User.objects.create_superuser('Administrador prueba')
        self.api = APIClient()
        self.api.force_authenticate(self.admin)
        self.user_admin = admin.site._registry[User]
        self.request = RequestFactory().get('/admin/accounts/user/')
        self.request.user = self.admin

    def window(self, kind='pat', quarter=0):
        now = timezone.now()
        return ReportingWindow.objects.create(kind=kind, year=now.year, quarter=quarter,
            opens_at=now-timedelta(days=1), closes_at=now+timedelta(days=1), evaluation_date=now.date())

    def assign(self, window, **extra):
        return self.api.post('/api/v1/control/assign/', {
            'window': window.pk, 'owner': self.worker.pk, **extra,
        }, format='json')

    def set_boss(self, boss):
        self.worker.immediate_supervisor = boss
        self.worker.full_clean()
        self.worker.save()

    def test_assignment_reuses_default_for_pat_and_quarters(self):
        self.set_boss(self.boss)
        for window in (self.window(), self.window('report', 1), self.window('report', 2)):
            response = self.assign(window)
            self.assertEqual(response.status_code, 201, response.data)
            self.assertEqual(response.data['supervisor'], self.boss.pk)
        self.worker.refresh_from_db()
        self.assertEqual(self.worker.immediate_supervisor_id, self.boss.pk)

    def test_change_affects_new_deliveries_not_history(self):
        self.set_boss(self.boss)
        previous = self.assign(self.window()).data['id']
        self.set_boss(self.admin)
        self.assertEqual(self.assign(self.window('report', 1)).data['supervisor'], self.admin.pk)
        self.assertEqual(Obligation.objects.get(pk=previous).supervisor_id, self.boss.pk)

    def test_missing_default_and_override_rejected(self):
        window = self.window()
        self.assertEqual(self.assign(window).status_code, 400)
        self.set_boss(self.boss)
        self.assertEqual(self.assign(window, supervisor=self.admin.pk).status_code, 400)
        self.assertFalse(Obligation.objects.exists())

    def test_inactive_boss_is_revalidated_at_assignment(self):
        self.set_boss(self.boss)
        self.boss.is_active = False
        self.boss.save()
        self.assertEqual(self.assign(self.window()).status_code, 400)

    def test_invalid_relationships_are_rejected(self):
        other_area = Department.objects.create(name='Otra área')
        outsider = User.objects.create_user('Otro director', role='director', department=other_area)
        assistant = User.objects.create_user('Auxiliar prueba', role='auxiliar', department=self.area)
        for boss in (self.worker, outsider, assistant):
            with self.subTest(boss=boss.username), self.assertRaises(ValidationError):
                self.set_boss(boss)

    def test_only_real_superadmin_can_manage_accounts_or_assign_deliveries(self):
        window = self.window()
        self.set_boss(self.boss)
        impostor = User.objects.create_user('Rol sin privilegios', role='superadmin', is_staff=True)
        for person in (self.worker, self.boss, impostor):
            person.is_staff = True
            person.save()
            self.request.user = person
            self.assertFalse(self.user_admin.has_change_permission(self.request, self.worker))
            self.client.force_login(person)
            response = self.client.post(f'/admin/accounts/user/{self.worker.pk}/change/', {
                'immediate_supervisor': self.admin.pk,
            })
            self.assertEqual(response.status_code, 403)
            self.api.force_authenticate(person)
            self.assertEqual(self.assign(window).status_code, 403)
        self.worker.refresh_from_db()
        self.assertEqual(self.worker.immediate_supervisor_id, self.boss.pk)

    def test_admin_change_persists_and_is_audited(self):
        self.client.force_login(self.admin)
        response = self.client.post(f'/admin/accounts/user/{self.worker.pk}/change/', {
            'username': self.worker.username, 'role': 'trabajador',
            'department': self.area.pk, 'immediate_supervisor': self.boss.pk,
            'is_active': True, 'date_joined_0': '2026-10-02', 'date_joined_1': '12:00:00',
            '_save': 'Guardar',
        })
        self.assertEqual(response.status_code, 302)
        self.worker.refresh_from_db()
        self.assertEqual(self.worker.immediate_supervisor_id, self.boss.pk)
        self.assertTrue(LogEntry.objects.filter(user=self.admin, object_id=str(self.worker.pk)).exists())

    def test_creation_form_accepts_default_supervisor(self):
        form = self.user_admin.get_form(self.request)(data={
            'username': 'Nuevo trabajador', 'password1': 'Qzv849', 'password2': 'Qzv849',
            'usable_password': 'true', 'role': 'trabajador', 'department': self.area.pk,
            'immediate_supervisor': self.boss.pk,
        })
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().immediate_supervisor_id, self.boss.pk)

    def test_superadmin_assigns_whole_group_without_rewriting_old_deliveries(self):
        previous = Obligation.objects.create(window=self.window(), owner=self.worker,
            department=self.area, supervisor=self.boss)
        another_boss = User.objects.create_user('Otro director', role='director', department=self.area)
        second = User.objects.create_user('Segundo trabajador', department=self.area,
                                          immediate_supervisor=self.boss)
        expected = {str(self.worker.pk): None, str(second.pk): self.boss.pk}
        payload = {'director': another_boss.pk, 'workers': [self.worker.pk, second.pk],
                   'expected': expected}
        response = self.api.post('/api/v1/control/supervisor-group/', payload, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['changed'], 2)
        self.worker.refresh_from_db()
        second.refresh_from_db()
        previous.refresh_from_db()
        self.assertEqual(self.worker.immediate_supervisor_id, another_boss.pk)
        self.assertEqual(second.immediate_supervisor_id, another_boss.pk)
        self.assertEqual(previous.supervisor_id, self.boss.pk)
        self.assertEqual(WorkflowEvent.objects.filter(action='supervisor_group_changed').count(), 1)
        # El listado obsoleto no puede volver a escribir sobre un cambio reciente.
        self.assertEqual(self.api.post('/api/v1/control/supervisor-group/', payload, format='json').status_code, 409)
        fresh = {str(self.worker.pk): another_boss.pk, str(second.pk): another_boss.pk}
        response = self.api.post('/api/v1/control/supervisor-group/', {
            'director': another_boss.pk, 'workers': [second.pk], 'expected': fresh,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.worker.refresh_from_db()
        self.assertIsNone(self.worker.immediate_supervisor_id)

    def test_supervisor_group_rejects_other_roles_and_departments(self):
        outsider_area = Department.objects.create(name='Otra área')
        outsider = User.objects.create_user('Trabajador externo', department=outsider_area)
        expected = {str(self.worker.pk): None}
        payload = {'director': self.boss.pk, 'workers': [self.worker.pk], 'expected': expected}
        for person in (self.worker, self.boss):
            self.api.force_authenticate(person)
            self.assertEqual(self.api.post('/api/v1/control/supervisor-group/', payload, format='json').status_code, 403)
        self.api.force_authenticate(self.admin)
        self.assertEqual(self.api.post('/api/v1/control/supervisor-group/', {
            **payload, 'workers': [outsider.pk],
        }, format='json').status_code, 400)
        self.assertEqual(self.api.post('/api/v1/control/supervisor-group/', {
            **payload, 'director': self.worker.pk,
        }, format='json').status_code, 404)
        self.assertIsNone(User.objects.get(pk=self.worker.pk).immediate_supervisor_id)
