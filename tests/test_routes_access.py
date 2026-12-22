"""
Who can do what on the routes pages (CRM-26 in la diaria's tracker).

- Logistics (and Admins) print, order and reroute routes. Everyone else only sees the list of each route, without the
  print button, and cannot open the order or reroute screens.
- In the special routes alert, community managers ("Administradores GDC") see "List" instead of "Reroute", and the
  reroute screen read-only: no message, instructions or route inputs, a link to schedule an address change, and no
  saving.
- Rerouting saves the label message and the special instructions of a row even when its route does not change: before,
  they were only saved together with a new route, and the edit was silently lost.
"""

from datetime import date, timedelta

from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from django.urls import reverse

from core.groups import sync_groups
from core.models import SubscriptionProduct
from logistics.models import Route
from tests.factories.core_factories import AddressFactory, ContactFactory, ProductFactory, SubscriptionFactory

ROUTE = 903
OTHER_ROUTE = 904
EXCLUDED_ROUTE = 953


def user_in(username, *groups):
    user = User.objects.create_user(username, f"{username}@example.com", "x", is_staff=True)
    user.groups.set(Group.objects.filter(name__in=groups))
    return user


@override_settings(WEB_UPDATE_USER_ENABLED=False, EXCLUDE_ROUTES_FROM_BILLING_LIST=[EXCLUDED_ROUTE])
class RoutesAccessTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        sync_groups(app_labels=["core"])
        cls.logistics = user_in("logistica", "Logistics")
        cls.admin = user_in("admin", "Admins")
        cls.gdc_manager = user_in("gdc_admin", "Administradores GDC", "Support")
        cls.support = user_in("soporte", "Support")
        cls.product = ProductFactory(
            name="Diario lunes", slug="crm26-lunes", type="S", weekday=1, offerable=True, digital=False, active=True
        )
        cls.route = Route.objects.create(number=ROUTE, name="Centro", active=True)
        cls.other_route = Route.objects.create(number=OTHER_ROUTE, name="Cordón", active=True)
        cls.excluded = Route.objects.create(number=EXCLUDED_ROUTE, name="Mal dirección", active=True)

    def _sp(self, route, **kwargs):
        contact = ContactFactory()
        subscription = SubscriptionFactory(
            contact=contact, active=True, start_date=date.today() - timedelta(days=10), end_date=None, payment_type="O"
        )
        return SubscriptionProduct.objects.create(
            subscription=subscription,
            product=self.product,
            address=AddressFactory(contact=contact),
            copies=1,
            route=route,
            **kwargs,
        )

    def _reroute_url(self, route):
        return reverse("change_route", args=[route.number])

    # Saving the reroute screen

    def test_message_and_instructions_saved_without_changing_route(self):
        sp = self._sp(self.route, order=4)
        self.client.force_login(self.logistics)

        self.client.post(
            self._reroute_url(self.route),
            {f"sp-{sp.pk}": str(ROUTE), f"message-{sp.pk}": "Dejar bajo puerta", f"instructions-{sp.pk}": "Timbre 2"},
        )

        sp.refresh_from_db()
        self.assertEqual(sp.label_message, "Dejar bajo puerta")
        self.assertEqual(sp.special_instructions, "Timbre 2")
        self.assertEqual(sp.route, self.route)
        self.assertEqual(sp.order, 4, "a row whose route did not change keeps its order")

    def test_message_cleared(self):
        sp = self._sp(self.route, label_message="Viejo", special_instructions="Viejas")
        self.client.force_login(self.logistics)

        self.client.post(
            self._reroute_url(self.route),
            {f"sp-{sp.pk}": str(ROUTE), f"message-{sp.pk}": "", f"instructions-{sp.pk}": ""},
        )

        sp.refresh_from_db()
        self.assertIsNone(sp.label_message)
        self.assertIsNone(sp.special_instructions)

    def test_reroute_saves_route_message_and_clears_order(self):
        sp = self._sp(self.route, order=4)
        self.client.force_login(self.admin)

        self.client.post(
            self._reroute_url(self.route), {f"sp-{sp.pk}": str(OTHER_ROUTE), f"message-{sp.pk}": "Portería"}
        )

        sp.refresh_from_db()
        self.assertEqual(sp.route, self.other_route)
        self.assertIsNone(sp.order)
        self.assertEqual(sp.label_message, "Portería")

    def test_route_that_does_not_exist_saves_nothing_for_that_row(self):
        sp = self._sp(self.route)
        self.client.force_login(self.logistics)

        self.client.post(self._reroute_url(self.route), {f"sp-{sp.pk}": "999", f"message-{sp.pk}": "Nuevo"})

        sp.refresh_from_db()
        self.assertEqual(sp.route, self.route)
        self.assertIsNone(sp.label_message)

    def test_redirect_keeps_the_product_filter(self):
        sp = self._sp(self.route)
        self.client.force_login(self.logistics)
        url = f"{self._reroute_url(self.route)}?product_id={self.product.pk}"

        response = self.client.post(url, {f"sp-{sp.pk}": str(ROUTE)})

        self.assertRedirects(response, url, fetch_redirect_response=False)

    # Read-only reroute screen

    def test_gdc_manager_sees_the_route_read_only(self):
        sp = self._sp(self.excluded, label_message="Dejar bajo puerta", special_instructions="Timbre 2")
        self.client.force_login(self.gdc_manager)

        response = self.client.get(self._reroute_url(self.excluded))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, f'name="sp-{sp.pk}"')
        self.assertNotContains(response, f'name="message-{sp.pk}"')
        self.assertNotContains(response, '<input type="submit"')
        self.assertContains(response, "<td>Dejar bajo puerta</td>", html=False)
        self.assertContains(response, "<td>Timbre 2</td>", html=False)
        self.assertContains(response, reverse("contact_detail", args=[sp.subscription.contact.pk]))
        self.assertContains(response, reverse("new_scheduled_task_address_change", args=[sp.subscription.contact.pk]))

    def test_gdc_manager_cannot_save(self):
        sp = self._sp(self.excluded)
        self.client.force_login(self.gdc_manager)

        response = self.client.post(self._reroute_url(self.excluded), {f"sp-{sp.pk}": str(ROUTE)})

        self.assertEqual(response.status_code, 403)
        sp.refresh_from_db()
        self.assertEqual(sp.route, self.excluded)

    def test_logistics_sees_the_inputs(self):
        sp = self._sp(self.route)
        self.client.force_login(self.logistics)

        response = self.client.get(self._reroute_url(self.route))

        self.assertContains(response, f'name="sp-{sp.pk}"')
        self.assertContains(response, f'name="message-{sp.pk}"')

    def test_others_cannot_open_reroute_or_order(self):
        self.client.force_login(self.support)

        for url in (
            self._reroute_url(self.route),
            reverse("order_route", args=[ROUTE]),
            reverse("order_route_list"),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    # Routes page and route list

    def test_routes_page_for_logistics(self):
        self._sp(self.excluded)
        self.client.force_login(self.logistics)

        response = self.client.get(reverse("list_routes"))

        self.assertContains(response, reverse("order_route", args=[ROUTE]))
        self.assertContains(response, self._reroute_url(self.route))
        self.assertContains(response, reverse("print_routes_simple", args=[ROUTE]))
        self.assertContains(response, ">Reroute</a>")

    def test_routes_page_for_others_only_lists(self):
        self._sp(self.excluded)
        self.client.force_login(self.support)

        response = self.client.get(reverse("list_routes"))

        self.assertContains(response, reverse("print_routes_simple", args=[ROUTE]))
        self.assertNotContains(response, reverse("order_route", args=[ROUTE]))
        self.assertNotContains(response, self._reroute_url(self.excluded))
        self.assertNotContains(response, ">Print</a>")

    def test_routes_page_alert_for_gdc_manager_says_list(self):
        self._sp(self.excluded)
        self.client.force_login(self.gdc_manager)

        response = self.client.get(reverse("list_routes"))

        self.assertContains(response, f'href="{self._reroute_url(self.excluded)}" target="_blank">List</a>')
        self.assertNotContains(response, ">Reroute</a>")

    def test_route_list_without_print_button_for_others(self):
        self._sp(self.route)
        url = reverse("print_routes_simple", args=[ROUTE])

        self.client.force_login(self.support)
        self.assertNotContains(self.client.get(url), "window.print()")

        self.client.force_login(self.logistics)
        self.assertContains(self.client.get(url), "window.print()")
