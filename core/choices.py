# coding=utf-8
from django.db.models import IntegerChoices, Q, TextChoices
from django.conf import settings
from django.utils.translation import gettext_lazy as _


ADDRESS_TYPE_CHOICES = (("digital", _("Digital")), ("physical", _("Physical")))

EDUCATION_CHOICES = (
    (1, _("Primary")),
    (2, _("Incomplete secondary")),
    (3, _("Complete secondary")),
    (4, _("Incomplete university")),
    (5, _("Complete university")),
    (6, _("Postgraduate")),
    (100, _("Doesn't want to inform")),
)

FREQUENCY_CHOICES = ((1, _("Monthly")), (3, _("Quarterly")), (6, _("Biannual")), (12, _("Annual")))

PRODUCT_BILLING_FREQUENCY_CHOICES = (
    (30, _("Monthly")),
    (90, _("Quarterly")),
    (365, _("Annual")),
    (730, _("Biannual")),
    (0, _("One-shot")),
)

PRODUCT_RENEWAL_TYPE_CHOICES = (
    ("N", _("New")),
    ("A", _("Automatic")),
    ("R", _("Renewal")),
)

SUBSCRIPTION_TYPE_CHOICES = (
    ("P", _("Promotion")),
    ("N", _("Normal")),
    ("F", _("Gift")),
    ("S", _("Staff")),
    ("C", _("Corporate")),
    ("A", _("Affiliate")),
)

SUBSCRIPTION_STATUS_CHOICES = (
    ("AP", _("Awaiting payment")),
    ("NC", _("Not consolidated")),
    ("OK", _("Normal")),
    ("PA", _("Paused")),
    ("DE", _("End because of debt")),
    ("NE", _("Normal end")),
    ("ER", _("Error")),
)

GENDERS = (
    ("M", _("Male")),
    ("F", _("Female")),
    ("O", _("Other")),
)

VARIABLE_TYPES = (
    ("impresion", _("Impression")),
    ("impresion_fs", _("Imperssion Weekend")),
)

PRIORITY_CHOICES = (
    (1, _("Highest")),
    (2, _("High")),
    (3, _("Normal")),
    (4, _("Low")),
    (5, _("Lowest")),
)

PRODUCTHISTORY_CHOICES = (
    ("A", _("Active")),
    ("I", _("Inactive")),
    ("P", _("Paused")),
    ("R", _("Resumed")),
)


class ACTIVITY_STATUS(TextChoices):
    PENDING = "P", _("Pending")
    COMPLETED = "C", _("Completed")
    DELAYED = "D", _("Delayed")
    EXPIRED = "E", _("Expired")


# Legacy tuple for backward compatibility - will be removed eventually
ACTIVITY_STATUS_CHOICES = (
    ("P", _("Pending")),
    ("C", _("Completed")),
    ("D", _("Delayed")),
    ("E", _("Expired")),
)

ACTIVITY_DIRECTION_CHOICES = (
    ("I", _("In")),
    ("O", _("Out")),
    ("N", _("Internal")),
    ("R", _("Renewal")),
)


class CAMPAIGN_STATUS(IntegerChoices):
    NOT_YET_CONTACTED = 1, _("Not yet contacted")
    CONTACTED = 2, _("Contacted")
    CALLED_COULD_NOT_CONTACT = 3, _("Called, could not contact")
    ENDED_WITH_CONTACT = 4, _("Ended with contact")
    ENDED_WITHOUT_CONTACT = 5, _("Ended without contact")
    SWITCH_TO_MORNING = 6, _("Switch to morning")
    SWITCH_TO_AFTERNOON = 7, _("Switch to afternoon/evening")


# Statuses of a contact still to be worked in a campaign: to be called, or to be handed to a seller of the other shift.
OPEN_CAMPAIGN_STATUSES = [
    CAMPAIGN_STATUS.NOT_YET_CONTACTED,
    CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT,
    CAMPAIGN_STATUS.SWITCH_TO_MORNING,
    CAMPAIGN_STATUS.SWITCH_TO_AFTERNOON,
]

