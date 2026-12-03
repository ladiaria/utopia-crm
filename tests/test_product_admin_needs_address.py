"""
The product admin shows "Digital" and whether the product needs an address, with the reason
(it/utopia-crm-ladiaria#227). Before, "Digital" was not on the form, and Product.needs_address could only be known by
knowing the rule.

Products are built by hand because this repository ships no product fixtures.
"""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import translation

from core.choices import PRODUCT_EDITION_FREQUENCY_ONE_SHOT
from core.models import Product


class TestProductAdminNeedsAddress(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("product-admin", password="x")
        cls.paper = Product.objects.create(name="Paper", slug="paper", type="S", edition_frequency=1)
        cls.digital = Product.objects.create(name="Online", slug="online", type="S", digital=True)
        cls.course = Product.objects.create(
            name="Course", slug="course", type="S", edition_frequency=PRODUCT_EDITION_FREQUENCY_ONE_SHOT
        )

    def setUp(self):
        self.client.force_login(self.admin)

    def change_page(self, product):
        with translation.override("en"):
            return self.client.get(reverse("admin:core_product_change", args=[product.id]))

    def test_digital_is_on_the_form(self):
        response = self.change_page(self.paper)
        self.assertContains(response, 'name="digital"')

    def test_needs_address_says_why(self):
        self.assertContains(self.change_page(self.paper), "Yes: delivered on paper")
        self.assertContains(self.change_page(self.digital), "No: digital, delivered to the email")
        self.assertContains(
            self.change_page(self.course),
            "Not in the subscription: one-shot. If it is delivered, like a magazine, the address goes separately",
        )

    def test_a_new_product_is_calculated_when_saved(self):
        with translation.override("en"):
            response = self.client.get(reverse("admin:core_product_add"))
        self.assertContains(response, "Calculated when the product is saved")
