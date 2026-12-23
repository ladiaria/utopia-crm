from collections import Counter, defaultdict

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext
from django.views.generic import TemplateView

from core.mixins import BreadcrumbsMixin
from core.models import Campaign
from core.templatetags.core_tags import in_group
from support.services.campaign_statuses import (
    keep_contacts_in_one_campaign,
    pending_activities_by_contact_and_campaign,
    shared_campaign_statuses,
)


class SharedCampaignContactsView(LoginRequiredMixin, UserPassesTestMixin, BreadcrumbsMixin, TemplateView):
    """
    Contacts still to be worked in more than one active campaign, for a manager to choose which one each stays in.

    `?campaigns=1-2` narrows the list to the contacts that are in all of those campaigns.
    Access: superusers and the 'Managers' and 'Admins' groups.
    """

    template_name = "campaign_management/shared_campaign_contacts.html"
    paginate_by = 50
    combinations_shown = 10

    def test_func(self):
        return in_group(self.request.user, "Managers")

    def breadcrumbs(self):
        return [
            {"url": reverse("home"), "label": _("Home")},
            {"url": reverse("campaign_management"), "label": _("Campaign Management")},
            {"label": _("Contacts in several campaigns"), "url": reverse("shared_campaign_contacts")},
        ]

    def filtered_campaign_ids(self):
        return {int(pk) for pk in self.request.GET.get("campaigns", "").split("-") if pk.isdecimal()}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        campaigns_by_contact = defaultdict(set)
        for contact_id, campaign_id in shared_campaign_statuses().values_list("contact_id", "campaign_id"):
            campaigns_by_contact[contact_id].add(campaign_id)

        campaign_ids = set().union(*campaigns_by_contact.values())
        campaigns = {campaign.pk: campaign for campaign in Campaign.objects.filter(pk__in=campaign_ids)}
        contacts_per_combination = Counter(tuple(sorted(ids)) for ids in campaigns_by_contact.values())
        selected = self.filtered_campaign_ids()
        contacts_per_campaign = Counter(pk for ids in campaigns_by_contact.values() for pk in ids)

        # Contacts with the same campaigns go together, so that a whole combination can be decided at once.
        contact_ids = sorted(
            (contact_id for contact_id, ids in campaigns_by_contact.items() if selected <= ids),
            key=lambda contact_id: (
                -contacts_per_combination[tuple(sorted(campaigns_by_contact[contact_id]))],
                sorted(campaigns_by_contact[contact_id]),
                contact_id,
            ),
        )
        page_obj = Paginator(contact_ids, self.paginate_by).get_page(self.request.GET.get("p"))
        contacts = self.get_contacts(page_obj.object_list)
        campaigns_in_page = {ccs.campaign_id for contact in contacts for ccs in contact["statuses"]}

        context.update(
            {
                "total": len(campaigns_by_contact),
                "filtered_total": len(contact_ids),
                "combinations": [
                    {
                        "campaigns": [campaigns[pk] for pk in ids],
                        "key": "-".join(map(str, ids)),
                        "count": count,
                        "selected": set(ids) == selected,
                    }
                    for ids, count in contacts_per_combination.most_common(self.combinations_shown)
                ],
                "campaign_options": sorted(
                    ({"campaign": campaigns[pk], "count": count} for pk, count in contacts_per_campaign.items()),
                    key=lambda option: option["campaign"].name.lower(),
                ),
                "selected_campaigns": sorted(
                    Campaign.objects.filter(pk__in=selected), key=lambda campaign: campaign.name.lower()
                ),
                "selected_key": self.request.GET.get("campaigns", "") if selected else "",
                "campaigns_in_page": sorted(
                    (campaigns[pk] for pk in campaigns_in_page), key=lambda campaign: campaign.name.lower()
                ),
                "contacts": contacts,
                "page_obj": page_obj,
            }
        )
        return context

    def get_contacts(self, contact_ids):
        """The contacts of the page, in order, each with its open campaign statuses and their pending activity."""
        activities = pending_activities_by_contact_and_campaign(contact_ids)
        statuses = defaultdict(list)
        for ccs in (
            shared_campaign_statuses()
            .filter(contact_id__in=contact_ids)
            .select_related("contact", "campaign", "seller")
            .order_by("campaign__priority", "campaign__name")
        ):
            ccs.pending_activity = activities.get((ccs.contact_id, ccs.campaign_id))
            statuses[ccs.contact_id].append(ccs)
        return [
            {
                "contact": statuses[contact_id][0].contact,
                "statuses": statuses[contact_id],
                "campaign_ids": "-".join(str(ccs.campaign_id) for ccs in statuses[contact_id]),
            }
            for contact_id in contact_ids
            if contact_id in statuses
        ]

    def get_decisions(self):
        """`{contact id: (campaign to keep, campaigns to leave)}` of the contacts with a campaign chosen."""
        decisions = {}
        for name, keep_id in self.request.POST.items():
            contact_id = name.removeprefix("keep-")
            if contact_id == name or not contact_id.isdecimal() or not keep_id.isdecimal():
                continue
            shown = self.request.POST.get(f"shown-{contact_id}", "")
            shown_ids = [int(pk) for pk in shown.split("-") if pk.isdecimal()]
            decisions[int(contact_id)] = (int(keep_id), shown_ids)
        return decisions

    def post(self, request, *args, **kwargs):
        decisions = self.get_decisions()
        if not decisions:
            messages.warning(request, _("No contact had a campaign chosen: nothing was changed."))
            return redirect(request.get_full_path())

        result = keep_contacts_in_one_campaign(decisions, done_by=request.user)
        decided = len(result["decided"])
        if decided:
            text = ngettext(
                "%(count)d contact was left in a single campaign.",
                "%(count)d contacts were left in a single campaign.",
                decided,
            ) % {"count": decided}
            if result["activities"]:
                text += " " + ngettext(
                    "%(count)d pending activity of the other campaigns was deleted.",
                    "%(count)d pending activities of the other campaigns were deleted.",
                    result["activities"],
                ) % {"count": result["activities"]}
            messages.success(request, text)
        if result["skipped"]:
            messages.warning(
                request,
                _(
                    "These contacts were not changed, because someone worked them or moved them in the meantime: "
                    "%(contacts)s."
                )
                % {"contacts": ", ".join(map(str, result["skipped"]))},
            )
        return redirect(request.get_full_path())
