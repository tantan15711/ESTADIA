"""Comprueba texto visible, sin traducir identificadores de tablas o permisos."""
from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.contrib import admin
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.utils import translation
from jsonschema import Draft202012Validator

from accounts.admin import permission_label
from accounts.models import Department, User
from forms_app.models import FormDefinition
from forms_app.serializers import schema_error_message
from oversight.models import Obligation, WorkflowEvent


class SpanishInterfaceTests(TestCase):
    def setUp(self):
        self.language = translation.override('es-mx')
        self.language.__enter__()
        self.addCleanup(self.language.__exit__, None, None, None)
        self.user = User.objects.create_superuser('admin_prueba', password='Localization-test-394')
        self.client.force_login(self.user)

    def test_admin_index_has_spanish_app_and_model_names(self):
        response = self.client.get('/admin/')
        for text in ('Administración SGOE', 'Usuarios y áreas de adscripción', 'Áreas de adscripción',
                     'Formatos y registros', 'Eventos de auditoría', 'Seguimiento de Planeación',
                     'Prórrogas', 'Dictámenes para gobierno', 'Entregas asignadas',
                     'Periodos de entrega', 'Planeación anual', 'Referencias de alineación'):
            self.assertContains(response, text)
        for text in ('Departments', 'Audit events', 'Government decisions', 'Annual plans'):
            self.assertNotContains(response, text)

    def test_user_form_and_permission_widgets_are_spanish(self):
        response = self.client.get('/admin/accounts/user/add/')
        for text in ('Perfil', 'Departamento', 'Área de adscripción', 'Monitoreo de Planeación', 'contraseña'):
            self.assertContains(response, text)
        self.assertContains(response, 'La contraseña debe contener al menos 6 caracteres.')
        self.assertNotContains(response, 'Su contraseña es muy corta.')
        self.assertNotContains(response, 'Single Sign-On')
        response = self.client.get(f'/admin/accounts/user/{self.user.pk}/change/')
        self.assertContains(response, 'Puede agregar área de adscripción')
        self.assertNotContains(response, 'Can add department')
        group = self.client.get('/admin/auth/group/add/')
        self.assertContains(group, 'Puede consultar periodo de entrega')

    def test_all_project_models_have_explicit_spanish_metadata(self):
        for app in ('accounts', 'forms_app', 'planning', 'oversight'):
            config = apps.get_app_config(app)
            self.assertNotEqual(config.verbose_name, app.title())
            for model in config.get_models():
                if model is User:
                    continue  # La identidad base hereda las traducciones de Django.
                self.assertNotEqual(model._meta.verbose_name, model._meta.model_name)
                for field in model._meta.fields:
                    if field.auto_created:
                        continue
                    self.assertNotEqual(field.verbose_name, field.name.replace('_', ' '), field.name)

    def test_permission_and_state_codes_do_not_change(self):
        permission = Permission.objects.get(codename='add_department', content_type__app_label='accounts')
        self.assertIn('Puede agregar área de adscripción', permission_label(permission))
        permission.refresh_from_db()
        self.assertEqual(permission.codename, 'add_department')
        self.assertEqual(Obligation(state='correction').get_state_display(), 'Corrección requerida')
        self.assertEqual(WorkflowEvent(action='submit').get_action_display(), 'Envío')

    def test_schema_validation_does_not_expose_english_library_messages(self):
        schema = {'type': 'string', 'maxLength': 2, 'title': 'Descripción'}
        error = next(Draft202012Validator(schema).iter_errors('Demasiado texto'))
        self.assertEqual(schema_error_message(error), 'Descripción: Use como máximo 2 caracteres.')

    def test_catalog_migration_preserves_ids_and_custom_names(self):
        department = Department.objects.create(name='Planeacion Educativa')
        standard = FormDefinition.objects.create(code='planeacion-cuatrimestral', name='Planeacion Cuatrimestral')
        custom = FormDefinition.objects.create(code='capacitacion-anual', name='Nombre personalizado')
        migrate = import_module('forms_app.migrations.0003_translate_seeded_labels').translate
        migrate(apps, SimpleNamespace(connection=SimpleNamespace(alias='default')))
        department.refresh_from_db()
        standard.refresh_from_db()
        custom.refresh_from_db()
        self.assertEqual(department.name, 'Planeación Educativa')
        self.assertEqual(standard.name, 'Planeación Cuatrimestral')
        self.assertEqual(custom.name, 'Nombre personalizado')
