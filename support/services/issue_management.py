"""
What was done to handle issues, for the community manager reports: closed issues by operator and by subcategory, and
invoices paid after their expiration date.

Two things count as a management action: a completed activity of the issue, and a change to its progress text. Both take
their author and date from the history: Activity.created_by is not filled in for the activities of issues, and the
progress is a single field that people keep adding to.

Every function runs a fixed number of queries, whatever the number of issues or invoices.
"""

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import date
from itertools import groupby
from operator import itemgetter
from statistics import median

from django.db.models import F, Q, TextField, Value
from django.db.models.functions import MD5, Coalesce

from core.models import Activity
from invoicing.models import Invoice
from support.models import Issue

# Invoicing and collections: the issues where a debt is handled
DEBT_ISSUE_CATEGORIES = ("I", "M")

# Upper limit, in days late, of each row of the late payments table. The last row has no limit.
LATE_DAYS_BUCKETS = (7, 15, 30, 45, 60, 90, 120)


def _progress_history(issue_ids):
    """
    Yield (issue_id, rows) with the history of each issue, oldest first. Each row is (assigned_to_id, author_id, day,
    progress_changed). The progress is compared by its hash, so the texts are not loaded.

    ``issue_ids`` is a list, not a queryset: with a subquery the planner walks the whole history table.
    """
    empty_hash = "d41d8cd98f00b204e9800998ecf8427e"  # md5 of ""
    progress_hash = MD5(Coalesce("progress", Value(""), output_field=TextField()))
    records = (
        Issue.history.filter(id__in=issue_ids)
        .order_by("id", "history_date", "history_id")
        .values_list("id", "assigned_to_id", "history_user_id", "history_date", progress_hash)
    )
    for issue_id, issue_records in groupby(records.iterator(chunk_size=5000), key=itemgetter(0)):
        rows = []
        previous_hash = empty_hash
        for _id, assigned_to_id, author_id, history_date, current_hash in issue_records:
            rows.append((assigned_to_id, author_id, history_date.date(), current_hash != previous_hash))
            previous_hash = current_hash
        yield issue_id, rows


def _authored_activities(issue_ids):
    """
    Yield (issue_id, author_id, day) for the completed activities of the issues, with the author and the day of the
    record that created each one.
    """
    issue_by_activity = dict(Activity.objects.filter(status="C", issue__in=issue_ids).values_list("id", "issue_id"))
    records = Activity.history.filter(id__in=list(issue_by_activity), history_type="+")
    for activity_id, author_id, history_date in records.values_list("id", "history_user_id", "history_date"):
        yield issue_by_activity[activity_id], author_id, history_date.date()


def closed_issues(closed_from, closed_to, category=None, sub_category=None, assigned_to=None):
    """Return the issues in a terminal status that were closed between two dates, both included."""
    issues = Issue.objects.filter(status__is_terminal=True, closing_date__range=(closed_from, closed_to))
    if category:
        issues = issues.filter(category=category)
    if sub_category:
        issues = issues.filter(sub_category=sub_category)
    if assigned_to:
        issues = issues.filter(assigned_to=assigned_to)
    return issues


def measure_closed_issues(issues):
    """
    Return a dict per assigned issue of ``issues`` with what its assignee did, from the day it was assigned to them:
    ``activities``, ``progress_notes``, ``actions`` (both together), ``assigned_on`` and ``days`` until it was closed.

    When an issue changed hands, only the last person's last stretch counts. Unassigned issues are left out.
    """
    assigned = issues.filter(assigned_to__isnull=False)
    rows = {
        row["id"]: {**row, "assigned_on": None, "activities": 0, "progress_notes": 0}
        for row in assigned.order_by("closing_date", "id").values(
            "id",
            "contact_id",
            "category",
            "sub_category_id",
            "closing_date",
            "assigned_to_id",
            sub_category_name=F("sub_category__name"),
            status_name=F("status__name"),
            username=F("assigned_to__username"),
            first_name=F("assigned_to__first_name"),
            last_name=F("assigned_to__last_name"),
        )
    }
    issue_ids = list(rows)

    for issue_id, history in _progress_history(issue_ids):
        row = rows[issue_id]
        assignee_id = row["assigned_to_id"]
        stretch = []
        for record in reversed(history):
            if record[0] != assignee_id:
                break
            stretch.append(record)
        if stretch:
            row["assigned_on"] = stretch[-1][2]
            row["progress_notes"] = sum(
                1 for _assignee, author_id, _day, changed in stretch if changed and author_id == assignee_id
            )

    for issue_id, author_id, day in _authored_activities(issue_ids):
        row = rows[issue_id]
        if author_id != row["assigned_to_id"]:
            continue
        # By day: an issue created already assigned gets its first activity in the same request
        if row["assigned_on"] is None or day >= row["assigned_on"]:
            row["activities"] += 1

    for row in rows.values():
        row["actions"] = row["activities"] + row["progress_notes"]
        row["days"] = max((row["closing_date"] - row["assigned_on"]).days, 0) if row["assigned_on"] else None
    return list(rows.values())


def summarize_issues(measured, key):
    """
    Group the result of measure_closed_issues() by ``key(row)``. Returns {key: totals}, with the number of issues, the
    ones without any action and the averages of activities, progress notes and days.
    """
    groups = defaultdict(list)
    for row in measured:
        groups[key(row)].append(row)
    return {group: _issue_totals(rows) for group, rows in groups.items()}


