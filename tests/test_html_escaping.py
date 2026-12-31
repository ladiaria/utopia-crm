"""
CRM-111: names, addresses and web comments are data written by people, so their tags must not reach the page as HTML.
"""

from pathlib import Path

from django.template import Context, Template
from django.test import SimpleTestCase, TestCase

import support
from core.models import Contact, Product, SubscriptionProduct
from core.utils import http_url, web_comment_body
from tests.factories import AddressFactory, ContactFactory, RouteFactory, SubscriptionFactory

SCRIPT = "<script>alert(1)</script>"


class ShowProductsHtmlTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.subscription = SubscriptionFactory(type="N")
        cls.label_contact = ContactFactory(last_name="Pérez")
        # save() rejects a name with tags, but bulk updates and old data skip that check
        Contact.objects.filter(pk=cls.label_contact.pk).update(name=SCRIPT)
        cls.label_contact.refresh_from_db()
        cls.address = AddressFactory(contact=cls.subscription.contact, address_1=SCRIPT)
        route = RouteFactory(number=56)
        for name, label_contact in (("Lunes & martes", None), ("Digital", cls.label_contact)):
            product = Product.objects.create(name=name, type="S", offerable=True)
            SubscriptionProduct.objects.create(
                subscription=cls.subscription,
                product=product,
                label_contact=label_contact,
                address=cls.address,
                route=route,
            )

    def test_the_names_are_escaped(self):
        for kwargs in ({}, {"ul": True}):
            with self.subTest(**kwargs):
                result = self.subscription.show_products_html(**kwargs)
                self.assertNotIn("<script", result)
                self.assertIn("&lt;script&gt;", result)
                self.assertIn("Lunes &amp; martes", result)

    def test_the_result_is_safe_so_templates_keep_the_line_breaks(self):
        self.assertTrue(hasattr(self.subscription.show_products_html(), "__html__"))
        self.assertEqual(self.subscription.show_products_html().count("<br>"), 1)
        self.assertEqual(self.subscription.show_products_html(ul=True).count("<li>"), 2)

    def test_without_br_it_is_plain_text_for_the_exports(self):
        self.assertEqual(
            self.subscription.show_products_html(br=False),
            f"Lunes & martes\nDigital ({self.label_contact.get_full_name()})",
        )

    def test_the_admin_column_escapes_the_address(self):
        result = self.subscription.edit_products_field()
        self.assertNotIn("<script", result)
        self.assertIn("&lt;script&gt;", result)
        self.assertIn(f'<a href="/admin/core/subscription/{self.subscription.id}/"', result)


class WebCommentsTest(SimpleTestCase):
    # Read from its file: an installed customization package may override this template
    template = Path(support.__file__).parent / "templates/contact_detail/tabs/_web_comments.html"

    def render(self, url="https://example.com/n", title="Nota", body="<p>Hola</p>"):
        comment = {"story": {"url": url, "metadata": {"title": title} if title else None}, "body": body}
        return Template(self.template.read_text()).render(Context({"web_comments": [comment]}))

    def test_only_the_text_of_the_comment_is_kept(self):
        for body in (
            f"<p>Hola</p>{SCRIPT}",
            "<p>Hola</p><img src=x onerror=alert(1)>",
            '<p onclick="alert(1)">Hola</p>',
            "<p>Hola</p>&lt;script&gt;alert(1)&lt;/script&gt;",
            "<p>Hola</p><scr<script>ipt>alert(1)</script>",
        ):
            with self.subTest(body=body):
                result = web_comment_body(body)
                self.assertIn("Hola", result)
                self.assertNotRegex(result, r"<(?!/?p>|br>)")

    def test_paragraphs_and_entities_are_kept(self):
        self.assertEqual(web_comment_body("<div>Uno &amp; dos</div><div>Tres</div>"), "<p>Uno &amp; dos<br>Tres</p>")

    def test_empty_body(self):
        for body in (None, ""):
            self.assertNotIn("None", web_comment_body(body))

    def test_only_http_links(self):
        self.assertEqual(http_url("HTTPS://example.com"), "HTTPS://example.com")
        for url in ("javascript:alert(1)", " javascript:alert(1)", "data:text/html,x", "//example.com", "", None):
            with self.subTest(url=url):
                self.assertEqual(http_url(url), "")

    def test_the_tab(self):
        self.assertIn('<a href="https://example.com/n">Nota</a>', self.render())
        result = self.render(url="javascript:alert(1)", title=SCRIPT, body=SCRIPT)
        self.assertNotIn("<script", result)
        self.assertNotIn("href", result)

    def test_the_tab_without_title_shows_the_url(self):
        self.assertIn('<a href="https://example.com/n">https://example.com/n</a>', self.render(title=None))
