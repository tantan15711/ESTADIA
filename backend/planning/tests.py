"""Contrato PAT y regresiones de seguridad con BD temporal, sin datos institucionales.

force_authenticate aisla negocio; las pruebas de accounts ya verifican sesion/CSRF.
Estas pruebas no validan plazos, autorizaciones ni formulas aun no acordadas.
"""

from unittest.mock import patch
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from accounts.models import Department, User
from forms_app.models import FormDefinition, Record
from .models import AlignmentReference, AnnualPlan, PlannedAction, ActionMonth, PlanEvent
from oversight.models import Obligation, ReportingWindow


class PatTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(name='Planeación PAT')
        cls.other_area = Department.objects.create(name='Otra área PAT')
        cls.owner = User.objects.create_user('pat-owner', first_name='Ana', last_name='Pérez',
                                             affiliation='Planeación PAT', position='Analista institucional', department=cls.department)
        cls.colleague = User.objects.create_user('pat-colleague', department=cls.department)
        cls.director = User.objects.create_user('pat-director', first_name='Jefa', last_name='Prueba',
                                                affiliation='Dirección', position='Directora de área', department=cls.department, role='director')
        cls.auxiliary = User.objects.create_user('pat-auxiliary', department=cls.department, role='auxiliar')
        cls.outsider = User.objects.create_user('pat-outsider', department=cls.other_area)
        cls.admin = User.objects.create_superuser('pat-admin', department=cls.department)
        cls.owner.immediate_supervisor = cls.director
        cls.owner.save(update_fields=['immediate_supervisor'])
        call_command('seed_pat_catalogs', verbosity=0)
        cls.pide = AlignmentReference.objects.get(framework='PIDE', code='N/A')

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    def create(self, **extra):
        payload = {'year': 2027, 'responsible_name': 'Responsable de prueba', 'actions': [
            {'description': 'Actividad de prueba', 'unit': 'Eventos',
             'months': [1, 3, 4], 'pide': str(self.pide.id)},
        ], **extra}
        response = self.client.post('/api/v1/annual-plans/', payload, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    def test_first_pat_exercise_is_2026(self):
        payload = {'year': 2025, 'actions': []}
        response = self.client.post('/api/v1/annual-plans/', payload, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('2026', str(response.data))

    def update(self, plan, **extra):
        return self.client.patch(f'/api/v1/annual-plans/{plan["id"]}/', {'version': plan['version'], **extra}, format='json')

    def test_saved_pat_draft_can_be_reedited_after_deadline_but_not_in_review(self):
        plan = self.create()
        now = timezone.now()
        window = ReportingWindow.objects.create(kind='pat', year=plan['year'], quarter=0,
            opens_at=now-timedelta(days=3), closes_at=now-timedelta(days=1))
        delivery = Obligation.objects.create(window=window, owner=self.owner,
            department=self.department, supervisor=self.director,
            plan_id=plan['id'])
        self.assertTrue(self.client.get(f'/api/v1/annual-plans/{plan["id"]}/').data['can_edit'])
        first = self.update(plan, actions=[{'id': plan['actions'][0]['id'],
            'description': 'Primera corrección', 'months': [1, 3, 4]}])
        self.assertEqual(first.status_code, 200, first.data)
        second = self.update(first.data, actions=[{'id': plan['actions'][0]['id'],
            'description': 'Segunda corrección', 'months': [1, 3, 4]}])
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(second.data['actions'][0]['description'], 'Segunda corrección')
        delivery.state = 'boss'
        delivery.save(update_fields=['state'])
        self.assertFalse(self.client.get(f'/api/v1/annual-plans/{plan["id"]}/').data['can_edit'])
        self.assertEqual(self.update(second.data, affiliation='No permitido').status_code, 403)

    def test_delete_own_unsent_pat_and_keep_assigned_delivery(self):
        plan = self.create()
        saved = AnnualPlan.objects.get(pk=plan['id'])
        now = timezone.now()
        window = ReportingWindow.objects.create(kind='pat', year=saved.year, quarter=0,
            opens_at=now-timedelta(days=1), closes_at=now+timedelta(days=1), evaluation_date=now.date())
        delivery = Obligation.objects.create(window=window, owner=self.owner, department=self.department,
                                              supervisor=self.director, plan=saved)
        url = f'/api/v1/annual-plans/{saved.pk}/'
        self.assertTrue(self.client.get(url).data['can_delete'])
        self.assertEqual(self.client.delete(url, {'version': plan['version']}, format='json').status_code, 204)
        self.assertFalse(AnnualPlan.objects.filter(pk=saved.pk).exists())
        self.assertFalse(PlannedAction.objects.filter(plan_id=saved.pk).exists())
        self.assertFalse(PlanEvent.objects.filter(plan_id=saved.pk).exists())
        delivery.refresh_from_db()
        self.assertIsNone(delivery.plan_id)

    def test_delete_pat_requires_owner_version_and_never_sent(self):
        plan = self.create()
        url = f'/api/v1/annual-plans/{plan["id"]}/'
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(url, {'version': plan['version']}, format='json').status_code, 403)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.delete(url, {'version': 99}, format='json').status_code, 409)
        self.assertEqual(self.client.delete(url, {}, format='json').status_code, 400)
        saved = AnnualPlan.objects.get(pk=plan['id'])
        now = timezone.now()
        window = ReportingWindow.objects.create(kind='pat', year=saved.year, quarter=0,
            opens_at=now-timedelta(days=1), closes_at=now+timedelta(days=1), evaluation_date=now.date())
        Obligation.objects.create(window=window, owner=self.owner, department=self.department,
                                  supervisor=self.director, plan=saved, state='accepted', submitted_at=now)
        self.assertFalse(self.client.get(url).data['can_delete'])
        self.assertEqual(self.client.delete(url, {'version': plan['version']}, format='json').status_code, 403)
        self.assertTrue(AnnualPlan.objects.filter(pk=saved.pk).exists())

    def test_pat_used_by_report_cannot_be_deleted(self):
        call_command('seed_catalogs', verbosity=0)
        plan = self.create(year=2026)
        Record.objects.create(form=FormDefinition.objects.get(pk='informe-trimestral'),
            owner=self.owner, department=self.department, title='Informe en captura',
            year=2026, period=1, data={'pat_plan_id': str(plan['id'])})
        url = f'/api/v1/annual-plans/{plan["id"]}/'
        self.assertFalse(self.client.get(url).data['can_delete'])
        self.assertEqual(self.client.delete(url, {'version': plan['version']}, format='json').status_code, 403)

    def test_create_relations_identity_and_dynamic_evaluation(self):
        plan = self.create()
        self.assertEqual(plan['evaluation_year'], 2027)
        self.assertFalse(plan['can_evaluate'])
        self.assertEqual(plan['owner'], self.owner.id)
        self.assertEqual(str(plan['department']), str(self.department.id))
        self.assertEqual(plan['document_code'], 'DP-RG.01')
        self.assertEqual(plan['actions'][0]['months'], [1, 3, 4])
        self.assertEqual(plan['actions'][0]['planned_quantity'], '3')
        self.assertEqual(plan['actions'][0]['number'], 1)
        self.assertEqual(ActionMonth.objects.count(), 3)
        self.assertEqual(PlanEvent.objects.get().action, 'created')

    def test_senior_cannot_create_own_pat(self):
        senior = User.objects.create_user('jefe-superior-pat', role=User.Role.SENIOR,
                                          department=self.department)
        self.client.force_authenticate(senior)
        response = self.client.post('/api/v1/annual-plans/', {'year': 2027}, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertFalse(AnnualPlan.objects.filter(owner=senior).exists())

    def test_planning_roles_cannot_create_pat_but_can_consult(self):
        self.auxiliary.planning_access = True
        self.auxiliary.save(update_fields=['planning_access'])
        for user in (self.admin, self.auxiliary):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user)
                response = self.client.post('/api/v1/annual-plans/', {'year': 2027}, format='json')
                self.assertEqual(response.status_code, 403)
                self.assertFalse(AnnualPlan.objects.filter(owner=user).exists())
                self.assertEqual(self.client.get('/api/v1/annual-plans/').status_code, 200)

    def test_director_can_create_own_pat(self):
        self.client.force_authenticate(self.director)
        response = self.client.post('/api/v1/annual-plans/', {'year': 2027}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(AnnualPlan.objects.get(pk=response.data['id']).owner, self.director)

    def test_list_searches_responsible_and_area_for_shared_overview(self):
        self.create()
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/v1/annual-plans/?search=Ana%20P%C3%A9rez').data['count'], 1)
        self.assertEqual(self.client.get('/api/v1/annual-plans/?search=Planeaci%C3%B3n%20PAT').data['count'], 1)
        self.assertEqual(self.client.get('/api/v1/annual-plans/?search=otra').data['count'], 0)

    def test_printed_names_come_from_profiles_not_client(self):
        self.owner.department_text = 'Departamento de Planeación'
        self.owner.save(update_fields=['department_text'])
        plan = self.create(supervisor_name='Jefa de prueba', responsible_position='Analista',
                           supervisor_position='Dirección', planning_director_name='Titular')
        self.assertEqual(plan['supervisor_name'], 'Jefa Prueba')
        self.assertEqual(plan['responsible_name'], 'Ana Pérez')
        self.assertEqual(plan['affiliation'], 'Planeación PAT')
        self.assertEqual(plan['department_text'], 'Departamento de Planeación')
        self.assertEqual(self.update(plan, department_text='Departamento falsificado').status_code, 400)
        self.assertEqual(plan['responsible_position'], 'Analista institucional')
        self.assertEqual(plan['supervisor_position'], 'Directora de área')
        self.assertEqual(plan['status'], 'draft')
        self.assertFalse(self.owner.is_staff)
        updated = self.update(plan, supervisor_name='Nombre actualizado')
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data['supervisor_name'], 'Jefa Prueba')

    def test_pdf_permissions_version_and_headers(self):
        plan = self.create()
        url = f'/api/v1/annual-plans/{plan["id"]}/pdf/'
        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {'version': 99}).status_code, 409)
        response = self.client.get(url, {'version': plan['version']}, HTTP_ACCEPT='application/pdf')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF-'))
        self.assertIn('no-store', response['Cache-Control'])
        denied_version = self.client.get(url, {'version': 99}, HTTP_ACCEPT='application/pdf')
        self.assertEqual(denied_version.status_code, 409)
        self.assertEqual(denied_version['Content-Type'], 'application/json')
        import re
        self.assertEqual(len(re.findall(rb'/Type /Page\b', response.content)), 2)
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get(url, {'version': 1}).status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(url, {'version': 1}).status_code, 403)

    def test_pdf_unit_is_vertical_and_zero_actual_is_visible(self):
        from decimal import Decimal
        from .pdf import RotatedUnit, decimal_text, quantity_cell

        width, height = RotatedUnit('Documento PAT 2025').wrap(41, 300)
        self.assertGreater(height, width)
        self.assertEqual(quantity_cell('1', 0, 62)._cellvalues[1][0].text, '0')
        self.assertEqual(decimal_text(Decimal('0.00')), '0')
        self.assertEqual(decimal_text(Decimal('1.00')), '1')

    def test_pdf_long_content_paginates_and_escapes_markup(self):
        plan = self.create(actions=[{'description': ('Actividad <b>literal</b> & seguimiento. ' * 120), 'months': [12]}])
        AnnualPlan.objects.filter(pk=plan['id']).update(evaluation_causes='Causa ' * 1600, next_year_decisions='Decisión final')
        response = self.client.get(f'/api/v1/annual-plans/{plan["id"]}/pdf/', {'version': 1})
        self.assertEqual(response.status_code, 200)
        import re
        self.assertGreater(len(re.findall(rb'/Type /Page\b', response.content)), 2)

    def test_anonymous_cannot_read(self):
        self.client.force_authenticate(None)
        for path in ['annual-plans/', 'alignments/', 'annual-plans/prior-year/?year=2027']:
            self.assertEqual(self.client.get(f'/api/v1/{path}').status_code, 403)

    def test_fields_assigned_by_server_and_unknown_fields_are_rejected(self):
        for field in ['owner', 'department', 'status', 'evaluation_year', 'document_code', 'surprise']:
            r = self.client.post('/api/v1/annual-plans/', {'year': 2027, field: 'x'}, format='json')
            self.assertEqual(r.status_code, 400, field)
        self.assertEqual(AnnualPlan.objects.count(), 0)

    def test_department_required(self):
        self.client.force_authenticate(User.objects.create_user('pat-no-area'))
        self.assertEqual(self.client.post('/api/v1/annual-plans/', {'year': 2027}, format='json').status_code, 403)

    def test_partial_draft_and_empty_actions_are_valid(self):
        plan = self.create(actions=[])
        self.assertEqual(plan['actions'], [])

    def test_year_and_quantity_validation(self):
        for value in [1999, 2101, 'bad']:
            self.assertEqual(self.client.post('/api/v1/annual-plans/', {'year': value}, format='json').status_code, 400)
        r = self.client.post('/api/v1/annual-plans/', {'year': 2027, 'actions': [{'planned_quantity': '-1'}]}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_calendar_rejects_duplicates_and_out_of_range(self):
        for months in [[0], [13], [1, 1], ['bad']]:
            r = self.client.post('/api/v1/annual-plans/', {'year': 2027, 'actions': [{'months': months}]}, format='json')
            self.assertEqual(r.status_code, 400, months)

    def test_achievement_is_limited_per_paragraph(self):
        # La evaluación ya no se captura con el borrador del PAT.
        r = self.client.post('/api/v1/annual-plans/', {'year': 2027, 'evaluation_achievements': ['palabra ' * 101]}, format='json')
        self.assertEqual(r.status_code, 400)
        plan = self.create()
        self.assertEqual(plan['evaluation_achievements'], [])

    def test_own_scope_and_director_read_only(self):
        plan = self.create()
        url = f'/api/v1/annual-plans/{plan["id"]}/'
        for user in [self.colleague, self.auxiliary, self.outsider]:
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.get('/api/v1/annual-plans/').data['count'], 0)
            self.assertEqual(self.client.get(url + 'quarterly-source/?quarter=1').status_code, 404)
            self.assertEqual(self.client.get(f'/api/v1/annual-plans/prior-year/?year=2028&plan={plan["id"]}').status_code, 404)
        self.client.force_authenticate(self.director)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.update(plan, affiliation='Forbidden').status_code, 404)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.update(plan, affiliation='Permitido').status_code, 200)

    def test_superadmin_label_alone_does_not_grant_access(self):
        plan = self.create()
        self.colleague.role = 'superadmin'; self.colleague.save()
        self.client.force_authenticate(self.colleague)
        self.assertEqual(self.client.get(f'/api/v1/annual-plans/{plan["id"]}/').status_code, 404)

    def test_update_requires_version_and_preserves_ids(self):
        plan = self.create()
        r = self.client.patch(f'/api/v1/annual-plans/{plan["id"]}/', {'year': 2028}, format='json')
        self.assertEqual(r.status_code, 400)
        r = self.update(plan, year=2028)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(AnnualPlan.objects.get(pk=plan['id']).year, 2027)
        action_id = plan['actions'][0]['id']
        r = self.update(plan, actions=[{'id': action_id, 'months': [12], 'description': 'Cambio'}])
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['evaluation_year'], 2027)
        self.assertEqual(r.data['version'], 2)
        self.assertEqual(r.data['actions'][0]['id'], action_id)
        self.assertEqual(r.data['actions'][0]['months'], [12])
        self.assertEqual(r.data['actions'][0]['planned_quantity'], '1')

    def test_stale_version_cannot_change_children_or_create_audit(self):
        plan = self.create()
        self.assertEqual(self.update(plan, affiliation='Primero').status_code, 200)
        r = self.update(plan, actions=[{'id': plan['actions'][0]['id'], 'description': 'Obsoleto', 'months': [12]}])
        self.assertEqual(r.status_code, 409)
        self.assertEqual(PlannedAction.objects.get().description, 'Actividad de prueba')
        self.assertEqual(PlanEvent.objects.count(), 2)
        self.assertEqual(ActionMonth.objects.count(), 3)

    def test_archive_restore_and_numbers_never_recycled(self):
        plan = self.create()
        original = plan['actions'][0]
        r = self.update(plan, actions=[{'description': 'Otra', 'months': [6]}])
        self.assertEqual(r.status_code, 200, r.data)
        archived, added = r.data['actions']
        self.assertFalse(archived['is_active'])
        self.assertEqual(added['number'], 2)
        restored = self.update(r.data, actions=[{'id': original['id'], 'is_active': True}, {'id': added['id']}])
        self.assertEqual(restored.status_code, 200, restored.data)
        self.assertTrue(restored.data['actions'][0]['is_active'])
        self.assertEqual(restored.data['actions'][0]['id'], original['id'])

    def test_omitting_actions_preserves_calendar(self):
        plan = self.create()
        r = self.update(plan, affiliation='Área de prueba')
        self.assertEqual(r.data['actions'], plan['actions'])

    def test_foreign_and_duplicate_action_ids_rejected(self):
        first, second = self.create(), self.create()
        r = self.update(second, actions=[{'id': first['actions'][0]['id']}])
        self.assertEqual(r.status_code, 400)
        repeated = {'id': second['actions'][0]['id']}
        self.assertEqual(self.update(second, actions=[repeated, repeated]).status_code, 400)
        self.assertEqual(self.update(second, actions=[{'number': 2}]).status_code, 400)

    def test_alignment_framework_and_inactive_validation(self):
        r = self.client.post('/api/v1/annual-plans/', {'year': 2027, 'actions': [{'cacei': str(self.pide.id)}]}, format='json')
        self.assertEqual(r.status_code, 400)
        plan = self.create()
        self.pide.is_active = False; self.pide.save()
        r = self.update(plan, actions=[{'id': plan['actions'][0]['id'], 'pide': str(self.pide.id)}])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.update(r.data, actions=[{'pide': str(self.pide.id)}]).status_code, 400)

    def test_used_reference_cannot_be_rewritten_in_admin(self):
        self.create()
        reference = AlignmentReference.objects.get(pk=self.pide.pk)
        reference.label = 'Cambio retroactivo'
        with self.assertRaises(ValidationError):
            reference.full_clean()

    def test_quarterly_source_distinct_actions_and_null_target(self):
        plan = self.create(actions=[{'description': 'Compartida', 'months': [1, 2, 3, 4]}, {'description': 'Final', 'months': [12]}, {'description': 'Sin mes'}])
        url = f'/api/v1/annual-plans/{plan["id"]}/quarterly-source/'
        first = self.client.get(url + '?quarter=1')
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(len(first.data['actions']), 1)
        second = self.client.get(url + '?quarter=2')
        self.assertEqual(first.data['actions'][0]['id'], second.data['actions'][0]['id'])
        self.assertIsNone(first.data['quarterly_target'])
        self.assertFalse(first.data['tracking_available'])
        self.assertEqual(self.client.get(url + '?quarter=3').data['actions'], [])
        for value in ['', '0', '5', 'bad']:
            self.assertEqual(self.client.get(url + '?quarter=' + value).status_code, 400)

    def test_prior_year_dynamic_private_and_not_zero_percent(self):
        own = self.create(year=2026)
        self.client.force_authenticate(self.colleague); self.create(year=2026)
        self.client.force_authenticate(self.owner)
        r = self.client.get('/api/v1/annual-plans/prior-year/?year=2027')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['evaluation_year'], 2026)
        self.assertEqual([p['id'] for p in r.data['plans']], [own['id']])
        self.assertIsNone(r.data['fulfillment_percentage'])
        self.assertEqual(self.client.get('/api/v1/annual-plans/prior-year/?year=2030').data['plans'], [])
        self.assertEqual(self.client.get('/api/v1/annual-plans/prior-year/?year=2027&plan=bad').status_code, 400)

    def test_no_authorization_signature_and_delete_requires_version(self):
        plan = self.create()
        url = f'/api/v1/annual-plans/{plan["id"]}/'
        self.assertEqual(self.client.delete(url).status_code, 400)
        self.assertEqual(self.client.post(url + 'approve/').status_code, 404)
        self.assertEqual(self.update(plan, status='approved').status_code, 400)

    def test_child_failure_rolls_back_plan_version_and_audit(self):
        plan = self.create()
        # Fallo artificial despues del compare-and-swap: toda la transaccion se revierte.
        with patch('planning.services.sync_actions', side_effect=RuntimeError('Fallo sintetico')):
            with self.assertRaises(RuntimeError):
                self.update(plan, affiliation='No debe persistir', actions=[])
        saved = AnnualPlan.objects.get(pk=plan['id'])
        self.assertEqual(saved.version, 1)
        self.assertEqual(saved.affiliation, 'Planeación PAT')
        self.assertEqual(PlanEvent.objects.count(), 1)

    def test_seed_is_idempotent_and_does_not_invent_catalogs(self):
        call_command('seed_pat_catalogs', verbosity=0)
        self.assertEqual(AlignmentReference.objects.count(), 6)
        self.assertEqual(set(AlignmentReference.objects.values_list('code', flat=True)), {'N/A', 'N/E'})
