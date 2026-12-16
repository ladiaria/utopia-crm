# coding=utf-8
import csv
import io
from datetime import date

from django.conf import settings
from django.contrib import admin
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.translation import override

from logistics.models import Distributor
from support.admin import IssueAdmin
from support.choices import ISSUE_DISTRIBUTOR_ROLES
from support.models import Issue, IssueStatus, IssueSubcategory
from support.services.issue_history import issue_history_entries
from tests.factories import ContactFactory, DistributorFactory, IssueFactory, UserFactory


@override_settings(
    ISSUE_DISTRIBUTOR_SUBCATEGORIES=["special-delivery"],
    ISSUE_BLOCK_LOGISTICS_IF_NOT_DELIVERED_OPEN=False,
)
class IssueDistributorTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = UserFactory(username="issue-dist-user")
        cls.contact = ContactFactory()
        cls.status_new, _ = IssueStatus.objects.get_or_create(
            slug=settings.ISSUE_STATUS_NEW, defaults={"name": settings.ISSUE_STATUS_NEW}
        )
        cls.sub_logistics, _ = IssueSubcategory.objects.get_or_create(
            slug="did-not-arrive-test",
            defaults={"name": "Did not arrive test", "category": "L"},
        )
        cls.sub_special, _ = IssueSubcategory.objects.get_or_create(
            slug="special-delivery",
            defaults={"name": "Special delivery", "category": "S"},
        )
        cls.sub_other_service, _ = IssueSubcategory.objects.get_or_create(
            slug="other-service-test",
            defaults={"name": "Other service test", "category": "S"},
        )
        cls.dist_active = DistributorFactory(name="Carlos Titular", active=True)
        cls.dist_sub = DistributorFactory(name="Ana Suplente", active=True)
        cls.dist_inactive = DistributorFactory(name="Pedro Inactivo", active=False)

    def setUp(self):
        self.client.force_login(self.user)

    def _new_issue_payload(self, category, sub_category, **extra):
        payload = {
            "contact": self.contact.id,
            "category": category,
            "date": date.today().isoformat(),
            "sub_category": sub_category.id,
            "activity_type": "N",
            "status": self.status_new.id,
            "copies": 1,
            "notes": "Nota de prueba",
        }
        payload.update(extra)
        return payload

    def test_new_issue_renders_distributor_fields_only_for_logistics_and_service(self):
        resp_logistics = self.client.get(reverse("new_issue", args=[self.contact.id, "L"]))
        self.assertContains(resp_logistics, 'id="id_distributor"')
        self.assertContains(resp_logistics, 'id="id_distributor_role"')

        resp_service = self.client.get(reverse("new_issue", args=[self.contact.id, "S"]))
        self.assertContains(resp_service, 'id="id_distributor"')
        self.assertContains(resp_service, 'id="id_distributor_role"')

        resp_invoicing = self.client.get(reverse("new_issue", args=[self.contact.id, "I"]))
        self.assertNotContains(resp_invoicing, 'id="id_distributor"')
        self.assertNotContains(resp_invoicing, 'id="id_distributor_role"')

    def test_new_logistics_issue_saves_distributor_and_role(self):
        url = reverse("new_issue", args=[self.contact.id, "L"])
        response = self.client.post(
            url,
            self._new_issue_payload(
                "L",
                self.sub_logistics,
                distributor=self.dist_active.id,
                distributor_role=ISSUE_DISTRIBUTOR_ROLES.TITULAR,
            ),
        )
        self.assertEqual(response.status_code, 302)
        issue = Issue.objects.latest("id")
        self.assertEqual(issue.distributor, self.dist_active)
        self.assertEqual(issue.distributor_role, ISSUE_DISTRIBUTOR_ROLES.TITULAR)

    def test_new_logistics_issue_without_distributor_is_optional_and_clears_role(self):
        url = reverse("new_issue", args=[self.contact.id, "L"])
        response = self.client.post(
            url,
            self._new_issue_payload(
                "L",
                self.sub_logistics,
                distributor="",
                distributor_role=ISSUE_DISTRIBUTOR_ROLES.SUBSTITUTE,
            ),
        )
        self.assertEqual(response.status_code, 302)
        issue = Issue.objects.latest("id")
        self.assertIsNone(issue.distributor)
        self.assertEqual(issue.distributor_role, "")

    def test_new_service_special_delivery_saves_distributor_and_role(self):
        url = reverse("new_issue", args=[self.contact.id, "S"])
        response = self.client.post(
            url,
            self._new_issue_payload(
                "S",
                self.sub_special,
                distributor=self.dist_sub.id,
                distributor_role=ISSUE_DISTRIBUTOR_ROLES.SUBSTITUTE,
            ),
        )
        self.assertEqual(response.status_code, 302)
        issue = Issue.objects.latest("id")
        self.assertEqual(issue.distributor, self.dist_sub)
        self.assertEqual(issue.distributor_role, ISSUE_DISTRIBUTOR_ROLES.SUBSTITUTE)

    def test_new_service_other_subcategory_clears_distributor_and_role(self):
        url = reverse("new_issue", args=[self.contact.id, "S"])
        response = self.client.post(
            url,
            self._new_issue_payload(
                "S",
                self.sub_other_service,
                distributor=self.dist_active.id,
                distributor_role=ISSUE_DISTRIBUTOR_ROLES.TITULAR,
            ),
        )
        self.assertEqual(response.status_code, 302)
        issue = Issue.objects.latest("id")
        self.assertIsNone(issue.distributor)
        self.assertEqual(issue.distributor_role, "")

    def test_view_issue_updates_distributor_and_preserves_inactive_assigned(self):
        issue = IssueFactory(
            contact=self.contact,
            category="L",
            sub_category=self.sub_logistics,
            status=self.status_new,
            distributor=self.dist_inactive,
            distributor_role=ISSUE_DISTRIBUTOR_ROLES.TITULAR,
        )
        url = reverse("view_issue", args=[issue.id])
        get_resp = self.client.get(url)
        self.assertEqual(get_resp.status_code, 200)
        form = get_resp.context["form"]
        dist_pks = list(form.fields["distributor"].queryset.values_list("pk", flat=True))
        self.assertIn(self.dist_active.pk, dist_pks)
        self.assertIn(self.dist_inactive.pk, dist_pks)

        post_resp = self.client.post(
            url,
            {
                "contact": self.contact.id,
                "sub_category": self.sub_logistics.id,
                "status": self.status_new.id,
                "distributor": self.dist_inactive.id,
                "distributor_role": ISSUE_DISTRIBUTOR_ROLES.SUBSTITUTE,
            },
        )
        self.assertEqual(post_resp.status_code, 302)
        issue.refresh_from_db()
        self.assertEqual(issue.distributor, self.dist_inactive)
        self.assertEqual(issue.distributor_role, ISSUE_DISTRIBUTOR_ROLES.SUBSTITUTE)

    def test_view_issue_changing_service_subcategory_away_clears_distributor(self):
        issue = IssueFactory(
            contact=self.contact,
            category="S",
            sub_category=self.sub_special,
            status=self.status_new,
            distributor=self.dist_active,
            distributor_role=ISSUE_DISTRIBUTOR_ROLES.TITULAR,
        )
        url = reverse("view_issue", args=[issue.id])
        response = self.client.post(
            url,
            {
                "contact": self.contact.id,
                "sub_category": self.sub_other_service.id,
                "status": self.status_new.id,
                "distributor": self.dist_active.id,
                "distributor_role": ISSUE_DISTRIBUTOR_ROLES.TITULAR,
            },
        )
        self.assertEqual(response.status_code, 302)
        issue.refresh_from_db()
        self.assertIsNone(issue.distributor)
        self.assertEqual(issue.distributor_role, "")

    def test_deleting_distributor_sets_null_without_deleting_issue(self):
        disposable = DistributorFactory(name="Temporal")
        issue = IssueFactory(
            contact=self.contact,
            category="L",
            sub_category=self.sub_logistics,
            distributor=disposable,
            distributor_role=ISSUE_DISTRIBUTOR_ROLES.TITULAR,
        )
        disposable.delete()
        issue.refresh_from_db()
        self.assertIsNone(issue.distributor)

    def test_list_issues_filter_and_csv_export(self):
        issue_titular = IssueFactory(
            contact=self.contact,
            category="L",
            sub_category=self.sub_logistics,
            status=self.status_new,
            distributor=self.dist_active,
            distributor_role=ISSUE_DISTRIBUTOR_ROLES.TITULAR,
        )
        issue_sub = IssueFactory(
            contact=self.contact,
            category="S",
            sub_category=self.sub_special,
            status=self.status_new,
            distributor=self.dist_sub,
            distributor_role=ISSUE_DISTRIBUTOR_ROLES.SUBSTITUTE,
        )

        list_url = reverse("list_issues")
        resp_dist = self.client.get(list_url, {"distributor": self.dist_active.id})
        self.assertEqual(list(resp_dist.context["issues"]), [issue_titular])

        resp_role = self.client.get(list_url, {"distributor_role": ISSUE_DISTRIBUTOR_ROLES.SUBSTITUTE})
        self.assertEqual(list(resp_role.context["issues"]), [issue_sub])

        resp_csv = self.client.get(list_url, {"export": "1"})
        self.assertEqual(resp_csv.status_code, 200)
        content = b"".join(resp_csv.streaming_content).decode("utf-8")
        rows = list(csv.reader(io.StringIO(content)))
        self.assertEqual(rows[0][-2:], ["Distributor", "Distributor role"])
        by_contact_and_role = [(r[-2], r[-1]) for r in rows[1:]]
        self.assertIn(("Carlos Titular", "Titular"), by_contact_and_role)
        self.assertIn(("Ana Suplente", "Substitute"), by_contact_and_role)

    def test_issue_history_records_distributor_and_role(self):
        issue = IssueFactory(
            contact=self.contact,
            category="L",
            sub_category=self.sub_logistics,
            status=self.status_new,
        )
        issue.distributor = self.dist_active
        issue.distributor_role = ISSUE_DISTRIBUTOR_ROLES.TITULAR
        issue.save()

        latest = issue_history_entries(issue)[0]
        changed = {c["field"]: (c["old"], c["new"]) for c in latest["changes"]}
        self.assertEqual(changed["Distributor"], (None, "Carlos Titular"))
        self.assertEqual(changed["Distributor role"], (None, "Titular"))

    def test_issue_admin_list_editable_distributor_role(self):
        model_admin = admin.site._registry[Issue]
        self.assertIsInstance(model_admin, IssueAdmin)
        self.assertIn("distributor", model_admin.list_display)
        self.assertIn("distributor_role", model_admin.list_display)
        self.assertIn("distributor_role", model_admin.list_editable)
        self.assertIn("distributor_role", model_admin.list_filter)

        issue = IssueFactory(
            contact=self.contact,
            category="L",
            sub_category=self.sub_logistics,
            status=self.status_new,
            distributor=self.dist_active,
            distributor_role=ISSUE_DISTRIBUTOR_ROLES.TITULAR,
        )
        superuser = UserFactory(username="admin-dist-user", is_superuser=True)
        self.client.force_login(superuser)

        changelist_url = reverse("admin:support_issue_changelist")
        get_resp = self.client.get(changelist_url)
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'name="form-0-distributor_role"')

        post_resp = self.client.post(
            changelist_url,
            {
                "form-TOTAL_FORMS": "1",
                "form-INITIAL_FORMS": "1",
                "form-MIN_NUM_FORMS": "0",
                "form-MAX_NUM_FORMS": "1000",
                "form-0-id": str(issue.id),
                "form-0-distributor_role": ISSUE_DISTRIBUTOR_ROLES.SUBSTITUTE,
                "_save": "Save",
            },
        )
        self.assertEqual(post_resp.status_code, 302)
        issue.refresh_from_db()
        self.assertEqual(issue.distributor_role, ISSUE_DISTRIBUTOR_ROLES.SUBSTITUTE)

    def test_distributor_spanish_verbose_names(self):
        with override("es"):
            self.assertEqual(str(Distributor._meta.verbose_name), "distribuidor")
            self.assertEqual(str(Distributor._meta.verbose_name_plural), "distribuidores")
