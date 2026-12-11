"""
Tests for cancelling a pause or ending it earlier (CRM-20), and for not leaving half a pause loose.

When a total pause is loaded, the next billing moves forward by its days: cancelling or shortening it gives them back. A
partial pause does not move the billing. The products are built by hand: the base repo ships no catalogue fixture.
"""

from datetime import date, timedelta

from django.contrib.admin.sites import site
from django.contrib.auth.models import Permission
from django.test import RequestFactory, TestCase
from django.urls import reverse

from core.models import Activity, SubscriptionProduct
from support.models import ScheduledTask
from support.services.pauses import PauseError, cancel_pause, change_pause_end, get_pause, is_paired_pause_half
from tests.factories import ContactFactory, ProductFactory, SubscriptionFactory, UserFactory

TODAY = date.today()
NEXT_BILLING = TODAY + timedelta(days=40)


def days(n):
    return TODAY + timedelta(days=n)


class PauseTestMixin:
    @classmethod
    def setUpTestData(cls):
        cls.monday = ProductFactory(
            name="Diario lunes", slug="crm20-lunes", type="S", weekday=1, offerable=True, digital=False, active=True
        )
        cls.tuesday = ProductFactory(
            name="Diario martes", slug="crm20-martes", type="S", weekday=2, offerable=True, digital=False, active=True
        )

    def setUp(self):
        self.contact = ContactFactory()
        self.subscription = SubscriptionFactory(
            contact=self.contact,
            active=True,
            status="OK",
            type="N",
            start_date=days(-30),
            next_billing=NEXT_BILLING,
            payment_type="O",
        )
        self.sp_monday = SubscriptionProduct.objects.create(
            subscription=self.subscription, product=self.monday, copies=1
        )
        self.sp_tuesday = SubscriptionProduct.objects.create(
            subscription=self.subscription, product=self.tuesday, copies=1
        )

    def total_pause(self, start_day, end_day, started=False):
        """A total pause as the contact detail loads it: the next billing already moved by its days."""
        start = ScheduledTask.objects.create(
            contact=self.contact, subscription=self.subscription, category="PD", execution_date=days(start_day)
        )
        end = ScheduledTask.objects.create(
            contact=self.contact,
            subscription=self.subscription,
            category="PA",
            execution_date=days(end_day),
            ends=start,
        )
        self.subscription.next_billing = NEXT_BILLING + timedelta(days=end_day - start_day)
        self.subscription.save()
        if started:
            start.execute()
            self.subscription.refresh_from_db()
        return start, end

    def partial_pause(self, start_day, end_day, started=False):
        start = ScheduledTask.objects.create(contact=self.contact, category="PS", execution_date=days(start_day))
        end = ScheduledTask.objects.create(
            contact=self.contact, category="PE", execution_date=days(end_day), ends=start
        )
        for task in (start, end):
            task.subscription_products.add(self.sp_monday)
        if started:
            start.execute()
        return start, end


class CancelPauseTest(PauseTestMixin, TestCase):
    def test_cancelling_a_pending_total_pause_gives_back_the_billing(self):
        start, end = self.total_pause(5, 15)
        self.assertEqual(self.subscription.next_billing, NEXT_BILLING + timedelta(days=10))

        change = cancel_pause(get_pause(start))

        self.assertFalse(ScheduledTask.objects.filter(pk__in=[start.pk, end.pk]).exists())
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.next_billing, NEXT_BILLING)
        self.assertEqual(change.next_billing_after, NEXT_BILLING)
        self.assertTrue(Activity.objects.filter(contact=self.contact, activity_type="N").exists())

    def test_cancelling_a_partial_pause_does_not_move_the_billing(self):
        start, end = self.partial_pause(5, 15)

        change = cancel_pause(get_pause(start))

        self.assertFalse(ScheduledTask.objects.filter(pk__in=[start.pk, end.pk]).exists())
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.next_billing, NEXT_BILLING)
        self.assertFalse(change.moved_billing)

    def test_a_started_pause_is_not_cancelled(self):
        start, end = self.total_pause(0, 10, started=True)
        with self.assertRaises(PauseError):
            cancel_pause(get_pause(start))
        self.assertTrue(ScheduledTask.objects.filter(pk=end.pk).exists())

    def test_a_loose_start_is_not_a_pause(self):
        start = ScheduledTask.objects.create(
            contact=self.contact, subscription=self.subscription, category="PD", execution_date=days(5)
        )
        with self.assertRaises(PauseError):
            get_pause(start)


