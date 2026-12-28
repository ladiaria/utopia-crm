import csv
from datetime import date, timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import HttpResponse
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView

from core.mixins import BreadcrumbsMixin
from support.choices import get_issue_categories
from support.forms import ClosedIssuesReportForm, LatePaymentsReportForm
from support.services.issue_management import (
    closed_issues,
    issue_totals,
    late_invoices_by_bucket,
    late_invoices_points,
    late_paid_invoices,
    measure_closed_issues,
    measure_late_invoices,
    summarize_issues,
    unpaid_expired_invoices,
)

CLOSED_ISSUES_DEFAULT_DAYS = 30
LATE_PAYMENTS_DEFAULT_DAYS = 180

# The few invoices paid later than this would squash the rest of the chart. They are still in the table and the CSV.
CHART_MAX_DAYS_LATE = 180


class CommunityManagerReportView(LoginRequiredMixin, PermissionRequiredMixin, BreadcrumbsMixin, TemplateView):
    """
    Base of the community manager's reports: a form with GET filters, that starts with default dates, and the same data
    as a CSV with ``?format=csv``.
    """

    permission_required = "support.can_manage_community_console"
    form_class = None
    report_name = None

    def breadcrumbs(self):
        return [
            {"url": reverse("home"), "label": _("Home")},
            {"url": reverse("community_manager_dashboard"), "label": _("Community manager dashboard")},
            {"label": self.report_name},
        ]

    def default_filters(self):
        raise NotImplementedError

    def render_csv(self, filters):
        raise NotImplementedError

    def report_context(self, filters):
        raise NotImplementedError

    def get_form(self):
        params = self.request.GET.dict()
        params.pop("format", None)
        return self.form_class(params or self.default_filters())

    def get(self, request, *args, **kwargs):
        self.form = self.get_form()
        if self.form.is_valid() and request.GET.get("format") == "csv":
            return self.render_csv(self.form.cleaned_data)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = self.form
        if self.form.is_valid():
            context.update(self.report_context(self.form.cleaned_data))
            filters = {name: value for name, value in self.form.data.items() if value}
            context["csv_url"] = f"?{urlencode({**filters, 'format': 'csv'})}"
        return context

    def csv_response(self, filename, header, rows):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="{filename}_{date.today():%Y%m%d}.csv"'
        writer = csv.writer(response)
        writer.writerow(header)
        writer.writerows(rows)
        return response


def _operator_label(row):
    full_name = f"{row['first_name']} {row['last_name']}".strip()
    return f"{full_name} ({row['username']})" if full_name else row["username"]


def _group_with_statuses(measured, group_key):
    """
    Return [(key, totals, [(status, totals), ...]), ...]: the totals of each group and, inside it, of each final status,
    from most to least issues.
    """
    statuses = {}
    by_status = summarize_issues(measured, lambda row: (group_key(row), row["status_name"]))
    for (key, status_name), totals in by_status.items():
        statuses.setdefault(key, []).append((status_name, totals))
    return [
        (key, totals, sorted(statuses[key], key=lambda item: -item[1]["total"]))
        for key, totals in summarize_issues(measured, group_key).items()
    ]


