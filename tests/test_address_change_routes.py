"""
Tests for routing address changes in advance (CRM-3).

Each paper product of an address change that has not run yet can get a route (ScheduledTaskProduct.route) in
Logistics > Route address changes: the products of one change can go to different routes. When it runs, each product
gets the new address with its route and an empty order. A product without a route goes back to the route it had at that
address (the way back from the beach house), or is left without one. The screen shows the start date and the date of
the next change of the same products.

A special route creates an "address change with error" issue, one per change, with an optional reason. If it is still
open when the change runs, it becomes "not delivered"; a resolved one stays as it is.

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
from support.models import Issue, IssueStatus, IssueSubcategory, ScheduledTask, ScheduledTaskProduct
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
        cls.paper_2 = ProductFactory(
            name="Diario martes", slug="crm3-martes", type="S", weekday=2, offerable=True, digital=False, active=True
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
            contact=self.contact, category="AC", execution_date=date.today() + timedelta(days=days), address=address
        )
        task.subscription_products.add(*(products or [self.sp]))
        if route:
            self._route(task, route)
        return task

    def _route(self, task, route, sp=None):
        """Routes a product of the change (self.sp unless told otherwise), as the screen does."""
        ScheduledTaskProduct.objects.filter(scheduledtask=task, subscriptionproduct=sp or self.sp).update(route=route)

    def _task_route(self, task, sp=None):
        return ScheduledTaskProduct.objects.get(scheduledtask=task, subscriptionproduct=sp or self.sp).route

    def _key(self, key):
        """A task alone stands for its row of self.sp; (task, product) for any other."""
        task, sp = key if isinstance(key, tuple) else (key, self.sp)
        return f"{task.pk}-{sp.pk}"

    def _post(self, values, original=None, reasons=None):
        data = {f"route-{self._key(key)}": value for key, value in values.items()}
        data.update({f"original-{self._key(key)}": value for key, value in (original or {}).items()})
        data.update({f"reason-{task.pk}": value for task, value in (reasons or {}).items()})
        return self.client.post(self.url, data)

    def _second_paper_product(self):
        """Another paper product of the same subscription, at home in its own route, moving to the beach too."""
        sp_2 = SubscriptionProduct.objects.create(
            subscription=self.sp.subscription, product=self.paper_2, address=self.home, route=self.beach_route, copies=1
        )
        self.to_beach.subscription_products.add(sp_2)
        return sp_2

    def _way_back(self):
        """Goes to the beach with the beach route and returns the pending way back home, without a route."""
        back_home = self._address_change(self.home, days=90)
        self._route(self.to_beach, self.beach_route)
        self.to_beach.execute()
        return back_home

    # Running the change

    def test_a_change_with_a_route_leaves_the_products_with_it_and_no_order(self):
        self._route(self.to_beach, self.beach_route)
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
        self.assertEqual(self._task_route(self.to_beach), self.beach_route)

    def test_emptying_the_route_removes_it(self):
        self._route(self.to_beach, self.beach_route)
        self._post({self.to_beach: ""}, {self.to_beach: str(BEACH_ROUTE)})
        self.assertIsNone(self._task_route(self.to_beach))

    def test_an_untouched_row_does_not_undo_what_someone_else_assigned(self):
        # The page was loaded without a route; meanwhile someone assigned one
        self._route(self.to_beach, self.beach_route)
        self._post({self.to_beach: ""}, {self.to_beach: ""})
        self.assertEqual(self._task_route(self.to_beach), self.beach_route)

    def test_wrong_values_save_nothing(self):
        other = self._address_change(self.beach, days=20)
        for wrong in ("50,5", "999"):
            with self.subTest(wrong=wrong):
                response = self._post({self.to_beach: str(BEACH_ROUTE), other: wrong}, {self.to_beach: "", other: ""})
                self.assertEqual(response.status_code, 200)
                self.assertIsNone(self._task_route(self.to_beach))
                # What was typed is still there
                tasks = {task.pk: task for task in response.context["tasks"]}
                self.assertEqual(tasks[other.pk].paper_products[0].form_route, wrong)

    def test_a_change_that_already_ran_is_not_saved(self):
        self.to_beach.execute()
        response = self._post({self.to_beach: str(BEACH_ROUTE)}, {self.to_beach: ""})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self._task_route(self.to_beach))

    def test_a_digital_product_is_not_routed_here(self):
        self.to_beach.subscription_products.add(self.digital_sp)
        row = (self.to_beach, self.digital_sp)
        response = self._post({row: str(BEACH_ROUTE)}, {row: ""})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self._task_route(self.to_beach, sp=self.digital_sp))

    # Products of one change on different routes

    def test_the_products_of_a_change_can_go_to_different_routes(self):
        sp_2 = self._second_paper_product()
        response = self._post(
            {self.to_beach: str(BEACH_ROUTE), (self.to_beach, sp_2): str(HOME_ROUTE)},
            {self.to_beach: "", (self.to_beach, sp_2): ""},
        )
        self.assertEqual(response.status_code, 302)
        self.to_beach.execute()
        self.sp.refresh_from_db()
        sp_2.refresh_from_db()
        self.assertEqual((self.sp.route, sp_2.route), (self.beach_route, self.home_route))
        self.assertEqual((self.sp.address, sp_2.address), (self.beach, self.beach))

    def test_the_list_shows_one_row_per_paper_product(self):
        sp_2 = self._second_paper_product()
        response = self.client.get(self.url)
        self.assertEqual(response.context["tasks"][0].paper_products, [self.sp, sp_2])
        self.assertContains(response, f'name="route-{self.to_beach.pk}-{sp_2.pk}"')
        self.assertNotContains(response, f'name="route-{self.to_beach.pk}-{self.digital_sp.pk}"')

    def test_a_change_with_a_product_without_route_is_not_routed(self):
        self._second_paper_product()
        self._route(self.to_beach, self.beach_route)
        self.assertEqual([task.pk for task in unrouted_address_changes()], [self.to_beach.pk])

    def test_a_product_without_route_goes_back_while_the_other_keeps_the_one_typed(self):
        sp_2 = self._second_paper_product()
        back_home = self._way_back()
        back_home.subscription_products.add(sp_2)
        self._route(back_home, self.special_route, sp=sp_2)
        back_home.execute()
        self.sp.refresh_from_db()
        sp_2.refresh_from_db()
        self.assertEqual((self.sp.route, sp_2.route), (self.home_route, self.special_route))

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
        self.assertEqual(tasks[back_home.pk].paper_products[0].back_route, self.home_route)

    def test_the_way_back_is_routed_once_at_the_beach(self):
        self._way_back()
        self.assertEqual(unrouted_address_changes(), [])
        self.assertEqual(list(self.client.get(self.url).context["tasks"]), [])

    def test_a_route_typed_wins_over_the_previous_one(self):
        back_home = self._way_back()
        self._route(back_home, self.beach_route)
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
        self._route(self.to_beach, self.beach_route)
        self.to_beach.execute()
        move.execute()
        self.sp.refresh_from_db()
        self.assertIsNone(self.sp.route)

    # Special routes

    def test_a_special_route_creates_an_address_change_with_error_issue(self):
        response = self._post({self.to_beach: str(SPECIAL_ROUTE)}, {self.to_beach: ""})
        self.assertEqual(response.status_code, 302)
        self.to_beach.refresh_from_db()
        self.assertEqual(self._task_route(self.to_beach), self.special_route)
        issue = self.to_beach.issue
        self.assertEqual(
            (issue.sub_category, issue.category, issue.address), (self.address_change_error, "S", self.beach)
        )
        self.assertIn(self.to_beach.execution_date.strftime("%d/%m/%Y"), issue.notes)
        # Not a "not delivered" one: the contact does not receive at that address yet
        self.assertFalse(Issue.objects.filter(sub_category=self.not_delivered).exists())

    def test_one_issue_per_change_for_all_its_special_routes(self):
        sp_2 = self._second_paper_product()
        self._post(
            {self.to_beach: str(SPECIAL_ROUTE), (self.to_beach, sp_2): str(SPECIAL_ROUTE)},
            {self.to_beach: "", (self.to_beach, sp_2): ""},
        )
        self.assertEqual(Issue.objects.filter(contact=self.contact).count(), 1)
        self.to_beach.refresh_from_db()
        self.assertIn(f"Diario martes {SPECIAL_ROUTE}", self.to_beach.issue.notes)

    def test_a_special_route_on_one_product_turns_the_issue_into_not_delivered(self):
        sp_2 = self._second_paper_product()
        self._post(
            {self.to_beach: str(BEACH_ROUTE), (self.to_beach, sp_2): str(SPECIAL_ROUTE)},
            {self.to_beach: "", (self.to_beach, sp_2): ""},
        )
        self.to_beach.refresh_from_db()
        self.to_beach.execute()
        self.assertEqual(Issue.objects.get(pk=self.to_beach.issue_id).sub_category, self.not_delivered)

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
        self.assertIsNone(self._task_route(other))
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
