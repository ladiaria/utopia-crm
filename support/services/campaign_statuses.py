"""
Contacts that are open in more than one active campaign, and how a contact leaves a campaign.

A contact is "open" in a campaign while it still has to be worked there: the same definition the seller offboarding
uses to give contacts back (it/utopia-crm-ladiaria#168).
"""

from collections import defaultdict

from django.contrib.admin.models import CHANGE, DELETION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils.translation import gettext as _

from core.choices import ACTIVITY_STATUS, CAMPAIGN_STATUS, RELEASABLE_CAMPAIGN_STATUSES, get_contacted_q
from core.models import Activity, ContactCampaignStatus
from support.services.seller_offboarding import open_resolution_q

# A contact not worked yet in the campaign: nobody called it nor closed it.
NOT_WORKED_Q = Q(status=CAMPAIGN_STATUS.NOT_YET_CONTACTED) & (
    Q(campaign_resolution__isnull=True) | Q(campaign_resolution="")
)

# Resolution of a worked contact that is taken out of a campaign to stay in another one.
CLOSE_WITHOUT_CONTACT_RESOLUTION = "CW"


def open_campaign_activities(contact_ids, campaign):
    return Activity.objects.filter(
        contact_id__in=contact_ids,
        campaign=campaign,
        status__in=[ACTIVITY_STATUS.PENDING, ACTIVITY_STATUS.DELAYED],
    )


def open_campaign_statuses():
    """The ContactCampaignStatus rows still to be worked, in active campaigns."""
    return ContactCampaignStatus.objects.filter(
        open_resolution_q(), campaign__active=True, status__in=RELEASABLE_CAMPAIGN_STATUSES
    )


def open_in_another_campaign():
    """Exists subquery for a ContactCampaignStatus queryset: the contact is also open in another active campaign."""
    return Exists(open_campaign_statuses().filter(contact=OuterRef("contact")).exclude(campaign=OuterRef("campaign")))


def shared_campaign_statuses():
    """The open rows of the contacts that are open in more than one active campaign."""
    return open_campaign_statuses().filter(open_in_another_campaign())


def pending_activities_by_contact_and_campaign(contact_ids):
    """`{(contact id, campaign id): next pending activity}` for these contacts, in a single query."""
    activities = (
        Activity.objects.filter(
            contact_id__in=contact_ids,
            campaign__active=True,
            status__in=[ACTIVITY_STATUS.PENDING, ACTIVITY_STATUS.DELAYED],
        )
        .select_related("seller")
        .order_by("datetime", "id")
    )
    by_key = {}
    for activity in activities:
        by_key.setdefault((activity.contact_id, activity.campaign_id), activity)
    return by_key


@transaction.atomic
def keep_contacts_in_one_campaign(decisions, done_by):
    """
    Leaves each contact in the chosen campaign and takes it out of the others.

    `decisions` is `{contact id: (campaign id to keep, campaign ids to leave)}`. The ones to leave are the ones the
    person saw: a campaign the contact entered later is not touched. Where nobody worked the contact its status is
    deleted, as the bulk delete does; where it was already worked it is closed instead, so the calls made are not lost
    from the campaign statistics. In both cases its pending activities in that campaign are deleted.

    A contact that is no longer open in the chosen campaign is skipped: taking it out of the others would leave it in
    none. Returns the ids of the contacts decided and skipped, and how many rows were deleted, closed, and activities
    deleted.
    """
    statuses = defaultdict(dict)
    locked = (
        open_campaign_statuses()
        .filter(contact_id__in=decisions)
        .select_related("contact", "campaign")
        .select_for_update(of=("self",))
        .order_by("id")
    )
    for ccs in locked:
        statuses[ccs.contact_id][ccs.campaign_id] = ccs

    decided, skipped, to_leave = [], [], []
    for contact_id, (keep_id, leave_ids) in decisions.items():
        contact_statuses = statuses[contact_id]
        leaving = [contact_statuses[pk] for pk in leave_ids if pk != keep_id and pk in contact_statuses]
        if keep_id not in contact_statuses or not leaving:
            skipped.append(contact_id)
            continue
        decided.append(contact_id)
        to_leave += [(ccs, contact_statuses[keep_id].campaign) for ccs in leaving]

    left_ids = [ccs.pk for ccs, _kept in to_leave]
    left = ContactCampaignStatus.objects.filter(pk__in=left_ids)
    not_worked_ids = set(left.filter(NOT_WORKED_Q).values_list("pk", flat=True))
    contacted_ids = set(left.filter(get_contacted_q()).values_list("pk", flat=True))

    contacts_by_campaign = defaultdict(list)
    for ccs, _kept in to_leave:
        contacts_by_campaign[ccs.campaign].append(ccs.contact_id)
    deleted_activities = 0
    for campaign, contact_ids in contacts_by_campaign.items():
        deleted_activities += open_campaign_activities(contact_ids, campaign).delete()[0]

    content_type_id = ContentType.objects.get_for_model(ContactCampaignStatus).pk
    for ccs, kept in to_leave:
        deleted = ccs.pk in not_worked_ids
        LogEntry.objects.log_action(
            user_id=done_by.pk,
            content_type_id=content_type_id,
            object_id=ccs.pk,
            object_repr=str(ccs.contact),
            action_flag=DELETION if deleted else CHANGE,
            change_message=_(
                "Taken out of campaign {campaign} (ID {campaign_id}) to stay in {kept} (ID {kept_id}), "
                "contact ID: {contact_id}"
            ).format(
                campaign=ccs.campaign.name,
                campaign_id=ccs.campaign_id,
                kept=kept.name,
                kept_id=kept.pk,
                contact_id=ccs.contact_id,
            ),
        )
        if not deleted:
            ccs.status = (
                CAMPAIGN_STATUS.ENDED_WITH_CONTACT if ccs.pk in contacted_ids else CAMPAIGN_STATUS.ENDED_WITHOUT_CONTACT
            )
            ccs.campaign_resolution = CLOSE_WITHOUT_CONTACT_RESOLUTION
            ccs.save()
    ContactCampaignStatus.objects.filter(pk__in=not_worked_ids).delete()

    return {
        "decided": decided,
        "skipped": skipped,
        "deleted": len(not_worked_ids),
        "closed": len(to_leave) - len(not_worked_ids),
        "activities": deleted_activities,
    }
