from datetime import date, timedelta

from django.contrib.auth.models import Permission, User
from django.db import connection
from django.forms.utils import ErrorDict
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from core.forms import SubscriptionAdminForm
from core.models import Subscription
from tests.factory import create_contact, create_subscription


def create_corporate(name, number_of_subscriptions=3):
    contact = create_contact(name, "29000808")
    corporate = create_subscription(contact, subscription_type="C")
    corporate.number_of_subscriptions = number_of_subscriptions
    corporate.save()
    return corporate


def create_affiliate(corporate, name, **kwargs):
    contact = create_contact(name, "29000809")
    return Subscription.objects.create(contact=contact, type="A", parent_subscription=corporate, **kwargs)


class TestCorporateTypeChangeInAdmin(TestCase):
    """A corporate subscription is born corporate: the admin can't turn an existing one into corporate or affiliate."""

    def type_errors(self, subscription, new_type):
        form = SubscriptionAdminForm(instance=subscription)
        form.cleaned_data = {"type": new_type}
        form._errors = ErrorDict()
        form.clean_corporate_type_change(new_type)
        return form.errors.get("type")

    def test_a_normal_subscription_cant_become_corporate_or_affiliate(self):
        subscription = create_subscription(create_contact("Normal", "29000808"))
        for new_type in ("C", "A"):
            with self.subTest(new_type=new_type):
                self.assertIsNotNone(self.type_errors(subscription, new_type))

    def test_other_type_changes_and_keeping_the_type_still_work(self):
        subscription = create_subscription(create_contact("Normal", "29000808"))
        self.assertIsNone(self.type_errors(subscription, "N"))
        self.assertIsNone(self.type_errors(subscription, "P"))
        self.assertIsNone(self.type_errors(create_corporate("Corporate"), "C"))

    def test_a_corporate_with_active_affiliates_cant_stop_being_corporate(self):
        corporate = create_corporate("Corporate")
        self.assertIsNone(self.type_errors(corporate, "N"))
        create_affiliate(corporate, "Affiliate")
        self.assertIsNotNone(self.type_errors(corporate, "N"))

    def test_the_error_links_the_docs_only_when_the_setting_is_there(self):
        subscription = create_subscription(create_contact("Normal", "29000808"))
        with override_settings(CORPORATE_SUBSCRIPTION_DOCS_URL=None):
            self.assertNotIn("href", str(self.type_errors(subscription, "C")))
        with override_settings(CORPORATE_SUBSCRIPTION_DOCS_URL="https://docs.example.com/corporate"):
            self.assertIn('href="https://docs.example.com/corporate"', str(self.type_errors(subscription, "C")))


class TestAffiliatesFollowTheirCorporate(TestCase):
    """Affiliates have no end date of their own: they last as long as their corporate subscription."""

    def setUp(self):
        self.corporate = create_corporate("Corporate")
        self.affiliate = create_affiliate(self.corporate, "Affiliate")

    def reload(self, subscription):
        return Subscription.objects.get(pk=subscription.pk)

    def test_an_end_date_on_the_corporate_goes_to_its_affiliates(self):
        end_date = date.today() + timedelta(30)
        self.corporate.end_date = end_date
        self.corporate.save()
        self.assertEqual(self.reload(self.affiliate).end_date, end_date)

        later = end_date + timedelta(30)
        self.corporate.end_date = later
        self.corporate.save()
        self.assertEqual(self.reload(self.affiliate).end_date, later)

    def test_removing_the_end_date_removes_it_from_the_affiliates_that_had_it(self):
        end_date = date.today() + timedelta(30)
        self.corporate.end_date = end_date
        self.corporate.save()
        self.corporate.end_date = None
        self.corporate.save()
        self.assertIsNone(self.reload(self.affiliate).end_date)

    def test_an_affiliate_that_ends_earlier_keeps_its_own_end_date(self):
        earlier = date.today() + timedelta(10)
        self.affiliate.end_date = earlier
        self.affiliate.save()
        self.corporate.end_date = date.today() + timedelta(30)
        self.corporate.save()
        self.assertEqual(self.reload(self.affiliate).end_date, earlier)

    def test_deactivating_the_corporate_deactivates_its_affiliates(self):
        self.corporate.active = False
        self.corporate.save()
        self.assertFalse(self.reload(self.affiliate).active)

    def test_inactive_affiliates_are_not_touched(self):
        self.affiliate.active = False
        self.affiliate.save()
        self.corporate.end_date = date.today() + timedelta(30)
        self.corporate.save()
        self.assertIsNone(self.reload(self.affiliate).end_date)

    def test_a_normal_subscription_does_not_touch_anything(self):
        normal = create_subscription(create_contact("Normal", "29000808"))
        normal.end_date = date.today() + timedelta(30)
        normal.save()
        self.assertIsNone(self.reload(self.affiliate).end_date)

    def test_a_corporate_that_replaces_another_one_keeps_its_affiliates_and_seats(self):
        # A product change books the end of the old one first, then creates the new one
        end_date = date.today() + timedelta(1)
        self.corporate.end_date = end_date
        self.corporate.save()
        new_corporate = Subscription.objects.create(
            contact=self.corporate.contact, type="C", start_date=end_date, updated_from=self.corporate
        )
        affiliate = self.reload(self.affiliate)
        self.assertEqual(affiliate.parent_subscription, new_corporate)
        self.assertIsNone(affiliate.end_date)
        self.assertEqual(self.reload(new_corporate).number_of_subscriptions, 3)

        # And the old one ending no longer touches it
        self.corporate.active = False
        self.corporate.save()
        self.assertTrue(self.reload(self.affiliate).active)

    def test_only_active_affiliates_take_a_slot(self):
        self.assertEqual(self.corporate.get_available_affiliate_slots(), 1)
        self.affiliate.active = False
        self.affiliate.save()
        self.assertEqual(self.corporate.get_available_affiliate_slots(), 2)


