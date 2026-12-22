import csv
import io

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from core.groups import sync_groups
from support.models import Issue, IssueReleaseLog, IssueStatus, IssueSubcategory
from support.services.community_issues import release_user_issues
from tests.factories import ContactFactory


class IssueReleaseLogTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        sync_groups(app_labels=["core"])
        admins_group = Group.objects.get(name="Admins")
        gdc_managers_group = Group.objects.get(name="Administradores GDC")

        cls.open_status = IssueStatus.objects.create(name="Open", is_terminal=False)
        cls.closed_status = IssueStatus.objects.create(name="Closed", is_terminal=True)
        cls.subcat_inactive = IssueSubcategory.objects.create(name="Inactive", category="I")
        cls.subcat_delivery = IssueSubcategory.objects.create(name="Delivery", category="L")

        cls.admin_gdc_manager = User.objects.create_user(username="admin-gdc", password="x", is_staff=True)
        cls.admin_gdc_manager.groups.add(admins_group, gdc_managers_group)
        cls.gdc_manager_only = User.objects.create_user(username="gdc-manager", password="x", is_staff=True)
        cls.gdc_manager_only.groups.add(gdc_managers_group)

        cls.leaving = User.objects.create_user(username="leaving", password="x", first_name="Mara", last_name="Conde")
        cls.other = User.objects.create_user(username="other-op", password="x")

    def _issue(self, assigned_to, sub_category=None, status=None):
        sub_category = sub_category or self.subcat_inactive
        return Issue.objects.create(
            contact=ContactFactory(),
            category=sub_category.category,
            sub_category=sub_category,
            status=status or self.open_status,
            assigned_to=assigned_to,
        )

    def test_release_keeps_a_log_with_the_released_issues(self):
        open_issue = self._issue(self.leaving)
        other_open_issue = self._issue(self.leaving, sub_category=self.subcat_delivery)
        self._issue(self.leaving, status=self.closed_status)

        released_ids = release_user_issues(self.leaving, done_by=self.admin_gdc_manager)

        release_log = IssueReleaseLog.objects.get()
        self.assertEqual(release_log.done_by, self.admin_gdc_manager)
        self.assertEqual(release_log.released_user, self.leaving)
        self.assertEqual(release_log.released_username, "leaving")
        self.assertEqual(release_log.issue_count, 2)
        self.assertIsNone(release_log.selected_pairs)
        self.assertCountEqual(release_log.issues.values_list("id", flat=True), released_ids)
        self.assertCountEqual(released_ids, [open_issue.id, other_open_issue.id])

    def test_partial_release_stores_the_selection(self):
        self._issue(self.leaving)
        self._issue(self.leaving, sub_category=self.subcat_delivery)

        release_user_issues(
            self.leaving, done_by=self.admin_gdc_manager, selected_pairs=[("I", self.subcat_inactive.id)]
        )

        release_log = IssueReleaseLog.objects.get()
        self.assertEqual(release_log.issue_count, 1)
        self.assertEqual(release_log.selected_pairs, [["I", self.subcat_inactive.id]])

    def test_nothing_released_keeps_no_log(self):
        self._issue(self.leaving, status=self.closed_status)

        self.assertEqual(release_user_issues(self.leaving, done_by=self.admin_gdc_manager), [])
        self.assertEqual(release_user_issues(self.leaving, done_by=self.admin_gdc_manager, selected_pairs=[]), [])
        self.assertFalse(IssueReleaseLog.objects.exists())

    def test_list_and_detail_show_where_the_issues_are_now(self):
        reassigned = self._issue(self.leaving)
        still_free = self._issue(self.leaving)
        release_user_issues(self.leaving, done_by=self.admin_gdc_manager)
        reassigned.assigned_to = self.other
        reassigned.save()
        release_log = IssueReleaseLog.objects.get()

        self.client.force_login(self.admin_gdc_manager)
        response = self.client.get(reverse("issue_release_log_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Mara Conde")
        self.assertContains(response, reverse("issue_release_log_detail", args=[release_log.id]))

        response = self.client.get(reverse("issue_release_log_detail", args=[release_log.id]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["reassigned_count"], 1)
        self.assertContains(response, reverse("view_issue", args=[reassigned.id]))
        self.assertContains(response, reverse("view_issue", args=[still_free.id]))

    def test_detail_downloads_csv(self):
        issue = self._issue(self.leaving)
        release_user_issues(self.leaving, done_by=self.admin_gdc_manager)
        release_log = IssueReleaseLog.objects.get()

        self.client.force_login(self.admin_gdc_manager)
        response = self.client.get(reverse("issue_release_log_detail", args=[release_log.id]), {"format": "csv"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        rows = list(csv.reader(io.StringIO(response.content.decode())))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][0], str(issue.id))
        self.assertEqual(rows[1][7], "")  # not assigned again
        self.assertEqual(rows[1][10], "admin-gdc")

    def test_only_admins_with_gdc_manage_permission(self):
        self._issue(self.leaving)
        release_user_issues(self.leaving, done_by=self.admin_gdc_manager)
        release_log = IssueReleaseLog.objects.get()

        self.client.force_login(self.gdc_manager_only)
        self.assertEqual(self.client.get(reverse("issue_release_log_list")).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("issue_release_log_detail", args=[release_log.id])).status_code,
            403,
        )
