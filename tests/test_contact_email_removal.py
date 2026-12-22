# coding=utf-8
"""
Only admins and managers can remove the email from a contact that already has one, on both contact forms (CRM-5).

The rule existed only in ContactAdminForm. The edit screen moved to ContactUpdateForm and lost it, so a seller could
remove the email from an older contact of a person to give it to a new one, instead of asking for the merge.
"""
from unittest import mock

from django.contrib.auth.models import Group, User
from django.test import RequestFactory, TestCase
from django.test.utils import override_settings
from django.urls import reverse

from core.forms import ContactAdminForm
from core.groups import sync_groups
from tests.factory import create_contact


EMAIL = "contacto@example.com"
CMS_OK = {"msg": "OK", "retval": 0}


def staff_user(username, *groups):
    user = User.objects.create_user(username, "%s@example.com" % username, "x", is_staff=True)
    user.groups.set(Group.objects.filter(name__in=groups))
    return user


# The CMS is not what these tests are about, and the email format check would reject example.com.
@override_settings(WEB_UPDATE_USER_ENABLED=True, WEB_UPDATE_USER_VALIDATION_MODULE=None, EMAIL_VALIDATION_ENABLED=False)
@mock.patch("core.models.updatewebuser", return_value={"msg": "OK"})
@mock.patch("core.models.validateEmailOnWeb", return_value=CMS_OK)
class TestEditScreenEmailRemoval(TestCase):
    @classmethod
    def setUpTestData(cls):
        sync_groups(app_labels=["core"])

    def setUp(self):
        with override_settings(WEB_UPDATE_USER_ENABLED=False, WEB_CREATE_USER_ENABLED=False):
            self.contact = create_contact(name="Contacto", phone="099111222", email=EMAIL)

    def _post(self, user, **data):
        self.client.force_login(user)
        fields = {"name": "Contacto", "email": EMAIL, "phone": "099111222", "id_document_type": "", "tags": "[]"}
        fields.update(data)
        return self.client.post(reverse("edit_contact", args=[self.contact.id]), fields)

    def test_a_seller_cannot_remove_the_email(self, *mocks):
        response = self._post(staff_user("vendedor", "Sellers", "GDC"), email="")

        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.contact.refresh_from_db()
        self.assertEqual(self.contact.email, EMAIL)

    def test_a_manager_can_remove_the_email(self, *mocks):
        response = self._post(staff_user("supervisor", "Managers"), email="")

        self.assertRedirects(response, reverse("contact_detail", args=[self.contact.id]), fetch_redirect_response=False)
        self.contact.refresh_from_db()
        self.assertFalse(self.contact.email)

    def test_a_seller_can_still_edit_the_rest(self, *mocks):
        response = self._post(staff_user("vendedor", "Sellers"), name="Contacto editado")

        self.assertRedirects(response, reverse("contact_detail", args=[self.contact.id]), fetch_redirect_response=False)
        self.contact.refresh_from_db()
        self.assertEqual(self.contact.name, "Contacto editado")

    def test_a_seller_can_save_a_contact_that_never_had_an_email(self, *mocks):
        self.contact.email = None
        self.contact.save()

        response = self._post(staff_user("vendedor", "Sellers"), email="", name="Sin email")

        self.assertRedirects(response, reverse("contact_detail", args=[self.contact.id]), fetch_redirect_response=False)

    def test_an_email_already_in_another_contact_asks_for_the_merge(self, *mocks):
        with override_settings(WEB_UPDATE_USER_ENABLED=False, WEB_CREATE_USER_ENABLED=False):
            other = create_contact(name="Otra ficha", phone="099333444", email="otra@example.com")

        response = self._post(staff_user("vendedor", "Sellers"), email=other.email)

        self.assertEqual(response.status_code, 200)
        error = " ".join(response.context["form"].errors["email"])
        self.assertIn(str(other.id), error)
        self.assertIn("merge", error)


@override_settings(WEB_UPDATE_USER_ENABLED=False, WEB_CREATE_USER_ENABLED=False)
class TestAdminFormEmailRemoval(TestCase):
    @classmethod
    def setUpTestData(cls):
        sync_groups(app_labels=["core"])

    def setUp(self):
        self.contact = create_contact(name="Contacto", phone="099111222", email=EMAIL)

    def _form(self, user):
        request = RequestFactory().post("/")
        request.user = user
        return ContactAdminForm(instance=self.contact, request=request)

    def test_the_admin_form_keeps_the_same_roles(self):
        self.assertFalse(self._form(staff_user("vendedor", "Sellers")).user_can_remove_email())
        self.assertTrue(self._form(staff_user("supervisor", "Managers")).user_can_remove_email())
        self.assertTrue(self._form(staff_user("admin", "Admins")).user_can_remove_email())
        self.assertTrue(
            self._form(User.objects.create_superuser("root", "root@example.com", "x")).user_can_remove_email()
        )