class TestCorporateSubscriptionViews(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("corporate", "corporate@example.com", "x", is_staff=True)
        self.user.user_permissions.add(Permission.objects.get(codename="can_add_corporate_subscription"))
        self.client.force_login(self.user)
        self.corporate = create_corporate("Corporate")
        create_affiliate(self.corporate, "Affiliate")

    def test_the_list_needs_the_permission(self):
        operator = User.objects.create_user("operator", "operator@example.com", "x", is_staff=True)
        self.client.force_login(operator)
        self.assertEqual(self.client.get(reverse("corporate_subscription_list")).status_code, 403)
        detail_url = reverse("corporate_subscription_detail", args=[self.corporate.id])
        self.assertEqual(self.client.get(detail_url).status_code, 403)

    def test_the_list_counts_seats_and_affiliates(self):
        response = self.client.get(reverse("corporate_subscription_list"))
        self.assertEqual(response.status_code, 200)
        totals = response.context["totals"]
        self.assertEqual(totals["count"], 1)
        self.assertEqual(totals["seats"], 3)
        self.assertEqual(totals["affiliates"], 1)
        self.assertEqual(totals["free_slots"], 1)
        row = response.context["corporate_subscriptions"][0]
        self.assertEqual(row.active_affiliates, 1)
        self.assertEqual(row.free_slots, 1)

    def test_the_list_does_not_query_per_row(self):
        def count_queries():
            with CaptureQueriesContext(connection) as queries:
                self.client.get(reverse("corporate_subscription_list"))
            return len(queries)

        with_one = count_queries()
        for number in range(3):
            create_affiliate(create_corporate(f"Corporate {number}"), f"Affiliate {number}")
        self.assertEqual(count_queries(), with_one)

    def test_the_detail_shows_active_and_ended_affiliates(self):
        create_affiliate(self.corporate, "Ended", active=False)
        response = self.client.get(reverse("corporate_subscription_detail", args=[self.corporate.id]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["active_affiliates"]), 1)
        self.assertEqual(len(response.context["inactive_affiliates"]), 1)
        self.assertEqual(response.context["available_slots"], 1)

    def test_the_detail_is_only_for_corporate_subscriptions(self):
        normal = create_subscription(create_contact("Normal", "29000808"))
        response = self.client.get(reverse("corporate_subscription_detail", args=[normal.id]))
        self.assertEqual(response.status_code, 404)

    def test_an_inactive_corporate_cant_get_new_affiliates(self):
        self.corporate.active = False
        self.corporate.save()
        response = self.client.get(reverse("add_affiliate_subscription", args=[self.corporate.id]))
        self.assertRedirects(
            response, reverse("contact_detail", args=[self.corporate.contact.id]), fetch_redirect_response=False
        )
