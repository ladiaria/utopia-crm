"""
Which products need an address (it/utopia-crm-ladiaria#224): only the ones delivered on paper. A digital product goes
to the contact's email address, and a one-shot product (a course, for instance) is not delivered at all.

Products are built by hand because this repository ships no product fixtures.
"""

from django.test import TestCase, override_settings

from core.choices import PRODUCT_EDITION_FREQUENCY_ONE_SHOT
from core.models import Address, Product
from tests.factory import create_contact, create_subscription


class TestProductNeedsAddress(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.paper = Product.objects.create(name="Paper", slug="paper", type="S", edition_frequency=1)
        cls.no_frequency = Product.objects.create(name="No frequency", slug="no-frequency", type="S")
        cls.digital = Product.objects.create(name="Online", slug="online", type="S", digital=True)
        cls.course = Product.objects.create(
            name="Course", slug="course", type="S", edition_frequency=PRODUCT_EDITION_FREQUENCY_ONE_SHOT
        )

    def test_the_property(self):
        self.assertTrue(self.paper.needs_address)
        self.assertTrue(self.no_frequency.needs_address)
        self.assertFalse(self.digital.needs_address)
        self.assertFalse(self.course.needs_address)

    def test_the_queryset_agrees_with_the_property(self):
        products = [self.paper, self.no_frequency, self.digital, self.course]
        in_queryset = set(Product.objects.needs_address().filter(pk__in=[p.pk for p in products]))
        self.assertEqual(in_queryset, {p for p in products if p.needs_address})


@override_settings(WEB_UPDATE_USER_ENABLED=False)
class TestBillingDataOfAProductNotDelivered(TestCase):
    """The invoice of a subscription whose first product is not delivered on paper goes to the contact's email."""

    def setUp(self):
        self.contact = create_contact("Billing", "099111666", email="billing@example.com")
        self.address = Address.objects.create(contact=self.contact, address_1="Street 1")

    def billing_address(self, **product_fields):
        product = Product.objects.create(type="S", billing_priority=1, **product_fields)
        subscription = create_subscription(self.contact)
        subscription.add_product(product, self.address)
        return subscription.get_billing_data_by_priority()["address"]

    def test_one_shot_goes_to_the_email(self):
        address = self.billing_address(
            name="Course", slug="course", edition_frequency=PRODUCT_EDITION_FREQUENCY_ONE_SHOT
        )
        self.assertEqual(address, self.contact.email)

    def test_paper_goes_to_its_address(self):
        self.assertEqual(self.billing_address(name="Paper", slug="paper", edition_frequency=1), "Street 1")
