from datetime import date

from dateutil.relativedelta import relativedelta
from django.test import TestCase

from tests.factories import InvoiceFactory, InvoiceItemFactory, ProductFactory, SubscriptionFactory


class TestMonthsInInvoicesWithProduct(TestCase):
    """The months of a temporary discount that a subscription already used, which decide when it is removed."""

    def setUp(self):
        self.subscription = SubscriptionFactory(type="N", status="OK", active=True, end_date=None)
        self.discount = ProductFactory(type="D", temporary_discount_months=2)

    def _invoice(self, **kwargs):
        invoice = InvoiceFactory(
            contact=self.subscription.contact,
            subscription=self.subscription,
            service_from=date(2026, 1, 1),
            service_to=date(2026, 1, 1) + relativedelta(months=1),
            **kwargs,
        )
        InvoiceItemFactory(invoice=invoice, product=self.discount)
        return invoice

    def test_counts_every_invoice_that_is_not_canceled(self):
        self._invoice(paid=True)
        self._invoice()
        self.assertEqual(self.subscription.months_in_invoices_with_product(self.discount.slug), 2)

    def test_canceled_invoices_do_not_count(self):
        self._invoice(canceled=True)
        self._invoice(paid=True)
        self.assertEqual(self.subscription.months_in_invoices_with_product(self.discount.slug), 1)
