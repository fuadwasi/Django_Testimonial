from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class BuiltInAuthTests(TestCase):
    def setUp(self):
        self.password = 'Str0ngPass!2026'
        self.user = User.objects.create_user(
            username='alice',
            email='alice@example.com',
            password=self.password,
        )

    def test_builtin_login_url_renders(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)

    def test_api_login_me_and_logout(self):
        unauth_me = self.client.get(reverse('accounts:me'))
        self.assertEqual(unauth_me.status_code, 403)

        login_resp = self.client.post(
            reverse('accounts:login'),
            {'username': 'alice', 'password': self.password},
            content_type='application/json',
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertEqual(login_resp.json()['username'], 'alice')

        me_resp = self.client.get(reverse('accounts:me'))
        self.assertEqual(me_resp.status_code, 200)
        self.assertEqual(me_resp.json()['email'], 'alice@example.com')

        logout_resp = self.client.post(reverse('accounts:logout'))
        self.assertEqual(logout_resp.status_code, 200)

        after_logout = self.client.get(reverse('accounts:me'))
        self.assertEqual(after_logout.status_code, 403)

    def test_api_register(self):
        resp = self.client.post(
            reverse('accounts:register'),
            {
                'username': 'bob',
                'email': 'bob@example.com',
                'password': self.password,
            },
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(User.objects.filter(username='bob').exists())
