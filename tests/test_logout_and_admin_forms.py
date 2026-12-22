from html.parser import HTMLParser

from django.conf import settings
from django.contrib.auth import SESSION_KEY
from django.contrib.auth.models import Group
from django.test import Client, TestCase
from django.urls import reverse

from tests.factories import UserFactory


class LogoutForms(HTMLParser):
    """Collects the forms that post to the logout URL, with their CSRF token and submit buttons, and any link to it."""

    def __init__(self, html):
        super().__init__()
        self.logout_url = reverse("logout")
        self.forms = []
        self.links = []
        self.buttons_by_form_id = []
        self._form = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "logout" in (attrs.get("href") or ""):
            self.links.append(attrs["href"].strip())
        elif tag == "form":
            self._form = {"id": attrs.get("id"), "method": attrs.get("method"), "token": None, "buttons": 0}
            if attrs.get("action") == self.logout_url:
                self.forms.append(self._form)
        elif tag == "input" and self._form and attrs.get("name") == "csrfmiddlewaretoken":
            self._form["token"] = attrs["value"]
        elif tag == "button" and attrs.get("type") == "submit":
            if attrs.get("form"):
                self.buttons_by_form_id.append(attrs["form"])
            elif self._form:
                self._form["buttons"] += 1

    def handle_endtag(self, tag):
        if tag == "form":
            self._form = None


class TestLogout(TestCase):
    """Django 5 only accepts POST to log out, so every logout control has to be a form."""

    def setUp(self):
        self.user = UserFactory(is_staff=True, is_superuser=True)
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)

    def assert_every_form_logs_out(self, url, expected_forms):
        page = LogoutForms(self.client.get(url).content.decode())
        self.assertEqual(page.links, [])
        self.assertEqual(len(page.forms), expected_forms)
        for form in page.forms:
            with self.subTest(url=url, form=form["id"]):
                self.assertEqual(form["method"], "post")
                self.assertEqual(form["buttons"] + page.buttons_by_form_id.count(form["id"]), 1)
                self.client.force_login(self.user)
                token = LogoutForms(self.client.get(url).content.decode()).forms[0]["token"]
                response = self.client.post(reverse("logout"), {"csrfmiddlewaretoken": token})
                self.assertRedirects(response, settings.LOGOUT_REDIRECT_URL, fetch_redirect_response=False)
                self.assertNotIn(SESSION_KEY, self.client.session)

    def test_sidebar_and_header_log_out_with_post(self):
        self.assert_every_form_logs_out(reverse("home"), expected_forms=2)

    def test_admin_header_logs_out_with_post(self):
        self.assert_every_form_logs_out(reverse("admin:index"), expected_forms=1)


class TestAdminForm(TestCase):
    """The admin forms use our own fieldset.html, which marks the line of a field with errors."""

    def setUp(self):
        self.client.force_login(UserFactory(is_staff=True, is_superuser=True))
        self.group = Group.objects.create(name="Before")
        self.url = reverse("admin:auth_group_change", args=[self.group.pk])

    def test_a_record_can_be_opened_and_saved(self):
        self.assertNotContains(self.client.get(self.url), "has_error")
        self.assertRedirects(self.client.post(self.url, {"name": "After"}), reverse("admin:auth_group_changelist"))
        self.group.refresh_from_db()
        self.assertEqual(self.group.name, "After")

    def test_the_field_with_errors_is_marked(self):
        self.assertContains(self.client.post(self.url, {"name": ""}), "has_error errors", count=1)
