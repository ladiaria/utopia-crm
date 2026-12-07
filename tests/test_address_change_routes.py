"""
Tests for routing address changes in advance (CRM-3).

An address change that has not run yet can get a route (ScheduledTask.route) in Logistics > Route address changes.
When it runs, its products get the new address with that route and an empty order. Without a route, each product goes
back to the route it had at that address (the way back from the beach house), or is left without one. The screen shows
the start date and the date of the next change of the same products.

A special route creates an "address change with error" issue, with an optional reason. If it is still open when the
change runs, it becomes "not delivered"; a resolved one stays as it is.

The products and routes are built by hand: the base repo ships no catalogue fixture.
"""

from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import SubscriptionProduct
from logistics.models import Route, RouteChange
from logistics.utils import pending_address_changes, unrouted_address_changes
from support.models import Issue, IssueStatus, IssueSubcategory, ScheduledTask
from tests.factories.core_factories import AddressFactory, ContactFactory, ProductFactory, SubscriptionFactory

SPECIAL_ROUTE = 950
HOME_ROUTE = 901
BEACH_ROUTE = 902


@override_settings(SPECIAL_ROUTES_FOR_SELLERS_LIST=[SPECIAL_ROUTE])
class AddressChangeRoutesTest(TestCase):
    url = reverse("assign_routes_address_changes")

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username="logistica", password="secret", email="l@example.com")
        cls.paper = ProductFactory(
            name="Diario lunes", slug="crm3-lunes", type="S", weekday=1, offerable=True, digital=False, active=True
        )
        cls.digital = ProductFactory(
            name="Web", slug="crm3-web", type="S", offerable=True, digital=True, active=True
        )  # No "digital" in the slug: a customization package may force a route on those (la diaria does)
        cls.home_route = Route.objects.create(number=HOME_ROUTE, active=True)
        cls.beach_route = Route.objects.create(number=BEACH_ROUTE, active=True)
        cls.special_route = Route.objects.create(number=SPECIAL_ROUTE, active=True)
        # The slugs come from the settings, so they match whatever local_settings defines
        cls.status = IssueStatus.objects.get_or_create(
            slug=getattr(settings, "ISSUE_STATUS_UNASSIGNED", "unassigned"), defaults={"name": "crm3-sin-asignar"}
        )[0]
        cls.resolved = IssueStatus.objects.create(name="crm3-resuelta", is_terminal=True)
        cls.not_delivered = IssueSubcategory.objects.get_or_create(
            slug=getattr(settings, "ISSUE_SUBCATEGORY_NOT_DELIVERED", "not-delivered"),
            defaults={"name": "crm3-no-entregado", "category": "S"},
        )[0]
        cls.address_change_error = IssueSubcategory.objects.get_or_create(
            slug=getattr(settings, "ISSUE_SUBCATEGORY_ADDRESS_CHANGE_ERROR", "address-change-error"),
            defaults={"name": "crm3-cambio-con-error", "category": "S"},
        )[0]

    def setUp(self):
        self.client.force_login(self.user)
        self.contact = ContactFactory()
        self.home = AddressFactory(contact=self.contact, address_1="Casa 123")
        self.beach = AddressFactory(contact=self.contact, address_1="Playa 456")
        subscription = SubscriptionFactory(
            contact=self.contact, active=True, start_date=date.today() - timedelta(days=30), payment_type="O"
        )
        self.sp = SubscriptionProduct.objects.create(
            subscription=subscription, product=self.paper, address=self.home, route=self.home_route, order=7, copies=1
        )
        self.digital_sp = SubscriptionProduct.objects.create(
            subscription=subscription, product=self.digital, address=self.home, copies=1
        )
        self.to_beach = self._address_change(self.beach, days=10)

    def _address_change(self, address, days, products=None, route=None):
        task = ScheduledTask.objects.create(
            contact=self.contact,
            category="AC",
            execution_date=date.today() + timedelta(days=days),
            address=address,
            route=route,
        )
        task.subscription_products.add(*(products or [self.sp]))
        return task

    def _post(self, values, original=None, reasons=None):
        data = {f"task-{task.pk}": value for task, value in values.items()}
        data.update({f"original-{task.pk}": value for task, value in (original or {}).items()})
        data.update({f"reason-{task.pk}": value for task, value in (reasons or {}).items()})
        return self.client.post(self.url, data)

    def _way_back(self):
        """Goes to the beach with the beach route and returns the pending way back home, without a route."""
        back_home = self._address_change(self.home, days=90)
        self.to_beach.route = self.beach_route
        self.to_beach.save()
        self.to_beach.execute()
        return back_home

    # Running the change

    def test_a_change_with_a_route_leaves_the_products_with_it_and_no_order(self):
        self.to_beach.route = self.beach_route
        self.to_beach.save()
        self.to_beach.execute()
        self.sp.refresh_from_db()
        self.assertEqual((self.sp.address, self.sp.route, self.sp.order), (self.beach, self.beach_route, None))
        # The old route is still logged
        self.assertTrue(RouteChange.objects.filter(contact=self.contact, old_route=self.home_route).exists())

    def test_the_old_route_is_logged_with_its_address(self):
        self.to_beach.execute()
        self.assertEqual(RouteChange.objects.get(contact=self.contact).address, self.home)

    def test_a_change_without_a_route_leaves_the_products_without_one(self):
        self.to_beach.execute()
        self.sp.refresh_from_db()
        self.assertEqual((self.sp.address, self.sp.route, self.sp.order), (self.beach, None, None))

    # Which changes are listed

    def test_pending_address_changes_skip_the_ones_that_cannot_be_routed(self):
        done = self._address_change(self.beach, days=-1)
        done.completed = True
        done.save()
        only_digital = self._address_change(self.beach, days=5, products=[self.digital_sp])
        pending = set(pending_address_changes())
        self.assertIn(self.to_beach, pending)
        self.assertNotIn(done, pending)
        self.assertNotIn(only_digital, pending)

    def test_the_list_shows_the_ones_without_route_unless_asked_for_all(self):
        routed = self._address_change(self.beach, days=20, route=self.beach_route)
        tasks = self.client.get(self.url).context["tasks"]
        self.assertEqual([task.pk for task in tasks], [self.to_beach.pk])
        tasks = self.client.get(self.url, {"show": "all"}).context["tasks"]
        self.assertEqual([task.pk for task in tasks], [self.to_beach.pk, routed.pk])

    def test_the_next_change_is_the_way_back(self):
        back_home = self._address_change(self.home, days=90)
        response = self.client.get(self.url, {"show": "all"})
        tasks = {task.pk: task for task in response.context["tasks"]}
        self.assertEqual(tasks[self.to_beach.pk].next_change, back_home)
        self.assertIsNone(tasks[back_home.pk].next_change)
        self.assertContains(response, back_home.execution_date.strftime("%d/%m/%Y"))

    def test_a_later_change_of_other_products_is_not_the_next_change(self):
        self._address_change(self.home, days=90, products=[self.digital_sp])
        tasks = self.client.get(self.url).context["tasks"]
        self.assertIsNone(tasks[0].next_change)

    # Saving

    def test_assigns_the_route(self):
        response = self._post({self.to_beach: str(BEACH_ROUTE)}, {self.to_beach: ""})
        self.assertEqual(response.status_code, 302)
        self.to_beach.refresh_from_db()
        self.assertEqual(self.to_beach.route, self.beach_route)

    def test_emptying_the_route_removes_it(self):
        self.to_beach.route = self.beach_route
        self.to_beach.save()
        self._post({self.to_beach: ""}, {self.to_beach: str(BEACH_ROUTE)})
        self.to_beach.refresh_from_db()
        self.assertIsNone(self.to_beach.route)

    def test_an_untouched_row_does_not_undo_what_someone_else_assigned(self):
        # The page was loaded without a route; meanwhile someone assigned one
        self.to_beach.route = self.beach_route
        self.to_beach.save()
        self._post({self.to_beach: ""}, {self.to_beach: ""})
        self.to_beach.refresh_from_db()
        self.assertEqual(self.to_beach.route, self.beach_route)

    def test_wrong_values_save_nothing(self):
        other = self._address_change(self.beach, days=20)
        for wrong in ("50,5", "999"):
            with self.subTest(wrong=wrong):
                response = self._post({self.to_beach: str(BEACH_ROUTE), other: wrong}, {self.to_beach: "", other: ""})
                self.assertEqual(response.status_code, 200)
                self.to_beach.refresh_from_db()
                self.assertIsNone(self.to_beach.route)
                # What was typed is still there
                tasks = {task.pk: task for task in response.context["tasks"]}
                self.assertEqual(tasks[other.pk].form_route, wrong)

    def test_a_change_that_already_ran_is_not_saved(self):
        self.to_beach.execute()
        response = self._post({self.to_beach: str(BEACH_ROUTE)}, {self.to_beach: ""})
        self.assertEqual(response.status_code, 200)
        self.to_beach.refresh_from_db()
        self.assertIsNone(self.to_beach.route)

    # The way back

    def test_the_way_back_goes_back_to_the_route_each_product_had_there(self):
        back_home = self._way_back()
        back_home.execute()
        self.sp.refresh_from_db()
        self.assertEqual((self.sp.address, self.sp.route, self.sp.order), (self.home, self.home_route, None))

    def test_the_way_back_is_routed_before_the_way_there_runs(self):
        # The products are still at home, with their route
        back_home = self._address_change(self.home, days=90)
        self.assertEqual([task.pk for task in unrouted_address_changes()], [self.to_beach.pk])
        tasks = self.client.get(self.url).context["tasks"]
        self.assertEqual([task.pk for task in tasks], [self.to_beach.pk])
        response = self.client.get(self.url, {"show": "all"})
        tasks = {task.pk: task for task in response.context["tasks"]}
        self.assertEqual(tasks[back_home.pk].back_routes, {self.sp.pk: self.home_route})

    def test_the_way_back_is_routed_once_at_the_beach(self):
        self._way_back()
        self.assertEqual(unrouted_address_changes(), [])
        self.assertEqual(list(self.client.get(self.url).context["tasks"]), [])

    def test_a_route_typed_wins_over_the_previous_one(self):
        back_home = self._way_back()
        back_home.route = self.beach_route
        back_home.save()
        back_home.execute()
        self.sp.refresh_from_db()
        self.assertEqual(self.sp.route, self.beach_route)

    def test_a_previous_special_route_is_not_given_back(self):
        self.sp.route = self.special_route
        self.sp.save()
        back_home = self._way_back()
        back_home.execute()
        self.sp.refresh_from_db()
        self.assertIsNone(self.sp.route)

    def test_route_changes_without_address_match_by_its_text(self):
        # Logged before RouteChange.address existed
        back_home = self._way_back()
        RouteChange.objects.filter(contact=self.contact).update(address=None)
        back_home.execute()
        self.sp.refresh_from_db()
        self.assertEqual(self.sp.route, self.home_route)

    def test_a_new_address_has_no_previous_route(self):
        elsewhere = AddressFactory(contact=self.contact, address_1="Otra 789")
        move = self._address_change(elsewhere, days=20)
        self.to_beach.route = self.beach_route
        self.to_beach.save()
        self.to_beach.execute()
        move.execute()
        self.sp.refresh_from_db()
        self.assertIsNone(self.sp.route)

    # Special routes

    def test_a_special_route_creates_an_address_change_with_error_issue(self):
        response = self._post({self.to_beach: str(SPECIAL_ROUTE)}, {self.to_beach: ""})
        self.assertEqual(response.status_code, 302)
        self.to_beach.refresh_from_db()
        self.assertEqual(self.to_beach.route, self.special_route)
        issue = self.to_beach.issue
        self.assertEqual(
            (issue.sub_category, issue.category, issue.address), (self.address_change_error, "S", self.beach)
        )
        self.assertIn(self.to_beach.execution_date.strftime("%d/%m/%Y"), issue.notes)
        # Not a "not delivered" one: the contact does not receive at that address yet
        self.assertFalse(Issue.objects.filter(sub_category=self.not_delivered).exists())

    def test_the_reason_is_optional_and_goes_after_the_description(self):
        self._post({self.to_beach: str(SPECIAL_ROUTE)}, {self.to_beach: ""}, {self.to_beach: "Balneario sin reparto"})
        self.to_beach.refresh_from_db()
        self.assertTrue(self.to_beach.issue.notes.endswith("\nBalneario sin reparto"))

    def test_a_change_with_an_open_issue_does_not_get_another(self):
        self._post({self.to_beach: str(SPECIAL_ROUTE)}, {self.to_beach: ""})
        self._post({self.to_beach: ""}, {self.to_beach: str(SPECIAL_ROUTE)})
        self._post({self.to_beach: str(SPECIAL_ROUTE)}, {self.to_beach: ""})
        self.assertEqual(Issue.objects.filter(contact=self.contact).count(), 1)

    def test_without_the_subcategory_nothing_is_saved(self):
        other = self._address_change(self.beach, days=20)
        self.address_change_error.delete()
        response = self._post(
            {self.to_beach: str(SPECIAL_ROUTE), other: str(BEACH_ROUTE)}, {self.to_beach: "", other: ""}
        )
        self.assertEqual(response.status_code, 200)
        other.refresh_from_db()
        self.assertIsNone(other.route)
        self.assertFalse(Issue.objects.exists())

    def test_running_turns_the_open_issue_into_not_delivered(self):
        self._post({self.to_beach: str(SPECIAL_ROUTE)}, {self.to_beach: ""})
        self.to_beach.refresh_from_db()
        self.to_beach.execute()
        issue = Issue.objects.get(pk=self.to_beach.issue_id)
        self.assertEqual(issue.sub_category, self.not_delivered)
        self.sp.refresh_from_db()
        self.assertEqual(self.sp.route, self.special_route)

    def test_a_resolved_issue_stays_as_it_is(self):
        self._post({self.to_beach: str(SPECIAL_ROUTE)}, {self.to_beach: ""})
        self.to_beach.refresh_from_db()
        Issue.objects.filter(pk=self.to_beach.issue_id).update(status=self.resolved)
        self.to_beach.execute()
        self.assertEqual(Issue.objects.get(pk=self.to_beach.issue_id).sub_category, self.address_change_error)

    def test_the_issue_stays_if_the_route_is_no_longer_special(self):
        self._post({self.to_beach: str(SPECIAL_ROUTE)}, {self.to_beach: ""})
        self._post({self.to_beach: str(BEACH_ROUTE)}, {self.to_beach: str(SPECIAL_ROUTE)})
        self.to_beach.refresh_from_db()
        self.to_beach.execute()
        self.assertEqual(Issue.objects.get(pk=self.to_beach.issue_id).sub_category, self.address_change_error)

    def test_merging_addresses_keeps_the_previous_route(self):
        back_home = self._way_back()
        copy = AddressFactory(contact=self.contact, address_1="Casa 123 (copia)")
        RouteChange.objects.filter(contact=self.contact).update(address=copy)
        back_home.address = copy
        back_home.save()
        self.assertEqual(self.home.merge_other_address_into_this(copy), [])
        back_home.refresh_from_db()
        back_home.execute()
        self.sp.refresh_from_db()
        self.assertEqual((self.sp.address, self.sp.route), (self.home, self.home_route))
