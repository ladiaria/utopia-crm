import csv
import io
from datetime import date, datetime, timedelta

from django.contrib.auth.models import Permission, User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from support.models import Issue, IssueStatus, IssueSubcategory
from support.services.issue_management import (
    closed_issues,
    late_invoices_by_bucket,
    late_invoices_points,
    late_paid_invoices,
    measure_closed_issues,
    measure_late_invoices,
    unpaid_expired_invoices,
)
from tests.factories import ActivityFactory, ContactFactory, InvoiceFactory

TODAY = date.today()


def days_ago(days):
    return TODAY - timedelta(days=days)


class ReportTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.open_status = IssueStatus.objects.create(name="Open", is_terminal=False)
        cls.solved = IssueStatus.objects.create(name="Solved", is_terminal=True)
        cls.unsolved = IssueStatus.objects.create(name="Unsolved", is_terminal=True)
        cls.debt = IssueSubcategory.objects.create(name="Debt", category="I")
        cls.delivery = IssueSubcategory.objects.create(name="Delivery", category="L")
        cls.ana = User.objects.create_user("ana", first_name="Ana", last_name="Paz", is_staff=True)
        cls.beto = User.objects.create_user("beto", is_staff=True)
        cls.manager = User.objects.create_user("manager", is_staff=True)
        cls.manager.user_permissions.add(Permission.objects.get(codename="can_manage_community_console"))

    def _record(self, instance, author, days):
        """Date the last history record of ``instance`` ``days`` ago, as made by ``author``."""
        record = instance.history.latest("history_id")
        record.history_user = author
        record.history_date = datetime.combine(days_ago(days), datetime.min.time())
        record.save()

    def _change(self, issue, author, days, **fields):
        for name, value in fields.items():
            setattr(issue, name, value)
        issue.save()
        self._record(issue, author, days)

    def _issue(self, assigned_to=None, days=20, contact=None, sub_category=None, author=None):
        sub_category = sub_category or self.debt
        issue = Issue.objects.create(
            contact=contact or ContactFactory(),
            category=sub_category.category,
            sub_category=sub_category,
            status=self.open_status,
            assigned_to=assigned_to,
        )
        # auto_now_add ignores the value on creation, and a second save() would add a history record
        issue.date_created = days_ago(days)
        Issue.objects.filter(pk=issue.pk).update(date_created=issue.date_created)
        self._record(issue, author, days)
        return issue

    def _activity(self, issue, author, days, status="C"):
        activity = ActivityFactory(contact=issue.contact, issue=issue, activity_type="C", status=status)
        self._record(activity, author, days)
        return activity

    def _close(self, issue, days=0, status=None, author=None):
        issue.status, issue.closing_date = status or self.solved, days_ago(days)
        issue.save()
        self._record(issue, author, days)