# Statuses of a contact that can be released or reassigned when offboarding a seller (all open statuses + contacted).
RELEASABLE_CAMPAIGN_STATUSES = OPEN_CAMPAIGN_STATUSES + [CAMPAIGN_STATUS.CONTACTED]


def get_contacted_statuses():
    """
    Returns the list of ContactCampaignStatus statuses that count as 'contacted'.
    A contact is considered contacted if we actually spoke with them:
    CONTACTED (2), ENDED_WITH_CONTACT (4), SWITCH_TO_MORNING (6), SWITCH_TO_AFTERNOON (7).
    """
    return [
        CAMPAIGN_STATUS.CONTACTED,
        CAMPAIGN_STATUS.ENDED_WITH_CONTACT,
        CAMPAIGN_STATUS.SWITCH_TO_MORNING,
        CAMPAIGN_STATUS.SWITCH_TO_AFTERNOON,
    ]


def get_contacted_q():
    """
    Q for the ContactCampaignStatus rows that count as contacted: the statuses of get_contacted_statuses(), except the
    contacts that the seller console moved to the other shift on their first "not found" call (the last console action
    is a "not found" one), because nobody answered. Contacts moved by hand with "switch to morning/afternoon" count.
    """
    switched_shift = Q(status__in=[CAMPAIGN_STATUS.SWITCH_TO_MORNING, CAMPAIGN_STATUS.SWITCH_TO_AFTERNOON])
    # "F" is SellerConsoleAction.ACTION_TYPES.NOT_FOUND (support imports core, so it can't be imported here)
    not_found_shift_switch = switched_shift & Q(last_console_action__action_type="F")
    return Q(status__in=get_contacted_statuses()) & ~not_found_shift_switch


CAMPAIGN_RESOLUTION_CHOICES = (
    ("SP", _("Started promotion")),
    ("AS", _("Already a subscriber")),
    ("DN", _("Do not call anymore")),
    ("EP", _("Error in promotion")),
    ("LO", _("Logistics")),
    ("NI", _("Not interested")),
    ("S1", _("Success with promotion")),
    ("S2", _("Success with direct sale")),
    ("SC", _("Scheduled")),
    ("CL", _("Call later")),
    ("NF", _("Not found")),
    ("UN", _("Cannot find contact")),
    ("CW", _("Close without contact")),
    ("LS", _("Closed due to lost schedule")),
)

# Resolutions that mean the campaign ended in a sale. They are the ones that must never be
# overwritten by an automated close.
SALE_RESOLUTIONS = ("S1", "S2")

# Resolutions that mean the contact was reached and said no.
REJECT_RESOLUTIONS = ("AS", "DN", "LO", "NI")

# Resolutions that close a contact in a campaign (sales, rejections, unreachable/closed).
# In-progress resolutions ("CL", "NF", "SC", "SP") remain open and can still be released or reassigned.
CLOSED_CAMPAIGN_RESOLUTIONS = SALE_RESOLUTIONS + REJECT_RESOLUTIONS + ("UN", "CW", "LS", "EP")

# How the campaign statistics panel breaks resolutions down, as (context_key, label, codes) rows.
# The two tuples differ in their denominator: the first is a percentage over the contacts with a
# resolution that were actually contacted, the second over those that were not. A resolution added
# to CAMPAIGN_RESOLUTION_CHOICES only needs a row here to show up in the panel and in its CSV.
CONTACTED_RESOLUTION_BREAKDOWN = (
    ("success_with_direct_sale", _("Success"), ("S2",)),
    ("total_rejects", _("Rejection"), REJECT_RESOLUTIONS),
    ("scheduled", _("Scheduled appointment"), ("SC",)),
    ("started_promotion", _("Promotion in progress"), ("SP",)),
    ("lost_schedule", _("Closed due to lost schedule"), ("LS",)),
)

NOT_CONTACTED_RESOLUTION_BREAKDOWN = (
    ("call_later", _("Contact not found, call later"), ("CL",)),
    ("unreachable", _("Unreachable"), ("UN",)),
    ("error_in_promotion", _("Error in data"), ("EP",)),
)

CAMPAIGN_RESOLUTION_REASONS_CHOICES = getattr(settings, "CAMPAIGN_RESOLUTION_REASONS_CHOICES", ())

