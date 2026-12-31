"""CRM-115: without a response from the CMS, cms_rest_api_request returns its error instead of raising."""

from unittest import mock

import requests
from django.test import SimpleTestCase, TestCase, override_settings

from core.models import Address
from core.utils import cms_rest_api_request
from tests.factories import AddressFactory

CMS_SETTINGS = {
    "LDSOCIAL_API_KEY": "key",
    "WEB_UPDATE_USER_ENABLED": True,
    "WEB_UPDATE_USER_URI": "https://cms.example.com/update/",
    "WEB_UPDATE_HTTP_BASIC_AUTH": None,
    "WEB_ADDRESS_SYNC_ENABLED": True,
}


@override_settings(**CMS_SETTINGS)
@mock.patch("core.utils.requests.patch")
class CmsRestApiRequestPatchTest(SimpleTestCase):
    def call(self):
        return cms_rest_api_request("test", "https://cms.example.com/update/", {"contact_id": 1}, "PATCH")

    def test_no_response(self, patch):
        for error in (requests.ConnectionError("refused"), requests.ConnectTimeout("timeout")):
            with self.subTest(error=error):
                patch.side_effect = error
                self.assertEqual(self.call(), "ERROR")

    def test_read_timeout(self, patch):
        patch.side_effect = requests.ReadTimeout("timeout")
        self.assertEqual(self.call(), "TIMEOUT")

    def test_error_status(self, patch):
        # A real Response: one with an error status is falsy, which a Mock would hide
        for status_code, expected in ((404, "NOT FOUND"), (500, "ERROR")):
            with self.subTest(status_code=status_code):
                response = requests.Response()
                response.status_code = status_code
                patch.return_value = response
                self.assertEqual(self.call(), expected)


@override_settings(**CMS_SETTINGS)
class AddressSaveWithoutCmsTest(TestCase):
    def test_the_address_is_saved(self):
        with override_settings(WEB_UPDATE_USER_ENABLED=False):
            address = AddressFactory(default=True)
        address.address_1 = "Treinta y Tres 1479"
        with mock.patch("core.utils.requests.patch", side_effect=requests.ConnectionError("refused")) as patch:
            address.save()
        patch.assert_called_once()
        self.assertEqual(Address.objects.get(pk=address.pk).address_1, "Treinta y Tres 1479")
