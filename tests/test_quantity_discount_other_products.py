"""
An "Other" product (a book, a donation) never counts toward quantity discounts, whether "Excluded from general
discounts" is checked or not (it/utopia-crm-ladiaria#90). Before, a book added without the checkbox made a
subscription with one product look like two, and gave it the quantity discount.

The rule and products are built by hand: this repository ships no product or price rule fixtures.
"""

from django.test import TestCase

from core.models import PriceRule, Product
from core.utils import process_products


class TestQuantityDiscountOtherProducts(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.online = Product.objects.create(name="Online", slug="online", type="S", price=500)
        cls.magazine = Product.objects.create(name="Magazine", slug="magazine", type="S", price=400)
        cls.book = Product.objects.create(name="Book", slug="book", type="O", price=800)
        cls.discount = Product.objects.create(name="Two products", slug="two-products", type="P", price=8)
        PriceRule.objects.create(
            active=True,
            amount_to_pick=2,
            amount_to_pick_condition="eq",
            mode=3,
            wildcard_mode="pool_or_any",
            resulting_product=cls.discount,
            priority=1,
        )

    def bundle(self, *products):
        return process_products({str(product.id): 1 for product in products})

    def test_two_subscription_products_get_the_quantity_discount(self):
        self.assertIn(self.discount.id, self.bundle(self.online, self.magazine))

    def test_an_other_product_does_not_count(self):
        self.assertFalse(self.book.has_implicit_discount)
        self.assertNotIn(self.discount.id, self.bundle(self.online, self.book))

    def test_an_other_product_does_not_make_three_out_of_two(self):
        # Two subscription products plus a book are still two: the "exactly 2" rule applies
        self.assertIn(self.discount.id, self.bundle(self.online, self.magazine, self.book))
