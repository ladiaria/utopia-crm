"""
Tests for assign_routes / assign_routes_future with special routes (CRM-1).

Assigning a special route (SPECIAL_ROUTES_FOR_SELLERS_LIST) creates one "not delivered" issue per subscription, like
rerouting does, with the reason typed in the confirmation modal (`issue-notes-<subscription id>`). The reason is
optional: without it, the automatic notes name the user who assigned the route. The save is all or nothing: if any row
fails, no route and no issue is saved.

The products, routes, issue status and subcategory are built by hand: the base repo ships no catalogue fixture, and
the slugs come from the settings so they match whatever local_settings defines (slugs are generated from the name).
"""

from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import SubscriptionProduct
from logistics.models import Route
from support.models import Issue, IssueStatus, IssueSubcategory
from tests.factories.core_factories import AddressFactory, ContactFactory, ProductFactory, SubscriptionFactory

SPECIAL_ROUTE = 950
NORMAL_ROUTE = 901


@override_settings(SPECIAL_ROUTES_FOR_SELLERS_LIST=[SPECIAL_ROUTE, SPECIAL_ROUTE + 1])
class AssignRoutesSpecialRoutesTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username="logistica", password="secret", email="l@example.com")
        cls.monday = ProductFactory(
            name="Diario lunes", slug="crm1-lunes", type="S", weekday=1, offerable=True, digital=False, active=True
        )
        cls.tuesday = ProductFactory(
            name="Diario martes", slug="crm1-martes", type="S", weekday=2, offerable=True, digital=False, active=True
        )
        cls.normal_route = Route.objects.create(number=NORMAL_ROUTE, active=True)
        cls.special_route = Route.objects.create(number=SPECIAL_ROUTE, active=True)
        cls.status = IssueStatus.objects.create(name=getattr(settings, "ISSUE_STATUS_UNASSIGNED", "unassigned"))
        cls.not_delivered = IssueSubcategory.objects.create(
            name=getattr(settings, "ISSUE_SUBCATEGORY_NOT_DELIVERED", "not-delivered"), category="S"
        )

    def setUp(self):
        self.client.force_login(self.user)
        self.subscription, (self.sp_monday, self.sp_tuesday) = self._subscription(active=True)
        self.other_subscription, (self.other_sp,) = self._subscription(active=True, products=[self.monday])

    def _subscription(self, active, start_date=None, products=None):
        contact = ContactFactory()
        address = AddressFactory(contact=contact)
        subscription = SubscriptionFactory(
            contact=contact,
            active=active,
            start_date=start_date or date.today() - timedelta(days=10),
            end_date=None,
            payment_type="O",
        )
        sps = [
            SubscriptionProduct.objects.create(subscription=subscription, product=product, address=address, copies=1)
            for product in (products or [self.monday, self.tuesday])
        ]
        return subscription, sps

    def _post(self, data, url_name="assign_routes"):
        return self.client.post(reverse(url_name), data)

    def _route(self, sp):
        sp.refresh_from_db()
        return sp.route.number if sp.route else None

    def test_normal_route_saves_without_issue(self):
        response = self._post({f"sp-{self.sp_monday.pk}": NORMAL_ROUTE})
        self.assertRedirects(response, reverse("assign_routes"), fetch_redirect_response=False)
        self.assertEqual(self._route(self.sp_monday), NORMAL_ROUTE)
        self.assertFalse(Issue.objects.exists())

    def test_special_route_creates_one_issue_per_subscription(self):
        response = self._post(
            {
                f"sp-{self.sp_monday.pk}": SPECIAL_ROUTE,
                f"sp-{self.sp_tuesday.pk}": SPECIAL_ROUTE,
                f"sp-{self.other_sp.pk}": NORMAL_ROUTE,
                f"issue-notes-{self.subscription.pk}": "  Vive en zona sin reparto  ",
            }
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self._route(self.sp_monday), SPECIAL_ROUTE)
        self.assertEqual(self._route(self.sp_tuesday), SPECIAL_ROUTE)
        self.assertEqual(self._route(self.other_sp), NORMAL_ROUTE)
        issue = Issue.objects.get()
        self.assertEqual(issue.subscription, self.subscription)
        self.assertEqual(issue.contact, self.subscription.contact)
        self.assertEqual(issue.category, "S")
        self.assertEqual(issue.sub_category, self.not_delivered)
        self.assertEqual(issue.status, self.status)
        self.assertEqual(issue.manager, self.user)
        self.assertEqual(issue.notes, "Vive en zona sin reparto")

    def test_special_route_without_reason_names_the_user(self):
        response = self._post(
            {
                f"sp-{self.sp_monday.pk}": SPECIAL_ROUTE,
                f"sp-{self.sp_tuesday.pk}": SPECIAL_ROUTE,
                f"issue-notes-{self.subscription.pk}": "   ",
            }
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self._route(self.sp_monday), SPECIAL_ROUTE)
        issue = Issue.objects.get()
        self.assertEqual(issue.manager, self.user)
        self.assertIn(str(SPECIAL_ROUTE), issue.notes)
        self.assertTrue(issue.notes.endswith(" logistica"), issue.notes)

    def test_automatic_notes_use_the_full_name(self):
        self.user.first_name, self.user.last_name = "Ana", "Pérez"
        self.user.save()
        self._post({f"sp-{self.sp_monday.pk}": SPECIAL_ROUTE})
        self.assertTrue(Issue.objects.get().notes.endswith(" Ana Pérez"))

    def test_route_that_does_not_exist_saves_nothing(self):
        data = {
            f"sp-{self.sp_monday.pk}": SPECIAL_ROUTE,
            f"sp-{self.sp_tuesday.pk}": 123456,
            f"sp-{self.other_sp.pk}": NORMAL_ROUTE,
            f"message-{self.other_sp.pk}": "Timbre roto",
            f"issue-notes-{self.subscription.pk}": "Vive en zona sin reparto",
        }
        response = self._post(data)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self._route(self.sp_monday))
        self.assertIsNone(self._route(self.sp_tuesday))
        self.assertIsNone(self._route(self.other_sp))
        self.assertFalse(Issue.objects.exists())
        self.assertTrue(response.context["has_errors"])
        # What was typed comes back, so it is not lost
        sps = {sp.pk: sp for sp in response.context["subscription_products"]}
        self.assertEqual(sps[self.sp_monday.pk].form_route, str(SPECIAL_ROUTE))
        self.assertEqual(sps[self.other_sp.pk].form_message, "Timbre roto")
        self.assertEqual(response.context["issue_notes"], {str(self.subscription.pk): "Vive en zona sin reparto"})

    def test_missing_subcategory_saves_nothing(self):
        # Without the subcategory the issue can't be created: the route must not be saved without it
        IssueSubcategory.objects.all().delete()
        response = self._post(
            {f"sp-{self.sp_monday.pk}": SPECIAL_ROUTE, f"issue-notes-{self.subscription.pk}": "Motivo"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self._route(self.sp_monday))
        self.assertFalse(Issue.objects.exists())

    def test_future_redirects_to_itself(self):
        subscription, (sp,) = self._subscription(
            active=False, start_date=date.today() + timedelta(days=5), products=[self.monday]
        )
        response = self._post(
            {f"sp-{sp.pk}": SPECIAL_ROUTE, f"issue-notes-{subscription.pk}": "Pidió no recibir hasta marzo"},
            url_name="assign_routes_future",
        )
        self.assertRedirects(response, reverse("assign_routes_future"), fetch_redirect_response=False)
        self.assertEqual(self._route(sp), SPECIAL_ROUTE)
        self.assertEqual(Issue.objects.get().subscription, subscription)

    def test_redirect_keeps_product_filter(self):
        url = f"{reverse('assign_routes')}?product_id={self.monday.pk}"
        response = self.client.post(url, {f"sp-{self.sp_monday.pk}": NORMAL_ROUTE})
        self.assertRedirects(response, url, fetch_redirect_response=False)

    def test_page_lists_rows_with_subscription_data(self):
        response = self.client.get(reverse("assign_routes"))
        self.assertContains(response, f'data-subscription-id="{self.subscription.pk}"')
        self.assertContains(response, 'id="special-routes-modal"')
        self.assertEqual(response.context["special_routes_list"], [SPECIAL_ROUTE, SPECIAL_ROUTE + 1])
