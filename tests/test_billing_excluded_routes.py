"""
Products in a route of EXCLUDE_ROUTES_FROM_BILLING_LIST are not delivered, so they are not billed (CRM-10 in la
diaria's tracker). The rest of the subscription is: a digital product next to a paper one in an excluded route is
billed on its own. A subscription with all its products in excluded routes is not billed at all.

Products are built by hand because this repository ships no product fixtures, and the prices are chosen to make the
assertions readable.
"""

from datetime import date

from django.test import TestCase, override_settings

from core.models import Product
from tests.factory import create_address, create_contact, create_product, create_route, create_subscription


@override_settings(WEB_UPDATE_USER_ENABLED=False, REQUIRE_ROUTE_FOR_BILLING=True, EXCLUDE_ROUTES_FROM_BILLING_LIST=[51])
class TestBillingWithExcludedRoutes(TestCase):
    def setUp(self):
        self.normal_route = create_route(number=1, name="Route 1")
        self.excluded_route = create_route(number=51, name="Wrong address")
        self.digital_route = create_route(number=56, name="Digital")
        create_product(name="Paper", price=500, type="S", billing_priority=1)
        create_product(name="Online", price=300, type="S", billing_priority=2)
        self.paper = Product.objects.get(slug="paper")
        self.digital = Product.objects.get(slug="online")
        self.digital.digital = True
        self.digital.save()
        self.contact = create_contact("Billing", "099111777", email="billing@example.com")
        self.address = create_address("Street 1", self.contact, address_type="physical")
        self.subscription = create_subscription(self.contact)

    def add(self, product, route):
        self.subscription.add_product(product=product, address=self.address, route=route)

    def test_only_the_digital_part_is_billed(self):
        self.add(self.paper, self.excluded_route)
        self.add(self.digital, self.digital_route)
        next_billing = self.subscription.next_billing

        invoice = self.subscription.bill(date.today(), 10)

        self.assertEqual(invoice.amount, 300)
        self.assertEqual(list(invoice.invoiceitem_set.values_list("product", flat=True)), [self.digital.id])
        self.assertEqual(invoice.route, 56)
        self.subscription.refresh_from_db()
        self.assertGreater(self.subscription.next_billing, next_billing)

    def test_all_products_in_excluded_routes_is_not_billed(self):
        self.add(self.paper, self.excluded_route)
        next_billing = self.subscription.next_billing

        with self.assertRaisesMessage(Exception, "can't be billed since it's on route 51"):
            self.subscription.bill(date.today(), 10)

        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.next_billing, next_billing)

    def test_out_of_excluded_routes_everything_is_billed(self):
        self.add(self.paper, self.normal_route)
        self.add(self.digital, self.digital_route)

        invoice = self.subscription.bill(date.today(), 10)

        self.assertEqual(invoice.amount, 800)

    def test_a_discount_on_the_excluded_product_is_left_out(self):
        discount = Product.objects.create(name="Paper discount", slug="paper-discount", type="D", price=100)
        discount.target_product = self.paper
        discount.save()
        self.add(self.paper, self.excluded_route)
        self.add(self.digital, self.digital_route)
        self.subscription.add_product(product=discount)

        invoice = self.subscription.bill(date.today(), 10)

        self.assertEqual(invoice.amount, 300)

    @override_settings(REQUIRE_ROUTE_FOR_BILLING=False)
    def test_without_require_route_routes_are_not_checked(self):
        self.add(self.paper, self.excluded_route)
        self.add(self.digital, self.digital_route)

        invoice = self.subscription.bill(date.today(), 10)

        self.assertEqual(invoice.amount, 800)
