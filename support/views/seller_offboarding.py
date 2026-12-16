from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin, UserPassesTestMixin
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView

from core.choices import RELEASABLE_CAMPAIGN_STATUSES
from core.mixins import BreadcrumbsMixin
from core.models import Activity, Campaign, ContactCampaignStatus
from support.forms import SellerOffboardingForm
from support.models import Seller
from support.services.seller_offboarding import (
    PENDING_AGENDA_STATUSES,
    offboard_seller,
    open_resolution_q,
    release_seller_campaign_contacts,
    seller_offboarding_preview,
)


class AdminsOnlyMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        user = self.request.user
        return user.is_superuser or user.groups.filter(name="Admins").exists()


class SellerOffboardingPermissionMixin(LoginRequiredMixin, PermissionRequiredMixin):
    permission_required = "support.can_offboard_seller"


class SellerOffboardingListView(SellerOffboardingPermissionMixin, BreadcrumbsMixin, TemplateView):
    """
    Lists active internal sellers with their open campaign contacts and pending agendas so an authorized user can
    choose one to offboard or release contacts by campaign.
    """

    template_name = "release_seller_contacts.html"

    def breadcrumbs(self):
        return [
            {"url": reverse("home"), "label": _("Home")},
            {"url": reverse("campaign_management"), "label": _("Campaign Management")},
            {"label": _("Offboard seller"), "url": reverse("release_seller_contacts")},
        ]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        sellers = list(Seller.objects.filter(internal=True).select_related("user", "shift").order_by("name"))
        seller_ids = [seller.pk for seller in sellers]

        open_contacts_by_seller = dict(
            ContactCampaignStatus.objects.filter(
                seller_id__in=seller_ids,
                campaign__active=True,
                status__in=RELEASABLE_CAMPAIGN_STATUSES,
            )
            .filter(open_resolution_q())
            .values("seller_id")
            .annotate(count=Count("id"))
            .values_list("seller_id", "count")
        )
        pending_agendas_by_seller = dict(
            Activity.objects.filter(
                seller_id__in=seller_ids,
                campaign__active=True,
                status__in=PENDING_AGENDA_STATUSES,
            )
            .values("seller_id")
            .annotate(count=Count("id"))
            .values_list("seller_id", "count")
        )

        for seller in sellers:
            seller.open_contacts_count = open_contacts_by_seller.get(seller.pk, 0)
            seller.pending_agendas_count = pending_agendas_by_seller.get(seller.pk, 0)

        context["seller_list"] = sellers
        return context


class SellerOffboardingConfirmView(SellerOffboardingPermissionMixin, BreadcrumbsMixin, TemplateView):
    """
    GET shows what will move when offboarding a seller and asks who receives pending agendas.
    POST performs the offboarding inside a transaction.
    """

    template_name = "seller_offboarding_confirm.html"

    def dispatch(self, request, *args, **kwargs):
        self.seller = get_object_or_404(Seller, pk=kwargs["seller_id"])
        return super().dispatch(request, *args, **kwargs)

    def breadcrumbs(self):
        return [
            {"url": reverse("home"), "label": _("Home")},
            {"url": reverse("campaign_management"), "label": _("Campaign Management")},
            {"label": _("Offboard seller"), "url": reverse("release_seller_contacts")},
            {"label": self.seller.name},
        ]

    def get(self, request, *args, **kwargs):
        preview = seller_offboarding_preview(self.seller)
        form = SellerOffboardingForm(seller=self.seller, require_agenda_seller=bool(preview["total_agendas"]))
        return render(
            request,
            self.template_name,
            {
                "seller": self.seller,
                "preview": preview,
                "form": form,
                "breadcrumbs": self.breadcrumbs(),
            },
        )

    def post(self, request, *args, **kwargs):
        preview = seller_offboarding_preview(self.seller)
        form = SellerOffboardingForm(
            request.POST,
            seller=self.seller,
            require_agenda_seller=bool(preview["total_agendas"]),
        )
        if form.is_valid():
            agenda_seller = form.cleaned_data.get("agenda_seller")
            try:
                result = offboard_seller(self.seller, agenda_seller=agenda_seller, done_by=request.user)
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                released_count = len(result["released_ccs_ids"])
                reassigned_ccs_count = len(result["reassigned_ccs_ids"])
                reassigned_agendas_count = len(result["reassigned_agenda_ids"])
                if reassigned_agendas_count and agenda_seller:
                    messages.success(
                        request,
                        _(
                            "%(seller)s was offboarded: %(released)d contacts returned to the pool, "
                            "%(agendas)d agendas and %(with_agenda)d campaign contacts reassigned to %(target)s."
                        )
                        % {
                            "seller": self.seller.name,
                            "released": released_count,
                            "agendas": reassigned_agendas_count,
                            "with_agenda": reassigned_ccs_count,
                            "target": agenda_seller.name,
                        },
                    )
                else:
                    messages.success(
                        request,
                        _("%(seller)s was offboarded: %(released)d contacts returned to the pool.")
                        % {
                            "seller": self.seller.name,
                            "released": released_count,
                        },
                    )
                return redirect("release_seller_contacts")

        return render(
            request,
            self.template_name,
            {
                "seller": self.seller,
                "preview": preview,
                "form": form,
                "breadcrumbs": self.breadcrumbs(),
            },
        )


class ReleaseSellerContactsByCampaignView(SellerOffboardingPermissionMixin, BreadcrumbsMixin, TemplateView):
    """
    Releases open campaign contacts (without pending agendas) from a seller for a single active campaign,
    without deactivating the seller.
    """

    template_name = "release_seller_contacts_by_campaign.html"

    def dispatch(self, request, *args, **kwargs):
        self.seller = get_object_or_404(Seller, pk=kwargs["seller_id"])
        return super().dispatch(request, *args, **kwargs)

    def breadcrumbs(self):
        return [
            {"url": reverse("home"), "label": _("Home")},
            {"url": reverse("campaign_management"), "label": _("Campaign Management")},
            {"label": _("Offboard seller"), "url": reverse("release_seller_contacts")},
            {"label": self.seller.name},
        ]

    def get(self, request, *args, **kwargs):
        if kwargs.get("campaign_id") is not None:
            return HttpResponseNotAllowed(["POST"])

        preview = seller_offboarding_preview(self.seller)
        campaigns = [c for c in preview["campaigns"] if c["to_release"] > 0 or c["with_agenda"] > 0]
        return render(
            request,
            self.template_name,
            {
                "seller": self.seller,
                "campaigns": campaigns,
                "breadcrumbs": self.breadcrumbs(),
            },
        )

    def post(self, request, *args, **kwargs):
        campaign_id = kwargs.get("campaign_id")
        if campaign_id is None:
            return HttpResponseNotAllowed(["GET"])

        campaign = get_object_or_404(Campaign, pk=campaign_id, active=True)
        result = release_seller_campaign_contacts(seller=self.seller, campaign=campaign, done_by=request.user)
        released_count = len(result["released_ccs_ids"])
        messages.success(
            request,
            _("%(count)d contacts of %(seller)s were released from campaign %(campaign)s.")
            % {
                "count": released_count,
                "seller": self.seller.name,
                "campaign": campaign.name,
            },
        )
        return redirect("release_seller_contacts_by_campaign", seller_id=self.seller.id)
