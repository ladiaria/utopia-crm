from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_api_key.models import APIKey

from tests.factories import ContactFactory


@override_settings(
    WEB_UPDATE_USER_ENABLED=False,
    WEB_UPDATE_SUBSCRIBER_MAP={"allow_polls": "allow_polls", "allow_promotions": "allow_promotions", "name": "name"},
)
class ContactApiBooleanFieldsTest(TestCase):
    URL = "/api/updateuserweb/"

    def setUp(self):
        key = APIKey.objects.create_key(name="cms")[1]
        # both headers: which one is read depends on ENV_HTTP_BASIC_AUTH in the local settings
        self.client = APIClient(HTTP_AUTHORIZATION=f"Api-Key {key}", HTTP_X_API_KEY=key)
        self.contact = ContactFactory(allow_polls=True, allow_promotions=True)

    def put(self, format="multipart", **data):
        # by default the data is sent as a form, like the CMS does
        return self.client.put(self.URL, {"contact_id": self.contact.id, **data}, format=format)

    def assertPolls(self, expected):
        self.contact.refresh_from_db()
        self.assertIs(self.contact.allow_polls, expected)

    def test_form_values_sent_by_the_cms(self):
        for value in (False, True):
            response = self.put(field="allow_polls", value=str(value))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"contact_id": self.contact.id})
            self.assertPolls(value)

    def test_json_booleans(self):
        for value in (False, True):
            self.assertEqual(self.put(format="json", field="allow_polls", value=value).status_code, 200)
            self.assertPolls(value)

    def test_several_fields_in_one_request(self):
        self.assertEqual(self.put(allow_polls="False", allow_promotions="False").status_code, 200)
        self.assertPolls(False)
        self.assertIs(self.contact.allow_promotions, False)

    def test_values_that_are_not_boolean_are_rejected(self):
        for value in ("not True", "1 == 2", "None", "maybe", ""):
            with self.subTest(value=value):
                response = self.put(field="allow_polls", value=value)
                self.assertEqual(response.status_code, 400)
                self.assertNotIn(value or "allow_polls", response.content.decode())
                self.assertPolls(True)

    def test_rejected_also_when_the_contact_is_found_by_email(self):
        response = self.put(contact_id=0, email=self.contact.email, field="allow_polls", value="not True")
        self.assertEqual(response.status_code, 400)
        self.assertPolls(True)

    def test_text_fields_are_saved_as_they_come(self):
        self.assertEqual(self.put(field="name", value="True").status_code, 200)
        self.contact.refresh_from_db()
        self.assertEqual(self.contact.name, "True")
