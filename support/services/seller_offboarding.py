import logging

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.utils.translation import gettext as _

from core.choices import (
    ACTIVITY_STATUS,
    CLOSED_CAMPAIGN_RESOLUTIONS,
    RELEASABLE_CAMPAIGN_STATUSES,
)
from core.models import Activity, ContactCampaignStatus
from support.models import Issue, Seller

logger = logging.getLogger(__name__)

PENDING_AGENDA_STATUSES = (ACTIVITY_STATUS.PENDING, ACTIVITY_STATUS.DELAYED)


def open_resolution_q():
    """Matches campaign statuses whose resolution has not closed the contact in the campaign."""
    return Q(campaign_resolution__isnull=True) | ~Q(campaign_resolution__in=CLOSED_CAMPAIGN_RESOLUTIONS)


def releasable_campaign_statuses(seller, campaign=None):
    """Open ContactCampaignStatus rows for a seller in active campaigns."""
    qs = ContactCampaignStatus.objects.filter(
        seller=seller,
        campaign__active=True,
        status__in=RELEASABLE_CAMPAIGN_STATUSES,
    ).filter(open_resolution_q())
    if campaign is not None:
        qs = qs.filter(campaign=campaign)
    return qs


def pending_seller_agendas(seller, campaign=None):
    """Pending or delayed activities for a seller in active campaigns."""
    qs = Activity.objects.filter(
        seller=seller,
        campaign__active=True,
        status__in=PENDING_AGENDA_STATUSES,
    )
    if campaign is not None:
        qs = qs.filter(campaign=campaign)
    return qs


def has_pending_agenda_subquery(seller):
    """Exists subquery matching a pending/delayed agenda of this seller for the same contact and active campaign."""
    return Exists(
        Activity.objects.filter(
            seller=seller,
            campaign_id=OuterRef("campaign_id"),
            contact_id=OuterRef("contact_id"),
            campaign__active=True,
            status__in=PENDING_AGENDA_STATUSES,
        )
    )


def seller_offboarding_preview(seller):
    """
    Return what offboarding this seller would move across active campaigns, without modifying anything.
    """
    campaigns_by_id = {}

    ccs_rows = (
        releasable_campaign_statuses(seller)
        .annotate(has_agenda=has_pending_agenda_subquery(seller))
        .values("campaign_id", "campaign__name")
        .annotate(
            to_release=Count("id", filter=Q(has_agenda=False)),
            with_agenda=Count("id", filter=Q(has_agenda=True)),
        )
    )
    for row in ccs_rows:
        campaigns_by_id[row["campaign_id"]] = {
            "campaign_id": row["campaign_id"],
            "campaign_name": row["campaign__name"],
            "to_release": row["to_release"],
            "with_agenda": row["with_agenda"],
            "agendas": 0,
        }

    agenda_rows = pending_seller_agendas(seller).values("campaign_id", "campaign__name").annotate(agendas=Count("id"))
    for row in agenda_rows:
        entry = campaigns_by_id.setdefault(
            row["campaign_id"],
            {
                "campaign_id": row["campaign_id"],
                "campaign_name": row["campaign__name"],
                "to_release": 0,
                "with_agenda": 0,
                "agendas": 0,
            },
        )
        entry["agendas"] = row["agendas"]

    campaigns = sorted(campaigns_by_id.values(), key=lambda c: c["campaign_name"])

    open_issues_count = 0
    if seller.user_id:
        open_issues_count = (
            Issue.objects.filter(assigned_to_id=seller.user_id).exclude(status__is_terminal=True).count()
        )

    return {
        "campaigns": campaigns,
        "total_to_release": sum(c["to_release"] for c in campaigns),
        "total_with_agenda": sum(c["with_agenda"] for c in campaigns),
        "total_agendas": sum(c["agendas"] for c in campaigns),
        "open_issues_count": open_issues_count,
    }


@transaction.atomic
def offboard_seller(seller, agenda_seller=None, done_by=None):
    """
    Offboard a seller across active campaigns:
    - Release open campaign contacts without a pending agenda (seller=None).
    - Reassign pending agendas and their open campaign contacts to agenda_seller.
    - Deactivate the seller (internal=False).
    """
    # Collect IDs before any update so updating Activity.seller does not alter the Exists subquery.
    agenda_ids = list(pending_seller_agendas(seller).values_list("id", flat=True))
    has_agenda = has_pending_agenda_subquery(seller)
    base_ccs = releasable_campaign_statuses(seller)
    reassigned_ccs_ids = list(base_ccs.filter(has_agenda).values_list("id", flat=True))
    released_ccs_ids = list(base_ccs.filter(~has_agenda).values_list("id", flat=True))

    if agenda_ids and agenda_seller is None:
        raise ValidationError(_("You must select a seller to receive the pending agendas."))

    if agenda_seller is not None:
        if agenda_seller.pk == seller.pk:
            raise ValidationError(
                _("The seller receiving the agendas must be different from the seller being offboarded.")
            )
        if not agenda_seller.internal:
            raise ValidationError(_("The seller receiving the agendas must be an active internal seller."))

    if released_ccs_ids:
        ContactCampaignStatus.objects.filter(id__in=released_ccs_ids).update(seller=None)
    if reassigned_ccs_ids:
        ContactCampaignStatus.objects.filter(id__in=reassigned_ccs_ids).update(seller=agenda_seller)
    if agenda_ids:
        Activity.objects.filter(id__in=agenda_ids).update(seller=agenda_seller)

    Seller.objects.filter(pk=seller.pk).update(internal=False)
    seller.internal = False

    done_by_repr = f"{done_by.username} ({done_by.pk})" if done_by else "unknown"
    agenda_seller_repr = f"{agenda_seller.name} ({agenda_seller.pk})" if agenda_seller else "None"
    logger.info(
        "Offboarded seller %s (%s) by %s | agenda_seller=%s | "
        "released_ccs_ids=%s | reassigned_ccs_ids=%s | reassigned_agenda_ids=%s",
        seller.name,
        seller.pk,
        done_by_repr,
        agenda_seller_repr,
        released_ccs_ids,
        reassigned_ccs_ids,
        agenda_ids,
    )

    return {
        "released_ccs_ids": released_ccs_ids,
        "reassigned_ccs_ids": reassigned_ccs_ids,
        "reassigned_agenda_ids": agenda_ids,
    }


@transaction.atomic
def release_seller_campaign_contacts(seller, campaign, done_by=None):
    """
    Release open campaign contacts without a pending agenda for a seller in a single active campaign,
    without deactivating the seller or touching pending agendas.
    """
    released_ccs_ids = list(
        releasable_campaign_statuses(seller, campaign=campaign)
        .filter(~has_pending_agenda_subquery(seller))
        .values_list("id", flat=True)
    )
    if released_ccs_ids:
        ContactCampaignStatus.objects.filter(id__in=released_ccs_ids).update(seller=None)

    done_by_repr = f"{done_by.username} ({done_by.pk})" if done_by else "unknown"
    logger.info(
        "Released campaign contacts for seller %s (%s) in campaign %s (%s) by %s | released_ccs_ids=%s",
        seller.name,
        seller.pk,
        campaign.name,
        campaign.pk,
        done_by_repr,
        released_ccs_ids,
    )

    return {"released_ccs_ids": released_ccs_ids}
