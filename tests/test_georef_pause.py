from datetime import timedelta
from unittest import mock

import requests
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from core.models import Variable
from util.location_utils import _georef_get, georef_habilitado


@override_settings(
    GEOREF_SERVICES=True,
    GEOREF_MAX_FALLOS_CONSECUTIVOS=3,
    GEOREF_MINUTOS_PAUSA=10,
    MANAGERS=[("Manager", "manager@example.com")],
)
class TestGeorefPause(TestCase):
    """The service failing several times in a row pauses georef; it used to turn it off until someone noticed."""

    def request(self, ok, minutes_later=0):
        response = mock.Mock(status_code=200)
        response.json.return_value = []
        result = {"return_value": response} if ok else {"side_effect": requests.exceptions.ConnectTimeout}
        with self.at(minutes_later), mock.patch("util.location_utils.requests.get", **result):
            with mock.patch("util.location_utils.logger"):
                return _georef_get("http://georef.test", {})

    def at(self, minutes_later):
        now = timezone.now() + timedelta(minutes=minutes_later)
        return mock.patch("util.location_utils.timezone.now", return_value=now)

    def enabled(self, minutes_later=0):
        with self.at(minutes_later):
            return georef_habilitado()

    def fail_until_paused(self):
        for _i in range(3):
            self.request(ok=False)

    def test_two_failures_do_not_pause(self):
        self.request(ok=False)
        self.request(ok=False)
        self.assertTrue(self.enabled())
        self.assertEqual(mail.outbox, [])

    def test_a_success_in_between_starts_the_count_again(self):
        for ok in (False, False, True, False, False):
            self.request(ok=ok)
        self.assertTrue(self.enabled())

    def test_the_third_failure_pauses_and_the_pause_expires_by_itself(self):
        self.fail_until_paused()
        self.assertFalse(self.enabled())
        self.assertFalse(self.enabled(minutes_later=9))
        self.assertTrue(self.enabled(minutes_later=11))

    def test_still_down_after_the_pause_one_failure_pauses_again(self):
        self.fail_until_paused()
        self.request(ok=False, minutes_later=11)
        self.assertFalse(self.enabled(minutes_later=20))
        self.assertTrue(self.enabled(minutes_later=22))

    def test_back_after_the_pause_it_stays_on(self):
        self.fail_until_paused()
        self.request(ok=True, minutes_later=11)
        self.assertTrue(self.enabled())
        self.request(ok=False, minutes_later=12)
        self.assertTrue(self.enabled(minutes_later=12))

    def test_managers_hear_once_when_it_goes_down_and_once_when_it_is_back(self):
        self.fail_until_paused()
        self.request(ok=False, minutes_later=11)
        self.request(ok=False, minutes_later=22)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("no responde", mail.outbox[0].subject)
        self.request(ok=True, minutes_later=33)
        self.request(ok=True, minutes_later=34)
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("volvió a funcionar", mail.outbox[1].subject)

    def test_turned_off_by_hand_it_stays_off(self):
        Variable.objects.create(name="georef_services_enabled", value="0")
        self.request(ok=True)
        self.assertFalse(self.enabled(minutes_later=60))

    def test_the_pause_never_touches_the_manual_switch(self):
        self.enabled()
        self.fail_until_paused()
        self.assertEqual(Variable.objects.get(name="georef_services_enabled").value, "1")

    def test_an_unreadable_pause_does_not_keep_it_off(self):
        Variable.objects.create(name="georef_pausada_hasta", value="mañana")
        self.assertTrue(self.enabled())

    def test_an_answer_that_is_not_json_is_a_failure_and_not_a_500(self):
        response = mock.Mock(status_code=200)
        response.json.side_effect = requests.exceptions.JSONDecodeError("Expecting value", "", 0)
        with mock.patch("util.location_utils.requests.get", return_value=response):
            with mock.patch("util.location_utils.logger"):
                self.assertIsNone(_georef_get("http://georef.test", {}))
        self.assertEqual(Variable.objects.get(name="georef_fallos_consecutivos").value, "1")
