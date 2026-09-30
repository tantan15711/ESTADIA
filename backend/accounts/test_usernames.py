"""Alta, edicion y autenticacion con nombres compuestos, sin datos reales."""

from django.contrib import admin
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import RequestFactory, SimpleTestCase, TestCase
from rest_framework.test import APIClient

from .models import User
from .validators import SpacedUsernameValidator


class UsernameValidatorTests(SimpleTestCase):
    def test_accepts_compound_unicode_and_existing_usernames(self):
        for value in ('Servicios Escolares', 'Secretar\u00eda Acad\u00e9mica', 'Área 2',
                      'adminlocal', 'area_2.test+aux@uptap', 'Área-A', 'Dos  Espacios'):
            with self.subTest(value=value):
                SpacedUsernameValidator()(value)

    def test_rejects_blank_controls_and_unsupported_symbols(self):
        for value in ('', '   ', ' Área', 'Área ', 'Área\tUno', 'Área\nUno',
                      'Área\n', 'Área/Uno', '<Area>', 'Área\u200bUno'):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                SpacedUsernameValidator()(value)


class UsernameAdminTests(TestCase):
    """Usa los formularios registrados en UserAdmin y la API de sesion con CSRF."""

    def setUp(self):
        cache.clear()
        self.request = RequestFactory().get('/admin/accounts/user/add/')
        self.request.user = User(is_superuser=True, is_staff=True)
        self.user_admin = admin.site._registry[User]

    def creation_form(self, username):
        form_class = self.user_admin.get_form(self.request)
        return form_class(data={
            'username': username, 'password1': 'Qzv849', 'password2': 'Qzv849',
            'usable_password': 'true', 'role': User.Role.WORKER,
        })

    def test_create_and_login_with_compound_username(self):
        form = self.creation_form('Servicios Escolares')
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertEqual(user.username, 'Servicios Escolares')
        client = APIClient(enforce_csrf_checks=True)
        token = client.get('/api/v1/auth/csrf/').json()['csrf_token']
        response = client.post('/api/v1/auth/login/', {
            'username': user.username, 'password': 'Qzv849',
        }, format='json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['user']['username'], user.username)
        self.assertEqual(client.get('/api/v1/auth/me/').json()['id'], user.pk)

    def test_rejects_duplicate_username(self):
        User.objects.create_user(username='Servicios Escolares')
        form = self.creation_form('Servicios Escolares')
        self.assertFalse(form.is_valid())
        self.assertIn('username', form.errors)

    def test_trims_outer_spaces_but_preserves_internal_spaces(self):
        form = self.creation_form('  Servicios Escolares  ')
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().username, 'Servicios Escolares')

    def test_rejects_names_over_150_characters_and_blank_names(self):
        for username in ('A' * 151, '   '):
            with self.subTest(username=username):
                form = self.creation_form(username)
                self.assertFalse(form.is_valid())
                self.assertIn('username', form.errors)

    def test_admin_can_rename_user_without_changing_password(self):
        user = User.objects.create_user(username='servicios', password='Qzv849')
        original_hash = user.password
        form_class = self.user_admin.get_form(self.request, obj=user)
        form = form_class(instance=user, data={
            'username': 'Servicios Escolares', 'role': User.Role.WORKER,
            'is_active': True, 'date_joined_0': '2026-09-29', 'date_joined_1': '12:00:00',
        })
        self.assertTrue(form.is_valid(), form.errors)
        saved = form.save()
        self.assertEqual(saved.username, 'Servicios Escolares')
        self.assertEqual(saved.password, original_hash)
