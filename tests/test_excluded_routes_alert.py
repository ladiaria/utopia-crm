"""
The alert about products in routes excluded from billing (CRM-10 in la diaria's tracker): they are neither delivered
nor billed, so the sidebar shows how many active subscriptions have one, and the routes page shows how many products
are in each of those routes.

Products and routes are built by hand: the base repo ships no catalogue fixture.
"""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import SubscriptionProduct
from core.templatetags.core_tags import subscriptions_in_excluded_routes
from logistics.models import Route
from logistics.utils import excluded_routes_summary
from tests.factories.core_factories import AddressFactory, ContactFactory, ProductFactory, SubscriptionFactory

EXCLUDED_ROUTE = 951
OTHER_EXCLUDED_ROUTE = 952
NORMAL_ROUTE = 901


@override_settings(
    WEB_UPDATE_USER_ENABLED=False, EXCLUDE_ROUTES_FROM_BILLING_LIST=[EXCLUDED_ROUTE, OTHER_EXCLUDED_ROUTE]
)
class ExcludedRoutesAlertTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username="soporte", password="secret", email="s@example.com")
        cls.monday = ProductFactory(name="Diario lunes", slug="crm10-lunes", type="S", digital=False, active=True)
        cls.tuesday = ProductFactory(name="Diario martes", slug="crm10-martes", type="S", digital=False, active=True)
        cls.excluded = Route.objects.create(number=EXCLUDED_ROUTE, name="Mal dirección", active=True)
        cls.other_excluded = Route.objects.create(number=OTHER_EXCLUDED_ROUTE, name="Repetido", active=True)
        cls.normal = Route.objects.create(number=NORMAL_ROUTE, name="Centro", active=True)

    def _subscription(self, route, active=True):
        contact = ContactFactory()
        address = AddressFactory(contact=contact)
        subscription = SubscriptionFactory(
            contact=contact, active=active, start_date=date.today() - timedelta(days=10), end_date=None
        )
        for product in (self.monday, self.tuesday):
            SubscriptionProduct.objects.create(
                subscription=subscription, product=product, address=address, route=route, copies=1
            )
        return subscription

    def test_counts_active_subscriptions_in_excluded_routes(self):
        self._subscription(self.excluded)
        self._subscription(self.excluded)
        self._subscription(self.excluded, active=False)
        self._subscription(self.normal)

        self.assertEqual(subscriptions_in_excluded_routes(), 2)

    def test_summary_by_route(self):
        self._subscription(self.excluded)
        self._subscription(self.excluded, active=False)

        summary = {route.number: route.products_count for route in excluded_routes_summary()}

        self.assertEqual(summary, {EXCLUDED_ROUTE: 2, OTHER_EXCLUDED_ROUTE: 0})

    def test_sidebar_and_routes_page_show_the_alert(self):
        self._subscription(self.excluded)
        self.client.force_login(self.user)

        response = self.client.get(reverse("list_routes"))

        self.assertContains(response, 'class="badge badge-danger right"', count=2)
        self.assertContains(response, "callout-danger")
        self.assertContains(response, reverse("change_route", args=[EXCLUDED_ROUTE]))

    def test_no_alert_without_products_in_excluded_routes(self):
        self._subscription(self.normal)
        self.client.force_login(self.user)

        response = self.client.get(reverse("list_routes"))

        self.assertNotContains(response, 'class="badge badge-danger right"')