class ClosedIssuesReportView(CommunityManagerReportView):
    """Closed issues by subcategory and by operator, split by final status, with what the operator did on them."""

    template_name = "community_manager_history.html"
    form_class = ClosedIssuesReportForm
    report_name = _("Closed issues history")

    def default_filters(self):
        today = date.today()
        return {"closed_from": today - timedelta(days=CLOSED_ISSUES_DEFAULT_DAYS), "closed_to": today}

    def get_measured(self, filters):
        return measure_closed_issues(closed_issues(**filters))

    def report_context(self, filters):
        measured = self.get_measured(filters)
        categories = dict(get_issue_categories())

        by_subcategory = [
            {
                "label": sub_category_name or _("No subcategory"),
                "detail": categories.get(category, _("Uncategorized")),
                "totals": totals,
                "statuses": statuses,
            }
            for (category, sub_category_name), totals, statuses in _group_with_statuses(
                measured, lambda row: (row["category"], row["sub_category_name"])
            )
        ]
        by_subcategory.sort(key=lambda group: (str(group["detail"]), -group["totals"]["total"]))

        operator_filters = {name: value for name, value in self.form.data.items() if value}
        by_operator = [
            {
                "label": label,
                "url": f"?{urlencode({**operator_filters, 'assigned_to': user_id})}",
                "totals": totals,
                "statuses": statuses,
            }
            for (user_id, label), totals, statuses in _group_with_statuses(
                measured, lambda row: (row["assigned_to_id"], _operator_label(row))
            )
        ]
        by_operator.sort(key=lambda group: -group["totals"]["total"])

        # With an operator chosen there are none to tell apart
        unassigned_count = 0
        if not filters["assigned_to"]:
            unassigned_count = closed_issues(**filters).filter(assigned_to__isnull=True).count()

        return {
            "totals": issue_totals(measured),
            "by_subcategory": by_subcategory,
            "by_operator": by_operator,
            "unassigned_count": unassigned_count,
        }

    def render_csv(self, filters):
        categories = dict(get_issue_categories())
        header = [
            _("Issue"),
            _("Contact ID"),
            _("Category"),
            _("Subcategory"),
            _("Final status"),
            _("Operator"),
            _("Assigned on"),
            _("Closing date"),
            _("Days until closed"),
            _("Activities"),
            _("Progress notes"),
        ]
        rows = (
            [
                row["id"],
                row["contact_id"],
                categories.get(row["category"], ""),
                row["sub_category_name"] or "",
                row["status_name"],
                _operator_label(row),
                f"{row['assigned_on']:%d/%m/%Y}" if row["assigned_on"] else "",
                f"{row['closing_date']:%d/%m/%Y}",
                row["days"] if row["days"] is not None else "",
                row["activities"],
                row["progress_notes"],
            ]
            for row in self.get_measured(filters)
        )
        return self.csv_response("closed_issues", header, rows)


class LatePaymentsReportView(CommunityManagerReportView):
    """Invoices paid after their expiration date: how late, and how many management actions there were before."""

    template_name = "community_manager_late_payments.html"
    form_class = LatePaymentsReportForm
    report_name = _("Invoices paid late")

    def default_filters(self):
        return {"issued_from": date.today() - timedelta(days=LATE_PAYMENTS_DEFAULT_DAYS)}

    def report_context(self, filters):
        measured = measure_late_invoices(late_paid_invoices(**filters))
        points = late_invoices_points(measured)
        without_actions = sum(1 for row in measured if not row["actions"])
        context = {
            "total": len(measured),
            "without_actions": without_actions,
            "with_actions": len(measured) - without_actions,
            "points": [point for point in points if point["x"] <= CHART_MAX_DAYS_LATE],
            "outside_chart": sum(point["count"] for point in points if point["x"] > CHART_MAX_DAYS_LATE),
            "chart_max_days": CHART_MAX_DAYS_LATE,
            "buckets": late_invoices_by_bucket(measured),
        }
        # Filtering by payment date leaves out the unpaid ones by definition
        if not (filters["paid_from"] or filters["paid_to"]):
            context["unpaid_count"] = unpaid_expired_invoices(
                filters["issued_from"], filters["issued_to"], filters["payment_type"]
            ).count()
        return context

    def render_csv(self, filters):
        payment_types = dict(settings.INVOICE_PAYMENT_METHODS)
        header = [
            _("Invoice"),
            _("Contact ID"),
            _("Issued on"),
            _("Expiration Date"),
            _("Payment date"),
            _("Days late"),
            _("Payment method"),
            _("Amount"),
            _("Activities"),
            _("Progress notes"),
        ]
        rows = (
            [
                row["id"],
                row["contact_id"],
                f"{row['creation_date']:%d/%m/%Y}",
                f"{row['expiration_date']:%d/%m/%Y}",
                f"{row['payment_date']:%d/%m/%Y}",
                row["days_late"],
                payment_types.get(row["payment_type"], row["payment_type"] or ""),
                row["amount"],
                row["activities"],
                row["progress_notes"],
            ]
            for row in measure_late_invoices(late_paid_invoices(**filters))
        )
        return self.csv_response("invoices_paid_late", header, rows)
