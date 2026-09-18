from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient
from .models import User


class SessionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='tester', password='Test-only-password-123!')

    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)

    def csrf(self):
        return self.client.get('/api/v1/auth/csrf/').json()['csrf_token']

    def sign_in(self):
        return self.client.post('/api/v1/auth/login/', {
            'username': 'tester', 'password': 'Test-only-password-123!',
        }, format='json', HTTP_X_CSRFTOKEN=self.csrf())

    def test_anonymous_login_requires_csrf(self):
        response = self.client.post('/api/v1/auth/login/', {
            'username': 'tester', 'password': 'Test-only-password-123!',
        }, format='json')
        self.assertEqual(response.status_code, 403)

    def test_login_session_and_logout(self):
        response = self.sign_in()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.cookies['sessionid']['httponly'])
        self.assertEqual(self.client.get('/api/v1/auth/me/').json()['username'], 'tester')
        session_id = self.client.cookies['sessionid'].value
        token = response.json()['csrf_token']
        self.assertEqual(self.client.post('/api/v1/auth/logout/', format='json', HTTP_X_CSRFTOKEN=token).status_code, 204)
        self.client.cookies['sessionid'] = session_id
        self.assertEqual(self.client.get('/api/v1/auth/me/').status_code, 403)

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.sign_in().status_code, 400)

    def test_logout_requires_csrf(self):
        self.sign_in()
        self.assertEqual(self.client.post('/api/v1/auth/logout/', format='json').status_code, 403)

    def test_invalid_credentials_have_generic_error(self):
        response = self.client.post('/api/v1/auth/login/', {
            'username': 'unknown', 'password': 'nope',
        }, format='json', HTTP_X_CSRFTOKEN=self.csrf())
        self.assertEqual(response.status_code, 400)
        self.assertNotIn('sessionid', response.cookies)

    def test_csrf_rejects_foreign_origin(self):
        response = self.client.post('/api/v1/auth/login/', {
            'username': 'tester', 'password': 'Test-only-password-123!',
        }, format='json', HTTP_X_CSRFTOKEN=self.csrf(), HTTP_ORIGIN='https://foreign.invalid')
        self.assertEqual(response.status_code, 403)

    def test_superuser_gets_correct_role(self):
        user = User.objects.create_superuser('root', password='Test-only-password-123!')
        self.assertEqual(user.role, User.Role.SUPERADMIN)

    def test_login_rate_limit(self):
        token = self.csrf()
        for _ in range(10):
            response = self.client.post('/api/v1/auth/login/', {}, format='json', HTTP_X_CSRFTOKEN=token)
            self.assertEqual(response.status_code, 400)
        response = self.client.post('/api/v1/auth/login/', {}, format='json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 429)
