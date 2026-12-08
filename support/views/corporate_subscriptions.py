from datetime import date

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Count, Q, Sum
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import DetailView, ListView

from core.mixins import BreadcrumbsMixin
from core.models import Subscription


class CorporateSubscriptionPermissionMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Same permission as creating a corporate subscription."""

    def test_func(self):
        return self.request.user.has_perm("core.can_add_corporate_subscription")


class CorporateSubscriptionListView(CorporateSubscriptionPermissionMixin, BreadcrumbsMixin, ListView):
    """
    Every corporate subscription with its seats and affiliates, and the totals of the active ones. The counts come
    from annotations: no query per row.
    """

    template_name = "subscriptions/corporate_subscription_list.html"
    context_object_name = "corporate_subscriptions"
    paginate_by = 50
    page_kwarg = "p"

    def breadcrumbs(self):
        return [
            {"label": _("Home"), "url": reverse("home")},
            {"label": _("Corporate subscriptions"), "url": reverse("corporate_subscription_list")},
        ]

    def get_queryset(self):
        queryset = (
            Subscription.objects.filter(type="C")
            .select_related("contact")
            .prefetch_related("products")
            .annotate(
                active_affiliates=Count("affiliate_subscriptions", filter=Q(affiliate_subscriptions__active=True)),
            )
        )
        if self.request.GET.get("status") != "all":
            queryset = queryset.filter(active=True)
        search = self.request.GET.get("q", "").strip()
        if search:
            queryset = queryset.filter(Q(contact__name__icontains=search) | Q(contact__last_name__icontains=search))
        return queryset.order_by("-active", "contact__name", "id")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for subscription in context["corporate_subscriptions"]:
            # The corporate subscription itself takes one of the seats
            subscription.free_slots = subscription.number_of_subscriptions - subscription.active_affiliates - 1
        active_corporates = Subscription.objects.filter(type="C", active=True)
        totals = active_corporates.aggregate(count=Count("id"), seats=Sum("number_of_subscriptions"))
        totals["seats"] = totals["seats"] or 0
        totals["affiliates"] = Subscription.objects.filter(
            type="A", active=True, parent_subscription__in=active_corporates
        ).count()
        totals["free_slots"] = totals["seats"] - totals["count"] - totals["affiliates"]
        context.update(
            {
                "totals": totals,
                "today": date.today(),
                "status": self.request.GET.get("status", "active"),
                "q": self.request.GET.get("q", ""),
            }
        )
        return context


class CorporateSubscriptionDetailView(CorporateSubscriptionPermissionMixin, BreadcrumbsMixin, DetailView):
    """A corporate subscription with its active affiliates and, apart, the ones that already ended."""

    template_name = "subscriptions/corporate_subscription_detail.html"
    context_object_name = "corporate_subscription"
    pk_url_kwarg = "subscription_id"

    def get_queryset(self):
        return Subscription.objects.filter(type="C").select_related("contact").prefetch_related("products")

    def breadcrumbs(self):
        return [
            {"label": _("Home"), "url": reverse("home")},
            {"label": _("Corporate subscriptions"), "url": reverse("corporate_subscription_list")},
            {"label": self.object.contact.get_full_name(), "url": ""},
        ]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        affiliates = self.object.affiliate_subscriptions.select_related("contact").order_by("start_date", "id")
        active_affiliates = [affiliate for affiliate in affiliates if affiliate.active]
        context.update(
            {
                "active_affiliates": active_affiliates,
                "inactive_affiliates": [affiliate for affiliate in affiliates if not affiliate.active],
                # The corporate subscription itself takes one of the seats
                "available_slots": self.object.number_of_subscriptions - len(active_affiliates) - 1,
                "today": date.today(),
            }
        )
        return context
