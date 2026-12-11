"""
Tests for the contact detail's «Scheduled tasks» tab (CRM-4): each pause is one row with its start and end, the
address changes say where and with which route, and what is still to run comes first.

Only presentation: how the tasks run is not touched. The products and routes are built by hand: the base repo ships no
catalogue fixture.
"""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from core.models import SubscriptionProduct
from logistics.models import Route
from support.models import ScheduledTask, ScheduledTaskProduct
from support.services.scheduled_task_rows import DONE, ONGOING, PENDING, scheduled_task_rows
from tests.factories.core_factories import AddressFactory, ContactFactory, ProductFactory, SubscriptionFactory

TODAY = date.today()


class ScheduledTaskRowsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username="crm4", password="secret", email="crm4@example.com")
        cls.monday = ProductFactory(
            name="Diario lunes", slug="crm4-lunes", type="S", weekday=1, offerable=True, digital=False, active=True
        )
        cls.tuesday = ProductFactory(
            name="Diario martes", slug="crm4-martes", type="S", weekday=2, offerable=True, digital=False, active=True
        )
        cls.route = Route.objects.create(number=904, active=True)

    def setUp(self):
        self.contact = ContactFactory()
        self.home = AddressFactory(contact=self.contact, address_1="Casa 123")
        self.beach = AddressFactory(contact=self.contact, address_1="Playa 456")
        # A normal one: the factory picks the type at random, and an affiliate without a parent breaks the detail
        self.subscription = SubscriptionFactory(
            contact=self.contact, type="N", active=True, start_date=TODAY - timedelta(days=30), payment_type="O"
        )
        self.sp_monday = SubscriptionProduct.objects.create(
            subscription=self.subscription, product=self.monday, address=self.home, copies=1
        )
        self.sp_tuesday = SubscriptionProduct.objects.create(
            subscription=self.subscription, product=self.tuesday, address=self.home, copies=1
        )

    def task(self, category, days, completed=False, ends=None, **kwargs):
        return ScheduledTask.objects.create(
            contact=self.contact,
            category=category,
            execution_date=TODAY + timedelta(days=days),
            completed=completed,
            ends=ends,
            **kwargs,
        )

    def total_pause(self, start_days, end_days, start_done=False, end_done=False):
        start = self.task("PD", start_days, start_done, subscription=self.subscription)
        end = self.task("PA", end_days, end_done, ends=start, subscription=self.subscription)
        return start, end

    def partial_pause(self, start_days, end_days, products):
        start = self.task("PS", start_days)
        end = self.task("PE", end_days, ends=start)
        for sp in products:
            start.subscription_products.add(sp)
            end.subscription_products.add(sp)
        return start, end

    def test_a_pause_is_one_row_with_its_start_and_end(self):
        start, end = self.total_pause(5, 15)
        [row] = scheduled_task_rows(self.contact)
        self.assertEqual((row.kind, row.pause_type, row.start, row.end), ("pause", "total", start, end))
        self.assertEqual(row.subscription, self.subscription)
        self.assertEqual(row.product_names, ["Diario lunes", "Diario martes"])

    def test_a_partial_pause_shows_the_products_it_stops(self):
        self.partial_pause(5, 15, [self.sp_tuesday])
        [row] = scheduled_task_rows(self.contact)
        self.assertEqual(row.pause_type, "partial")
        self.assertEqual(row.product_names, ["Diario martes"])

    def test_the_status_of_a_pause_follows_its_two_halves(self):
        self.total_pause(5, 15)
        self.total_pause(-5, 5, start_done=True)
        self.total_pause(-15, -5, start_done=True, end_done=True)
        statuses = {row.start.execution_date: row.status for row in scheduled_task_rows(self.contact)}
        self.assertEqual(
            statuses,
            {
                TODAY + timedelta(days=5): PENDING,
                TODAY - timedelta(days=5): ONGOING,
                TODAY - timedelta(days=15): DONE,
            },
        )

    def test_a_start_without_its_end_is_flagged(self):
        start, end = self.total_pause(-5, 5, start_done=True)
        end.delete()
        [row] = scheduled_task_rows(self.contact)
        self.assertEqual((row.start, row.end, row.status), (start, None, ONGOING))
        self.assertTrue(row.missing_end)
        self.assertFalse(row.missing_start)

    def test_an_end_without_its_start_is_its_own_row(self):
        start, end = self.partial_pause(5, 15, [self.sp_monday])
        # As the ones left before CRM-20, when deleting the start set the end's `ends` to null
        end.ends = None
        end.save()
        start.delete()
        [row] = scheduled_task_rows(self.contact)
        self.assertEqual((row.start, row.end, row.pause_type, row.status), (None, end, "partial", PENDING))
        self.assertTrue(row.missing_start)
        self.assertEqual(row.date, end.execution_date)

    def test_an_address_change_shows_its_products_and_routes(self):
        change = self.task("AC", 3, address=self.beach)
        ScheduledTaskProduct.objects.create(scheduledtask=change, subscriptionproduct=self.sp_monday, route=self.route)
        ScheduledTaskProduct.objects.create(scheduledtask=change, subscriptionproduct=self.sp_tuesday)
        [row] = scheduled_task_rows(self.contact)
        self.assertEqual((row.kind, row.task, row.status), ("address_change", change, PENDING))
        self.assertEqual(row.products_by_route, [(self.route, ["Diario lunes"]), (None, ["Diario martes"])])

    def test_ongoing_first_then_pending_soonest_first_then_done_latest_first(self):
        old_change = self.task("AC", -30, completed=True, address=self.beach)
        recent_change = self.task("AC", -2, completed=True, address=self.home)
        later_change = self.task("AC", 20, address=self.beach)
        soon_pause, _ = self.total_pause(4, 10)
        ongoing_pause, _ = self.total_pause(-1, 3, start_done=True)
        order = [row.task or row.start for row in scheduled_task_rows(self.contact)]
        self.assertEqual(order, [ongoing_pause, soon_pause, later_change, recent_change, old_change])

    def queries_to_render(self):
        """The queries to build the rows and read everything the tab shows of them."""
        with CaptureQueriesContext(connection) as queries:
            for row in scheduled_task_rows(self.contact):
                str(row.task.address) if row.task else None
                [(str(route), names) for route, names in row.products_by_route]
                row.product_names
        return len(queries)

    def test_the_queries_do_not_grow_with_the_tasks(self):
        def add_one_of_each():
            change = self.task("AC", 3, address=self.beach)
            ScheduledTaskProduct.objects.create(
                scheduledtask=change, subscriptionproduct=self.sp_monday, route=self.route
            )
            self.total_pause(5, 15)
            self.partial_pause(5, 15, [self.sp_tuesday])

        add_one_of_each()
        few = self.queries_to_render()
        add_one_of_each()
        add_one_of_each()
        self.assertEqual(self.queries_to_render(), few)

    def test_the_tab_shows_the_pause_as_one_row(self):
        self.total_pause(5, 15)
        self.client.force_login(self.user)
        content = self.client.get(reverse("contact_detail", args=[self.contact.pk])).content.decode()
        tab = content.split('id="tasks"', 1)[1]
        self.assertEqual(tab.count("Total pause"), 1)
        self.assertIn("Stops receiving on", tab)
        self.assertIn((TODAY + timedelta(days=15)).strftime("%d/%m/%Y"), tab)
        self.assertNotIn("No end scheduled", tab)
        # The tab's badge counts rows: the pause once, not its two tasks
        tab_link = content.split('href="#tasks"', 1)[1].split("</a>", 1)[0]
        self.assertIn(">1</div>", tab_link)
