"""Adds many contacts to a campaign at once, with the same number of queries whatever the amount."""

from dataclasses import dataclass, field
from datetime import date

from django.contrib import messages
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils.translation import gettext as _
from taggit.models import Tag, TaggedItem

from core.models import Contact, ContactCampaignStatus
from invoicing.models import Invoice

BATCH_SIZE = 1000
MISSING_IDS_SHOWN = 20


@dataclass
class CampaignContactsResult:
    added: list = field(default_factory=list)
    already_in_campaign: list = field(default_factory=list)
    in_active_campaign: list = field(default_factory=list)
    debtors: list = field(default_factory=list)
    missing: list = field(default_factory=list)


def expired_invoices():
    """The invoices that make a contact a debtor: the same ones as Contact.get_expired_invoices, for many contacts."""
    return Invoice.objects.filter(
        expiration_date__lt=date.today(), paid=False, debited=False, canceled=False, uncollectible=False
    ).order_by()


def tag_contacts(contact_ids, tag_name):
    """Adds the tag to all the contacts, creating it if it doesn't exist. The ones that already had it stay the same."""
    tag, _created = Tag.objects.get_or_create(name=tag_name)
    content_type = ContentType.objects.get_for_model(Contact)
    TaggedItem.objects.bulk_create(
        [TaggedItem(tag=tag, content_type=content_type, object_id=contact_id) for contact_id in contact_ids],
        batch_size=BATCH_SIZE,
        ignore_conflicts=True,
    )


@transaction.atomic
def add_contacts_to_campaign(contact_ids, campaign, tag_name="", ignore_in_active_campaign=False, ignore_debtors=False):
    """
    Adds the contacts to the campaign, in the order of `contact_ids`: it is the order they are handed to sellers.

    With `tag_name`, the contacts that end up in the campaign get that tag, also the ones that were already there. The
    ones left out don't: the tag is how people see, on the contact, which campaigns it was in.
    """
    contact_ids = list(dict.fromkeys(contact_ids))
    existing = set(Contact.objects.filter(pk__in=contact_ids).order_by().values_list("pk", flat=True))
    statuses = ContactCampaignStatus.objects.filter(contact_id__in=existing).order_by()
    in_campaign = set(statuses.filter(campaign=campaign).values_list("contact_id", flat=True))
    in_active_campaign, debtors = set(), set()
    if ignore_in_active_campaign:
        in_active_campaign = set(statuses.filter(campaign__active=True).values_list("contact_id", flat=True))
    if ignore_debtors:
        debtors = set(expired_invoices().filter(contact_id__in=existing).values_list("contact_id", flat=True))

    result = CampaignContactsResult()
    for contact_id in contact_ids:
        if contact_id not in existing:
            result.missing.append(contact_id)
        elif contact_id in in_campaign:
            result.already_in_campaign.append(contact_id)
        elif contact_id in in_active_campaign:
            result.in_active_campaign.append(contact_id)
        elif contact_id in debtors:
            result.debtors.append(contact_id)
        else:
            result.added.append(contact_id)

    ContactCampaignStatus.objects.bulk_create(
        [ContactCampaignStatus(contact_id=contact_id, campaign=campaign) for contact_id in result.added],
        batch_size=BATCH_SIZE,
        ignore_conflicts=True,
    )
    if tag_name:
        tag_contacts(result.added + result.already_in_campaign, tag_name)
    return result


def show_result(request, result, campaign):
    """Tells the person how many contacts were added and why each of the others was not."""
    level = messages.success if result.added else messages.warning
    level(request, _("Contacts added to %(campaign)s: %(count)d") % {"campaign": campaign, "count": len(result.added)})
    for text, contact_ids in (
        (_("Already in the campaign: %(count)d"), result.already_in_campaign),
        (_("Left out because they are in another active campaign: %(count)d"), result.in_active_campaign),
        (_("Left out because they are debtors: %(count)d"), result.debtors),
    ):
        if contact_ids:
            messages.warning(request, text % {"count": len(contact_ids)})
    if result.missing:
        ids = ", ".join(str(contact_id) for contact_id in result.missing[:MISSING_IDS_SHOWN])
        if len(result.missing) > MISSING_IDS_SHOWN:
            ids += "…"
        messages.error(
            request, _("Contact IDs that don't exist: %(count)d (%(ids)s)") % {"count": len(result.missing), "ids": ids}
        )