def _issue_totals(rows):
    total = len(rows)
    without_actions = sum(1 for row in rows if not row["actions"])
    days = [row["days"] for row in rows if row["days"] is not None]
    return {
        "total": total,
        "without_actions": without_actions,
        "without_actions_pct": 100 * without_actions / total if total else 0,
        "avg_activities": sum(row["activities"] for row in rows) / total if total else 0,
        "avg_progress_notes": sum(row["progress_notes"] for row in rows) / total if total else 0,
        "avg_days": sum(days) / len(days) if days else None,
        "median_days": median(days) if days else None,
    }


def issue_totals(measured):
    """Return the same totals as summarize_issues() for all the rows together."""
    return _issue_totals(measured)


def _invoices_in_range(issued_from=None, issued_to=None, payment_type=None):
    invoices = Invoice.objects.filter(canceled=False)
    if issued_from:
        invoices = invoices.filter(creation_date__gte=issued_from)
    if issued_to:
        invoices = invoices.filter(creation_date__lte=issued_to)
    if payment_type:
        invoices = invoices.filter(payment_type=payment_type)
    return invoices


def late_paid_invoices(issued_from=None, issued_to=None, paid_from=None, paid_to=None, payment_type=None):
    """Return the invoices that were paid after their expiration date."""
    invoices = _invoices_in_range(issued_from, issued_to, payment_type).filter(
        Q(paid=True) | Q(debited=True), payment_date__gt=F("expiration_date")
    )
    if paid_from:
        invoices = invoices.filter(payment_date__gte=paid_from)
    if paid_to:
        invoices = invoices.filter(payment_date__lte=paid_to)
    return invoices


def unpaid_expired_invoices(issued_from=None, issued_to=None, payment_type=None):
    """Return the expired invoices that are still owed: the ones the late payments report cannot show."""
    return _invoices_in_range(issued_from, issued_to, payment_type).filter(
        paid=False, debited=False, uncollectible=False, expiration_date__lt=date.today()
    )


def measure_late_invoices(invoices):
    """
    Return a dict per invoice with ``days_late`` and what was done about the contact's debt between the expiration date
    and the payment, both included: ``activities``, ``progress_notes`` and ``actions`` (both together).

    Invoices and issues are not linked, so the actions are the ones on any invoicing or collections issue of the
    contact. Two invoices late at the same time share them.
    """
    rows = list(
        invoices.order_by("payment_date", "id").values(
            "id", "contact_id", "creation_date", "expiration_date", "payment_date", "payment_type", "amount"
        )
    )
    if not rows:
        return rows

    # Only the issues that were open at some point between the first expiration date and the last payment
    issue_contacts = dict(
        Issue.objects.filter(
            Q(closing_date__isnull=True) | Q(closing_date__gte=min(row["expiration_date"] for row in rows)),
            category__in=DEBT_ISSUE_CATEGORIES,
            contact__in={row["contact_id"] for row in rows},
            date_created__lte=max(row["payment_date"] for row in rows),
        ).values_list("id", "contact_id")
    )
    issue_ids = list(issue_contacts)

    progress_days = defaultdict(list)
    for issue_id, history in _progress_history(issue_ids):
        for assigned_to_id, author_id, day, changed in history:
            # Only the person in charge: anyone else who edits the text is not the one handling the debt
            if changed and author_id is not None and author_id == assigned_to_id:
                progress_days[issue_contacts[issue_id]].append(day)

    activity_days = defaultdict(list)
    for issue_id, author_id, day in _authored_activities(issue_ids):
        if author_id is not None:
            activity_days[issue_contacts[issue_id]].append(day)

    for days in (*progress_days.values(), *activity_days.values()):
        days.sort()

    for row in rows:
        row["days_late"] = (row["payment_date"] - row["expiration_date"]).days
        row["activities"] = _count_between(activity_days.get(row["contact_id"]), row)
        row["progress_notes"] = _count_between(progress_days.get(row["contact_id"]), row)
        row["actions"] = row["activities"] + row["progress_notes"]
    return rows


def _count_between(days, row):
    if not days:
        return 0
    return bisect_right(days, row["payment_date"]) - bisect_left(days, row["expiration_date"])


def late_invoices_points(measured):
    """Return the scatter chart points: [{x: days late, y: actions, count: invoices}, ...]."""
    counts = Counter((row["days_late"], row["actions"]) for row in measured)
    return [{"x": days, "y": actions, "count": count} for (days, actions), count in sorted(counts.items())]


def late_invoices_by_bucket(measured):
    """
    Group the result of measure_late_invoices() by days late. ``cumulative_pct`` is, out of the invoices paid without
    any action, how many had already been paid by the end of the bucket.
    """
    buckets = [
        {"from": low, "to": high, "total": 0, "without_actions": 0, "with_actions": 0, "actions": 0}
        for low, high in zip((1, *(limit + 1 for limit in LATE_DAYS_BUCKETS)), (*LATE_DAYS_BUCKETS, None))
    ]
    for row in measured:
        bucket = buckets[bisect_left(LATE_DAYS_BUCKETS, row["days_late"])]
        bucket["total"] += 1
        bucket["actions"] += row["actions"]
        bucket["with_actions" if row["actions"] else "without_actions"] += 1

    all_without_actions = sum(bucket["without_actions"] for bucket in buckets)
    accumulated = 0
    for bucket in buckets:
        accumulated += bucket["without_actions"]
        bucket["cumulative_pct"] = 100 * accumulated / all_without_actions if all_without_actions else None
        bucket["avg_actions"] = bucket["actions"] / bucket["total"] if bucket["total"] else None
    return buckets