class ChangePauseEndTest(PauseTestMixin, TestCase):
    def test_ending_a_started_total_pause_today_reactivates_and_moves_the_billing(self):
        start, end = self.total_pause(-5, 10, started=True)
        self.assertFalse(self.subscription.active)

        change = change_pause_end(get_pause(start), TODAY)

        self.subscription.refresh_from_db()
        end.refresh_from_db()
        self.assertTrue(self.subscription.active)
        self.assertEqual(self.subscription.status, "OK")
        self.assertTrue(end.completed)
        self.assertEqual(end.execution_date, TODAY)
        # Loaded as 15 days, it lasted 5: the 10 left come back
        self.assertEqual(self.subscription.next_billing, NEXT_BILLING + timedelta(days=5))
        self.assertEqual(change.next_billing_after, NEXT_BILLING + timedelta(days=5))

    def test_ending_a_started_partial_pause_today_reactivates_its_products(self):
        start, end = self.partial_pause(-5, 10, started=True)
        self.sp_monday.refresh_from_db()
        self.assertFalse(self.sp_monday.active)

        change_pause_end(get_pause(start), TODAY)

        self.sp_monday.refresh_from_db()
        self.subscription.refresh_from_db()
        self.assertTrue(self.sp_monday.active)
        self.assertEqual(self.subscription.next_billing, NEXT_BILLING)

    def test_shortening_a_pending_pause_only_moves_the_end(self):
        start, end = self.total_pause(5, 20)

        change_pause_end(get_pause(start), days(12))

        end.refresh_from_db()
        self.subscription.refresh_from_db()
        self.assertEqual(end.execution_date, days(12))
        self.assertFalse(end.completed)
        self.assertTrue(self.subscription.active)
        self.assertEqual(self.subscription.next_billing, NEXT_BILLING + timedelta(days=7))

    def test_invalid_new_ends(self):
        start, end = self.total_pause(-5, 10, started=True)
        pause = get_pause(start)
        for new_end in (days(-5), days(-1), days(10), days(11)):
            with self.subTest(new_end=new_end), self.assertRaises(PauseError):
                change_pause_end(pause, new_end)
        end.refresh_from_db()
        self.assertEqual(end.execution_date, days(10))

    def test_a_finished_pause_is_not_changed(self):
        start, end = self.total_pause(-10, -2, started=True)
        end.execute()
        with self.assertRaises(PauseError):
            change_pause_end(get_pause(start), TODAY)


class LooseHalvesTest(PauseTestMixin, TestCase):
    def test_deleting_the_start_takes_the_end(self):
        start, end = self.partial_pause(5, 15)
        start.delete()
        self.assertFalse(ScheduledTask.objects.filter(pk=end.pk).exists())

    def test_admin_does_not_delete_half_of_a_pause(self):
        start, end = self.total_pause(5, 15)
        admin = site._registry[ScheduledTask]
        request = RequestFactory().get("/")
        request.user = UserFactory(is_superuser=True)
        self.assertFalse(admin.has_delete_permission(request, start))
        self.assertFalse(admin.has_delete_permission(request, end))
        perms_needed = admin.get_deleted_objects([end], request)[2]
        self.assertTrue(perms_needed)

    def test_admin_deletes_a_loose_half(self):
        loose = ScheduledTask.objects.create(
            contact=self.contact, subscription=self.subscription, category="PD", execution_date=days(5)
        )
        self.assertFalse(is_paired_pause_half(loose))
        admin = site._registry[ScheduledTask]
        request = RequestFactory().get("/")
        request.user = UserFactory(is_superuser=True)
        self.assertTrue(admin.has_delete_permission(request, loose))
        self.assertFalse(admin.get_deleted_objects([loose], request)[2])


class EditPauseViewTest(PauseTestMixin, TestCase):
    def login(self, with_permission=True):
        user = UserFactory()
        if with_permission:
            user.user_permissions.add(Permission.objects.get(codename="change_scheduledtask"))
        self.client.force_login(user)

    def test_without_permission(self):
        start, end = self.total_pause(5, 15)
        self.login(with_permission=False)
        response = self.client.get(reverse("edit_pause", args=[start.id]))
        self.assertEqual(response.status_code, 403)

    def test_get_shows_the_pause_and_what_cancelling_does(self):
        start, end = self.total_pause(5, 15)
        self.login()
        response = self.client.get(reverse("edit_pause", args=[start.id]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["cancel_preview"].next_billing_after, NEXT_BILLING)
        self.assertContains(response, 'name="action" value="cancel"')

    def test_post_cancel(self):
        start, end = self.total_pause(5, 15)
        self.login()
        response = self.client.post(reverse("edit_pause", args=[start.id]), {"action": "cancel"})
        self.assertRedirects(response, reverse("contact_detail", args=[self.contact.id]) + "#tasks")
        self.assertFalse(ScheduledTask.objects.filter(pk=start.pk).exists())

    def test_post_change_end_with_a_bad_date_changes_nothing(self):
        start, end = self.total_pause(5, 15)
        self.login()
        response = self.client.post(reverse("edit_pause", args=[start.id]), {"action": "change_end", "new_end": "nada"})
        self.assertRedirects(response, reverse("edit_pause", args=[start.id]))
        end.refresh_from_db()
        self.assertEqual(end.execution_date, days(15))

    def test_the_contact_detail_links_to_it(self):
        start, end = self.total_pause(5, 15)
        user = UserFactory(is_superuser=True)
        self.client.force_login(user)
        response = self.client.get(reverse("contact_detail", args=[self.contact.id]))
        self.assertContains(response, reverse("edit_pause", args=[start.id]))
