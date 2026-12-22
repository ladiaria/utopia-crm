from datetime import date, timedelta

from django.contrib.auth.models import Group, Permission, User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from core.groups import sync_groups
from support.models import Issue, IssueStatus, IssueSubcategory
from support.services.community_issues import (
    get_gdc_users,
    outside_team_open_issues,
    parse_category_subcategory_selections,
    release_user_issues,
)
from tests.factories import ContactFactory


class CommunityIssueReleaseServiceTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        sync_groups(app_labels=["core"])
        cls.gdc_group = Group.objects.get(name="GDC")
        cls.admins_group = Group.objects.get(name="Admins")
        cls.console_perm = Permission.objects.get(codename="can_access_community_console")

        cls.open_status = IssueStatus.objects.create(name="Open", is_terminal=False)
        cls.closed_status = IssueStatus.objects.create(name="Closed", is_terminal=True)
        cls.subcategory = IssueSubcategory.objects.create(name="Delivery", category="L")

        cls.admin_user = User.objects.create_user(username="release-admin", password="x", is_staff=True)
        cls.admin_user.groups.add(cls.admins_group)

        cls.manager_user = User.objects.create_user(username="issue-creator", password="x", is_staff=True)

    def _issue(self, assigned_to, status=None, next_action_date=None, manager=None):
        return Issue.objects.create(
            contact=ContactFactory(),
            category="L",
            sub_category=self.subcategory,
            status=status,
            assigned_to=assigned_to,
            manager=manager or self.manager_user,
            next_action_date=next_action_date,
        )

    def test_release_user_issues_unassigns_open_only_and_records_history(self):
        target = User.objects.create_user(
            username="leaving-gdc",
            password="x",
            is_staff=True,
            is_active=True,
        )
        target.groups.add(self.gdc_group)
        other = User.objects.create_user(username="other-gdc", password="x", is_staff=True)
        other.groups.add(self.gdc_group)

        open_issue = self._issue(target, status=self.open_status)
        no_status_issue = self._issue(target, status=None)
        closed_issue = self._issue(target, status=self.closed_status)
        other_issue = self._issue(other, status=self.open_status)

        closed_history_before = closed_issue.history.count()
        other_history_before = other_issue.history.count()

        released_ids = release_user_issues(target, done_by=self.admin_user)

        self.assertCountEqual(released_ids, [open_issue.pk, no_status_issue.pk])

        for issue in (open_issue, no_status_issue):
            issue.refresh_from_db()
            self.assertIsNone(issue.assigned_to)
            self.assertEqual(issue.manager, self.manager_user)
            latest_history = issue.history.order_by("-history_id").first()
            self.assertIsNone(latest_history.assigned_to_id)
            self.assertEqual(latest_history.history_user_id, self.admin_user.pk)
            self.assertTrue(latest_history.history_change_reason)

        closed_issue.refresh_from_db()
        self.assertEqual(closed_issue.assigned_to, target)
        self.assertEqual(closed_issue.status, self.closed_status)
        self.assertIsNotNone(closed_issue.closing_date)
        self.assertEqual(closed_issue.history.count(), closed_history_before)

        other_issue.refresh_from_db()
        self.assertEqual(other_issue.assigned_to, other)
        self.assertEqual(other_issue.history.count(), other_history_before)

        target.refresh_from_db()
        self.assertTrue(target.is_active)
        self.assertTrue(target.groups.filter(pk=self.gdc_group.pk).exists())

    def test_release_user_issues_with_none_open_returns_empty(self):
        target = User.objects.create_user(username="empty-gdc", password="x", is_staff=True)
        self._issue(target, status=self.closed_status)

        self.assertEqual(release_user_issues(target, done_by=self.admin_user), [])

    def test_outside_team_open_issues_includes_inactive_and_no_perm_excludes_team_terminal_and_unassigned(self):
        today = date.today()

        team_by_group = User.objects.create_user(username="gdc-group-user", password="x", is_staff=True, is_active=True)
        team_by_group.groups.add(self.gdc_group)
        self._issue(team_by_group, status=self.open_status)

        team_by_direct = User.objects.create_user(
            username="gdc-direct-user", password="x", is_staff=True, is_active=True
        )
        team_by_direct.user_permissions.add(self.console_perm)
        self._issue(team_by_direct, status=self.open_status)

        inactive_ex_gdc = User.objects.create_user(
            username="inactive-ex",
            first_name="Ana",
            last_name="Pérez",
            password="x",
            is_staff=True,
            is_active=False,
        )
        inactive_ex_gdc.groups.add(self.gdc_group)
        self._issue(inactive_ex_gdc, status=self.open_status, next_action_date=today - timedelta(days=1))
        self._issue(inactive_ex_gdc, status=None, next_action_date=None)
        self._issue(inactive_ex_gdc, status=self.closed_status)

        no_perm_active = User.objects.create_user(
            username="no-perm-user",
            password="x",
            is_staff=False,
            is_active=True,
        )
        self._issue(no_perm_active, status=self.open_status, next_action_date=today)

        only_closed = User.objects.create_user(username="only-closed", password="x", is_active=False)
        self._issue(only_closed, status=self.closed_status)

        self._issue(None, status=self.open_status)

        gdc_user_ids = list(get_gdc_users().values_list("pk", flat=True))
        outside = outside_team_open_issues(gdc_user_ids, today=today)

        by_username = {row["username"]: row for row in outside}
        self.assertIn("inactive-ex", by_username)
        self.assertIn("no-perm-user", by_username)
        for excluded in ("gdc-group-user", "gdc-direct-user", "only-closed"):
            self.assertNotIn(excluded, by_username)

        self.assertEqual(by_username["inactive-ex"]["full_name"], "Ana Pérez")
        self.assertFalse(by_username["inactive-ex"]["is_active"])
        self.assertEqual(by_username["inactive-ex"]["overdue"], 1)
        self.assertEqual(by_username["inactive-ex"]["no_date"], 1)
        self.assertEqual(by_username["inactive-ex"]["total"], 2)

        self.assertEqual(by_username["no-perm-user"]["full_name"], "no-perm-user")
        self.assertTrue(by_username["no-perm-user"]["is_active"])
        self.assertFalse(by_username["no-perm-user"]["is_staff"])
        self.assertEqual(by_username["no-perm-user"]["today_count"], 1)
        self.assertEqual(by_username["no-perm-user"]["total"], 1)

    def test_parse_category_subcategory_selections(self):
        self.assertEqual(
            parse_category_subcategory_selections(["L:5", "L:", ":5", ":", "L:5"]),
            [("L", 5), ("L", None), ("", 5), ("", None)],
        )
        for bad in (["bad"], ["L:abc"], ["L:1", "nope"]):
            with self.assertRaises(ValidationError):
                parse_category_subcategory_selections(bad)

    def test_release_user_issues_with_selected_pairs_and_uncategorized(self):
        target = User.objects.create_user(username="partial-gdc", password="x", is_staff=True)
        other = User.objects.create_user(username="partial-other", password="x", is_staff=True)
        billing_subcat = IssueSubcategory.objects.create(name="Billing", category="S")

        selected_delivery = self._issue(target, status=self.open_status)
        unselected_billing = Issue.objects.create(
            contact=ContactFactory(),
            category="S",
            sub_category=billing_subcat,
            status=self.open_status,
            assigned_to=target,
            manager=self.manager_user,
        )
        uncat_null = Issue.objects.create(
            contact=ContactFactory(),
            category=None,
            sub_category=None,
            status=self.open_status,
            assigned_to=target,
            manager=self.manager_user,
        )
        uncat_empty = Issue.objects.create(
            contact=ContactFactory(),
            category="",
            sub_category=None,
            status=self.open_status,
            assigned_to=target,
            manager=self.manager_user,
        )
        l_no_sub = Issue.objects.create(
            contact=ContactFactory(),
            category="L",
            sub_category=None,
            status=self.open_status,
            assigned_to=target,
            manager=self.manager_user,
        )
        closed_delivery = self._issue(target, status=self.closed_status)
        other_delivery = self._issue(other, status=self.open_status)

        closed_history_before = closed_delivery.history.count()
        unselected_history_before = unselected_billing.history.count()

        # Empty selected_pairs releases nothing.
        self.assertEqual(release_user_issues(target, done_by=self.admin_user, selected_pairs=[]), [])

        released_ids = release_user_issues(
            target,
            done_by=self.admin_user,
            selected_pairs=[("L", self.subcategory.pk), ("", None), ("L", None)],
        )
        self.assertCountEqual(
            released_ids,
            [selected_delivery.pk, uncat_null.pk, uncat_empty.pk, l_no_sub.pk],
        )

        for issue in (selected_delivery, uncat_null, uncat_empty, l_no_sub):
            issue.refresh_from_db()
            self.assertIsNone(issue.assigned_to)

        unselected_billing.refresh_from_db()
        closed_delivery.refresh_from_db()
        other_delivery.refresh_from_db()
        self.assertEqual(unselected_billing.assigned_to, target)
        self.assertEqual(unselected_billing.history.count(), unselected_history_before)
        self.assertEqual(closed_delivery.assigned_to, target)
        self.assertEqual(closed_delivery.history.count(), closed_history_before)
        self.assertEqual(other_delivery.assigned_to, other)


class CommunityManagerReleaseViewsTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        sync_groups(app_labels=["core"])
        cls.gdc_group = Group.objects.get(name="GDC")
        cls.gdc_managers_group = Group.objects.get(name="Administradores GDC")
        cls.admins_group = Group.objects.get(name="Admins")

        cls.open_status = IssueStatus.objects.create(name="Open", is_terminal=False)
        cls.closed_status = IssueStatus.objects.create(name="Closed", is_terminal=True)
        cls.subcat_delivery = IssueSubcategory.objects.create(name="Delivery", category="L")
        cls.subcat_billing = IssueSubcategory.objects.create(name="Billing", category="S")

        cls.gdc_manager_only = User.objects.create_user(username="gdc-manager", password="x", is_staff=True)
        cls.gdc_manager_only.groups.add(cls.gdc_managers_group)

        cls.admin_without_gdc = User.objects.create_user(username="plain-admin", password="x", is_staff=True)
        cls.admin_without_gdc.groups.add(cls.admins_group)

        cls.admin_gdc_manager = User.objects.create_user(username="admin-gdc", password="x", is_staff=True)
        cls.admin_gdc_manager.groups.add(cls.admins_group, cls.gdc_managers_group)

        cls.superuser = User.objects.create_superuser(username="super-gdc", password="x", email="super@example.com")

        cls.creator = User.objects.create_user(username="creator", password="x", is_staff=True)

    def _issue(self, assigned_to, status=None, sub_category=None, next_action_date=None):
        subcat = sub_category or self.subcat_delivery
        return Issue.objects.create(
            contact=ContactFactory(),
            category=subcat.category,
            sub_category=subcat,
            status=status if status is not None else self.open_status,
            assigned_to=assigned_to,
            manager=self.creator,
            next_action_date=next_action_date,
        )

    def test_anonymous_redirects_to_login(self):
        url = reverse("community_manager_release_issues", args=[self.gdc_manager_only.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_non_admin_gdc_manager_sees_outside_block_without_button_and_gets_403_on_release(self):
        inactive_user = User.objects.create_user(username="inactive-op", password="x", is_staff=True, is_active=False)
        issue = self._issue(inactive_user)

        self.client.force_login(self.gdc_manager_only)
        overview_response = self.client.get(reverse("community_manager_overview"))
        self.assertEqual(overview_response.status_code, 200)
        self.assertContains(overview_response, "inactive-op")
        release_url = reverse("community_manager_release_issues", args=[inactive_user.pk])
        self.assertNotContains(overview_response, release_url)

        self.assertEqual(self.client.get(release_url).status_code, 403)
        self.assertEqual(self.client.post(release_url).status_code, 403)
        issue.refresh_from_db()
        self.assertEqual(issue.assigned_to, inactive_user)

    def test_admin_without_gdc_manage_permission_gets_403(self):
        target = User.objects.create_user(username="op-1", password="x", is_staff=True)
        issue = self._issue(target)

        self.client.force_login(self.admin_without_gdc)
        release_url = reverse("community_manager_release_issues", args=[target.pk])
        self.assertEqual(self.client.get(release_url).status_code, 403)
        self.assertEqual(self.client.post(release_url).status_code, 403)
        issue.refresh_from_db()
        self.assertEqual(issue.assigned_to, target)

    def test_admin_overview_shows_button_only_when_user_has_open_issues(self):
        busy_member = User.objects.create_user(username="busy-op", password="x", is_staff=True)
        busy_member.groups.add(self.gdc_group)
        self._issue(busy_member)

        idle_member = User.objects.create_user(username="idle-op", password="x", is_staff=True)
        idle_member.groups.add(self.gdc_group)

        self.client.force_login(self.admin_gdc_manager)
        response = self.client.get(reverse("community_manager_overview"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("community_manager_release_issues", args=[busy_member.pk]))
        self.assertNotContains(response, reverse("community_manager_release_issues", args=[idle_member.pk]))

    def test_get_confirmation_is_read_only_and_post_releases_outside_user_to_dashboard_pool(self):
        inactive_user = User.objects.create_user(
            username="departed-op",
            first_name="Luis",
            last_name="Gómez",
            password="x",
            is_staff=True,
            is_active=False,
        )
        open_delivery = self._issue(inactive_user, sub_category=self.subcat_delivery)
        open_billing = self._issue(inactive_user, sub_category=self.subcat_billing)
        closed_issue = self._issue(inactive_user, status=self.closed_status, sub_category=self.subcat_delivery)

        release_url = reverse("community_manager_release_issues", args=[inactive_user.pk])
        self.client.force_login(self.admin_gdc_manager)

        dashboard_before = self.client.get(reverse("community_manager_dashboard")).context["grand_totals"]["total"]

        get_response = self.client.get(release_url)
        self.assertEqual(get_response.status_code, 200)
        self.assertContains(get_response, "Luis Gómez")
        self.assertContains(get_response, "Delivery")
        self.assertContains(get_response, "Billing")
        self.assertEqual(get_response.context["breakdown"]["total"], 2)

        # GET must not modify any issue.
        open_delivery.refresh_from_db()
        open_billing.refresh_from_db()
        self.assertEqual(open_delivery.assigned_to, inactive_user)
        self.assertEqual(open_billing.assigned_to, inactive_user)

        post_response = self.client.post(release_url, follow=True)
        self.assertRedirects(post_response, reverse("community_manager_overview"))
        outside_usernames = [row["username"] for row in post_response.context["outside_team_data"]]
        self.assertNotIn("departed-op", outside_usernames)
        self.assertNotContains(post_response, "departed-op")

        open_delivery.refresh_from_db()
        open_billing.refresh_from_db()
        closed_issue.refresh_from_db()
        self.assertIsNone(open_delivery.assigned_to)
        self.assertIsNone(open_billing.assigned_to)
        self.assertEqual(open_delivery.manager, self.creator)
        self.assertEqual(closed_issue.assigned_to, inactive_user)

        dashboard_response = self.client.get(reverse("community_manager_dashboard"))
        self.assertEqual(dashboard_response.status_code, 200)
        self.assertEqual(dashboard_response.context["grand_totals"]["total"], dashboard_before + 2)

    def test_outside_team_block_hidden_when_empty(self):
        # Clear any pre-existing outside-team open issues inside this test transaction so we verify the empty state.
        gdc_ids = list(get_gdc_users().values_list("pk", flat=True))
        Issue.objects.exclude(status__is_terminal=True).filter(assigned_to__isnull=False).exclude(
            assigned_to_id__in=gdc_ids
        ).delete()

        self.client.force_login(self.admin_gdc_manager)
        response = self.client.get(reverse("community_manager_overview"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["outside_team_data"], [])
        self.assertNotContains(response, "Open issues of people outside the team")

    def test_superuser_can_release_issues(self):
        target = User.objects.create_user(username="op-super", password="x", is_staff=True)
        target.groups.add(self.gdc_group)
        issue = self._issue(target)

        self.client.force_login(self.superuser)
        response = self.client.post(reverse("community_manager_release_issues", args=[target.pk]))
        self.assertEqual(response.status_code, 302)
        issue.refresh_from_db()
        self.assertIsNone(issue.assigned_to)

    def test_outside_team_block_renders_even_when_no_active_gdc_users_exist(self):
        # Remove GDC permissions from all active users in this test.
        User.objects.filter(groups=self.gdc_managers_group).update(is_active=False)
        self.superuser.is_active = True
        self.superuser.save(update_fields=["is_active"])

        inactive_user = User.objects.create_user(username="sole-orphan", password="x", is_active=False)
        self._issue(inactive_user)

        self.client.force_login(self.superuser)
        response = self.client.get(reverse("community_manager_overview"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["team_data"], [])
        outside_usernames = [row["username"] for row in response.context["outside_team_data"]]
        self.assertIn("sole-orphan", outside_usernames)
        self.assertContains(response, "sole-orphan")
        self.assertContains(response, reverse("community_manager_release_issues", args=[inactive_user.pk]))

    def test_outside_team_uses_constant_query_count(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        self.client.force_login(self.admin_gdc_manager)

        orphan_1 = User.objects.create_user(username="orphan-1", password="x", is_active=False)
        self._issue(orphan_1)

        with CaptureQueriesContext(connection) as q_one:
            response_one = self.client.get(reverse("community_manager_overview"))
        self.assertEqual(response_one.status_code, 200)
        count_one = len(response_one.context["outside_team_data"])

        for idx in range(2, 5):
            u = User.objects.create_user(username=f"orphan-{idx}", password="x", is_active=False)
            self._issue(u)

        with CaptureQueriesContext(connection) as q_four:
            response_four = self.client.get(reverse("community_manager_overview"))

        self.assertEqual(response_four.status_code, 200)
        self.assertEqual(len(response_four.context["outside_team_data"]), count_one + 3)
        self.assertEqual(len(q_four), len(q_one))

    def test_get_confirmation_renders_checked_selection_checkboxes(self):
        target = User.objects.create_user(username="op-checkboxes", password="x", is_staff=True)
        target.groups.add(self.gdc_group)
        self._issue(target, sub_category=self.subcat_delivery)
        self._issue(target, sub_category=self.subcat_billing)

        self.client.force_login(self.admin_gdc_manager)
        response = self.client.get(reverse("community_manager_release_issues", args=[target.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="selection_mode" value="1"')
        self.assertContains(response, f'value="L:{self.subcat_delivery.pk}"')
        self.assertContains(response, f'value="S:{self.subcat_billing.pk}"')
        self.assertContains(response, 'id="select-all-issues"')

    def test_post_partial_selection_releases_only_selected_subcategory(self):
        target = User.objects.create_user(username="op-partial", password="x", is_staff=True)
        target.groups.add(self.gdc_group)
        open_delivery = self._issue(target, sub_category=self.subcat_delivery)
        open_billing = self._issue(target, sub_category=self.subcat_billing)

        self.client.force_login(self.admin_gdc_manager)
        dashboard_before = self.client.get(reverse("community_manager_dashboard")).context["grand_totals"]["total"]

        release_url = reverse("community_manager_release_issues", args=[target.pk])
        response = self.client.post(
            release_url,
            {"selection_mode": "1", "selection": [f"L:{self.subcat_delivery.pk}"]},
        )
        self.assertRedirects(response, reverse("community_manager_overview"))

        open_delivery.refresh_from_db()
        open_billing.refresh_from_db()
        self.assertIsNone(open_delivery.assigned_to)
        self.assertEqual(open_billing.assigned_to, target)

        dashboard_response = self.client.get(reverse("community_manager_dashboard"))
        self.assertEqual(dashboard_response.context["grand_totals"]["total"], dashboard_before + 1)

    def test_post_empty_or_malformed_selection_returns_200_with_error_and_releases_nothing(self):
        target = User.objects.create_user(username="op-invalid-sel", password="x", is_staff=True)
        target.groups.add(self.gdc_group)
        open_issue = self._issue(target, sub_category=self.subcat_delivery)

        self.client.force_login(self.admin_gdc_manager)
        release_url = reverse("community_manager_release_issues", args=[target.pk])

        empty_resp = self.client.post(release_url, {"selection_mode": "1"})
        self.assertEqual(empty_resp.status_code, 200)
        self.assertTrue(empty_resp.context["selection_error"])
        open_issue.refresh_from_db()
        self.assertEqual(open_issue.assigned_to, target)

        bad_resp = self.client.post(release_url, {"selection_mode": "1", "selection": ["L:not-an-int"]})
        self.assertEqual(bad_resp.status_code, 200)
        self.assertTrue(bad_resp.context["selection_error"])
        open_issue.refresh_from_db()
        self.assertEqual(open_issue.assigned_to, target)
