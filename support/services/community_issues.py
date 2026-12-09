import logging
from datetime import date

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.utils.translation import gettext as _
from simple_history.utils import bulk_update_with_history

from support.choices import get_issue_categories
from support.models import Issue, IssueReleaseLog, IssueSubcategory

logger = logging.getLogger(__name__)


def is_admin(user):
    """Return True if the user is authenticated and either a superuser or in the Admins group."""
    return bool(user and user.is_authenticated and (user.is_superuser or user.groups.filter(name="Admins").exists()))


def get_gdc_users():
    """Return active users who can access the community management console (directly or via a group)."""
    return User.objects.filter(
        Q(user_permissions__codename="can_access_community_console")
        | Q(groups__permissions__codename="can_access_community_console"),
        is_active=True,
    ).distinct()


def open_issues_assigned_to(user):
    """Return non-terminal issues (including those with no status) currently assigned to the given user or user ID."""
    return Issue.objects.filter(assigned_to=user).exclude(status__is_terminal=True)


def build_user_issues_breakdown(user_issues, today=None, category_dict=None):
    """
    Aggregate an open-issue queryset into category/subcategory counts and date buckets.

    Returns a dict with ``categories`` (sorted by category name) plus ``overdue``, ``today_count``,
    ``future``, ``no_date``, and ``total`` sums.
    """
    if today is None:
        today = date.today()
    if category_dict is None:
        category_dict = dict(get_issue_categories())

    breakdown_data = (
        user_issues.values("category", "sub_category__id", "sub_category__name")
        .annotate(
            overdue=Count("id", filter=Q(next_action_date__lt=today)),
            today_count=Count("id", filter=Q(next_action_date=today)),
            future=Count("id", filter=Q(next_action_date__gt=today)),
            no_date=Count("id", filter=Q(next_action_date__isnull=True)),
            total=Count("id"),
        )
        .order_by("category", "sub_category__name")
    )

    user_categories = {}
    for row in breakdown_data:
        cat_key = row["category"] or ""
        if cat_key not in user_categories:
            user_categories[cat_key] = {
                "name": category_dict.get(cat_key, _("Uncategorized")),
                "key": cat_key,
                "subcategories": [],
                "overdue": 0,
                "today_count": 0,
                "future": 0,
                "no_date": 0,
                "total": 0,
            }
        cat = user_categories[cat_key]
        sub_id = row["sub_category__id"]
        cat["subcategories"].append(
            {
                "id": sub_id,
                "name": row["sub_category__name"] or _("No subcategory"),
                "selection_key": f"{cat_key}:{sub_id if sub_id is not None else ''}",
                "overdue": row["overdue"],
                "today_count": row["today_count"],
                "future": row["future"],
                "no_date": row["no_date"],
                "total": row["total"],
            }
        )
        cat["overdue"] += row["overdue"]
        cat["today_count"] += row["today_count"]
        cat["future"] += row["future"]
        cat["no_date"] += row["no_date"]
        cat["total"] += row["total"]

    sorted_categories = sorted(user_categories.values(), key=lambda c: c["name"])
    return {
        "categories": sorted_categories,
        "overdue": sum(c["overdue"] for c in sorted_categories),
        "today_count": sum(c["today_count"] for c in sorted_categories),
        "future": sum(c["future"] for c in sorted_categories),
        "no_date": sum(c["no_date"] for c in sorted_categories),
        "total": sum(c["total"] for c in sorted_categories),
    }


def outside_team_open_issues(gdc_user_ids, today=None):
    """
    Return open-issue summary rows for users outside ``gdc_user_ids`` (inactive or lacking console permission).
    """
    if today is None:
        today = date.today()

    rows = (
        Issue.objects.exclude(status__is_terminal=True)
        .filter(assigned_to__isnull=False)
        .exclude(assigned_to_id__in=gdc_user_ids)
        .values(
            "assigned_to",
            "assigned_to__username",
            "assigned_to__first_name",
            "assigned_to__last_name",
            "assigned_to__is_active",
            "assigned_to__is_staff",
        )
        .annotate(
            overdue=Count("id", filter=Q(next_action_date__lt=today)),
            today_count=Count("id", filter=Q(next_action_date=today)),
            future=Count("id", filter=Q(next_action_date__gt=today)),
            no_date=Count("id", filter=Q(next_action_date__isnull=True)),
            total=Count("id"),
        )
        .order_by("assigned_to__username")
    )

    result = []
    for row in rows:
        first_name = row["assigned_to__first_name"] or ""
        last_name = row["assigned_to__last_name"] or ""
        full_name = f"{first_name} {last_name}".strip() or row["assigned_to__username"]
        result.append(
            {
                "user_id": row["assigned_to"],
                "username": row["assigned_to__username"],
                "full_name": full_name,
                "is_active": row["assigned_to__is_active"],
                "is_staff": row["assigned_to__is_staff"],
                "overdue": row["overdue"],
                "today_count": row["today_count"],
                "future": row["future"],
                "no_date": row["no_date"],
                "total": row["total"],
            }
        )
    return result


