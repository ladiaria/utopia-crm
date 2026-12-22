from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse

import settings as base_settings
from tests.factories import UserFactory


# test_settings uses a fast hasher, so these tests bring back the list the CRM really runs with
@override_settings(PASSWORD_HASHERS=base_settings.PASSWORD_HASHERS)
class TestPasswordHashers(TestCase):
    """Passwords stored in SHA1 move to PBKDF2 when their owner logs in, without closing anybody's session (CRM-44)."""

    def setUp(self):
        self.user = UserFactory(username="seller")
        self.store_in_sha1("secret")

    def store_in_sha1(self, raw_password):
        User.objects.filter(pk=self.user.pk).update(password=make_password(raw_password, hasher="sha1"))
        self.user.refresh_from_db()

    def log_in(self, password="secret"):
        client = Client()
        client.post(reverse("login"), {"username": "seller", "password": password})
        return client

    def assertLoggedIn(self, client):
        self.assertEqual(client.get(reverse("contact_list")).status_code, 200)

    def assertLoggedOut(self, client):
        self.assertEqual(client.get(reverse("contact_list")).status_code, 302)

    def test_a_new_password_is_stored_in_pbkdf2(self):
        self.user.set_password("another")
        self.assertTrue(self.user.password.startswith("pbkdf2_sha256$"))

    def test_logging_in_moves_the_password_to_pbkdf2_and_keeps_it_working(self):
        self.assertLoggedIn(self.log_in())
        self.user.refresh_from_db()
        self.assertTrue(self.user.password.startswith("pbkdf2_sha256$"))
        self.assertLoggedIn(self.log_in())

    def test_a_wrong_password_neither_logs_in_nor_moves_it(self):
        self.assertLoggedOut(self.log_in("wrong"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.password.startswith("sha1$"))

    def test_a_session_opened_before_the_change_stays_open(self):
        old_hashers = ["django.contrib.auth.hashers.SHA1PasswordHasher"]
        with override_settings(PASSWORD_HASHERS=old_hashers):
            client = self.log_in()
        self.user.refresh_from_db()
        self.assertTrue(self.user.password.startswith("sha1$"))
        self.assertLoggedIn(client)
