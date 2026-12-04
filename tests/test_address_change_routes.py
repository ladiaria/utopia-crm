"""
Tests for routing address changes in advance (CRM-3).

An address change that has not run yet can get a route (ScheduledTask.route) in Logistics > Route address changes.
When it runs, its products get the new address with that route and an empty order; without a route they are left
without one, as before. The screen shows the start date and the date of the next change of the same products.

The products and routes are built by hand: the base repo ships no catalogue fixture.
"""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import SubscriptionProduct
from logistics.models import Route, RouteChange
from logistics.utils import pending_address_changes
from support.models import ScheduledTask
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

    def _post(self, values, original=None):
        data = {f"task-{task.pk}": value for task, value in values.items()}
        data.update({f"original-{task.pk}": value for task, value in (original or {}).items()})
        return self.client.post(self.url, data)

    # Running the change

    def test_a_change_with_a_route_leaves_the_products_with_it_and_no_order(self):
        self.to_beach.route = self.beach_route
        self.to_beach.save()
        self.to_beach.execute()
        self.sp.refresh_from_db()
        self.assertEqual((self.sp.address, self.sp.route, self.sp.order), (self.beach, self.beach_route, None))
        # The old route is still logged
        self.assertTrue(RouteChange.objects.filter(contact=self.contact, old_route=self.home_route).exists())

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
        for wrong in ("50,5", "999", str(SPECIAL_ROUTE)):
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
