from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView

from core.mixins import BreadcrumbsMixin
from support.models import Issue
from support.services.issue_history import issue_history_entries
from support.views.seller_offboarding import AdminsOnlyMixin


class IssueHistoryView(AdminsOnlyMixin, BreadcrumbsMixin, TemplateView):
    """
    Readable change history of one issue, newest first: who changed what, when, and why (if a reason was recorded).
    Only for Admins and superusers.
    """

    template_name = "issue_history.html"

    def get_issue(self):
        if not hasattr(self, "_issue"):
            self._issue = get_object_or_404(Issue.objects.select_related("contact"), pk=self.kwargs["issue_id"])
        return self._issue

    def breadcrumbs(self):
        issue = self.get_issue()
        return [
            {"url": reverse("home"), "label": _("Home")},
            {"url": reverse("contact_list"), "label": _("Contacts")},
            {"url": reverse("contact_detail", args=[issue.contact.id]), "label": issue.contact.get_full_name()},
            {"url": reverse("view_issue", args=[issue.id]), "label": _("Issue #{}").format(issue.id)},
            {"label": _("History")},
        ]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        issue = self.get_issue()
        context["issue"] = issue
        context["entries"] = issue_history_entries(issue)
        return context