class ClosedIssuesTestCase(ReportTestCase):
    def _measure(self, **filters):
        return {row["id"]: row for row in measure_closed_issues(closed_issues(days_ago(30), TODAY, **filters))}

    def test_counts_activities_and_progress_changes_of_the_operator(self):
        issue = self._issue(days=20)
        self._change(issue, self.manager, 15, assigned_to=self.ana)
        self._activity(issue, self.ana, 12)
        self._change(issue, self.ana, 10, progress="Called, no answer")
        self._change(issue, self.ana, 8, progress="Called, no answer. Will pay")
        self._change(issue, self.ana, 7, next_action_date=TODAY)  # not a progress change
        self._close(issue, days=5)

        row = self._measure()[issue.pk]

        self.assertEqual((row["activities"], row["progress_notes"], row["actions"]), (1, 2, 3))
        self.assertEqual(row["assigned_on"], days_ago(15))
        self.assertEqual(row["days"], 10)

    def test_leaves_out_what_others_did_and_pending_activities(self):
        issue = self._issue(assigned_to=self.ana)
        self._activity(issue, self.beto, 10)
        self._activity(issue, self.ana, 10, status="P")
        self._change(issue, self.beto, 9, progress="Written by someone else")
        self._change(issue, None, 8, progress="Written by a process")
        self._close(issue)

        self.assertEqual(self._measure()[issue.pk]["actions"], 0)

    def test_only_the_last_stretch_of_the_last_operator_counts(self):
        issue = self._issue(assigned_to=self.ana, days=25)
        self._change(issue, self.ana, 24, progress="First time")
        self._activity(issue, self.ana, 24)
        self._change(issue, self.manager, 20, assigned_to=self.beto)
        self._change(issue, self.beto, 19, progress="Beto's")
        self._change(issue, self.manager, 6, assigned_to=self.ana)
        self._change(issue, self.ana, 5, progress="Second time")
        self._close(issue, days=2)

        row = self._measure()[issue.pk]

        self.assertEqual((row["activities"], row["progress_notes"], row["days"]), (0, 1, 4))

    def test_progress_written_when_the_issue_is_created_counts(self):
        issue = Issue.objects.create(
            contact=ContactFactory(), category="I", status=self.open_status, assigned_to=self.ana, progress="Called"
        )
        self._record(issue, self.ana, 3)
        self._close(issue)

        self.assertEqual(self._measure()[issue.pk]["progress_notes"], 1)

    def test_filters_and_issues_left_out(self):
        in_debt = self._issue(assigned_to=self.ana)
        in_delivery = self._issue(assigned_to=self.beto, sub_category=self.delivery)
        unassigned, still_open, old = self._issue(), self._issue(assigned_to=self.ana), self._issue(self.ana, days=60)
        for issue in (in_debt, in_delivery, unassigned):
            self._close(issue)
        self._close(old, days=40)

        self.assertEqual(set(self._measure()), {in_debt.pk, in_delivery.pk})
        self.assertEqual(set(self._measure(category="L")), {in_delivery.pk})
        self.assertEqual(set(self._measure(sub_category=self.debt)), {in_debt.pk})
        self.assertEqual(set(self._measure(assigned_to=self.beto)), {in_delivery.pk})
        self.assertNotIn(still_open.pk, self._measure())

    def test_queries_do_not_grow_with_the_issues(self):
        def closed_with_activity():
            issue = self._issue(assigned_to=self.ana)
            self._activity(issue, self.ana, 3)
            self._close(issue)

        closed_with_activity()
        with CaptureQueriesContext(connection) as with_one:
            self._measure()
        for _i in range(4):
            closed_with_activity()
        with self.assertNumQueries(len(with_one)):
            self.assertEqual(len(self._measure()), 5)


class ClosedIssuesViewTestCase(ReportTestCase):
    def setUp(self):
        self.url = reverse("community_manager_history")
        self.client.force_login(self.manager)
        worked, untouched, failed = (self._issue(assigned_to=self.ana) for _i in range(3))
        self._activity(worked, self.ana, 5)
        self._close(worked)
        self._close(untouched)
        self._close(failed, status=self.unsolved)
        self._close(self._issue())

    def test_groups_by_operator_and_final_status(self):
        response = self.client.get(self.url)

        self.assertEqual(response.context["totals"]["total"], 3)
        self.assertEqual(response.context["totals"]["without_actions"], 2)
        self.assertEqual(response.context["unassigned_count"], 1)
        (group,) = response.context["by_operator"]
        self.assertEqual(group["label"], "Ana Paz (ana)")
        statuses = [(name, totals["total"]) for name, totals in group["statuses"]]
        self.assertEqual(statuses, [("Solved", 2), ("Unsolved", 1)])
        (group,) = response.context["by_subcategory"]
        self.assertEqual(group["label"], "Debt")

    def test_csv_has_one_row_per_issue(self):
        response = self.client.get(self.url, {"closed_from": days_ago(5), "closed_to": TODAY, "format": "csv"})

        rows = list(csv.reader(io.StringIO(response.content.decode())))
        self.assertEqual(len(rows), 4)
        self.assertEqual(sorted(row[9] for row in rows[1:]), ["0", "0", "1"])

    def test_dates_the_wrong_way_round_show_an_error(self):
        response = self.client.get(self.url, {"closed_from": TODAY, "closed_to": days_ago(5)})

        self.assertIn("closed_to", response.context["form"].errors)
        self.assertNotIn("totals", response.context)

    def test_needs_the_permission(self):
        self.client.force_login(self.ana)
        for name in ("community_manager_history", "community_manager_late_payments"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)


