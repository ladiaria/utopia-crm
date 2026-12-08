from datetime import date

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _, ngettext
from django.views.generic import TemplateView

from core.mixins import BreadcrumbsMixin
from support.services.community_issues import (
    build_user_issues_breakdown,
    get_gdc_users,
    open_issues_assigned_to,
    parse_category_subcategory_selections,
    release_user_issues,
)
from support.views.seller_offboarding import AdminsOnlyMixin


class CommunityManagerReleaseIssuesView(AdminsOnlyMixin, PermissionRequiredMixin, BreadcrumbsMixin, TemplateView):
    """
    Confirmation and execution view for releasing all open (non-terminal) issues of a user
    back to the community manager unassigned pool.
    """

    template_name = "community_manager_release_confirm.html"
    permission_required = "support.can_manage_community_console"

    def get_target_user(self):
        if not hasattr(self, "_target_user"):
            self._target_user = get_object_or_404(User, pk=self.kwargs["user_id"])
        return self._target_user

    def breadcrumbs(self):
        return [
            {"url": reverse("home"), "label": _("Home")},
            {"url": reverse("community_manager_dashboard"), "label": _("Community manager dashboard")},
            {"url": reverse("community_manager_overview"), "label": _("Team overview")},
            {"label": _("Release issues")},
        ]

    def _build_context(self, selected_keys=None, selection_error=None):
        target_user = self.get_target_user()
        today = date.today()
        breakdown = build_user_issues_breakdown(open_issues_assigned_to(target_user), today=today)
        is_in_gdc_team = get_gdc_users().filter(pk=target_user.pk).exists()
        return {
            "target_user": target_user,
            "breakdown": breakdown,
            "is_in_gdc_team": is_in_gdc_team,
            "selected_keys": selected_keys,
            "selection_error": selection_error,
            "breadcrumbs": self.breadcrumbs(),
        }

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, self._build_context())

    def post(self, request, *args, **kwargs):
        target_user = self.get_target_user()
        raw_selections = request.POST.getlist("selection")
        selection_submitted = "selection_mode" in request.POST or bool(raw_selections)

        if selection_submitted:
            if not raw_selections:
                return render(
                    request,
                    self.template_name,
                    self._build_context(
                        selected_keys=set(),
                        selection_error=_("Select at least one category or subcategory to release."),
                    ),
                )
            try:
                selected_pairs = parse_category_subcategory_selections(raw_selections)
            except ValidationError as exc:
                return render(
                    request,
                    self.template_name,
                    self._build_context(
                        selected_keys=set(),
                        selection_error=exc.messages[0],
                    ),
                )
        else:
            selected_pairs = None

        released_ids = release_user_issues(target_user, done_by=request.user, selected_pairs=selected_pairs)
        count = len(released_ids)
        display_name = target_user.get_full_name() or target_user.username
        if count:
            messages.success(
                request,
                ngettext(
                    "%(count)d open issue of %(user)s was returned to the unassigned pool.",
                    "%(count)d open issues of %(user)s were returned to the unassigned pool.",
                    count,
                )
                % {"count": count, "user": display_name},
            )
        else:
            messages.info(
                request,
                _("%(user)s had no open issues to release.") % {"user": display_name},
            )
        return redirect("community_manager_overview")