def parse_category_subcategory_selections(raw_values):
    """
    Parse ``"<category_key>:<sub_category_id_or_empty>"`` strings into deduplicated ``(cat_key, sub_id)`` tuples.
    """
    pairs = []
    seen = set()
    for value in raw_values:
        cat_key, sep, sub_raw = value.partition(":")
        if not sep:
            raise ValidationError(_("Invalid selection."))
        if sub_raw == "":
            sub_id = None
        else:
            try:
                sub_id = int(sub_raw)
            except ValueError as exc:
                raise ValidationError(_("Invalid selection.")) from exc
        pair = (cat_key, sub_id)
        if pair not in seen:
            seen.add(pair)
            pairs.append(pair)
    return pairs


def filter_issues_by_pairs(queryset, pairs):
    """Filter an issue queryset to rows matching any ``(category_key, sub_category_id)`` pair."""
    if not pairs:
        return queryset.none()
    combined = None
    for cat_key, sub_id in pairs:
        cat_q = (Q(category__isnull=True) | Q(category="")) if cat_key == "" else Q(category=cat_key)
        sub_q = Q(sub_category__isnull=True) if sub_id is None else Q(sub_category_id=sub_id)
        pair_q = cat_q & sub_q
        combined = pair_q if combined is None else (combined | pair_q)
    return queryset.filter(combined)


def describe_selected_pairs(pairs):
    """Readable labels ("Category / Subcategory") for the ``selected_pairs`` stored in an ``IssueReleaseLog``."""
    category_dict = dict(get_issue_categories())
    sub_ids = [sub_id for _cat, sub_id in pairs if sub_id is not None]
    sub_names = dict(IssueSubcategory.objects.filter(pk__in=sub_ids).values_list("pk", "name"))
    labels = []
    for cat_key, sub_id in pairs:
        cat_label = category_dict.get(cat_key, _("Uncategorized")) if cat_key else _("Uncategorized")
        sub_label = sub_names.get(sub_id, f"#{sub_id}") if sub_id is not None else _("No subcategory")
        labels.append(f"{cat_label} / {sub_label}")
    return labels


@transaction.atomic
def release_user_issues(user, done_by=None, selected_pairs=None):
    """
    Unassign open (non-terminal) issues currently assigned to ``user``.

    When ``selected_pairs`` is provided, only issues matching those ``(category, sub_category_id)`` pairs are
    released (an empty list releases nothing). Leaves terminal issues, ``Issue.manager``, and the user's
    account/permissions untouched. Records history per issue via ``bulk_update_with_history``, keeps an
    ``IssueReleaseLog`` with the released issues, and returns the released issue IDs.
    """
    if selected_pairs is not None:
        if len(selected_pairs) == 0:
            return []
        base_qs = filter_issues_by_pairs(open_issues_assigned_to(user), selected_pairs)
    else:
        base_qs = open_issues_assigned_to(user)

    issues = list(base_qs.select_for_update(of=("self",)))
    released_ids = [issue.pk for issue in issues]

    if issues:
        for issue in issues:
            issue.assigned_to = None
        reason = _("Open issues released from %(username)s") % {"username": user.username}
        bulk_update_with_history(
            issues,
            Issue,
            ["assigned_to"],
            batch_size=500,
            default_user=done_by,
            default_change_reason=reason[:100],
        )
        release_log = IssueReleaseLog.objects.create(
            done_by=done_by,
            released_user=user,
            released_username=user.username,
            issue_count=len(released_ids),
            selected_pairs=[list(pair) for pair in selected_pairs] if selected_pairs is not None else None,
        )
        release_log.issues.add(*released_ids)

    done_by_repr = f"{done_by.username} ({done_by.pk})" if done_by else "unknown"
    logger.info(
        "Released open issues for user %s (%s) by %s | selected_pairs=%s | released_issue_ids=%s",
        user.username,
        user.pk,
        done_by_repr,
        selected_pairs,
        released_ids,
    )
    return released_ids
