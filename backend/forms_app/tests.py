"""Regresiones del contrato de borradores, permisos y persistencia."""

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from datetime import date, timedelta
from importlib import import_module
from unittest.mock import patch
from rest_framework.test import APIClient
from accounts.models import Department, User
from planning.models import AnnualPlan
from oversight.models import Obligation, ObligationReviewStep, ReportingWindow, WorkflowEvent
from .models import AuditEvent, FormDefinition, Record


class DraftTests(TestCase):
    """Prueba roles y departamentos en una base aislada, no en datos locales.

    force_authenticate aisla las reglas de negocio; accounts.tests cubre la
    sesion real. El conflicto se simula enviando dos veces una version vieja,
    no mediante peticiones simultaneas ni una prueba de carga de PostgreSQL.
    """

    @classmethod
    def setUpTestData(cls):
        """Prepara dos departamentos, perfiles y un borrador de referencia."""
        call_command('seed_catalogs', verbosity=0)
        cls.department = Department.objects.get(name='Planeación Educativa')
        cls.other_department = Department.objects.create(name='Otra área')
        cls.owner = User.objects.create_user('worker', department=cls.department)
        cls.colleague = User.objects.create_user('colleague', department=cls.department)
        cls.director = User.objects.create_user('director', department=cls.department, role='director')
        cls.outsider = User.objects.create_user('outsider', department=cls.other_department)
        cls.admin = User.objects.create_superuser('admin', department=cls.department)
        cls.record = Record.objects.create(title='Borrador original', form_id='informe-trimestral',
            owner=cls.owner, department=cls.department, year=2026, period=1, data={'observaciones': 'Original'},
            schema_version=FormDefinition.objects.get(pk='informe-trimestral').schema_version)

    def setUp(self):
        """Arranca cada caso como propietario; cada prueba puede cambiar de actor."""
        self.client = APIClient()
        self.client.force_authenticate(self.owner)
        self.url = f'/api/v1/records/{self.record.pk}/'

    def payload(self, **extra):
        """Construye una captura valida y permite sustituir campos para casos negativos."""
        return {'form': 'informe-trimestral', 'title': 'Captura de prueba', 'year': 2026, 'period': 2,
                'data': {'area_trabajo': 'Planeación'}, **extra}

    def test_delete_own_unsent_report_clears_prepared_delivery(self):
        now = timezone.now()
        window = ReportingWindow.objects.create(kind='report', year=2026, quarter=1,
            opens_at=now-timedelta(days=1), closes_at=now+timedelta(days=1), evaluation_date=now.date())
        delivery = Obligation.objects.create(window=window, owner=self.owner, department=self.department,
                                              supervisor=self.director, source_record=self.record)
        AuditEvent.objects.create(record=self.record, actor=self.owner, action='created', version=1)
        self.assertTrue(self.client.get(self.url).data['can_delete'])
        self.assertEqual(self.client.delete(self.url, {'version': 1}, format='json').status_code, 204)
        self.assertFalse(Record.objects.filter(pk=self.record.pk).exists())
        self.assertFalse(AuditEvent.objects.filter(record_id=self.record.pk).exists())
        delivery.refresh_from_db()
        self.assertIsNone(delivery.source_record_id)

    def test_delete_report_requires_owner_version_and_never_sent(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(self.url, {'version': 1}, format='json').status_code, 403)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.delete(self.url, {'version': 2}, format='json').status_code, 409)
        self.assertEqual(self.client.delete(self.url, {}, format='json').status_code, 400)
        now = timezone.now()
        window = ReportingWindow.objects.create(kind='report', year=2026, quarter=1,
            opens_at=now-timedelta(days=1), closes_at=now+timedelta(days=1), evaluation_date=now.date())
        Obligation.objects.create(window=window, owner=self.owner, department=self.department,
                                  supervisor=self.director, source_record=self.record,
                                  state='accepted', submitted_at=now)
        self.assertFalse(self.client.get(self.url).data['can_delete'])
        self.assertIn(self.client.delete(self.url, {'version': 1}, format='json').status_code, (403,))
        self.assertTrue(Record.objects.filter(pk=self.record.pk).exists())

    def test_anonymous_cannot_read_catalog_or_drafts(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/v1/forms/').status_code, 403)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_create_persists_owner_and_department_on_server(self):
        self.owner.department_text = 'Departamento de prueba'
        self.owner.save(update_fields=['department_text'])
        response = self.client.post('/api/v1/records/', self.payload(), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        saved = Record.objects.get(pk=response.data['id'])
        self.assertEqual(saved.owner, self.owner)
        self.assertEqual(saved.department, self.department)
        self.assertEqual(saved.department_text, 'Departamento de prueba')
        self.assertEqual(response.data['department_text'], 'Departamento de prueba')
        self.assertEqual(saved.data['area_trabajo'], self.department.name)
        self.assertEqual(saved.data['work_area'], self.department.name)
        self.assertEqual(saved.data['month_year'], timezone.localdate(saved.created_at).strftime('%Y-%m'))
        self.assertEqual(AuditEvent.objects.filter(record=saved, action='created').count(), 1)
        another_session = APIClient()
        another_session.force_authenticate(self.owner)
        self.assertEqual(another_session.get(f'/api/v1/records/{saved.pk}/').data['data'], saved.data)

    def test_new_report_cannot_skip_prior_quarter_from_2027(self):
        now = timezone.now()
        later = self.client.post('/api/v1/records/', self.payload(year=2027, period=2), format='json')
        self.assertEqual(later.status_code, 403)
        self.assertIn('T1', str(later.data))
        window = ReportingWindow.objects.create(kind='report', year=2027, quarter=1,
            opens_at=now-timedelta(days=1), closes_at=now+timedelta(days=1))
        prior = Obligation.objects.create(window=window, owner=self.owner, department=self.department,
                                          supervisor=self.director, state='draft')
        self.assertEqual(self.client.post('/api/v1/records/', self.payload(year=2027, period=2), format='json').status_code, 403)
        prior.state = 'boss'
        prior.submitted_at = now
        prior.save(update_fields=['state', 'submitted_at'])
        self.assertEqual(self.client.post('/api/v1/records/', self.payload(year=2027, period=2), format='json').status_code, 201)

    def test_initial_fourth_quarter_2026_can_be_created_without_prior_reports(self):
        response = self.client.post('/api/v1/records/', self.payload(year=2026, period=4), format='json')
        self.assertEqual(response.status_code, 201, response.data)

    def test_quarterly_signatures_come_from_profile_and_creation_date(self):
        self.owner.first_name, self.owner.last_name = 'Ana', 'Pérez'
        self.owner.immediate_supervisor = self.director
        self.owner.save(update_fields=['first_name', 'last_name', 'immediate_supervisor'])
        self.director.first_name, self.director.last_name = 'Luis', 'Torres'
        self.director.save(update_fields=['first_name', 'last_name'])
        forged = {'prepared_by': 'Otra persona', 'report_date': '2323-02-11',
                  'approved_by': 'Jefe inventado', 'received_date': '2026-04-15',
                  'area_trabajo': 'Área inventada', 'work_area': 'Otra área', 'month_year': '2323-02'}
        response = self.client.post('/api/v1/records/', self.payload(data=forged), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        record = Record.objects.get(pk=response.data['id'])
        self.assertEqual(record.data['prepared_by'], 'Ana Pérez')
        self.assertEqual(record.data['approved_by'], 'Luis Torres')
        self.assertEqual(record.data['report_date'], timezone.localdate(record.created_at).isoformat())
        self.assertEqual(record.data['received_date'], '')
        self.assertEqual(record.data['work_area'], self.department.name)
        self.assertEqual(record.data['area_trabajo'], self.department.name)
        self.assertEqual(record.data['month_year'], timezone.localdate(record.created_at).strftime('%Y-%m'))
        changed = self.client.patch(f'/api/v1/records/{record.pk}/',
            {'version': record.version, 'data': forged}, format='json')
        self.assertEqual(changed.status_code, 200, changed.data)
        self.assertEqual(changed.data['data']['prepared_by'], 'Ana Pérez')
        self.assertEqual(changed.data['data']['approved_by'], 'Luis Torres')
        self.assertEqual(changed.data['data']['report_date'], record.data['report_date'])
        self.assertEqual(changed.data['data']['received_date'], '')
        self.assertEqual(changed.data['data']['work_area'], self.department.name)
        self.assertEqual(changed.data['data']['month_year'], record.data['month_year'])

    def test_quarterly_signature_uses_assigned_immediate_supervisor(self):
        self.owner.first_name = 'Ana'
        self.owner.immediate_supervisor = self.director
        self.owner.save(update_fields=['first_name', 'immediate_supervisor'])
        assigned_boss = User.objects.create_user('assigned-boss', role='director', department=self.department,
                                                  first_name='Beatriz', last_name='Soto')
        now = timezone.now()
        quarter = (timezone.localdate().month - 1) // 3 + 1
        window = ReportingWindow.objects.create(kind='report', year=2026, quarter=quarter,
            opens_at=now-timedelta(days=1), closes_at=now+timedelta(days=1))
        Obligation.objects.create(window=window, owner=self.owner, department=self.department,
                                  supervisor=assigned_boss)
        response = self.client.post('/api/v1/records/', self.payload(period=quarter), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['data']['approved_by'], 'Beatriz Soto')

    def test_another_draft_cannot_inherit_accepted_report_reception_date(self):
        now = timezone.now()
        quarter = (timezone.localdate().month - 1) // 3 + 1
        linked = Record.objects.create(title='Informe oficial', form_id='informe-trimestral',
            owner=self.owner, department=self.department, year=2026, period=quarter,
            schema_version=self.record.schema_version)
        window = ReportingWindow.objects.create(kind='report', year=2026, quarter=quarter,
            opens_at=now-timedelta(days=1), closes_at=now+timedelta(days=1))
        delivery = Obligation.objects.create(window=window, owner=self.owner, department=self.department,
            supervisor=self.director, source_record=linked, state='accepted')
        WorkflowEvent.objects.create(obligation=delivery, actor=self.admin,
            action='approve', snapshot={'state': 'accepted'})
        response = self.client.post('/api/v1/records/', self.payload(period=quarter,
            data={'received_date': '2323-02-11'}), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['data']['received_date'], '')

    def test_signature_migration_repairs_existing_report_without_changing_reception(self):
        self.owner.first_name, self.owner.last_name = 'Ana', 'Pérez'
        self.owner.immediate_supervisor = self.director
        self.owner.save(update_fields=['first_name', 'last_name', 'immediate_supervisor'])
        self.director.first_name, self.director.last_name = 'Luis', 'Torres'
        self.director.save(update_fields=['first_name', 'last_name'])
        self.record.data = {'prepared_by': 'Nombre libre', 'report_date': '2323-02-11',
                            'approved_by': 'Jefe libre', 'received_date': '2026-04-15'}
        self.record.save(update_fields=['data'])
        from django.apps import apps
        migration = import_module('forms_app.migrations.0007_report_signature_fields')
        migration.fill_report_signatures(apps, None)
        self.record.refresh_from_db()
        self.assertEqual(self.record.data['prepared_by'], 'Ana Pérez')
        self.assertEqual(self.record.data['approved_by'], 'Luis Torres')
        self.assertEqual(self.record.data['report_date'], timezone.localdate(self.record.created_at).isoformat())
        self.assertEqual(self.record.data['received_date'], '2026-04-15')

    def test_reception_migration_uses_final_approval_and_clears_unapproved_dates(self):
        now = timezone.now()
        window = ReportingWindow.objects.create(kind='report', year=2026, quarter=1,
            opens_at=now-timedelta(days=2), closes_at=now+timedelta(days=2))
        delivery = Obligation.objects.create(window=window, owner=self.owner, department=self.department,
            supervisor=self.director, source_record=self.record, state='accepted')
        approval = WorkflowEvent.objects.create(obligation=delivery, actor=self.admin,
            action='approve', snapshot={'state': 'accepted'})
        self.record.data = {'received_date': '2323-02-11'}
        self.record.save(update_fields=['data'])
        draft = Record.objects.create(title='Otro borrador', form_id='informe-trimestral',
            owner=self.colleague, department=self.department, year=2026, period=1,
            schema_version=self.record.schema_version, data={'received_date': '2323-02-11'})
        migration = import_module('forms_app.migrations.0008_report_received_date')
        from django.apps import apps
        migration.sync_report_received_dates(apps, None)
        self.record.refresh_from_db()
        draft.refresh_from_db()
        self.assertEqual(self.record.data['received_date'], timezone.localdate(approval.created_at).isoformat())
        self.assertEqual(draft.data['received_date'], '')

    def test_header_migration_replaces_manual_values_without_changing_report_period(self):
        self.record.data = {'area_trabajo': 'Libre', 'work_area': 'Libre', 'month_year': '2027-12'}
        self.record.save(update_fields=['data'])
        migration = import_module('forms_app.migrations.0009_report_static_header')
        from django.apps import apps
        migration.fill_report_headers(apps, None)
        self.record.refresh_from_db()
        self.assertEqual(self.record.data['area_trabajo'], self.department.name)
        self.assertEqual(self.record.data['work_area'], self.department.name)
        self.assertEqual(self.record.data['month_year'], timezone.localdate(self.record.created_at).strftime('%Y-%m'))
        self.assertEqual((self.record.year, self.record.period), (2026, 1))

    def test_ownership_and_workflow_cannot_be_forged(self):
        for field, value in [('owner', self.colleague.pk), ('department', str(self.other_department.pk)),
                             ('department_text', 'Departamento falsificado'),
                             ('status', 'approved'), ('schema_version', 99)]:
            response = self.client.post('/api/v1/records/', self.payload(**{field: value}), format='json')
            self.assertEqual(response.status_code, 400, field)

    def test_missing_department_cannot_create(self):
        self.client.force_authenticate(User.objects.create_user('unassigned'))
        self.assertEqual(self.client.post('/api/v1/records/', self.payload(), format='json').status_code, 403)

    def test_senior_cannot_create_own_report(self):
        senior = User.objects.create_user('jefe-superior-informe', role=User.Role.SENIOR,
                                          department=self.department)
        self.client.force_authenticate(senior)
        response = self.client.post('/api/v1/records/', self.payload(), format='json')
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Record.objects.filter(owner=senior).exists())

    def test_planning_roles_cannot_create_report_but_can_consult(self):
        auxiliary = User.objects.create_user('auxiliar-informe', role=User.Role.ASSISTANT,
                                              planning_access=True, department=self.department)
        for user in (self.admin, auxiliary):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user)
                response = self.client.post('/api/v1/records/', self.payload(), format='json')
                self.assertEqual(response.status_code, 403)
                self.assertFalse(Record.objects.filter(owner=user).exists())
                self.assertEqual(self.client.get('/api/v1/records/').status_code, 200)

    def test_director_can_create_own_report(self):
        self.client.force_authenticate(self.director)
        response = self.client.post('/api/v1/records/', self.payload(), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Record.objects.get(pk=response.data['id']).owner, self.director)

    def test_list_filters_report_by_person_area_and_quarter(self):
        self.owner.first_name = 'Ana'
        self.owner.last_name = 'Pérez'
        self.owner.save(update_fields=['first_name', 'last_name'])
        self.client.force_authenticate(self.admin)
        url = '/api/v1/records/?form=informe-trimestral&year=2026&period=1'
        self.assertEqual(self.client.get(f'{url}&search=Ana%20P%C3%A9rez').data['count'], 1)
        self.assertEqual(self.client.get(f'{url}&search=Planeaci%C3%B3n%20Educativa').data['count'], 1)
        self.assertEqual(self.client.get(url.replace('period=1', 'period=2')).data['count'], 0)
        self.assertEqual(self.client.get('/api/v1/records/?period=5').status_code, 400)

    def test_workers_cannot_see_colleagues_or_other_departments(self):
        for user in [self.colleague, self.outsider]:
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(self.url).status_code, 404)
            self.assertEqual(self.client.get('/api/v1/records/').data['count'], 0)
            self.assertEqual(self.client.patch(self.url, {'title': 'Forged', 'version': 1}, format='json').status_code, 404)

    def test_director_cannot_read_unassigned_colleague_in_same_department(self):
        self.client.force_authenticate(self.director)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.patch(self.url, {'title': 'Change', 'version': 1}, format='json').status_code, 404)
        foreign = Record.objects.create(title='Foreign', form_id='informe-trimestral', owner=self.outsider,
            department=self.other_department, year=2026, period=1)
        self.assertEqual(self.client.get(f'/api/v1/records/{foreign.pk}/').status_code, 404)

    def test_only_assigned_reviewers_can_read_report(self):
        senior = User.objects.create_user('jefe superior', role=User.Role.SENIOR,
                                          department=self.department)
        other_director = User.objects.create_user('otro director', role=User.Role.DIRECTOR,
                                                  department=self.department)
        now = timezone.now()
        window = ReportingWindow.objects.create(kind='report', year=2026, quarter=1,
            opens_at=now-timedelta(days=1), closes_at=now+timedelta(days=1), evaluation_date=now.date())
        item = Obligation.objects.create(window=window, owner=self.owner,
            department=self.department, supervisor=self.director, source_record=self.record)
        ObligationReviewStep.objects.create(obligation=item, reviewer=self.director, position=0)
        ObligationReviewStep.objects.create(obligation=item, reviewer=senior, position=1)
        for reviewer in (self.director, senior):
            self.client.force_authenticate(reviewer)
            self.assertEqual(self.client.get(self.url).status_code, 200)
            self.assertEqual(self.client.patch(self.url, {'version': 1, 'title': 'Cambio'}, format='json').status_code, 403)
        self.client.force_authenticate(other_director)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_superuser_can_manage_records(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.patch(self.url, {'title': 'Updated', 'version': 1}, format='json').status_code, 200)

    def test_role_name_alone_does_not_grant_superuser_access(self):
        self.colleague.role = 'superadmin'
        self.colleague.save()
        self.client.force_authenticate(self.colleague)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_stale_version_cannot_overwrite_new_data(self):
        first = self.client.patch(self.url, {'title': 'First update', 'version': 1}, format='json')
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data['version'], 2)
        second = self.client.patch(self.url, {'title': 'Lost update', 'version': 1}, format='json')
        self.assertEqual(second.status_code, 409)
        self.record.refresh_from_db()
        self.assertEqual(self.record.title, 'First update')
        self.assertEqual(self.record.events.count(), 1)

    def test_saved_report_draft_can_be_reedited_with_overdue_work_but_not_in_review(self):
        now = timezone.now()
        overdue_window = ReportingWindow.objects.create(kind='report', year=2026, quarter=2,
            opens_at=now-timedelta(days=3), closes_at=now-timedelta(days=1))
        Obligation.objects.create(window=overdue_window, owner=self.owner,
            department=self.department, supervisor=self.director)
        first = self.client.patch(self.url, {'version': 1,
            'data': {'observaciones': 'Primera corrección'}}, format='json')
        self.assertEqual(first.status_code, 200, first.data)
        delivery_window = ReportingWindow.objects.create(kind='report', year=2026, quarter=1,
            opens_at=now-timedelta(days=3), closes_at=now-timedelta(days=1))
        delivery = Obligation.objects.create(window=delivery_window, owner=self.owner,
            department=self.department, supervisor=self.director, source_record=self.record)
        second = self.client.patch(self.url, {'version': first.data['version'],
            'data': {'observaciones': 'Segunda corrección'}}, format='json')
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(second.data['data']['observaciones'], 'Segunda corrección')
        delivery.state = 'boss'
        delivery.save(update_fields=['state'])
        self.assertFalse(self.client.get(self.url).data['can_edit'])
        self.assertEqual(self.client.patch(self.url, {'version': second.data['version'],
            'data': {'observaciones': 'No permitido'}}, format='json').status_code, 403)

    def test_patch_requires_version(self):
        self.assertEqual(self.client.patch(self.url, {'title': 'No versión'}, format='json').status_code, 400)

    def test_rejects_invalid_calendar_and_year(self):
        for extra in [{'period': 5}, {'year': 1999}, {'form': 'capacitacion-anual', 'period': 2},
                      {'form': 'planeacion-cuatrimestral', 'period': 4}]:
            self.assertEqual(self.client.post('/api/v1/records/', self.payload(**extra), format='json').status_code, 400)

    def test_rejects_unknown_or_invalid_payload_fields(self):
        for payload in [{'firma': 'image'}, ['not an object'], {'observaciones': 'x' * 5001}]:
            self.assertEqual(self.client.post('/api/v1/records/', self.payload(data=payload), format='json').status_code, 400)

    def test_partial_data_is_valid_for_drafts(self):
        self.assertEqual(self.client.post('/api/v1/records/', self.payload(data={}), format='json').status_code, 201)

    def test_quarterly_year_is_fixed_after_creation(self):
        response = self.client.patch(self.url, {'year': 2027, 'version': 1}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Record.objects.get(pk=self.record.pk).year, 2026)
        self.assertEqual(self.client.patch(self.url, {'period': 2, 'version': 1}, format='json').status_code, 400)
        response = self.client.post('/api/v1/records/', self.payload(data={'month_year': '2027-01'}), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['data']['month_year'], timezone.localdate().strftime('%Y-%m'))
        self.assertEqual((response.data['year'], response.data['period']), (2026, 2))

    def test_new_report_uses_opened_period_even_when_elaborated_later(self):
        now = timezone.now()
        window = ReportingWindow.objects.create(kind='report', year=2026, quarter=1,
            opens_at=now-timedelta(days=1), closes_at=now+timedelta(days=1))
        Obligation.objects.create(window=window, owner=self.owner, department=self.department,
                                  supervisor=self.director)
        with patch('forms_app.serializers.timezone.localdate', return_value=date(2027, 2, 3)):
            response = self.client.post('/api/v1/records/', self.payload(year=2026, period=1), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual((response.data['year'], response.data['period']), (2026, 1))
        self.assertEqual(response.data['data']['month_year'], '2027-02')
        self.assertEqual(response.data['data']['report_date'], '2027-02-03')
        self.assertEqual(self.client.post('/api/v1/records/', self.payload(year=2025), format='json').status_code, 400)

    def test_quarterly_pat_must_match_owner_area_and_year(self):
        own = AnnualPlan.objects.create(owner=self.owner, department=self.department, year=2026)
        colleague = AnnualPlan.objects.create(owner=self.colleague, department=self.department, year=2026)
        other_year = AnnualPlan.objects.create(owner=self.owner, department=self.department, year=2027)
        for plan in (colleague, other_year):
            response = self.client.post('/api/v1/records/', self.payload(data={'pat_plan_id': str(plan.pk)}), format='json')
            self.assertEqual(response.status_code, 400, response.data)
        response = self.client.post('/api/v1/records/', self.payload(data={'pat_plan_id': str(own.pk)}), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        other_own = AnnualPlan.objects.create(owner=self.owner, department=self.department, year=2026)
        foreign_action = other_own.actions.create(number=1, description='Otra planeación')
        response = self.client.post('/api/v1/records/', self.payload(data={
            'pat_plan_id': str(own.pk), 'actions': [{'pat_action_id': str(foreign_action.pk)}],
        }), format='json')
        self.assertEqual(response.status_code, 400, response.data)
        response = self.client.patch(self.url, {'version': 1, 'data': {'pat_plan_id': str(colleague.pk)}}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_delete_requires_version(self):
        self.assertEqual(self.client.delete(self.url).status_code, 400)

    def test_filter_validation_and_matching(self):
        self.assertEqual(self.client.get('/api/v1/records/?year=bad').status_code, 400)
        self.assertEqual(self.client.get('/api/v1/records/?year=2026&search=original').data['count'], 1)
        self.assertEqual(self.client.get('/api/v1/records/?year=2025').data['count'], 0)

    def test_inactive_form_cannot_create(self):
        FormDefinition.objects.filter(pk='informe-trimestral').update(is_active=False)
        self.assertEqual(self.client.post('/api/v1/records/', self.payload(), format='json').status_code, 400)

    def test_form_cannot_change_on_existing_record(self):
        self.assertEqual(self.client.patch(self.url, {'form': 'capacitacion-anual', 'version': 1}, format='json').status_code, 400)

    def test_seed_is_idempotent_and_preserves_existing_schemas(self):
        form = FormDefinition.objects.get(pk='informe-trimestral')
        form.name = 'Institutional name'
        form.save()
        call_command('seed_catalogs', verbosity=0)
        self.assertEqual(FormDefinition.objects.count(), 3)
        form.refresh_from_db()
        self.assertEqual(form.name, 'Institutional name')

    def test_schema_change_requires_migration(self):
        form = FormDefinition.objects.get(pk='informe-trimestral')
        FormDefinition.objects.filter(pk=form.pk).update(schema_version=form.schema_version + 1)
        self.assertEqual(self.client.patch(self.url, {'title': 'Change', 'version': 1}, format='json').status_code, 400)
