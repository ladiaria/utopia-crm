from unittest.mock import Mock, patch

import requests
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_api_key.models import APIKey

from core.utils import (
    MAILTRAIN_LIST_TIMEOUT,
    MAILTRAIN_TIMEOUT,
    MailtrainError,
    get_emails_from_mailtrain_list,
    get_mailtrain_lists,
    mailtrain_api_call,
)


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


@override_settings(MAILTRAIN_API_URL="https://mailtrain.example.com/api/", MAILTRAIN_API_KEY="s3cret-key")
class MailtrainErrorLogTests(SimpleTestCase):
    """The errors of requests include the URL, which has the API key and sometimes the email."""

    def get_log(self, send, endpoint="lists/a@example.com", **kwargs):
        # Patched below requests.get, so that requests builds the real URL and the real text of the error
        with patch("requests.adapters.HTTPAdapter.send", autospec=True, side_effect=send):
            with self.assertLogs("core.utils", "ERROR") as logs:
                self.assertIsNone(mailtrain_api_call(endpoint, **kwargs))
        output = "\n".join(logs.output)
        for private in ("s3cret-key", "access_token", "a@example.com", "a%40example.com"):
            self.assertNotIn(private, output)
        return output

    @staticmethod
    def http_error(adapter, request, **kwargs):
        response = requests.Response()
        response.status_code, response.url, response.request = 403, request.url, request
        return response

    @staticmethod
    def connection_error(adapter, request, **kwargs):
        raise requests.ConnectionError(f"Max retries exceeded with url: {request.url}", request=request)

    def test_http_error(self):
        self.assertIn("HTTPError in lists, status 403", self.get_log(self.http_error))

    def test_connection_error(self):
        self.assertIn("ConnectionError in lists", self.get_log(self.connection_error))

    def test_the_list_is_logged_when_there_is_no_email_in_the_endpoint(self):
        output = self.get_log(self.http_error, "subscribe/abc", method="post", data={"EMAIL": "a@example.com"})
        self.assertIn("HTTPError in subscribe/abc, status 403", output)

    @override_settings(MAILTRAIN_API_KEY=None)
    def test_missing_configuration_is_still_explained(self):
        with self.assertLogs("core.utils", "ERROR") as logs:
            self.assertIsNone(mailtrain_api_call("lists/a@example.com"))
        self.assertIn("not configured properly", logs.output[0])


def batch(*subscriptions):
    """An answer of Mailtrain's subscriptions API with these (email, status) pairs. The total is null in production."""
    rows = [{"email": email, "status": status} for email, status in subscriptions]
    return Mock(**{"json.return_value": {"data": {"total": None, "subscriptions": rows}}})


@override_settings(MAILTRAIN_API_URL="https://mailtrain.example.com/api/", MAILTRAIN_API_KEY="test")
@patch("core.utils.MAILTRAIN_LIST_BATCH_SIZE", 2)
class MailtrainListEmailsTests(SimpleTestCase):
    def test_reads_every_batch_and_filters_by_status(self):
        answers = [batch(("c@example.com", 1), ("b@example.com", 2)), batch(("a@example.com", 1)), batch()]
        with patch("core.utils.requests.get", side_effect=answers) as mock_get:
            self.assertEqual(get_emails_from_mailtrain_list("abc", 1), ["c@example.com", "a@example.com"])
        # start and limit have to go in the URL: Mailtrain ignores the body of a GET
        sent = [(c.kwargs["params"]["start"], c.kwargs["params"]["limit"]) for c in mock_get.call_args_list]
        self.assertEqual(sent, [(0, 2), (2, 2), (3, 2)])
        self.assertEqual(mock_get.call_args.kwargs["params"]["access_token"], "test")
        self.assertEqual(mock_get.call_args.kwargs["timeout"], MAILTRAIN_LIST_TIMEOUT)

    def test_an_empty_list_is_not_an_error(self):
        with patch("core.utils.requests.get", side_effect=[batch()]):
            self.assertEqual(get_emails_from_mailtrain_list("abc", 1), [])

    def test_an_error_in_the_second_batch_does_not_return_a_partial_list(self):
        answers = [batch(("c@example.com", 1), ("b@example.com", 1)), requests.Timeout]
        with patch("core.utils.requests.get", side_effect=answers):
            self.assertRaises(MailtrainError, get_emails_from_mailtrain_list, "abc", 1)

    def test_an_unexpected_answer_is_an_error(self):
        for answer in (Mock(**{"json.side_effect": ValueError}), Mock(**{"json.return_value": {"error": "x"}})):
            with self.subTest(answer=answer), patch("core.utils.requests.get", return_value=answer):
                self.assertRaises(MailtrainError, get_emails_from_mailtrain_list, "abc", 1)


@override_settings(MAILTRAIN_API_URL="https://mailtrain.example.com/api/", MAILTRAIN_API_KEY="test")
class MailtrainListAPITests(TestCase):
    def setUp(self):
        key = APIKey.objects.create_key(name="cms")[1]
        # both headers: which one is read depends on the settings of the installation
        self.client = APIClient(HTTP_AUTHORIZATION=f"Api-Key {key}", HTTP_X_API_KEY=key)

    def test_returns_the_subscribed_emails(self):
        with patch("core.utils.requests.get", side_effect=[batch(("a@example.com", 1)), batch()]):
            response = self.client.get("/api/mailtrain_subscribers/list/abc/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"subscribed_emails": ["a@example.com"]})

    def test_a_mailtrain_failure_is_an_error_and_not_an_empty_list(self):
        with patch("core.utils.requests.get", side_effect=requests.Timeout):
            response = self.client.get("/api/mailtrain_subscribers/list/abc/")
        self.assertEqual(response.status_code, 424)
        self.assertNotIn("subscribed_emails", response.json())