class LatePaymentsTestCase(ReportTestCase):
    def _invoice(self, expired=30, paid=10, contact=None, **kwargs):
        kwargs.setdefault("paid", paid is not None)
        return InvoiceFactory(
            contact=contact or ContactFactory(),
            creation_date=days_ago(expired + 14),
            expiration_date=days_ago(expired),
            payment_date=days_ago(paid) if paid is not None else None,
            **kwargs,
        )

    def _measure(self, **filters):
        return {row["id"]: row for row in measure_late_invoices(late_paid_invoices(**filters))}

    def test_only_invoices_paid_after_the_expiration_date(self):
        late = self._invoice()
        debited_late = self._invoice(paid=5, debited=True)
        self._invoice(expired=30, paid=30)
        self._invoice(paid=None)
        self._invoice(canceled=True)

        measured = self._measure()

        self.assertEqual(set(measured), {late.pk, debited_late.pk})
        self.assertEqual(measured[late.pk]["days_late"], 20)
        self.assertEqual(unpaid_expired_invoices().count(), 1)

    def test_actions_between_the_expiration_date_and_the_payment(self):
        invoice = self._invoice(expired=30, paid=10)
        issue = self._issue(assigned_to=self.ana, days=40, contact=invoice.contact)
        self._change(issue, self.ana, 35, progress="Before the expiration date")
        self._activity(issue, self.beto, 30)
        self._change(issue, self.ana, 20, progress="Called")
        self._change(issue, self.beto, 15, progress="Not in charge")
        self._activity(issue, self.ana, 10)
        self._activity(issue, self.ana, 9)
        other = self._issue(assigned_to=self.ana, days=40, contact=invoice.contact, sub_category=self.delivery)
        self._activity(other, self.ana, 20)

        row = self._measure()[invoice.pk]

        self.assertEqual((row["activities"], row["progress_notes"], row["actions"]), (2, 1, 3))

    def test_filters_by_issue_and_payment_dates(self):
        old, recent = self._invoice(expired=100, paid=50), self._invoice(expired=30, paid=10)

        self.assertEqual(set(self._measure(issued_from=days_ago(60))), {recent.pk})
        self.assertEqual(set(self._measure(issued_to=days_ago(60))), {old.pk})
        self.assertEqual(set(self._measure(paid_from=days_ago(20))), {recent.pk})
        self.assertEqual(set(self._measure(paid_to=days_ago(20))), {old.pk})

    def test_points_and_buckets(self):
        rows = [{"days_late": days, "actions": actions} for days, actions in ((1, 0), (7, 0), (8, 2), (8, 2), (500, 0))]

        self.assertEqual(late_invoices_points(rows)[2], {"x": 8, "y": 2, "count": 2})
        buckets = late_invoices_by_bucket(rows)
        self.assertEqual([bucket["total"] for bucket in buckets], [2, 2, 0, 0, 0, 0, 0, 1])
        self.assertEqual((buckets[1]["from"], buckets[1]["to"], buckets[1]["with_actions"]), (8, 15, 2))
        self.assertAlmostEqual(buckets[0]["cumulative_pct"], 200 / 3)
        self.assertEqual(buckets[-1]["cumulative_pct"], 100)

    def test_view_and_csv(self):
        self.client.force_login(self.manager)
        url = reverse("community_manager_late_payments")
        self._invoice()
        self._invoice(paid=None)

        response = self.client.get(url)
        self.assertEqual(response.context["total"], 1)
        self.assertEqual(response.context["unpaid_count"], 1)
        self.assertContains(response, "late-payments-points")

        response = self.client.get(url, {"paid_from": days_ago(20)})
        self.assertNotIn("unpaid_count", response.context)

        response = self.client.get(url, {"paid_from": days_ago(20), "format": "csv"})
        rows = list(csv.reader(io.StringIO(response.content.decode())))
        self.assertEqual((len(rows), rows[1][5]), (2, "20"))

    def test_view_needs_a_start_date(self):
        self.client.force_login(self.manager)

        response = self.client.get(reverse("community_manager_late_payments"), {"paid_to": TODAY})

        self.assertTrue(response.context["form"].non_field_errors())
        self.assertNotIn("total", response.context)

    def test_activities_made_by_a_process_do_not_count(self):
        invoice = self._invoice()
        issue = self._issue(assigned_to=self.ana, days=40, contact=invoice.contact)
        self._activity(issue, None, 20)

        self.assertEqual(self._measure()[invoice.pk]["actions"], 0)
