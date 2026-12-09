import csv

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import DetailView, ListView

from core.mixins import BreadcrumbsMixin
from support.models import IssueReleaseLog
from support.services.community_issues import describe_selected_pairs
from support.services.issue_history import user_label
from support.views.seller_offboarding import AdminsOnlyMixin


class IssueReleaseLogPermissionMixin(AdminsOnlyMixin, PermissionRequiredMixin):
    permission_required = "support.can_manage_community_console"


def _base_breadcrumbs():
    return [
        {"url": reverse("home"), "label": _("Home")},
        {"url": reverse("community_manager_dashboard"), "label": _("Community manager dashboard")},
        {"url": reverse("community_manager_overview"), "label": _("Team overview")},
    ]


class IssueReleaseLogListView(IssueReleaseLogPermissionMixin, BreadcrumbsMixin, ListView):
    """Every release of a user's open issues, newest first."""

    template_name = "issue_release_log_list.html"
    context_object_name = "release_logs"
    paginate_by = 50
    page_kwarg = "p"  # components/_pagination.html builds its links with "p"

    def get_queryset(self):
        return IssueReleaseLog.objects.select_related("done_by", "released_user")

    def breadcrumbs(self):
        return _base_breadcrumbs() + [{"label": _("Issue releases")}]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for release_log in context["release_logs"]:
            release_log.selection_labels = (
                describe_selected_pairs(release_log.selected_pairs) if release_log.selected_pairs is not None else None
            )
        return context


class IssueReleaseLogDetailView(IssueReleaseLogPermissionMixin, BreadcrumbsMixin, DetailView):
    """
    The issues of one release and where they are now (status and assignee), so it is easy to check whether they
    were already handed out again. ``?format=csv`` downloads the same list.
    """

    template_name = "issue_release_log_detail.html"
    context_object_name = "release_log"
    pk_url_kwarg = "release_log_id"

    def get_object(self, queryset=None):
        if not hasattr(self, "_release_log"):
            self._release_log = get_object_or_404(
                IssueReleaseLog.objects.select_related("done_by", "released_user"), pk=self.kwargs["release_log_id"]
            )
        return self._release_log

    def get_issues(self):
        return (
            self.get_object()
            .issues.select_related("contact", "status", "sub_category", "assigned_to")
            .order_by("date", "id")
        )

    def breadcrumbs(self):
        release_log = self.get_object()
        return _base_breadcrumbs() + [
            {"url": reverse("issue_release_log_list"), "label": _("Issue releases")},
            {"label": f"{release_log.released_username} · {release_log.date:%d/%m/%Y %H:%M}"},
        ]

    def get(self, request, *args, **kwargs):
        if request.GET.get("format") == "csv":
            return self.render_csv()
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        release_log = self.object
        issues = list(self.get_issues())
        context["issues"] = issues
        context["reassigned_count"] = sum(1 for issue in issues if issue.assigned_to_id is not None)
        context["selection_labels"] = (
            describe_selected_pairs(release_log.selected_pairs) if release_log.selected_pairs is not None else None
        )
        return context

    def render_csv(self):
        release_log = self.get_object()
        response = HttpResponse(content_type="text/csv")
        filename = f"issue_release_{release_log.released_username}_{release_log.date:%Y%m%d_%H%M}.csv"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        writer = csv.writer(response)
        writer.writerow(
            [
                _("Issue"),
                _("Date"),
                _("Contact ID"),
                _("Contact"),
                _("Category"),
                _("Subcategory"),
                _("Status now"),
                _("Currently assigned to"),
                _("Next action date"),
                _("Released on"),
                _("Released by"),
            ]
        )
        released_on = f"{release_log.date:%d/%m/%Y %H:%M}"
        released_by = user_label(release_log.done_by) or ""
        for issue in self.get_issues():
            writer.writerow(
                [
                    issue.id,
                    f"{issue.date:%d/%m/%Y}",
                    issue.contact_id,
                    issue.contact.get_full_name(),
                    issue.get_category(),
                    issue.sub_category.name if issue.sub_category else "",
                    issue.status.name if issue.status else "",
                    user_label(issue.assigned_to) or "",
                    f"{issue.next_action_date:%d/%m/%Y}" if issue.next_action_date else "",
                    released_on,
                    released_by,
                ]
            )
        return response
