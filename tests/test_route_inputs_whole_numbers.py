"""
Tests for route and order inputs that are not whole numbers (CRM-2).

The route and order fields of assign_routes, change_route, order_route and change_subscription_routes only accept
digits. The browser blocks anything else, but a comma, a dot or a minus sign that reaches the server must show an error
for that row instead of a 500, and leave the row as it was.
"""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from core.models import SubscriptionProduct
from logistics.models import Route
from tests.factories.core_factories import AddressFactory, ContactFactory, ProductFactory, SubscriptionFactory

BAD_VALUES = ["50,5", "50.5", "-3", "5e1"]


class RouteInputsWholeNumbersTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username="logistica", password="secret", email="l@example.com")
        cls.product = ProductFactory(
            name="Diario lunes", slug="crm2-lunes", type="S", weekday=1, offerable=True, digital=False, active=True
        )
        cls.route = Route.objects.create(number=902, active=True)
        Route.objects.create(number=50, active=True)

    def setUp(self):
        self.client.force_login(self.user)
        contact = ContactFactory()
        self.subscription = SubscriptionFactory(
            contact=contact, active=True, start_date=date.today() - timedelta(days=10), end_date=None, payment_type="O"
        )
        self.sp = SubscriptionProduct.objects.create(
            subscription=self.subscription,
            product=self.product,
            address=AddressFactory(contact=contact),
            copies=1,
            route=self.route,
            order=7,
        )

    def _errors(self, response):
        return [str(m) for m in get_messages(response.wsgi_request) if m.level_tag == "error"]

    def test_change_route(self):
        for value in BAD_VALUES:
            with self.subTest(value=value):
                response = self.client.post(reverse("change_route", args=[self.route.pk]), {f"sp-{self.sp.pk}": value})
                self.assertEqual(response.status_code, 302)
                self.assertTrue(any(value in error for error in self._errors(response)))
                self.sp.refresh_from_db()
                self.assertEqual(self.sp.route, self.route)

    def test_order_route(self):
        for value in BAD_VALUES:
            with self.subTest(value=value):
                response = self.client.post(
                    reverse("order_route", args=[self.route.pk]), {f"sp-order-{self.sp.pk}": value}
                )
                self.assertEqual(response.status_code, 302)
                self.assertTrue(any(value in error for error in self._errors(response)))
                self.sp.refresh_from_db()
                self.assertEqual(self.sp.order, 7)

    def test_order_route_keeps_text_instructions(self):
        # Instructions are text: the field used to be type="number", which emptied them in the browser
        self.sp.special_instructions = "Dejar en el buzón"
        self.sp.save()
        response = self.client.get(reverse("order_route", args=[self.route.pk]))
        content = response.content.decode()
        self.assertRegex(content, r'type="text"\s+name="instructions-')
        self.assertNotRegex(content, r'type="number"\s+name="instructions-')
        self.assertIn('value="Dejar en el buzón"', content)

    def test_change_subscription_routes(self):
        for value in BAD_VALUES:
            with self.subTest(value=value):
                response = self.client.post(
                    reverse("change_subscription_routes", args=[self.subscription.pk]), {f"sp-{self.sp.pk}": value}
                )
                self.assertEqual(response.status_code, 302)
                self.assertTrue(any(value in error for error in self._errors(response)))
                self.sp.refresh_from_db()
                self.assertEqual(self.sp.route, self.route)

    def test_assign_routes(self):
        self.sp.route = None
        self.sp.save()
        for value in BAD_VALUES:
            with self.subTest(value=value):
                response = self.client.post(reverse("assign_routes"), {f"sp-{self.sp.pk}": value})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(any(value in error for error in self._errors(response)))
                self.sp.refresh_from_db()
                self.assertIsNone(self.sp.route)

    def test_inputs_only_take_digits(self):
        response = self.client.get(reverse("change_route", args=[self.route.pk]))
        self.assertContains(response, "js/digits_only.js")
        self.assertContains(response, 'class="form-control digits-only"')
