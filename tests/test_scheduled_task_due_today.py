"""
Loading a pause or an address change for today applies it when saving; a later date waits for the nightly run (CRM-61).
There is no "Apply now" any more: it ran the task whatever its date, and a pause loaded for next month started at once.
"""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse

from core.models import Address
from support.forms import NewPauseScheduledTaskForm, PartialPauseTaskForm
from support.models import ScheduledTask
from tests.factories import UserFactory
from tests.test_pauses import NEXT_BILLING, PauseTestMixin, days


class TestDueTodayRunsWhenSaving(PauseTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(UserFactory(is_staff=True, is_superuser=True))

    def post_total_pause(self, start_day, end_day, **extra):
        data = {
            "subscription": self.subscription.pk,
            "date_1": days(start_day).isoformat(),
            "date_2": days(end_day).isoformat(),
            "activity_type": "C",
        }
        data.update(extra)
        return self.client.post(reverse("new_scheduled_task_total_pause", args=[self.contact.pk]), data)

    def test_total_pause_from_today_starts_when_saving(self):
        self.post_total_pause(0, 10)
        self.subscription.refresh_from_db()
        self.assertEqual((self.subscription.active, self.subscription.status), (False, "PA"))
        self.assertTrue(ScheduledTask.objects.get(subscription=self.subscription, category="PD").completed)
        self.assertFalse(ScheduledTask.objects.get(subscription=self.subscription, category="PA").completed)
        # The billing moves once, when it is loaded: starting it does not move it again
        self.assertEqual(self.subscription.next_billing, NEXT_BILLING + timedelta(days=10))

    def test_future_total_pause_waits_even_if_apply_now_comes(self):
        # A form left open before the deploy still sends the checkbox: it must not start the pause
        self.post_total_pause(15, 45, apply_now="on")
        self.subscription.refresh_from_db()
        self.assertEqual((self.subscription.active, self.subscription.status), (True, "OK"))
        self.assertFalse(ScheduledTask.objects.get(subscription=self.subscription, category="PD").completed)

    def test_partial_pause_from_today_starts_when_saving(self):
        self.client.post(
            reverse("new_scheduled_task_partial_pause", args=[self.contact.pk]),
            {
                "date_1": days(0).isoformat(),
                "date_2": days(7).isoformat(),
                "activity_type": "C",
                f"sp{self.sp_monday.pk}": "on",
            },
        )
        self.sp_monday.refresh_from_db()
        self.sp_tuesday.refresh_from_db()
        self.assertEqual((self.sp_monday.active, self.sp_tuesday.active), (False, True))
        self.assertTrue(ScheduledTask.objects.get(contact=self.contact, category="PS").completed)

    def test_future_partial_pause_waits(self):
        self.client.post(
            reverse("new_scheduled_task_partial_pause", args=[self.contact.pk]),
            {
                "date_1": days(3).isoformat(),
                "date_2": days(7).isoformat(),
                "activity_type": "C",
                f"sp{self.sp_monday.pk}": "on",
            },
        )
        self.sp_monday.refresh_from_db()
        self.assertTrue(self.sp_monday.active)

    def post_address_change(self, day, **extra):
        address = Address.objects.create(contact=self.contact, address_1="Soriano 1234", city="Montevideo")
        data = {
            "date_1": days(day).isoformat(),
            "contact_address": address.pk,
            "activity_type": "C",
            f"sp{self.sp_monday.pk}": "on",
        }
        data.update(extra)
        self.client.post(reverse("new_scheduled_task_address_change", args=[self.contact.pk]), data)
        self.sp_monday.refresh_from_db()
        return address

    def test_address_change_for_today_changes_when_saving(self):
        address = self.post_address_change(0)
        self.assertEqual(self.sp_monday.address, address)
        self.assertTrue(ScheduledTask.objects.get(contact=self.contact, category="AC").completed)

    def test_future_address_change_waits_even_if_apply_now_comes(self):
        address = self.post_address_change(5, apply_now="on")
        self.assertNotEqual(self.sp_monday.address, address)
        self.assertFalse(ScheduledTask.objects.get(contact=self.contact, category="AC").completed)

    def test_the_forms_no_longer_offer_apply_now(self):
        for name in (
            "new_scheduled_task_total_pause",
            "new_scheduled_task_partial_pause",
            "new_scheduled_task_address_change",
        ):
            response = self.client.get(reverse(name, args=[self.contact.pk]))
            self.assertNotContains(response, 'name="apply_now"')


class TestPauseFormsLabels(TestCase):
    def test_every_field_has_its_own_label(self):
        # Without one Django makes it from the field name ("Date 1"), which is never translated
        for form_class in (NewPauseScheduledTaskForm, PartialPauseTaskForm):
            for name, field in form_class.base_fields.items():
                self.assertIsNotNone(field.label, f"{form_class.__name__}.{name}")

    def test_the_end_must_be_after_the_start(self):
        form = PartialPauseTaskForm(data={"date_1": days(5).isoformat(), "date_2": days(5).isoformat()})
        self.assertFalse(form.is_valid())
        self.assertIn("The pause must end after it starts.", form.non_field_errors())
