from unittest.mock import patch

import requests
from django.test import SimpleTestCase, override_settings

from core.utils import MAILTRAIN_TIMEOUT, get_mailtrain_lists, mailtrain_api_call


@override_settings(MAILTRAIN_API_URL="https://mailtrain.example.com/api/", MAILTRAIN_API_KEY="test")
class MailtrainTimeoutTests(SimpleTestCase):
    def test_get_timeout_returns_none(self):
        with patch("core.utils.requests.get", side_effect=requests.Timeout) as mock_get:
            self.assertIsNone(mailtrain_api_call("lists/a@example.com"))
        self.assertEqual(mock_get.call_args.kwargs["timeout"], MAILTRAIN_TIMEOUT)

    def test_post_timeout_returns_none(self):
        with patch("core.utils.requests.post", side_effect=requests.Timeout) as mock_post:
            self.assertIsNone(mailtrain_api_call("subscribe/abc", method="post", data={"EMAIL": "a@example.com"}))
        self.assertEqual(mock_post.call_args.kwargs["timeout"], MAILTRAIN_TIMEOUT)

    def test_contact_lists_are_empty_on_timeout(self):
        with patch("core.utils.requests.get", side_effect=requests.Timeout):
            self.assertEqual(get_mailtrain_lists("a@example.com"), [])
