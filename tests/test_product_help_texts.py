"""
Every field of the product form says what it does (it/utopia-crm-ladiaria#226), so the form can be used without
knowing the CRM beforehand. A new field added to the form without a help text fails here.
"""

from django.contrib import admin
from django.test import RequestFactory, TestCase

from core.models import Product


class TestProductHelpTexts(TestCase):
    def form_fields(self):
        model_admin = admin.site._registry[Product]
        request = RequestFactory().get("/")
        for _name, options in model_admin.get_fieldsets(request):
            for field in options["fields"]:
                yield field

    def test_every_model_field_on_the_form_has_a_help_text(self):
        model_fields = {field.name for field in Product._meta.get_fields()}
        missing = [
            name
            for name in self.form_fields()
            if name in model_fields and not str(Product._meta.get_field(name).help_text).strip()
        ]
        self.assertEqual(missing, [])

    def test_has_implicit_discount_is_shown_as_what_it_does(self):
        self.assertEqual(
            str(Product._meta.get_field("has_implicit_discount").verbose_name), "Excluded from general discounts"
        )
