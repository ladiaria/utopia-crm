"""
Every field of the price rule form says what it does, and the form links to how price rules work
(it/utopia-crm-ladiaria#230). A new field added to the form without a help text fails here.
"""

from django.contrib import admin
from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from core.models import PriceRule


class TestPriceRuleHelpTexts(TestCase):
    def fieldsets(self):
        model_admin = admin.site._registry[PriceRule]
        request = RequestFactory().get("/")
        request.user = User(is_superuser=True)
        return model_admin.get_fieldsets(request)

    def test_every_editable_field_is_on_the_form(self):
        on_the_form = {field for _name, options in self.fieldsets() for field in options["fields"]}
        editable = {
            field.name
            for field in PriceRule._meta.get_fields()
            if getattr(field, "editable", False) and not field.auto_created
        }
        self.assertEqual(editable - on_the_form, set())

    def test_every_field_on_the_form_has_a_help_text(self):
        missing = [
            field
            for _name, options in self.fieldsets()
            for field in options["fields"]
            if not str(PriceRule._meta.get_field(field).help_text).strip()
        ]
        self.assertEqual(missing, [])

    @override_settings(PRICE_RULES_HELP_URL="https://example.com/price-rules")
    def test_the_form_links_to_the_help_url(self):
        description = self.fieldsets()[0][1]["description"]
        self.assertIn('href="https://example.com/price-rules"', description)

    @override_settings(PRICE_RULES_HELP_URL="https://example.com/price-rules")
    def test_the_admin_form_renders_with_the_link(self):
        user = User.objects.create_superuser("pricerule-admin", "pricerule-admin@example.com", "x")
        self.client.force_login(user)
        response = self.client.get(reverse("admin:core_pricerule_add"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="https://example.com/price-rules"')

    def test_replace_one_is_gone(self):
        # "Replace one" never worked and was removed (it/utopia-crm-ladiaria#231)
        self.assertNotIn(2, [value for value, _label in PriceRule._meta.get_field("mode").choices])
        self.assertNotIn("choose_one_product", [field.name for field in PriceRule._meta.get_fields()])
