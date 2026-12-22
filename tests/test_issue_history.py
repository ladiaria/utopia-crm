from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from core.groups import sync_groups
from support.models import Issue, IssueStatus, IssueSubcategory
from support.services.issue_history import issue_history_entries
from tests.factories import ContactFactory


class IssueHistoryTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        sync_groups(app_labels=["core"])
        cls.admin_user = User.objects.create_user(username="history-admin", password="x", is_staff=True)
        cls.admin_user.groups.add(Group.objects.get(name="Admins"))
        cls.plain_user = User.objects.create_user(username="history-plain", password="x", is_staff=True)
        cls.operator = User.objects.create_user(username="operator", password="x", first_name="Ana", last_name="Pérez")
        cls.open_status = IssueStatus.objects.create(name="Open", is_terminal=False)
        cls.subcategory = IssueSubcategory.objects.create(name="Inactive", category="I")

    def _issue(self, **kwargs):
        defaults = {
            "contact": ContactFactory(),
            "category": "I",
            "sub_category": self.subcategory,
            "status": self.open_status,
            "assigned_to": self.operator,
        }
        defaults.update(kwargs)
        return Issue.objects.create(**defaults)

    def _release(self, issue):
        issue.assigned_to = None
        issue._change_reason = "Open issues released from operator"
        issue._history_user = self.admin_user
        issue.save()

    def test_entries_are_newest_first_with_readable_before_and_after(self):
        issue = self._issue()
        self._release(issue)

        entries = issue_history_entries(issue)

        self.assertEqual([entry["type"] for entry in entries], ["~", "+"])
        latest = entries[0]
        self.assertEqual(latest["reason"], "Open issues released from operator")
        self.assertEqual(latest["user"], "history-admin")
        self.assertEqual(
            latest["changes"],
            [{"field": "Assigned to", "old": "Ana Pérez (operator)", "new": None, "long_text": False}],
        )

    def test_creation_lists_initial_values(self):
        issue = self._issue()

        creation = issue_history_entries(issue)[0]

        self.assertEqual(creation["type"], "+")
        changed_fields = {change["field"]: change["new"] for change in creation["changes"]}
        self.assertEqual(changed_fields["Assigned to"], "Ana Pérez (operator)")
        self.assertEqual(changed_fields["Status"], "Open")
        self.assertEqual(changed_fields["Subcategory"], "Inactive")

    def test_empty_string_and_none_are_not_a_change(self):
        issue = self._issue(answer_2=None)
        issue.answer_2 = ""
        issue.save()

        latest = issue_history_entries(issue)[0]

        self.assertEqual(latest["changes"], [])

    def test_long_text_fields_are_flagged(self):
        issue = self._issue(progress="first call")
        issue.progress = "first call\nsecond call"
        issue.save()

        change = issue_history_entries(issue)[0]["changes"][0]

        self.assertEqual(change["field"], "Progress")
        self.assertTrue(change["long_text"])
        self.assertEqual(change["old"], "first call")

    def test_view_is_only_for_admins(self):
        issue = self._issue()
        self._release(issue)
        url = reverse("issue_history", args=[issue.id])

        self.client.force_login(self.plain_user)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(self.admin_user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Open issues released from operator")
        self.assertContains(response, "Ana Pérez (operator)")

    def test_view_requires_login(self):
        issue = self._issue()
        response = self.client.get(reverse("issue_history", args=[issue.id]))
        self.assertEqual(response.status_code, 302)

    def test_history_button_only_for_admins(self):
        issue = self._issue()
        history_url = reverse("issue_history", args=[issue.id])

        self.client.force_login(self.admin_user)
        self.assertContains(self.client.get(reverse("view_issue", args=[issue.id])), history_url)

        self.client.force_login(self.plain_user)
        self.assertNotContains(self.client.get(reverse("view_issue", args=[issue.id])), history_url)
