"""Politica de claves: limites y formularios reales usados por el administrador.

Las claves literales son datos sinteticos de pruebas, no accesos del sistema.
"""

from django.contrib import admin
from django.contrib.auth.forms import AdminPasswordChangeForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.test import RequestFactory, SimpleTestCase, TestCase

from .models import User


class PasswordPolicyTests(SimpleTestCase):
    def test_accepts_six_characters_with_either_letter_case(self):
        for password in ('qzv849', 'QZV849', 'Qz!849'):
            with self.subTest(password=password):
                validate_password(password)

    def test_rejects_short_missing_letter_or_missing_number(self):
        cases = (
            ('Qz849', 'password_too_short'),
            ('938471', 'password_no_letter'),
            ('!93847', 'password_no_letter'),
            ('QzvRtp', 'password_no_number'),
            ('Qz!rtp', 'password_no_number'),
            ('', 'password_too_short'),
        )
        for password, code in cases:
            with self.subTest(password=password):
                with self.assertRaises(ValidationError) as caught:
                    validate_password(password)
                self.assertIn(code, [error.code for error in caught.exception.error_list])

    def test_preserves_common_password_and_similarity_checks(self):
        for password, code in (
            ('password1', 'password_too_common'),
            ('institucional937', 'password_too_similar'),
        ):
            with self.subTest(code=code):
                with self.assertRaises(ValidationError) as caught:
                    validate_password(password, User(username='institucional937'))
                self.assertIn(code, [error.code for error in caught.exception.error_list])


class AdminPasswordPolicyTests(TestCase):
    """Verifica que UserAdmin use la politica al crear y al cambiar claves."""

    def creation_form(self, password):
        request = RequestFactory().get('/admin/accounts/user/add/')
        request.user = User(is_superuser=True, is_staff=True)
        form_class = admin.site._registry[User].get_form(request)
        return form_class(data={
            'username': 'persona_prueba', 'password1': password,
            'password2': password, 'usable_password': 'true',
            'role': User.Role.WORKER,
        })

    def test_admin_can_create_with_six_characters(self):
        form = self.creation_form('Qzv849')
        self.assertTrue(form.is_valid(), form.errors)
        self.assertTrue(form.save().check_password('Qzv849'))

    def test_admin_rejects_missing_number_on_creation(self):
        form = self.creation_form('QzvRtp')
        self.assertFalse(form.is_valid())
        self.assertIn('password_no_number', [e.code for e in form.errors.as_data()['password2']])

    def test_admin_password_change_uses_same_policy(self):
        user = User.objects.create_user('persona_prueba', password='Previous-test-923')
        for password, valid in (('Qzv849', True), ('QzvRtp', False), ('938471', False), ('Qz849', False)):
            with self.subTest(password=password):
                form = AdminPasswordChangeForm(user, data={
                    'password1': password, 'password2': password, 'usable_password': 'true',
                })
                self.assertEqual(form.is_valid(), valid, form.errors)
                if valid:
                    self.assertTrue(form.save().check_password(password))
