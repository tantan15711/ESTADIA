"""Regresiones del contrato de borradores, permisos y persistencia."""

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient
from accounts.models import Department, User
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

    def test_anonymous_cannot_read_catalog_or_drafts(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/v1/forms/').status_code, 403)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_create_persists_owner_and_department_on_server(self):
        response = self.client.post('/api/v1/records/', self.payload(), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        saved = Record.objects.get(pk=response.data['id'])
        self.assertEqual(saved.owner, self.owner)
        self.assertEqual(saved.department, self.department)
        self.assertEqual(saved.data['area_trabajo'], 'Planeación')
        self.assertEqual(AuditEvent.objects.filter(record=saved, action='created').count(), 1)
        another_session = APIClient()
        another_session.force_authenticate(self.owner)
        self.assertEqual(another_session.get(f'/api/v1/records/{saved.pk}/').data['data'], saved.data)

    def test_ownership_and_workflow_cannot_be_forged(self):
        for field, value in [('owner', self.colleague.pk), ('department', str(self.other_department.pk)),
                             ('status', 'approved'), ('schema_version', 99)]:
            response = self.client.post('/api/v1/records/', self.payload(**{field: value}), format='json')
            self.assertEqual(response.status_code, 400, field)

    def test_missing_department_cannot_create(self):
        self.client.force_authenticate(User.objects.create_user('unassigned'))
        self.assertEqual(self.client.post('/api/v1/records/', self.payload(), format='json').status_code, 403)

    def test_workers_cannot_see_colleagues_or_other_departments(self):
        for user in [self.colleague, self.outsider]:
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(self.url).status_code, 404)
            self.assertEqual(self.client.get('/api/v1/records/').data['count'], 0)
            self.assertEqual(self.client.patch(self.url, {'title': 'Forged', 'version': 1}, format='json').status_code, 404)

    def test_director_can_read_department_but_not_edit_others(self):
        self.client.force_authenticate(self.director)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['can_edit'])
        self.assertEqual(self.client.patch(self.url, {'title': 'Change', 'version': 1}, format='json').status_code, 403)
        foreign = Record.objects.create(title='Foreign', form_id='informe-trimestral', owner=self.outsider,
            department=self.other_department, year=2026, period=1)
        self.assertEqual(self.client.get(f'/api/v1/records/{foreign.pk}/').status_code, 404)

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

    def test_patch_requires_version(self):
        self.assertEqual(self.client.patch(self.url, {'title': 'No versión'}, format='json').status_code, 400)

    def test_rejects_invalid_calendar_and_year(self):
        for extra in [{'period': 5}, {'year': 1999}, {'form': 'capacitacion-anual', 'period': 2},
                      {'form': 'planeacion-cuatrimestral', 'period': 4}]:
            self.assertEqual(self.client.post('/api/v1/records/', self.payload(**extra), format='json').status_code, 400)

    def test_rejects_unknown_or_invalid_payload_fields(self):
        for payload in [{'firma': 'image'}, ['not an object'], {'area_trabajo': 7}, {'observaciones': 'x' * 5001}]:
            self.assertEqual(self.client.post('/api/v1/records/', self.payload(data=payload), format='json').status_code, 400)

    def test_partial_data_is_valid_for_drafts(self):
        self.assertEqual(self.client.post('/api/v1/records/', self.payload(data={}), format='json').status_code, 201)

    def test_no_deletion_until_workflow_is_approved(self):
        self.assertEqual(self.client.delete(self.url).status_code, 405)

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
        FormDefinition.objects.filter(pk='informe-trimestral').update(schema_version=3)
        self.assertEqual(self.client.patch(self.url, {'title': 'Change', 'version': 1}, format='json').status_code, 400)