DEFAULT_ACTIVITY_TYPES = (
    ("S", _("Campaign start")),
    ("C", _("Call")),
    ("M", _("E-mail")),
    ("L", _("Link hit")),
    ("W", _("WhatsApp message or other apps")),
    ("E", _("Event participation")),
    ("I", _("In-place visit")),
)


def get_activity_types():
    """
    Returns activity types with 'Internal' (N) always included as a required system type.

    The 'Internal' type is used for system-generated activities (unsubscriptions,
    reactivations, etc.) and must always be available regardless of custom activity types.
    """
    # Internal activity type - required by the system for automated activities
    internal_type = ("N", _("Internal"))

    # Get custom types or use defaults
    custom_types = getattr(settings, "CUSTOM_ACTIVITY_TYPES", DEFAULT_ACTIVITY_TYPES)

    # Always ensure Internal type is included
    if internal_type not in custom_types:
        return custom_types + (internal_type,)
    return custom_types


PRODUCT_WEEKDAYS = (
    (1, _("Monday")),
    (2, _("Tuesday")),
    (3, _("Wednesday")),
    (4, _("Thursday")),
    (5, _("Friday")),
    (6, _("Saturday")),
    (7, _("Sunday")),
    (8, _("All week")),
    (9, _("Weekdays")),
    (10, _("Weekends")),
)

PRODUCT_EDITION_FREQUENCY = (
    (1, _("Daily")),
    (2, _("Weekly")),
    (3, _("Monthly")),
    (4, _("One-shot")),
    (5, _("Others")),
)
# Billed once and removed from the subscription after its invoice. Asks no address in the subscription: see
# Product.needs_address
PRODUCT_EDITION_FREQUENCY_ONE_SHOT = 4

# Price rules: how they work, with diagrams and examples, is in docs/en/price_rules.md (it/utopia-crm-ladiaria#230).
PRICERULE_MODE_CHOICES = (
    (1, _("Replace them with the resulting product")),
    # 2 was "Replace one": it never worked and was removed (it/utopia-crm-ladiaria#231). Do not reuse the value.
    (3, _("Add the resulting product")),
)

PRICERULE_WILDCARD_MODE_CHOICES = (
    ("pool_and_any", _("One it looks for, plus any other product")),
    ("pool_or_any", _("Every product of the subscription (ignores the list)")),
)

PRICERULE_AMOUNT_TO_PICK_CONDITION_CHOICES = (("eq", _("Exactly")), ("gt", _("More than")))

DYNAMIC_CONTACT_FILTER_MODES = [
    (1, _("At least one of the products")),
    (2, _("All products")),
    (3, "Newsletters"),
]

ENVELOPE_CHOICES = (
    (1, _("Paid envelope")),
    (2, _("Free envelope")),
)

DEBTOR_CONCACTS_CHOICES = (
    (1, _("Exclude debtors")),
    (2, _("Only debtors")),
)

EMAIL_REPLACEMENT_STATUS_CHOICES = (
    ("suggested", _("Suggested")),
    ("requested", _("Requested")),
    ("approved", _("Approved")),
    ("rejected", _("Rejected")),
)

EMAIL_BOUNCE_ACTION_INVALID = 1
EMAIL_BOUNCE_ACTION_MAXREACH = 2
EMAIL_BOUNCE_ACTIONLOG_CHOICES = (
    (EMAIL_BOUNCE_ACTION_INVALID, _("invalid email")),
    (EMAIL_BOUNCE_ACTION_MAXREACH, _("max bounce reached")),
)


class FreeSubscriptionRequestedBy(TextChoices):
    HR = "HR", _("Human resources")
    ADVERTISEMENT = "AD", _("Advertisement")
    MANAGEMENT = "MA", _("Management")
    NEWSROOM = "JD", _("Newsroom")
    PROMOTION = "PR", _("Promotion")


class PhoneValidationSource(TextChoices):
    """Where a contact's phone number was confirmed to be theirs."""

    CALL_CENTER = "call_center", _("Call center")
    INCOMING_CALL = "incoming_call", _("Incoming call")
    WEB = "web", _("Web")
    WHATSAPP = "whatsapp", _("WhatsApp")
