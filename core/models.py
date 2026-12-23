# coding=utf-8
from pydoc import locate
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from requests.exceptions import RequestException

from django.contrib.auth.models import User
from django.contrib.gis.db import models as gismodels
from django.contrib.gis.geos import Point
from django.conf import settings
from django.core.validators import RegexValidator, MinValueValidator, MaxValueValidator
from django.db import connection, models, transaction
from django.db.models import F, Q, Sum, Count, Max, Prefetch
from django.db.utils import IntegrityError
from django.forms import ValidationError
from django.utils.translation import gettext_lazy as _, gettext
from django_extensions.db.fields import AutoSlugField
from django.utils.html import mark_safe
from django.utils.functional import cached_property
from django.utils.text import format_lazy
from django.urls import reverse
from django.utils import timezone

from taggit.managers import TaggableManager
from simple_history.models import HistoricalRecords
from simple_history.utils import bulk_update_with_history
from phonenumber_field.modelfields import PhoneNumberField
from phonenumber_field.phonenumber import PhoneNumber
from phonenumbers import NumberParseException

from util.currency import get_default_currency, is_default_currency, split_by_currency
from util.dates import get_default_next_billing, get_default_start_date, diff_month

from .managers import ProductManager
from .choices import (
    ACTIVITY_DIRECTION_CHOICES,
    ACTIVITY_STATUS,
    ADDRESS_TYPE_CHOICES,
    CAMPAIGN_RESOLUTION_CHOICES,
    CAMPAIGN_RESOLUTION_REASONS_CHOICES,
    CAMPAIGN_STATUS,
    DEBTOR_CONCACTS_CHOICES,
    DYNAMIC_CONTACT_FILTER_MODES,
    EDUCATION_CHOICES,
    ENVELOPE_CHOICES,
    FREQUENCY_CHOICES,
    GENDERS,
    OPEN_CAMPAIGN_STATUSES,
    PRICERULE_MODE_CHOICES,
    PRICERULE_WILDCARD_MODE_CHOICES,
    PRICERULE_AMOUNT_TO_PICK_CONDITION_CHOICES,
    PRIORITY_CHOICES,
    PRODUCT_BILLING_FREQUENCY_CHOICES,
    PRODUCT_EDITION_FREQUENCY,
    PRODUCT_EDITION_FREQUENCY_ONE_SHOT,
    PRODUCT_WEEKDAYS,
    PRODUCTHISTORY_CHOICES,
    SALE_RESOLUTIONS,
    SUBSCRIPTION_STATUS_CHOICES,
    SUBSCRIPTION_TYPE_CHOICES,
    VARIABLE_TYPES,
    EMAIL_REPLACEMENT_STATUS_CHOICES,
    EMAIL_BOUNCE_ACTIONLOG_CHOICES,
    EMAIL_BOUNCE_ACTION_MAXREACH,
    FreeSubscriptionRequestedBy,
    PhoneValidationSource,
    get_activity_types,
)
from .utils import (
    delete_email_from_mailtrain_list,
    subscribe_email_to_mailtrain_list,
    get_emails_from_mailtrain_list,
    validateEmailOnWeb,
    emailTakeoverOnWeb,
    updatewebuser,
)
from .orm_helpers import get_latest_from_prefetch
from .fields import LowercaseEmailField


regex_alphanumeric = r"^[@A-Za-z0-9ñüáéíóúÑÜÁÉÍÓÚ _'.\-]*$"  # noqa
regex_alphanumeric_msg = _(
    "This field only supports alphanumeric characters, at, apostrophes, spaces, hyphens, underscores, and periods."
)

alphanumeric = RegexValidator(regex_alphanumeric, regex_alphanumeric_msg)

min_month = MinValueValidator(1, _("Month can't be less than 1"))
max_month = MaxValueValidator(12, _("Month can't be more than 12"))
min_year = MinValueValidator(
    datetime.now().year,
    _("Year is not valid, minimum value is %s" % datetime.now().year),
)


class Institution(models.Model):
    """
    If the contact comes from an institution. This holds the institutions.
    """

    name = models.CharField(max_length=255, verbose_name=_("Name"))
    old_pk = models.PositiveIntegerField(blank=True, null=True, db_index=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("institution")
        verbose_name_plural = _("institutions")
        ordering = ("name",)


class Ocupation(models.Model):
    """
    Model containing the possible ocupations for a contact.
    """

    code = models.CharField(max_length=3, primary_key=True, verbose_name=_("Code"))
    name = models.CharField(max_length=128, verbose_name=_("Name"))

    def __str__(self):
        return self.name

    class Meta:
        ordering = ("code",)
        verbose_name = _("ocupation")
        verbose_name_plural = _("ocupations")


class Subtype(models.Model):
    """
    Holds the origin of a contact. Probably will be deprecated soon and will be totally replaced by tags.
    """

    name = models.CharField(max_length=255, verbose_name=_("name"))
    description = models.TextField(blank=True, null=True, verbose_name=_("Description"))
    old_pk = models.PositiveIntegerField(blank=True, null=True, db_index=True)

    def get_contact_count(self):
        return self.contact_set.all().count()

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("subtype")
        verbose_name_plural = _("subtypes")
        ordering = ("name",)


class Variable(models.Model):
    """
    Different variables that need to be stored in database. They usually work like settings but in a dynamic way.
    """

    name = models.CharField(max_length=255, verbose_name=_("name"))
    value = models.CharField(max_length=500, verbose_name=_("value"))
    type = models.CharField(max_length=255, blank=True, choices=VARIABLE_TYPES, verbose_name=_("type"))

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("variable")
        verbose_name_plural = _("variables")
        ordering = ("name",)


class ProductSubscriptionPeriod(models.Model):
    """
    Represents a period of time for a product. This is used mainly to categorize the product by its duration.
    """

    name = models.CharField(max_length=255, unique=True)
    months_duration = models.PositiveIntegerField(help_text=_("Number of months this period represents."))
    description = models.TextField(blank=True, help_text=_("Optional description for this period, if needed."))

    class Meta:
        verbose_name = _("Product Subscription Period")
        verbose_name_plural = _("Product Subscription Periods")
        ordering = ['months_duration']

    def __str__(self):
        return self.name


class Product(models.Model):
    """
    Products that a subscription can have. (They must have a billing priority to be billed).
    """

    class RenewalTypeChoices(models.TextChoices):
        """Choices for the renewal type"""

        AUTOMATIC = "A", _("Automatic")
        MANUAL = "M", _("Manual")
        BOTH = "X", _("Both")

    class ProductTypeChoices(models.TextChoices):
        """Choices for the product type"""

        SUBSCRIPTION = "S", _("Subscription")
        NEWSLETTER = "N", _("Newsletter")
        DISCOUNT = "D", _("Discount")
        PERCENTAGE_DISCOUNT = "P", _("Percentage discount")
        OTHER = "O", _("Other")

    # The types that billing takes the address and route of the invoice from (get_first_product_by_priority)
    BILLING_TYPES = (ProductTypeChoices.SUBSCRIPTION, ProductTypeChoices.OTHER)

    class BillingModeChoices(models.TextChoices):
        PER_FREQUENCY = "F", _("Per Frequency")
        FIXED = "X", _("Fixed Price")
        CUSTOM = "C", _("Custom")

    class DiscountCategoryChoices(models.TextChoices):
        """Choices for the discount category field"""

        RETENTION = "R", _("Retention")
        PROMOTION = "P", _("Promotion")
        STAFF = "S", _("Staff")
        OTHER = "O", _("Other")

    name = models.CharField(
        max_length=100,
        verbose_name=_("Name"),
        unique=True,
        db_index=True,
        help_text=_(
            "Shown on invoices and in the CRM lists. Changing it does not change the invoices already issued: each "
            "one keeps the name the product had."
        ),
    )
    slug = AutoSlugField(
        populate_from="name",
        max_length=100,
        unique=True,
        editable=True,
        help_text=_(
            "Internal name. The code and other systems find the product by its slug: changing it on a product that "
            "is already sold disconnects it from everything that names it."
        ),
    )
    active = models.BooleanField(
        default=getattr(settings, "CORE_PRODUCT_ACTIVE_DEFAULT", False),
        verbose_name=_("Active"),
        help_text=_(
            "Some screens only show active products. It does not take the product off invoices: the subscriptions "
            'that already have it keep billing it. To stop offering it in subscriptions, uncheck "Allow offer".'
        ),
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name=_("Price"),
        help_text=_(
            'In a subscription product, the price per month: with the "Per frequency" billing mode it is '
            'multiplied by the months billed together. In an "Other" product, the price per copy, with no '
            "discounts. A change applies from the next invoice of every subscription with this product; the "
            "invoices already issued do not change."
        ),
    )
    type = models.CharField(
        max_length=1,
        default="O",
        choices=ProductTypeChoices.choices,
        db_index=True,
        verbose_name=_("Type"),
        help_text=_(
            "Subscription: what the contact receives every period. Other: anything else (a book, a donation), "
            "charged per copy with no discounts, and never counted toward discounts for several products. Discount "
            "and Percentage discount subtract an amount or a percentage."
        ),
    )
    weekday = models.IntegerField(
        default=None,
        choices=PRODUCT_WEEKDAYS,
        null=True,
        blank=True,
        verbose_name=_("Weekday"),
        help_text=_(
            "The day it comes out, for products delivered on given days. Logistics uses it to list each day's "
            "deliveries."
        ),
    )
    offerable = models.BooleanField(
        default=False,
        verbose_name=_("Allow offer"),
        help_text=_(
            "Shown in the product lists when creating or editing a subscription and when adding or changing "
            'products, and counted in the sales statistics. It does not depend on "Active": uncheck it to stop '
            "offering the product."
        ),
    )
    # The field name says something else than what it does: it is shown as "Excluded from general discounts"
    # (it/utopia-crm-ladiaria#90). Renaming the column is a separate, costlier step.
    has_implicit_discount = models.BooleanField(
        default=False,
        verbose_name=_("Excluded from general discounts"),
        help_text=_(
            "Check it when the price already includes its own discount, and on one-shot subscription products, like a "
            'course. The product does not count toward quantity discounts (price rules that count every product) and '
            "does not receive percentage discounts without a target product. It still receives the discounts that "
            'target it and the discount for billing several months at once. "Other" products behave like this '
            "already, checked or not."
        ),
    )
    billing_priority = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name=_("Billing priority"),
        help_text=_(
            "Orders the products of a subscription for billing: the invoice takes its address and route from the "
            "product with the lowest number. Two active Subscription or Other products cannot have the same number."
        ),
    )
    digital = models.BooleanField(
        default=getattr(settings, "CORE_PRODUCT_DIGITAL_DEFAULT", False),
        verbose_name=_("Digital"),
        help_text=_(
            "Delivered to the contact's email address, not on paper: it never asks for an address. When it is the "
            "subscription's first product by billing priority, the invoice goes to the email."
        ),
    )
    edition_frequency = models.IntegerField(
        default=None,
        choices=PRODUCT_EDITION_FREQUENCY,
        null=True,
        blank=True,
        verbose_name=_("Edition frequency"),
        help_text=_(
            "How often it comes out. A one-shot product is billed once and removed from the subscription after that "
            "invoice. It asks no address in the subscription: if it has to be delivered, like a magazine, the delivery "
            "is arranged separately. Its invoice goes to the email."
        ),
    )
    temporary_discount_months = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name=_("Temporary discount months"),
        help_text=_(
            "The product is removed from the subscription by itself once it has been billed this many months. "
            "Empty: it stays."
        ),
    )
    target_product = models.ForeignKey(
        "self",
        blank=True,
        null=True,
        on_delete=models.SET_NULL,
        limit_choices_to={"active": True, "type": "S"},
        verbose_name=_("Target product"),
        help_text=_(
            "The subscription product this discount applies to. Only active subscription products are shown. "
            "Without one, a percentage discount applies to the whole subscription, except the products excluded "
            "from general discounts."
        ),
    )
    cms_subscription_type = models.SlugField(
        max_length=100,
        unique=True,
        blank=True,
        null=True,
        verbose_name=_("CMS subscription type"),
        help_text=_(
            "The name of the equivalent plan on the website (utopia-cms). In the CRM, only the MercadoPago product "
            "sync reads it."
        ),
    )
    internal_code = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name=_("Internal code"),
        help_text=_("A code for your own use. It can be searched in the product list; nothing else reads it."),
    )
    billing_days = models.PositiveSmallIntegerField(
        default=30,
        verbose_name=_("Billing frequency"),
        choices=PRODUCT_BILLING_FREQUENCY_CHOICES,
        null=True,
        blank=True,
        help_text=_(
            "Informative: how many months are billed together comes from the subscription's frequency, not from "
            "this field."
        ),
    )
    renewal_type = models.CharField(
        max_length=1,
        default=RenewalTypeChoices.AUTOMATIC,
        choices=RenewalTypeChoices.choices,
        verbose_name=_("Renewal type"),
        null=True,
        blank=True,
        help_text=_("Informative: the renewal type that counts is the subscription's."),
    )
    duration_months = models.PositiveSmallIntegerField(
        default=1,
        verbose_name=_("Duration in months"),
        null=True,
        blank=True,
        help_text=_("With the MercadoPago product sync, it is the plan's billing frequency."),
    )
    subscription_period = models.ForeignKey(
        ProductSubscriptionPeriod,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("Subscription Period"),
        help_text=_("Informative: groups products by duration, for instance in the product list filter."),
    )
    terms_and_conditions = models.ManyToManyField(
        "core.TermsAndConditions",
        through="core.TermsAndConditionsProduct",
    )
    mercadopago_skip_sync = models.BooleanField(
        default=False,
        verbose_name=_("Do not sync this product with a MercadoPago plan"),
        help_text=_(
            "If checked, this product will not be synchronized with a MercadoPago plan until this field is unchecked "
            "and the object is saved. This means that the field is disabled if the product has a MercadoPago ID set."
        ),
    )
    mercadopago_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name=_("MercadoPago ID"),
        help_text=_("If MercadoPago product sync is enabled, this field is auto-filled when this product is saved."),
    )
    billing_mode = models.CharField(
        max_length=1,
        default=BillingModeChoices.PER_FREQUENCY,
        choices=BillingModeChoices.choices,
        verbose_name=_("Billing mode"),
        help_text=_(
            "How the product is billed. Fixed uses the price set in the product, per frequency uses the "
            "price calculated from the products in the subscription with the frequency set in the product."
        ),
    )
    discount_category = models.CharField(
        max_length=1,
        choices=DiscountCategoryChoices.choices,
        verbose_name=_("Discount category"),
        null=True,
        blank=True,
        help_text=_(
            "Category of the discount. Mandatory if the product type is discount. The retention screen offers the "
            'active "Retention" discounts.'
        ),
    )
    objects = ProductManager()

    def __str__(self):
        name = self.name
        if self.type == "N":
            name += ", newsletter"
        return "%s" % name

    def natural_key(self):
        return (self.slug,)

    @property
    def needs_address(self):
        """
        Whether the product needs an address in the subscription, because it is delivered on paper with it: not
        digital, which goes to the contact's email, nor one-shot. A one-shot product is either not delivered (a
        course) or delivered once, apart from the subscription's deliveries (a book or a magazine): its address does
        not go in the subscription product. The forms that sell products, the billing data and anything that looks
        for paper products without an address ask this, not ``digital``.
        For querysets: ``Product.objects.needs_address()``.
        """
        return not self.digital and self.edition_frequency != PRODUCT_EDITION_FREQUENCY_ONE_SHOT

    @staticmethod
    def billing_priority_order(prefix=""):
        """
        Ordering by billing priority with a fixed tie-break: products without priority go last (also in MySQL and
        MariaDB, which sort NULL first), and two products with the same priority are sorted by id, so the result does
        not change from one query to the next. `prefix` is the lookup to the product, e.g. "product__".
        """
        return (F(f"{prefix}billing_priority").asc(nulls_last=True), f"{prefix}id")

    def billing_priority_tie(self):
        """
        Returns the first other active billing product (see BILLING_TYPES) with this product's billing priority, or
        None. Only an active billing product with a priority can tie: an empty priority is allowed.
        """
        if not self.active or self.type not in self.BILLING_TYPES or self.billing_priority is None:
            return None
        return (
            Product.objects.filter(active=True, type__in=self.BILLING_TYPES, billing_priority=self.billing_priority)
            .exclude(pk=self.pk)
            .order_by("id")
            .first()
        )

    def billing_priority_changed(self):
        """True for a new product, or if its billing priority, type or active differ from the saved ones."""
        if self.pk is None:
            return True
        saved = Product.objects.filter(pk=self.pk).values("billing_priority", "type", "active").first()
        return saved != {"billing_priority": self.billing_priority, "type": self.type, "active": self.active}

    def clean_fields(self, exclude=None):
        """
        Two active billing products cannot share a billing priority: billing would not know which one gives the address
        and route of the invoice. Only checked when the priority, type or active change, so a tie saved before
        this rule existed does not block editing the other fields of those products.
        """
        super().clean_fields(exclude=exclude)
        if not self.billing_priority_changed():
            return
        tie = self.billing_priority_tie()
        if tie:
            message = _(
                "The billing priority %(priority)s is already used by %(product)s (id %(id)s). Two active "
                "subscription or other products cannot share it, because billing would not know which one to use. "
                "Choose another number or leave it empty."
            ) % {"priority": self.billing_priority, "product": tie.name, "id": tie.id}
            # A form without the field (e.g. the admin list) cannot take a field error
            if exclude and "billing_priority" in exclude:
                raise ValidationError(message)
            raise ValidationError({"billing_priority": message})

    def get_weekday(self):
        """
        Returns the weekday of the product. Used only for products that are bound to a specific day.
        """
        weekdays = dict(PRODUCT_WEEKDAYS)
        return weekdays.get(self.weekday, "N/A")

    def has_terms_and_conditions(self):
        return self.terms_and_conditions.exists()

    def get_last_terms_and_conditions(self):
        if self.has_terms_and_conditions():
            return (
                self.terms_and_conditions.through.objects.filter(product=self)
                .order_by("-date")
                .first()
                .terms_and_conditions
            )
        return None

    @property
    def duration_days(self):
        if self.duration_months == 12:
            return 365
        elif self.duration_months == 24:
            return 730
        else:
            return self.duration_months * 30

    class Meta:
        verbose_name = _("product")
        verbose_name_plural = _("products")
        ordering = ("id",)


class EmailBounceActionLog(models.Model):
    created = models.DateField(editable=False, auto_now_add=True)
    contact = models.ForeignKey("Contact", blank=True, null=True, on_delete=models.SET_NULL)
    email = LowercaseEmailField(editable=False)
    action = models.PositiveSmallIntegerField(choices=EMAIL_BOUNCE_ACTIONLOG_CHOICES)

    @staticmethod
    def email_is_bouncer(email):
        """Returns last created date iff the email given has a 'bounce detection' in the past 90 days"""
        if email:
            email = email.lower()
        return (
            email
            and EmailBounceActionLog.objects.filter(
                created__gt=date.today() - timedelta(90), email=email, action=EMAIL_BOUNCE_ACTION_MAXREACH
            ).aggregate(created_max=Max("created"))["created_max"]
        )

    class Meta:
        unique_together = ("created", "contact", "email", "action")
        ordering = ("-created", "email")
        verbose_name = _("Email Bounce Action Log")
        verbose_name_plural = _("Email Bounce Action Logs")


class IdDocumentType(models.Model):
    id = models.PositiveIntegerField(primary_key=True)
    name = models.CharField(max_length=50, verbose_name=_("Name"))

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("ID Document Type")
        verbose_name_plural = _("ID Document Types")
        ordering = ["id"]


# Tag that Contact.merge_other_contact_into_this leaves on the contact merged away, which is not deleted.
MERGED_AWAY_CONTACT_TAG = "eliminar"


class Contact(models.Model):
    """Holds people personal information"""

    class ContactTypeChoices(models.TextChoices):
        """Choices for the contact type"""

        PERSON = "P", _("Person")
        COMPANY = "C", _("Company")

    subtype = models.ForeignKey(
        Subtype,
        blank=True,
        null=True,
        verbose_name=_("Subtype"),
        on_delete=models.SET_NULL,
    )
    referrer = models.ForeignKey(
        "self",
        related_name="referred",
        blank=True,
        null=True,
        verbose_name=_("Referrer"),
        on_delete=models.SET_NULL,
    )
    institution = models.ForeignKey(
        Institution,
        blank=True,
        null=True,
        verbose_name=_("Institution"),
        on_delete=models.SET_NULL,
    )

    name = models.CharField(max_length=100, validators=[alphanumeric], verbose_name=_("Name"))
    last_name = models.CharField(
        max_length=100, validators=[alphanumeric], blank=True, null=True, verbose_name=_("Last name")
    )
    contact_type = models.CharField(
        max_length=1,
        choices=ContactTypeChoices.choices,
        default="P",
        verbose_name=_("Contact type"),
        null=True,
        blank=True,
    )
    id_document = models.CharField(max_length=20, blank=True, null=True, verbose_name=_("Identifcation Document"))
    id_document_type = models.ForeignKey(
        "core.IdDocumentType",
        blank=True,
        null=True,
        verbose_name=_("Document type"),
        on_delete=models.SET_NULL,
    )
    phone = PhoneNumberField(blank=True, default="", verbose_name=_("Phone"), db_index=True)
    phone_extension = models.CharField(blank=True, default="", max_length=16, verbose_name=_("Phone extension"))
    mobile = PhoneNumberField(blank=True, default="", verbose_name=_("Mobile"), db_index=True)
    # When and how phone and mobile were confirmed to belong to the contact. Changing a number through save() clears
    # its validation (see reset_changed_phone_validations); work_phone has none.
    phone_validated_at = models.DateTimeField(blank=True, null=True, verbose_name=_("Phone validated at"))
    phone_validation_source = models.CharField(
        blank=True,
        default="",
        max_length=16,
        choices=PhoneValidationSource.choices,
        verbose_name=_("Phone validation source"),
    )
    mobile_validated_at = models.DateTimeField(blank=True, null=True, verbose_name=_("Mobile validated at"))
    mobile_validation_source = models.CharField(
        blank=True,
        default="",
        max_length=16,
        choices=PhoneValidationSource.choices,
        verbose_name=_("Mobile validation source"),
    )
    work_phone = models.CharField(blank=True, default="", max_length=50, verbose_name=_("Work phone"), db_index=True)
    work_phone_extension = models.CharField(
        blank=True,
        default="",
        max_length=16,
        verbose_name=_("Work phone extension"),
    )
    email = LowercaseEmailField(blank=True, null=True, unique=True, verbose_name=_("Email"))
    no_email = models.BooleanField(default=False, verbose_name=_("No email"))
    gender = models.CharField(max_length=1, choices=GENDERS, blank=True, null=True, verbose_name=_("Gender"))
    ocupation = models.ForeignKey(
        Ocupation,
        blank=True,
        null=True,
        verbose_name=_("Ocupation"),
        on_delete=models.SET_NULL,
    )
    education = models.PositiveSmallIntegerField(
        blank=True, null=True, choices=EDUCATION_CHOICES, verbose_name=_("Education")
    )
    birthdate = models.DateField(blank=True, null=True, verbose_name=_("Birthdate"))
    private_birthdate = models.BooleanField(default=False, verbose_name=_("Private birthdate"))
    protected = models.BooleanField(default=False, blank=True, verbose_name=_("Protected"))
    protection_reason = models.TextField(blank=True, null=True, verbose_name=_("Protection reason"))
    notes = models.TextField(blank=True, null=True, verbose_name=_("Notes"))
    tags = TaggableManager(blank=True)
    allow_polls = models.BooleanField(default=True, verbose_name=_("Allows polls"))
    allow_promotions = models.BooleanField(default=True, verbose_name=_("Allows promotions"))
    cms_date_joined = models.DateTimeField(blank=True, null=True, verbose_name=_("CMS join date"))
    ranking = models.PositiveSmallIntegerField(blank=True, null=True, verbose_name=_("Ranking"))
    person_type = models.ForeignKey(
        'core.PersonType', blank=True, null=True, verbose_name=_("Person type"), on_delete=models.SET_NULL
    )
    business_entity_type = models.ForeignKey(
        'core.BusinessEntityType',
        blank=True,
        null=True,
        verbose_name=_("Business entity type"),
        on_delete=models.SET_NULL,
    )
    history = HistoricalRecords()

    def __str__(self):
        return self.get_full_name()

    def get_absolute_url(self):
        return reverse('contact_detail', args=[str(self.id)])

    def get_normalized_email(self):
        """
        Returns the normalized (lowercased) email if it exists.
        """
        return self.email.lower() if self.email else None

    def get_old_email(self):
        """
        Returns the old email in lowercase if it exists.
        """
        if self.id:
            old_email = self.__class__.objects.get(id=self.id).email
            return old_email.lower() if old_email else None

    def clean(self, debug=False):
        email = self.get_normalized_email()

        if self.pk and self.__class__.objects.filter(pk=self.pk).exists():
            old_email = self.get_old_email()
            if old_email and old_email != email:
                if EmailBounceActionLog.email_is_bouncer(email):
                    raise ValidationError(
                        {"email": f"El email '{email}' registra exceso de rebotes, no se permite su utilización"}
                    )

        if settings.WEB_UPDATE_USER_ENABLED and email and self.id:
            self.custom_clean(email, debug)

    def custom_clean(self, email, debug):
        # TODO: a good improvement will be to receive also the old_email and include it in the api call for trying to
        #       dedupe this scneario: no subscriber has my contact_id but there are two subscribers with two different
        #       contact ids, one with the old email and the other with the new email.
        resp = validateEmailOnWeb(self.id, email)
        if resp in ("TIMEOUT", "ERROR"):
            # TODO: Alert user about web timeout or error
            if debug:
                print("%s calling validatiion email CMS api for contact %d" % (resp, self.id))
        else:
            msg = resp.get("msg")
            if msg != "OK":
                retval = resp.get("retval")
                # Takeover automatico SOLO en MercadoPago (self-service): la vista de alta MP
                # setea self._takeover_autoexec = True. En cualquier otro origen (call center,
                # ediciones) el flag no esta y el flujo sigue exactamente como antes (dedupe/
                # bloqueo), sin regresion.
                if (
                    retval and retval > 0
                    and getattr(settings, "WEB_EMAIL_TAKEOVER_ENABLED", False)
                    and getattr(self, "_takeover_autoexec", False)
                ):
                    run = emailTakeoverOnWeb(self.id, email, confirm=True)
                    if run not in ("TIMEOUT", "ERROR") and run.get("retval") == 1:
                        # takeover hecho: reconsultar, ahora el email ya no esta en conflicto.
                        return self.custom_clean(email, debug)
                    # no aplicable (staff / contenido no movible / suscripcion activa) o error:
                    # mostrar el mensaje legible del CMS si lo hay, sin caer al dedupe generico.
                    human_msg = run.get("msg") if isinstance(run, dict) else None
                    raise ValidationError({"email": human_msg or msg})
                # Call center: the operator does NOT execute a takeover (it can delete a web
                # account). The view opts in by setting self._takeover_enqueue = True, and then a
                # resolvable conflict is filed as a request for someone with can_takeover_email to
                # review. Without the flag -- batch jobs, management commands, any other save --
                # nothing changes: the block below is the same as it has always been.
                if (
                    retval and retval > 0
                    and getattr(settings, "WEB_EMAIL_TAKEOVER_ENABLED", False)
                    and getattr(self, "_takeover_enqueue", False)
                ):
                    queued = self.enqueue_email_takeover(email, msg)
                    if queued:
                        # Filed. Drop the email change and let the rest of the contact be saved:
                        # raising here would lose every other edit the operator just made. The
                        # view reads self.takeover_queued afterwards to show it (same pattern as
                        # self.sync_error).
                        self.email = self.get_old_email()
                        self.takeover_queued = email
                        return
                # calling a "dedupe" custom api if available (not opensourced yet in utopia-cms)
                custom_validation_module_name = getattr(settings, "WEB_UPDATE_USER_VALIDATION_MODULE", None)
                if custom_validation_module_name and retval > 0:
                    dedupe_resp = locate(custom_validation_module_name).dedupeOnWeb(self.id, retval, email)
                    if dedupe_resp in ("TIMEOUT", "ERROR"):
                        # TODO: Alert user about web timeout or error
                        if debug:
                            print("%s calling dedupe CMS api with: %d, %d, %s" % (dedupe_resp, self.id, retval, email))
                        raise ValidationError({"email": msg})
                    elif dedupe_resp.get("retval") != 1:
                        raise ValidationError({"email": msg})
                    else:
                        # calling "me" again for security reasons (maybe another user in web can be in conflict)
                        self.custom_clean(email, debug)
                else:
                    raise ValidationError({"email": msg})

    def enqueue_email_takeover(self, email, cms_msg):
        """
        Ask the CMS what a takeover of `email` would do (preview, nothing is touched) and, if it
        would fix the conflict, file a request for a reviewer holding `can_takeover_email`.

        Returns the queued request, or None when the conflict is not something a takeover can fix
        and the caller should fall through to the usual dedupe/block path. Raises ValidationError
        carrying the CMS's own readable reason only for the reasons a human has to see
        (BLOCKING_PREVIEW_REASONS: staff account, active subscription, unmovable content, social
        auth conflict), because there that is far more useful to the operator than the generic
        "this email is taken".
        """
        from .email_takeover_queue import BLOCKING_PREVIEW_REASONS, enqueue_takeover, preview_takeover

        preview = preview_takeover(self.id, email)
        if preview in ("TIMEOUT", "ERROR") or not isinstance(preview, dict):
            # The web did not answer. Nothing is known, so nothing is queued: fall through and let
            # the contact be blocked as usual rather than filing a request on a guess.
            return None
        if preview.get("retval") != 1:
            # Only the reasons a human has to decide on stop here. Anything else -- above all
            # "not_safe", the address belonging to a web account with another contact_id -- goes
            # back to the caller as None so the conflict reaches the dedupe, which handles exactly
            # that case and did so before this queue existed. Raising on every refusal turned the
            # most common call center conflict into a dead end. See BLOCKING_PREVIEW_REASONS.
            if preview.get("reason") in BLOCKING_PREVIEW_REASONS:
                raise ValidationError({"email": preview.get("msg")})
            return None
        # Note: the CMS's "fix_email_only" (the address already belongs to this contact's own web
        # account) cannot reach this point -- email_check_api would have answered OK and there
        # would be no conflict to resolve. It is filtered where it does happen, right after a
        # contact is created (see queue_takeover_after_create).
        return enqueue_takeover(self, email, preview.get("detail"))

    VALIDATED_PHONE_FIELDS = ("phone", "mobile")

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        instance._loaded_phones = instance._phones_snapshot(field_names)
        return instance

    def _phones_snapshot(self, field_names=None):
        """The phones and their validation dates as they are, so that save() can tell when a number changed."""
        names = [name for field in self.VALIDATED_PHONE_FIELDS for name in (field, f"{field}_validated_at")]
        return {name: str(getattr(self, name)) for name in names if field_names is None or name in field_names}

    def reset_changed_phone_validations(self, update_fields=None):
        """
        Clears the validation of each phone or mobile number that changed since the contact was loaded, unless its
        validation changed too (whoever changed the number also validated the new one). A contact that was not loaded
        from the database keeps what it was given. Returns the names of the fields it cleared.

        bulk_update() and update() skip save(), and therefore this: whoever changes numbers in bulk clears their
        validation by hand. With update_fields, only the numbers it saves count.
        """
        loaded = getattr(self, "_loaded_phones", {})
        cleared = []
        for field in self.VALIDATED_PHONE_FIELDS:
            validated_at = f"{field}_validated_at"
            if update_fields is not None and field not in update_fields:
                continue
            if field not in loaded or str(getattr(self, field)) == loaded[field]:
                continue
            if validated_at in loaded and str(getattr(self, validated_at)) != loaded[validated_at]:
                continue
            if getattr(self, validated_at) or getattr(self, f"{field}_validation_source"):
                setattr(self, validated_at, None)
                setattr(self, f"{field}_validation_source", "")
                cleared += [validated_at, f"{field}_validation_source"]
        return cleared

    def _save_phone_fields(self, fields, user, reason):
        """
        Saves only these fields, with a history record, without save(): what changes here is not something the web
        system needs to hear about contact by contact (the same as the bulk scripts that clean phones).
        """
        bulk_update_with_history([self], Contact, fields, default_user=user, default_change_reason=reason)
        self._loaded_phones = self._phones_snapshot()

    def mark_phone_validated(self, field, source, user=None, when=None):
        """Records that phone or mobile (field) was confirmed to be the contact's, now unless when is given."""
        if field not in self.VALIDATED_PHONE_FIELDS or not getattr(self, field):
            raise ValueError(f"There is no {field} to validate")
        setattr(self, f"{field}_validated_at", when or datetime.now())
        setattr(self, f"{field}_validation_source", source)
        self._save_phone_fields(
            [f"{field}_validated_at", f"{field}_validation_source"],
            user,
            gettext("%(field)s validated (%(source)s)")
            % {"field": self._meta.get_field(field).verbose_name, "source": PhoneValidationSource(source).label},
        )

    def validate_phone_number(self, number, source, when=None, user=None):
        """
        Validates the phone or mobile that is exactly this number (any format the phone fields take), for example the
        one a message came from. A number that is validated at a later date keeps that date. Returns the field it
        validated, or None when no field has the number or there was nothing to change.
        """
        try:
            wanted = PhoneNumber.from_string(str(number), region=settings.PHONENUMBER_DEFAULT_REGION)
        except NumberParseException:
            return None
        if not wanted.is_valid():
            return None
        when = when or datetime.now()
        for field in self.VALIDATED_PHONE_FIELDS:
            value = getattr(self, field)
            if not value or str(value) != wanted.as_e164:
                continue
            validated_at = getattr(self, f"{field}_validated_at")
            if validated_at and validated_at >= when:
                return None
            self.mark_phone_validated(field, source, user=user, when=when)
            return field
        return None

    def validate_the_only_phone(self, source, user=None):
        """
        Validates the phone or mobile when it is the contact's only number, for example after the seller spoke with the
        person: with more numbers (the institutional phone counts) nothing says which one answered. Returns the field it
        validated, or None.
        """
        numbers = [field for field in ("phone", "mobile", "work_phone") if getattr(self, field)]
        if numbers not in (["phone"], ["mobile"]):
            return None
        self.mark_phone_validated(numbers[0], source, user=user)
        return numbers[0]

    def remove_phone(self, field, user=None, reason=""):
        """
        Deletes a wrong phone or mobile number (field), with its validation and, for the phone, its extension. The
        contact's history keeps the number, with the user and the reason.
        """
        if field not in self.VALIDATED_PHONE_FIELDS:
            raise ValueError(f"{field} is not a phone that can be removed")
        fields = [field, f"{field}_validated_at", f"{field}_validation_source"]
        setattr(self, field, "")
        setattr(self, f"{field}_validated_at", None)
        setattr(self, f"{field}_validation_source", "")
        if field == "phone":
            self.phone_extension = ""
            fields.append("phone_extension")
        self._save_phone_fields(fields, user, reason)

    def save(self, *args, **kwargs):
        cleared = self.reset_changed_phone_validations(kwargs.get("update_fields"))
        if cleared and kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | set(cleared)
        skip_clean = getattr(self, "_skip_clean", False)
        if not getattr(self, "updatefromweb", False) and not skip_clean:
            self.clean(debug=settings.DEBUG_CONTACT_CLEAN)
        # TODO: next line breaks test_subscriptor.TestContact.test2_cliente_que_no_tiene_email_debe_tener_email_en_...
        #       Fix the test and explain why the field is not needed anymore or submit a different solution.
        self.no_email = self.email is None
        try:
            result = super().save(*args, **kwargs)
        except IntegrityError as ie_exc:
            if skip_clean:
                raise ValidationError(ie_exc)
            else:
                raise
        self._loaded_phones = self._phones_snapshot()
        return result

    def is_debtor(self):
        """
        Checks if the contact has expired invoices, returns True or False
        """
        return bool(self.expired_invoices_count())

    def get_pending_invoices(self):
        """
        Returns a queryset with the pending invoices for the contact.
        """
        return self.invoice_set.filter(paid=False, debited=False, canceled=False, uncollectible=False)

    def pending_invoices_count(self):
        return self.get_pending_invoices().count()

    def get_expired_invoices(self):
        """
        Returns a queryset with the expired invoices for the contact.
        """
        return self.invoice_set.filter(
            expiration_date__lt=date.today(),
            paid=False,
            debited=False,
            canceled=False,
            uncollectible=False,
        )

    def expired_invoices_count(self):
        """
        Counts the amount of expired invoices for the contact.
        """
        return self.get_expired_invoices().count()

    def get_total_invoices_count(self):
        return self.invoice_set.count()

    def get_paid_invoices_count(self):
        return self.invoice_set.filter(Q(paid=True) | Q(debited=True)).count()

    def get_latest_invoice(self):
        if self.invoice_set.exists():
            return self.invoice_set.latest("id")
        else:
            return None

    def add_to_campaign(self, campaign_id):
        """
        Adds a contact to a campaign if not already added.

        Args:
            campaign_id (int): The ID of the campaign to add the contact to.

        Returns:
            str: A success message if the contact was added.

        Raises:
            Campaign.DoesNotExist: If the campaign with the given ID doesn't exist.
            ContactAlreadyInCampaignError: If the contact is already in the campaign.
        """
        try:
            campaign = Campaign.objects.get(pk=campaign_id)
        except Campaign.DoesNotExist:
            raise Campaign.DoesNotExist(f"Campaign with ID {campaign_id} does not exist.")

        contact_campaign_status, created = ContactCampaignStatus.objects.get_or_create(contact=self, campaign=campaign)

        if created:
            return _("Contact {name} (ID: {id}) added to campaign {campaign}").format(
                name=self.get_full_name(),
                id=self.id,
                campaign=campaign.name,
            )
        else:
            raise Exception(
                _("Contact %(name)s (ID: %(id)s) is already in campaign %(campaign)s")
                % {
                    "name": self.get_full_name(),
                    "id": self.id,
                    "campaign": campaign.name,
                }
            )

    def has_active_subscription(self, count=False):
        """
        Checks if the contact has any active subscription. If count is passed through this, it will instead return
        how many of these they have.
        """
        subs = self.subscriptions.filter(active=True)
        return subs.exists() if count is False else subs.count()

    def get_debt(self):
        """
        Returns how much money the contact owes, in the local currency. What is owed in other currencies is never
        added to it: see get_debt_in_other_currencies.
        """
        local, _ = split_by_currency(self.get_expired_invoices())
        return local.aggregate(Sum("amount"))["amount__sum"]

    def get_debt_in_other_currencies(self):
        """What the contact owes in currencies other than the local one: [{"currency", "count", "total"}]."""
        return split_by_currency(self.get_expired_invoices())[1]

    def has_no_open_issues(self, category=None):
        """
        Checks if all the issues for this contact are finalized, that is, in a terminal status
        (IssueStatus.is_terminal).
        """
        if category:
            return (
                self.issue_set.filter(
                    status__is_terminal=True,
                    category=category,
                ).count()
                == self.issue_set.filter(category=category).count()
            )
        else:
            return (
                self.issue_set.filter(status__is_terminal=True).count()
                == self.issue_set.all().count()
            )

    def get_subscriptions(self):
        """
        Returns a queryset with the subscriptions of this contact.
        """
        return self.subscriptions.all()

    def get_active_subscriptions(self, exclude_id=None):
        result = self.subscriptions.filter(active=True)
        if exclude_id:
            result = result.exclude(id=exclude_id)
        return result

    def get_active_subscriptionproducts(self):
        return (
            SubscriptionProduct.objects.filter(subscription__active=True, subscription__contact=self)
            .select_related('product')  # Assumes `product` is a ForeignKey
            .prefetch_related(
                Prefetch(
                    'label_contact',
                    queryset=Contact.objects.only('id', 'name', 'last_name'),  # Customize fields as needed
                )
            )
            .order_by("product__billing_priority", "product__id")
        )

    def get_subscriptions_with_expired_invoices(self):
        """
        Returns a list with the distinct subscriptions that have expired invoices
        """
        subscriptions = []
        for invoice in self.get_expired_invoices():
            for invoice_item in invoice.invoiceitem_set.all():
                if invoice_item.subscription and invoice_item.subscription not in subscriptions:
                    subscriptions.append(invoice_item.subscription)
        return subscriptions

    def get_first_active_subscription(self):
        """
        Returns the first active subscription by id
        """
        if self.has_active_subscription():
            return self.subscriptions.filter(active=True)[0]
        else:
            return None

    def last_activity(self):
        """
        Returns the latest activity of this contact.
        """
        return get_latest_from_prefetch(self, "activity_set")

    def last_incoming_activity(self):
        """
        Returns the latest incoming activity (direction='I') of this contact.
        """
        try:
            return self.activity_set.filter(direction='I').latest('datetime')
        except Activity.DoesNotExist:
            return None

    def last_outgoing_activity(self):
        """
        Returns the latest outgoing activity (direction='O') of this contact.
        """
        try:
            return self.activity_set.filter(direction='O').latest('datetime')
        except Activity.DoesNotExist:
            return None

    def get_last_activity_formatted(self):
        """
        Returns formatted string with both last incoming and outgoing activities.
        Format: "<b>In:</b> DD/MM/YYYY Type | <b>Out:</b> DD/MM/YYYY Type"
        Returns HTML-safe string with bold labels.
        """
        parts = []

        last_in = self.last_incoming_activity()
        if last_in:
            in_date = last_in.datetime.date().strftime("%d/%m/%Y")
            in_type = last_in.get_activity_type_display() or ''
            parts.append(f'<b>{_("In")}:</b> {in_date} {in_type}')

        last_out = self.last_outgoing_activity()
        if last_out:
            out_date = last_out.datetime.date().strftime("%d/%m/%Y")
            out_type = last_out.get_activity_type_display() or ''
            parts.append(f'<b>{_("Out")}:</b> {out_date} {out_type}')

        return mark_safe(' | '.join(parts)) if parts else None

    def get_gender(self):
        """
        Gets the description of the gender (Male, Female, Other)
        """
        genders = dict(GENDERS)
        return genders.get(self.gender, "N/A")

    def add_newsletter(self, newsletter_id):
        sn, created = SubscriptionNewsletter.objects.get_or_create(
            contact=self, product=Product.objects.get(id=newsletter_id, type="N")
        )
        if not created and not sn.active:
            sn.active = True
            sn.save()

    def add_newsletter_by_slug(self, newsletter_slug):
        try:
            sn, created = SubscriptionNewsletter.objects.get_or_create(
                contact=self, product=Product.objects.get(slug=newsletter_slug, type="N")
            )
            if not created and not sn.active:
                sn.active = True
                sn.save()
        except (Product.DoesNotExist, SubscriptionNewsletter.MultipleObjectsReturned):
            pass

    def get_newsletters(self):
        """
        Returns a queryset with all the newsletters that this contact has subscriptions in (active or inactive).
        """
        return self.subscriptionnewsletter_set.all()

    def get_active_newsletters(self):
        """
        Returns a queryset with all the newsletters that this contact has subscriptions in (active only).
        """
        return self.get_newsletters().filter(active=True)

    def remove_newsletter(self, newsletter_id):
        try:
            newsletter = Product.objects.get(id=newsletter_id, type="N")
        except Product.DoesNotExist:
            raise _("Invalid product id")
        else:
            self.get_active_newsletters().filter(product=newsletter).delete()

    def remove_newsletters(self):
        """Remove all contac's active newsletters"""
        self.get_active_newsletters().delete()

    def has_newsletter(self, newsletter_id):
        return self.get_active_newsletters().filter(product_id=newsletter_id).exists()

    def get_newsletter_products(self):
        return Product.objects.filter(
            type="N", subscriptionnewsletter__contact=self, subscriptionnewsletter__active=True
        )

    def get_last_paid_invoice(self):
        """
        Returns the last paid invoice for this contact if it exists. Returns None if they have none.
        """
        try:
            return self.invoice_set.filter(Q(paid=True) | Q(debited=True)).latest("id")
        except Exception:
            return None

    def add_product_history(
        self,
        subscription,
        product,
        new_status,
        campaign=None,
        seller=None,
        override_date=None,
    ):
        """
        Adds a product history for this contact on the ContactProductHistory table. This is used to keep record of
        how many times a Contact has been active or inactive, and when. Soon this will be improved.
        """
        # TODO: this method should be migrated to the Subscription model

        history_of_this_product = subscription.contactproducthistory_set.filter(product=product)

        if history_of_this_product.exists():
            latest_history_of_this_product = history_of_this_product.latest("id")
        else:
            latest_history_of_this_product = None

        if latest_history_of_this_product:
            if latest_history_of_this_product.status == new_status:
                # if this is the same event, we will do nothing
                pass
            else:
                # if this is a different event, then we will activate or deactivate accordingly
                ContactProductHistory.objects.create(
                    contact=self,
                    subscription=subscription,
                    date=override_date or date.today(),
                    product=product,
                    status=new_status,
                    seller=seller,
                )
        else:
            ContactProductHistory.objects.create(
                contact=self,
                subscription=subscription,
                date=override_date or date.today(),
                product=product,
                status=new_status,
                seller=seller,
            )

    def get_total_issues_count(self):
        return self.issue_set.all().count()

    def get_finished_issues_count(self):
        return self.issue_set.filter(status__is_terminal=True).count()

    def get_open_issues_count(self):
        return self.get_total_issues_count() - self.get_finished_issues_count()

    def get_open_issues_by_subcategory_count(self, sub_category_slug):
        return (
            self.issue_set.filter(sub_category__slug=sub_category_slug)
            .exclude(status__is_terminal=True)
            .count()
        )

    def get_open_issues_by_category_count(self, category):
        return (
            self.issue_set.filter(category=category)
            .exclude(status__is_terminal=True)
            .count()
        )

    def get_finished_issues_by_category_count(self, category):
        return self.issue_set.filter(category=category, status__is_terminal=True).count()

    def get_total_scheduledtask_count(self):
        return self.scheduledtask_set.count()

    def get_total_activities_count(self):
        return self.activity_set.count()

    def do_not_call(self, phone_att="phone"):
        number = getattr(self, phone_att)
        if phone_att == "work_phone":
            return DoNotCallNumber.objects.filter(number__iexact=number).exists()
        elif not number:
            return False
        elif isinstance(number, str):
            return DoNotCallNumber.objects.filter(number__contains=number).exists()
        elif number.national_number is None:
            return False
        return DoNotCallNumber.objects.filter(number__contains=number.national_number).exists()

    def do_not_call_phone(self):
        return self.do_not_call("phone")

    def do_not_call_work_phone(self):
        return self.do_not_call("work_phone")

    def do_not_call_mobile(self):
        return self.do_not_call("mobile")

    def get_email_bounce_action(self):
        if not self.email:
            return None
        return EmailBounceActionLog.objects.filter(email=self.email).order_by("-created").first()

    def date_of_first_invoice(self):
        if self.invoice_set.exists():
            return self.invoice_set.first().creation_date
        else:
            return None

    def merge_other_contact_into_this(
        self,
        source: "Contact",
        name: str = None,
        last_name: str = None,
        id_document: str = None,
        phone: str = None,
        mobile: str = None,
        work_phone: str = None,
        email: str = None,
        gender: str = None,
        subtype_id: str = None,
        education: str = None,
        ocupation_id: str = None,
        birthdate: str = None,
    ) -> list:
        """Takes a source contact and merges it within this one. It allows the manual overriding of data.

        Args:
            source (Contact): The contact whose data is going to be deleted and merged into this one.
            name (str, optional): Override name. Defaults to None.
            last_name (str, optional): Override last name. Defaults to None.
            id_document (str, optional): Override id document. Defaults to None.
            phone (str, optional): Override phone. Defaults to None.
            mobile (str, optional): Override mobie. Defaults to None.
            work_phone (str, optional): Override work phone. Defaults to None.
            email (str, optional): Override email address. Defaults to None.
            gender (str, optional): Override gender. Defaults to None.
            subtype_id (str, optional): Override subtype_id. Defaults to None.
            education (str, optional): Override education choice. Defaults to None.
            ocupation_id (str, optional): Override ocupation_id. Defaults to None.
            birthdate (str, optional): Override birthdate. Defaults to None.
        """
        errors = []
        try:
            if email:
                source.email = None
                source.no_email = True
                source.save()
            if not email or email == "":
                self.email = None
                self.no_email = True
            else:
                self.email = email.strip()
                self.no_email = False
            self.save()  # check for the try
            if name:
                self.name = name.strip()
            if last_name:
                self.last_name = last_name.strip()
            if id_document:
                if source.id_document == id_document.strip():
                    source.id_document = None
                    source.save()
                self.id_document = id_document.strip()
            if self.id_document == "":
                self.id_document = None
            if phone:
                self.phone = phone.strip()
            if work_phone:
                self.work_phone = work_phone.strip()
            if mobile:
                self.mobile = mobile.strip()
            if gender:
                self.gender = gender.strip()
            if subtype_id:
                self.subtype_id = int(subtype_id.strip())
            if education:
                self.education = education.strip()
            if ocupation_id:
                # Ocupation's primary key is a code like "011": as an int it would lose the leading zero.
                self.ocupation_id = ocupation_id.strip()
            if birthdate:
                self.birthdate = birthdate.strip()
            self.notes = (
                f"Combined from {source.id} - {source.get_full_name()} at {date.today()}" + f"\n{self.notes or ''}"
            )
            if source.notes:
                self.notes += f"\n\nNotes imported from {source.id} - {source.get_full_name()}\n\n"
                self.notes += source.notes
            # The mark of a merged-away contact stays with the source: if the source had been merged away before,
            # copying it would mark this contact, the one that stays, for deletion too.
            for tag in source.tags.exclude(name=MERGED_AWAY_CONTACT_TAG):
                self.tags.add(tag.name)
            self.save()
            source.addresses.update(contact=self)
            source.subscriptions.update(contact=self)
            source.invoice_set.update(contact=self)
            # We need to delete the activities that have a campaign and are yet to be resolved
            source.activity_set.filter(campaign__isnull=False, status__in=["A", "P"]).delete()
            # Then we update the contact of the remaining activities
            source.activity_set.update(contact=self)
            source.issue_set.update(contact=self)
            # The campaigns of the source that were already worked move to this contact, so their history is kept. The
            # open ones are deleted, like the pending activities above: left on the source, they keep an empty contact
            # assigned to a seller, and moved here they could reserve this contact for a campaign that hides it from
            # every other one (see Campaign.get_not_contacted). ContactCampaignStatus is unique on (contact, campaign):
            # where this contact is already in the campaign, its own status stays.
            source_statuses = source.contactcampaignstatus_set
            source_statuses.filter(status__in=OPEN_CAMPAIGN_STATUSES).delete()
            source_statuses.filter(campaign__in=self.contactcampaignstatus_set.values("campaign")).delete()
            source_statuses.update(contact=self)
            source.contactproducthistory_set.update(contact=self)
            source.tags.add(MERGED_AWAY_CONTACT_TAG)

        except Exception as e:
            errors.append(e)

        return errors

    def add_single_invoice_with_products(self, products, payment_type, expiration_days=30):
        """
        Creates a one-time invoice for this contact. `products` is either an iterable of products (one copy each)
        or a dict mapping each product to its number of copies.
        """
        from invoicing.models import Invoice

        copies_by_product = products if isinstance(products, dict) else dict.fromkeys(products, 1)

        invoice = Invoice.objects.create(
            contact=self,
            payment_type=payment_type,
            creation_date=date.today(),
            expiration_date=date.today() + timedelta(days=expiration_days),
            service_to=date.today(),
            service_from=date.today(),
            amount=0,
        )
        for product, copies in copies_by_product.items():
            invoice.add_item(product, copies=copies)
        invoice.amount = invoice.get_total_amount()
        invoice.save()
        return invoice

    def get_full_name(self):
        return " ".join(filter(None, (self.name, self.last_name)))

    get_full_name.short_description = _("Full name")

    def get_full_id_document(self):
        return " ".join(
            filter(None, (self.id_document_type.name if self.id_document_type else None, self.id_document))
        )

    get_full_id_document.short_description = _("Full ID document")

    def create_address_from_email(self):
        if self.email:
            address = Address.objects.create(
                address_1=self.email,
                city=getattr(settings, "DEFAULT_CITY", None),
                state=State.objects.get(name=getattr(settings, "DEFAULT_STATE", None)),
                address_type="digital",
                contact=self,
            )
            return address
        return None

    def get_last_subscription(self):
        return self.subscriptions.order_by("-id").first()

    def get_last_subscription_renewal_type(self):
        last_subscription = self.get_last_subscription()
        if last_subscription:
            return last_subscription.get_renewal_type_display()
        return None

    def get_last_subscription_end_date(self, include_cancelled=False, include_unsubscribed=False):
        """
        Get the end date of the last subscription.

        Args:
            include_cancelled: Whether to include cancelled subscriptions
            include_unsubscribed: Whether to include unsubscribed subscriptions

        Returns:
            Date object or None
        """
        queryset = self.subscriptions.all()

        if not include_cancelled:
            # Filter out cancelled subscriptions by checking if their invoices are cancelled
            queryset = queryset.filter(invoice__canceled=False)

        if not include_unsubscribed:
            # Filter out unsubscribed subscriptions
            queryset = queryset.filter(unsubscription_date__isnull=True)

        last_subscription = queryset.order_by("-start_date").first()

        if last_subscription and last_subscription.end_date:
            return last_subscription.end_date
        return None

    class Meta:
        verbose_name = _("contact")
        verbose_name_plural = _("contacts")
        ordering = ("-id",)
        permissions = [
            ("can_merge_contacts", _("Can merge contacts")),
            ("can_export_contacts", _("Can export contacts")),
        ]


class Country(models.Model):
    name = models.CharField(max_length=50)
    code = models.CharField(max_length=2, unique=True)  # ISO 3166-1 alpha-2 codes
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("country")
        verbose_name_plural = _("countries")
        ordering = ('name',)


class State(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10, null=True, blank=True)  # State/region code
    country = models.ForeignKey(Country, on_delete=models.SET_NULL, null=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("state")
        verbose_name_plural = _("states")
        ordering = ('name',)
        unique_together = [['code', 'country']]


class City(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10, null=True, blank=True)
    state = models.ForeignKey(State, on_delete=models.SET_NULL, null=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("city")
        verbose_name_plural = _("cities")
        ordering = ('name',)


class Address(models.Model):
    """
    Model that contains all the addresses for each contact. They're reused throughout the subscriptions,
    issues, and more models. This uses settings.
    """

    contact = models.ForeignKey(
        Contact,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        verbose_name=_("Contact"),
        related_name="addresses",
    )
    address_1 = models.CharField(max_length=255, blank=True, null=True, verbose_name=_("Address 1"))
    address_2 = models.CharField(max_length=255, blank=True, null=True, verbose_name=_("Address 2"))
    city = models.CharField(
        max_length=64,
        blank=True,
        null=True,
        default=getattr(settings, "DEFAULT_CITY", None),
        verbose_name=_("City"),
    )
    email = LowercaseEmailField(blank=True, null=True, verbose_name=_("Email"))
    address_type = models.CharField(max_length=50, choices=ADDRESS_TYPE_CHOICES, verbose_name=_("Address type"))
    notes = models.TextField(blank=True, null=True, verbose_name=_("Notes"))
    default = models.BooleanField(default=False, verbose_name=_("Default"))
    # history = HistoricalRecords()
    picture = models.FileField(upload_to="address_pictures/", blank=True, null=True)
    google_maps_url = models.CharField(max_length=2048, null=True, blank=True)
    do_not_show = models.BooleanField(default=False, help_text=_("Do not show in picture/google maps list"))

    # GEOREF fields
    georef_point = gismodels.PointField(blank=True, null=True)
    latitude = models.DecimalField(null=True, blank=True, max_digits=10, decimal_places=6)
    longitude = models.DecimalField(null=True, blank=True, max_digits=10, decimal_places=6)
    verified = models.BooleanField(null=True, default=False)
    needs_georef = models.BooleanField(null=True, default=False)
    # These last three fields are here for debug reasons. The first one is totally unused
    address_georef_id = models.IntegerField(null=True, blank=True)
    state_georef_id = models.IntegerField(null=True, blank=True)
    city_georef_id = models.IntegerField(null=True, blank=True)
    country_old = models.CharField(
        verbose_name=_("Country (old)"),
        max_length=50,
        blank=True,
        null=True,
    )
    state_old = models.CharField(
        verbose_name=_("State (old)"),
        max_length=50,
        blank=True,
        null=True,
        default=getattr(settings, "DEFAULT_STATE", None),
    )
    if settings.USE_STATES_CHOICE:
        state_old.choices = settings.STATES

    # New fields with explicit column names
    country = models.ForeignKey(
        'core.Country',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("Country"),
        db_column='country_fk',  # Explicit different column name
    )
    state = models.ForeignKey(
        'core.State',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("State"),
        db_column='state_fk',  # Explicit different column name
    )
    city_fk = models.ForeignKey(
        'core.City',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("City"),
        db_column='city_fk',  # Explicit different column name
    )
    name = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name=_("Name"),
        help_text=_("Name of the address. It can be a reference to the address or the name of the person"),
    )

    @cached_property
    def country_name(self):
        return self.country.name if self.country else None

    @cached_property
    def state_name(self):
        return self.state.name if self.state else None

    @cached_property
    def needs_state(self):
        """
        Whether a missing state is a missing piece of data: only when the address has no country, or its country has
        states to choose from. A foreign address (PayPal, for instance) has no state on file to point to.
        """
        if self.state_id:
            return False
        return self.country_id is None or not self.is_abroad

    @cached_property
    def is_abroad(self):
        """
        Whether the address is in a country with no states on file, so a list that names only the street would not
        tell where it is (it/utopia-crm-ladiaria#145). With no country it is not: its state, if any, says where.
        """
        return self.country_id is not None and not State.objects.filter(country_id=self.country_id).exists()

    @cached_property
    def abroad_label(self):
        """Street, city and country: how a foreign address reads in a short list."""
        return ", ".join(filter(None, (self.address_1, self.get_city(), self.country_name)))

    def __str__(self):
        address_str = ', '.join(
            filter(None, (self.address_1, self.address_2, self.get_city(), self.state_name, self.country_name))
        )
        return f"{address_str} ({self.name})" if self.name else address_str

    def add_note(self, note):
        self.notes = f"{note}" if not self.notes else self.notes + f"\n{note}"
        self.save()

    def get_routes(self):
        sps = SubscriptionProduct.objects.filter(address=self.id).order_by('route')
        routes = []
        for sp in sps:
            if sp.route:
                routes.append(str(sp.route.number))
        if len(routes) > 0:
            routes = list(set(routes))
            return ", ".join(routes)
        else:
            return "N/A"

    def reset_georef(self):
        self.latitude, self.longitude, self.georef_point = None, None, None
        self.state_georef_id, self.city_georef_id = None, None
        self.needs_georef = True
        self.verified = False
        self.save()

    def save(self, *args, **kwargs):
        if self.latitude and self.longitude:
            self.georef_point = Point(float(self.longitude), float(self.latitude), srid=4326)
        if self.georef_point and not (self.latitude and self.longitude):
            self.latitude = self.georef_point.y
            self.longitude = self.georef_point.x
        if self.state_georef_id and self.city_georef_id and self.georef_point:
            self.verified = True
            self.needs_georef = False
        if self.country_id is None and self.state_id:
            # The country of an address without one is its state's: a state belongs to a single country
            self.country_id = self.state.country_id
        super(Address, self).save(*args, **kwargs)

    def get_city(self):
        return self.city_fk.name if self.city_fk else self.city

    def get_option_label(self):
        """
        How the address reads in a list to choose from: street, second line, city and state. The second line is there
        to help the agent tell which address is which.
        """
        return ", ".join(filter(None, (self.address_1, self.address_2, self.get_city(), self.state_name)))

    @staticmethod
    def same_place_key(address_1, city, state_id):
        """
        What two addresses of a contact must share to be the same one: street, city and state, with no regard for case
        or repeated spaces. The second line doesn't count: it holds complementary information (the cross streets, how
        to find the door), and the same address loaded twice rarely carries the same words there. The apartment goes
        in the street line. Nothing looser than this: telling apart two neighbours is not a call to make on
        resemblance.
        """

        def clean(value):
            return " ".join((value or "").split()).lower()

        return clean(address_1), clean(city), state_id

    @classmethod
    def find_same(cls, contact, address_1, city, state):
        """
        The contact's address that is the same one as these values (see same_place_key), or None. Among several, the
        verified one goes first, then the oldest.
        """
        if contact is None:
            return None
        key = cls.same_place_key(address_1, city, state.id if state else None)
        same = [
            address
            for address in cls.objects.filter(contact=contact)
            if cls.same_place_key(address.address_1, address.city, address.state_id) == key
        ]
        same.sort(key=lambda address: (not address.verified, address.id))
        return same[0] if same else None

    @classmethod
    def find_same_or_create(cls, contact, address_1, address_2, city, state, notes=None):
        """
        For the forms where an agent types a new address in passing (an issue, a scheduled address change): the
        contact's same address if it has one (see find_same), else a new one. Returns (address, created).

        What was typed is not lost on the address used: the second line fills it if it had none, and the notes are
        added to its own.
        """
        address = cls.find_same(contact, address_1, city, state)
        if address is None:
            address = cls.objects.create(
                contact=contact, address_1=address_1, address_2=address_2, city=city, state=state, notes=notes
            )
            return address, True
        changed = False
        if address_2 and not address.address_2:
            address.address_2, changed = address_2, True
        if notes and notes not in (address.notes or ""):
            address.notes, changed = f"{address.notes}\n{notes}" if address.notes else notes, True
        if changed:
            address.save()
        return address, False

    def merge_other_address_into_this(
        self,
        source: "Address",
        address_1: str = None,
        address_2: str = None,
        city: str = None,
        email: str = None,
        address_type: str = None,
        notes: str = None,
        default: bool = None,
        name: str = None,
        state_id: int = None,
        country_id: int = None,
        city_fk_id: int = None,
        latitude: float = None,
        longitude: float = None,
        google_maps_url: str = None,
    ) -> list:
        """Takes a source address and merges it into this one, allowing manual field overrides.

        Args:
            source (Address): The address to be merged into this one and then deleted.
            address_1 (str, optional): Override address line 1.
            address_2 (str, optional): Override address line 2.
            city (str, optional): Override city string.
            email (str, optional): Override email.
            address_type (str, optional): Override address type.
            notes (str, optional): Override notes.
            default (bool, optional): Override default status.
            name (str, optional): Override address name.
            state_id (int, optional): Override state FK.
            country_id (int, optional): Override country FK.
            city_fk_id (int, optional): Override city FK.
            latitude (float, optional): Override latitude.
            longitude (float, optional): Override longitude.
            google_maps_url (str, optional): Override Google Maps URL.

        Returns:
            list: List of errors encountered during merge, empty if successful.
        """
        if source.pk == self.pk:
            return [_("An address can't be merged into itself.")]
        errors = []
        try:
            # One transaction: an error halfway leaves both addresses as they were
            with transaction.atomic():
                # Update fields with provided overrides
                if address_1 is not None:
                    self.address_1 = address_1.strip() if address_1 else None
                if address_2 is not None:
                    self.address_2 = address_2.strip() if address_2 else None
                if city is not None:
                    self.city = city.strip() if city else None
                if email is not None:
                    self.email = email.strip() if email else None
                if address_type is not None:
                    self.address_type = address_type
                if name is not None:
                    self.name = name.strip() if name else None
                if default is not None:
                    self.default = default
                elif source.default:
                    # The default mark goes with the merge, or the contact would be left with no default address
                    self.default = True
                if google_maps_url is not None:
                    self.google_maps_url = google_maps_url.strip() if google_maps_url else None

                # Handle FK fields
                if state_id is not None:
                    self.state_id = state_id if state_id else None
                if country_id is not None:
                    self.country_id = country_id if country_id else None
                if city_fk_id is not None:
                    self.city_fk_id = city_fk_id if city_fk_id else None

                # Handle georef data
                if latitude is not None:
                    self.latitude = latitude
                if longitude is not None:
                    self.longitude = longitude

                # Merge notes
                if notes is not None:
                    self.notes = notes
                else:
                    # Append source notes if not overridden
                    merge_note = f"Merged from address {source.id} on {date.today()}"
                    if self.notes:
                        self.notes = f"{merge_note}\n{self.notes}"
                    else:
                        self.notes = merge_note

                    if source.notes:
                        self.notes += f"\n\nNotes from address {source.id}:\n{source.notes}"

                self.save()

                # Transfer all related objects from source to target. Every FK to Address has to be here: the
                # product and billing ones are SET_NULL (a subscription silently left with no address), the issue and
                # scheduled task ones are CASCADE (deleted along with the source).
                source.subscriptionproduct_set.update(address=self)
                Subscription.objects.filter(billing_address=source).update(billing_address=self)
                source.issue_set.update(address=self)
                source.scheduledtask_set.update(address=self)
                # SET_NULL, but a way back to this address finds the route the products had here through it
                from logistics.models import RouteChange

                RouteChange.objects.filter(address=source).update(address=self)

                # Delete the source address. Without its default mark first: deleting a default address tells the web
                # the contact has no address, and this one already took the mark.
                if source.default:
                    Address.objects.filter(pk=source.pk).update(default=False)
                    source.default = False
                source.delete()

        except Exception as e:
            errors.append(str(e))

        return errors

    class Meta:
        verbose_name = _("address")
        verbose_name_plural = _("addresses")
        permissions = [
            ("can_merge_addresses", _("Can merge addresses")),
        ]


class SubscriptionProduct(models.Model):
    """
    Contains a single product of type 'S' (subscription) inside of a subscription for a single contact.
    This allows contacts to have more than one product with its respective amount of copies, address where the product
    is delivered, and route/order.
    """

    product = models.ForeignKey("core.Product", on_delete=models.CASCADE, null=True, verbose_name=_("Product"))
    subscription = models.ForeignKey("core.Subscription", on_delete=models.CASCADE, verbose_name=_("Subscription"))
    copies = models.PositiveSmallIntegerField(default=1, verbose_name=_("Copies"))
    address = models.ForeignKey(
        "core.Address", blank=True, null=True, on_delete=models.SET_NULL, verbose_name=_("Address")
    )
    route = models.ForeignKey(
        "logistics.Route",
        blank=True,
        null=True,
        verbose_name=_("Route"),
        on_delete=models.SET_NULL,
    )
    order = models.PositiveSmallIntegerField(verbose_name=_("Order"), blank=True, null=True)
    label_message = models.CharField(max_length=40, blank=True, null=True, verbose_name=_("Label message"))
    special_instructions = models.TextField(blank=True, null=True, verbose_name=_("Special instructions"))
    label_contact = models.ForeignKey(
        "core.contact", blank=True, null=True, on_delete=models.SET_NULL, verbose_name=_("Label contact")
    )
    seller = models.ForeignKey(
        "support.Seller", blank=True, null=True, on_delete=models.SET_NULL, verbose_name=_("Seller")
    )
    has_envelope = models.PositiveSmallIntegerField(
        blank=True, null=True, verbose_name=_("Envelope"), choices=ENVELOPE_CHOICES
    )
    original_datetime = models.DateTimeField(
        blank=True,
        null=True,
        default=timezone.now,
        verbose_name=_("Original date and time"),
        help_text=_(
            "Date and time when the subscription product was originally created, regardless of the subscription."
            " This product might have been inherited from another subscription."
        ),
    )
    active = models.BooleanField(default=True)

    def __str__(self):
        parts = [str(self.product)] if self.product else []
        if self.address:
            parts.append(str(self.address.address_1))
        try:
            parts.append(self.subscription.contact.get_full_name())
        except Subscription.DoesNotExist:
            pass
        return " - ".join(parts)

    def get_subscription_active(self):
        return self.subscription.active

    class Meta:
        verbose_name = _("Subscription Product")
        verbose_name_plural = _("Subscription Products")


class SubscriptionNewsletter(models.Model):
    """
    Similar to SubscriptionProduct, this contains a single product of type 'N' (newsletter) for a single contact, but
    inside of the same contact. So one contact can only have one set of newsletters which they will receive.
    """

    product = models.ForeignKey("core.Product", on_delete=models.CASCADE, limit_choices_to={"type": "N"})
    contact = models.ForeignKey("core.Contact", on_delete=models.CASCADE)
    active = models.BooleanField(default=True)

    def __str__(self):
        return str(self.product)


class Subscription(models.Model):
    """
    Model that holds a contract in which the contact will be able to receive one or more products (see
    SubscriptionProduct). This will allow you to bill the contact for this service (invoicing app) if the subscription
    has a paid type.
    # TODO: active field can be implemented using status field, it will be less confusing and redundant, do it ASAP
    """

    class RENEWAL_TYPE_CHOICES(models.TextChoices):
        AUTOMATIC = "A", _("Auto-renewal subscription")
        MANUAL = "M", _("One-time subscription")

    class InactivityReasonChoices(models.IntegerChoices):
        # Formerly INACTIVITY_REASONS
        NORMAL_END = 1, _("Normal end")
        PAUSED = 2, _("Paused")
        ADDED_PRODUCTS = 3, _("Added products")
        CHANGED_PRODUCTS = 4, _("Changed products")
        DEBTOR = 13, _("Debtor")
        DEBTOR_AUTOMATIC = 16, _("Debtor, automatic unsubscription")
        RETENTION = 17, _("Retention")
        ALL_PRODUCTS_REMOVED = 18, _("All products removed")
        NOT_APPLICABLE = 99, _("N/A")

    class UnsubscriptionTypeChoices(models.IntegerChoices):
        # Formerly UNSUBSCRIPTION_TYPE
        COMPLETE = 1, _("Complete unsubscription")
        PARTIAL = 2, _("Partial unsubscription")
        CHANGED_PRODUCTS = 3, _("Changed products")
        ADDED_PRODUCTS = 4, _("Added products")
        RETENTION = 5, _("Retention")
        ALL_PRODUCTS_REMOVED = 6, _("All products removed")

    campaign = models.ForeignKey(
        "core.Campaign", blank=True, null=True, verbose_name=_("Campaign"), on_delete=models.SET_NULL
    )
    active = models.BooleanField(default=True, verbose_name=_("Active"))
    contact = models.ForeignKey(
        Contact, on_delete=models.CASCADE, verbose_name=_("Contact"), related_name="subscriptions"
    )
    type = models.CharField(max_length=1, default="N", choices=SUBSCRIPTION_TYPE_CHOICES, verbose_name=_("Type"))
    status = models.CharField(
        default="OK", max_length=2, choices=SUBSCRIPTION_STATUS_CHOICES, verbose_name=_("Status")
    )

    # Billing information. This is added in case it's necessary.
    billing_name = models.CharField(max_length=100, blank=True, null=True, verbose_name=_("Billing name"))
    billing_id_doc = models.CharField(
        max_length=20, blank=True, null=True, verbose_name=_("Billing Identification Document")
    )
    rut = models.CharField(max_length=12, blank=True, null=True, verbose_name=_("UTR"))
    billing_phone = PhoneNumberField(blank=True, default="", verbose_name=_("Billing phone"), db_index=True)
    billing_phone_extension = models.CharField(
        blank=True, default="", max_length=16, verbose_name=_("Billing phone extension")
    )
    balance = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name=_("Balance"),
        help_text=_("Positive for discount, negative for surcharge"),
    )
    send_bill_copy_by_email = models.BooleanField(default=True, verbose_name=_("Send bill copy by email"))
    billing_address = models.ForeignKey(
        Address,
        blank=True,
        null=True,
        verbose_name=_("Billing address"),
        related_name="billing_contacts",
        on_delete=models.SET_NULL,
    )
    billing_email = LowercaseEmailField(blank=True, null=True, verbose_name=_("Billing email"))
    envelope = models.BooleanField(default=False, verbose_name=_("Envelope"), null=True)
    free_envelope = models.BooleanField(default=False, verbose_name=_("Free envelope"), null=True)
    start_date = models.DateField(blank=True, null=True, default=get_default_start_date, verbose_name=_("Start date"))
    end_date = models.DateField(blank=True, null=True, verbose_name=_("End date"))
    next_billing = models.DateField(
        default=get_default_next_billing, blank=True, null=True, verbose_name=_("Next billing")
    )
    highlight_in_listing = models.BooleanField(default=False, verbose_name=_("Highlight in listing"))
    send_pdf = models.BooleanField(default=False, verbose_name=_("Send pdf"))
    inactivity_reason = models.IntegerField(
        choices=InactivityReasonChoices.choices,
        blank=True,
        null=True,
        verbose_name=_("Inactivity reason"),
        help_text=_("Reason for the inactivity of the subscription"),
    )
    pickup_point = models.ForeignKey(
        "logistics.PickupPoint", on_delete=models.CASCADE, blank=True, null=True, verbose_name=_("Pickup point")
    )

    # Unsubscription
    unsubscription_date = models.DateField(blank=True, null=True, verbose_name=_("Unsubscription date"))
    unsubscription_manager = models.ForeignKey(
        User, verbose_name=_("Unsubscription manager"), null=True, blank=True, on_delete=models.SET_NULL
    )
    unsubscription_reason = models.PositiveSmallIntegerField(
        choices=settings.UNSUBSCRIPTION_REASON_CHOICES,
        blank=True,
        null=True,
        verbose_name=_("Unsubscription reason"),
        help_text=_("Reason why the user finished definitively the subscription"),
    )
    unsubscription_channel = models.PositiveSmallIntegerField(
        choices=settings.UNSUBSCRIPTION_CHANNEL_CHOICES,
        blank=True,
        null=True,
        verbose_name=_("Unsubscription channel"),
    )
    unsubscription_type = models.PositiveSmallIntegerField(
        choices=UnsubscriptionTypeChoices.choices,
        blank=True,
        null=True,
        verbose_name=_("Unsubscription type"),
    )
    unsubscription_addendum = models.TextField(blank=True, null=True, verbose_name=_("Unsubscription addendum"))
    unsubscription_products = models.ManyToManyField(
        Product,
        related_name="unsubscriptions",
    )
    added_products = models.ManyToManyField(
        Product,
        related_name="subscriptions_added",
        blank=True,
    )

    # Product
    products = models.ManyToManyField(Product, through="SubscriptionProduct", verbose_name=_("Products"))
    frequency = models.PositiveSmallIntegerField(
        default=1, help_text=_("Frequency of billing in months"), verbose_name=_("Frequency")
    )
    payment_type = models.CharField(
        # TODO: Should've been deprecated when the new FKs for method and type were introduced, do it ASAP
        max_length=2,
        choices=settings.SUBSCRIPTION_PAYMENT_METHODS,
        null=True,
        blank=True,
        verbose_name=_("Payment type"),
    )
    currency = models.CharField(
        _("Currency"),
        max_length=3,
        default=get_default_currency,
        help_text=_("ISO 4217 code. Its invoices are in this currency."),
    )

    updated_from = models.OneToOneField(
        "core.Subscription", on_delete=models.SET_NULL, blank=True, null=True, verbose_name=_("Updated from")
    )
    payment_certificate = models.FileField(
        upload_to="certificates/", blank=True, null=True, verbose_name=_("Payment certificate")
    )

    free_subscription_requested_by = models.CharField(
        max_length=2,
        choices=FreeSubscriptionRequestedBy.choices,
        null=True,
        blank=True,
        verbose_name=_("Free subscription requested by"),
    )
    validated = models.BooleanField(default=False, verbose_name=_("Validated"))
    validated_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        verbose_name=_("Validated by"),
        on_delete=models.SET_NULL,
        related_name="validated_subscriptions",
    )
    validated_date = models.DateTimeField(blank=True, null=True, verbose_name=_("Validated date"))
    renewal_type = models.CharField(
        max_length=2,
        choices=RENEWAL_TYPE_CHOICES.choices,
        default="A",
        verbose_name=_("Renewal type"),
    )

    history = HistoricalRecords()

    billing_contact = models.ForeignKey(
        Contact,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="billed_subscriptions",
        verbose_name=_("Billing Contact"),
    )
    terms_and_conditions = models.ForeignKey(
        "core.TermsAndConditions",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("Terms and conditions"),
    )
    number_of_subscriptions = models.IntegerField(
        default=1,
        help_text="Number of subscriptions to create, more than 1 for corporate subscriptions",
        verbose_name=_("Number of subscriptions"),
    )
    override_price = models.IntegerField(
        null=True,
        blank=True,
        help_text="Override the price of the subscription, useful for corporate subscriptions",
        verbose_name=_("Override price"),
    )
    parent_subscription = models.ForeignKey(
        "core.Subscription",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("Parent subscription"),
        related_name="affiliate_subscriptions",
    )
    payment_method_fk = models.ForeignKey(
        "core.PaymentMethod",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("Payment method"),
        help_text=_(
            "Payment method used to pay for the subscription, for example: "
            "'Cash', 'Credit Card', 'Debit Card', 'Bank Transfer', etc."
        ),
    )
    payment_type_fk = models.ForeignKey(
        "core.PaymentType",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("Payment type"),
        help_text=_(
            "Payment type used to pay for the subscription, for example:"
            " 'American Express', 'Visa', 'Mastercard', etc."
        ),
    )
    creation_date = models.DateTimeField(auto_now_add=True, verbose_name=_("Creation date"), null=True, blank=True)

    def __str__(self):
        parts = [gettext("Active") if self.active else gettext("Inactive"), gettext("subscription")]
        try:
            parts.extend([gettext("for the contact"), self.contact.get_full_name()])
        except Contact.DoesNotExist:
            pass
        parts.extend([gettext("with"), str(self.get_product_count()), gettext("products")])
        return " ".join(parts)

    def get_product_count(self):
        """
        Returns the amount of products in this subscription
        """
        return self.products.count() if self.pk else 0

    def sync_affiliates_with_parent(self, previous_end_date, was_active):
        """
        Affiliates have no end date of their own: they last as long as their corporate subscription. When it gets
        deactivated they are deactivated too, and when it gets an end date (or it changes) its active affiliates get
        the same one. If the end date is removed (the unsubscription was cancelled), those that had it lose it.
        Each affiliate is saved on its own so its signals run (product history, web user sync).
        """
        affiliates = self.affiliate_subscriptions.filter(active=True)
        if was_active and not self.active:
            for affiliate in affiliates:
                affiliate.active = False
                affiliate.save()
            return
        if self.end_date == previous_end_date:
            return
        for affiliate in affiliates:
            if self.end_date:
                if (
                    affiliate.end_date is None
                    or affiliate.end_date > self.end_date
                    or affiliate.end_date == previous_end_date
                ):
                    affiliate.end_date = self.end_date
                    affiliate.save()
            elif affiliate.end_date == previous_end_date:
                affiliate.end_date = None
                affiliate.save()

    def get_used_affiliate_slots(self):
        """
        Returns the number of used affiliate slots for the parent subscription. It already adds the current
        subscription. An affiliate that is no longer active frees its slot.
        """
        return self.affiliate_subscriptions.filter(active=True).count() + 1

    def get_available_affiliate_slots(self):
        """
        Returns the number of available affiliate slots for the parent subscription. It already subtracts the current
        subscription from the total number of subscriptions.
        """
        return self.number_of_subscriptions - self.get_used_affiliate_slots()

    def edit_products_field(self):
        """
        Simple function that shows a link to edit the current subscription under a list of products.
        It's used to reduce clutter in the admin panel, only showing a small amount of information.
        """
        text = '<table style="padding:5px;">'
        subscription_products = SubscriptionProduct.objects.filter(subscription=self)
        for sp in subscription_products:
            text += (
                '<tr style="padding:5px;"><td style="padding:5px;">{}</td><td style="padding:5px;">{} un.</td>'
                '<td style="padding:5px;">{}</td></tr>'.format(sp.product.name, sp.copies, sp.address)
            )
        text += "</table>"
        text += "<a href='/admin/core/subscription/{}/' target='_blank'>Edit</a>".format(self.id)
        return mark_safe(text)

    edit_products_field.allow_tags = True
    edit_products_field.short_description = "Products"

    def add_product(
        self,
        product,
        address=None,
        copies=1,
        message=None,
        instructions=None,
        route=None,
        order=None,
        seller_id=None,
        override_date=None,
        label_contact=None,
        tag=False,
        track_as_added=False,
    ):
        """
        Used to add products to the current subscription. It is encouraged to always use this method when you want
        to add a product to a subscription, so you always have control of what happens here. This also creates a
        product history with the current subscription, product, and date, with the type 'A' (Activation).

        Pass track_as_added=True when the product is genuinely new (not copied from a prior subscription).
        This populates the added_products M2M field used for altas analytics.
        """
        sp = SubscriptionProduct.objects.create(
            subscription=self,
            product=product,
            address=address,
            copies=copies,
            label_message=message or None,
            special_instructions=instructions or None,
            label_contact=label_contact,
            seller_id=seller_id,
            route=route,
            order=order,
        )
        self.contact.add_product_history(
            subscription=self,
            product=product,
            new_status="A",
            campaign=self.campaign,
            seller=sp.seller,
            override_date=override_date,
        )
        if product.edition_frequency == 4 and tag:
            self.contact.tags.add(product.slug + "-added")
        if track_as_added:
            self.added_products.add(product)
        return sp

    def remove_product(self, product):
        """
        Used to remove products from the current subscription. It is encouraged to always use this method when you want
        to remove a product from a subscription, so you always have control of what happens here. This also creates a
        product history with the current subscription, product, and date, with the type 'D' (De-activation).

        If that was the last product, mark the subscription as inactive, and mark the reason as ALL_PRODUCTS_REMOVED.
        """
        try:
            sp = SubscriptionProduct.objects.get(subscription=self, product=product)
            sp.delete()
        except SubscriptionProduct.DoesNotExist:
            pass
        else:
            self.contact.add_product_history(self, product, "D")

        if not self.subscriptionproduct_set.exists():
            self.active = False
            self.status = "OK"
            self.inactivity_reason = self.InactivityReasonChoices.ALL_PRODUCTS_REMOVED
            self.unsubscription_addendum = _("All products were removed.")
            self.unsubscription_type = self.UnsubscriptionTypeChoices.ALL_PRODUCTS_REMOVED
            self.end_date = date.today()
            self.save()

    def get_billing_contact(self):
        """
        Returns the contact to bill for this subscription.
        If no specific billing contact is set, returns the subscription's contact.
        """
        return self.billing_contact or self.contact

    def get_billing_name(self):
        """
        Gets the billing name for the contact. If it doesn't have one, then the contact's name is returned.
        Used primarily in invoicing.
        """
        billing_contact = self.get_billing_contact()
        if self.billing_name:
            return self.billing_name
        else:
            return billing_contact.get_full_name()

    def get_billing_phone(self):
        """
        Gets the billing phone for the contact. If it doesn't have one, then the contact's phone is returned.
        Used primarily in invoicing.
        """
        billing_contact = self.get_billing_contact()
        if self.billing_phone:
            return self.billing_phone
        else:
            return billing_contact.phone

    def get_billing_document(self):
        """
        Gets the billing id_document for the contact. It chooses between rut, id_document and the contact_id_document
        in that order.
        Used primarily in invoicing.
        """
        billing_contact = self.get_billing_contact()
        if self.rut:
            return self.rut
        elif self.billing_id_doc:
            return self.billing_id_doc
        else:
            return billing_contact.id_document

    def get_billing_address(self):
        """
        Gets the billing address for the contact. If there is none set, then it will return the first address.
        It will return None given the case there's no available address in any products of the subscription.
        Used primaily in invoicing.
        """
        if self.billing_address:
            return self.billing_address.address_1
        else:
            subscription_products = SubscriptionProduct.objects.filter(subscription=self)
            addresses = [sp.address for sp in subscription_products if sp.address]
            if not addresses:
                if self.contact.email:
                    return self.contact.email
                else:
                    return None
            else:
                return addresses[0].address_1

    def get_billing_state(self):
        """
        Gets the billing state for the contact. If it doesn't have one, it will chose the contact's first address'
        state.
        Used primarily in invoicing.
        """
        if self.billing_address and self.billing_address.state_name:
            return self.billing_address.state_name
        else:
            sub_prods = SubscriptionProduct.objects.filter(subscription=self)
            addresses = [sp.address for sp in sub_prods]
            if addresses:
                return addresses[0].state_name
            else:
                return ""

    def get_billing_city(self):
        """
        Gets the billing city for the contact. If it doesn't have one, it will chose the contact's first address'
        city.
        Used primarily in invoicing.
        """
        if self.billing_address and self.billing_address.city:
            return self.billing_address.city
        else:
            sub_prods = SubscriptionProduct.objects.filter(subscription=self)
            addresses = [sp.address for sp in sub_prods]
            if addresses:
                return addresses[0].city
            else:
                return ""

    def get_first_product_by_priority(self):
        """
        Returns the first product by priority
        """
        return (
            self.products.filter(type__in=Product.BILLING_TYPES).order_by(*Product.billing_priority_order()).first()
        )

    def get_first_subscription_product_by_priority(self, exclude_routes=None):
        """
        Returns the SubscriptionProduct of the first product by priority, leaving out the ones in `exclude_routes`
        (route numbers), or None.
        """
        subscription_products = self.subscriptionproduct_set.filter(product__type__in=Product.BILLING_TYPES)
        if exclude_routes:
            subscription_products = subscription_products.exclude(route_id__in=exclude_routes)
        return (
            subscription_products.select_related("product", "address")
            .order_by(*Product.billing_priority_order("product__"), "id")
            .first()
        )

    def get_billing_data_by_priority(self, exclude_routes=None):
        """
        This will order products by their billing_priority attribute, and billing data included in the first
        SubscriptionProduct that matches that priority will be returned in a dictionary. This is used to complete the
        billing information for when invoices are created. Products in `exclude_routes` (route numbers) are skipped.

        Used primarily in invoicing.
        """
        result = {}
        sp = self.get_first_subscription_product_by_priority(exclude_routes)
        if sp:
            result.update({"name": self.get_billing_name()})
            # TODO: "56" route should be turned into a feature and its id should not be used in a hardcoded way
            default_state = getattr(settings, "DEFAULT_STATE", None)
            default_city = getattr(settings, "DEFAULT_CITY", None)
            # A product that is not delivered on paper (digital or one-shot) is billed to the contact's email
            if not sp.product.needs_address and self.contact.email:
                route, address, state, city = 56, self.contact.email, default_state, default_city
            elif sp.address and sp.address.address_1:
                route, address, state, city = sp.route_id, sp.address.address_1, sp.address.state_name, sp.address.city
            else:
                route, address, state, city = None, None, None, None
            if not address:
                address = getattr(settings, "DEFAULT_BILLING_ADDRESS", None)
            result.update({"address": address, "route": route, "order": sp.order, "state": state, "city": city})
            if settings.DEBUG:
                print(f"DEBUG: get_billing_data_by_priority (if product) result: {result}")
        elif settings.DEBUG:
            print(("DEBUG: No product found in the billing data for subscription %d." % self.id))
        return result

    def get_full_address_by_priority(self):
        for product in Product.objects.filter(type="S").order_by(*Product.billing_priority_order()):
            if self.subscriptionproduct_set.filter(subscription=self, product=product).exists():
                sp = self.subscriptionproduct_set.filter(subscription=self, product=product).first()
                if sp.address:
                    return sp.address
        return None

    def get_address_by_priority(self):
        for product in Product.objects.filter(type="S").order_by(*Product.billing_priority_order()):
            if self.subscriptionproduct_set.filter(subscription=self, product=product).exists():
                sp = self.subscriptionproduct_set.filter(subscription=self, product=product).first()
                if sp.address:
                    return sp.address.address_1
        return None

    def get_address_2_by_priority(self):
        for product in Product.objects.filter(type="S").order_by(*Product.billing_priority_order()):
            if self.subscriptionproduct_set.filter(subscription=self, product=product).exists():
                sp = self.subscriptionproduct_set.filter(subscription=self, product=product).first()
                if sp.address:
                    return sp.address.address_2
        return None

    def get_frequency_discount(self):
        """
        Returns the amount discounted configured in settings, for this subscription frequency
        """
        return getattr(settings, "DISCOUNT_%d_MONTHS" % self.frequency, 0)

    def get_first_day_of_the_week(self):
        """
        Returns an integer representing the first weekday (based on isoweekday) on the products this subscription has.
        Returns 6 if no weekday products are found.
        """
        # Check weekdays 1-5 in order and return the first match
        for weekday in range(1, 6):
            if SubscriptionProduct.objects.filter(subscription=self, product__weekday=weekday).exists():
                return weekday
        return 6

    def get_invoiceitems(self):
        """
        Returns invoiceitems for each product
        """
        from invoicing.models import InvoiceItem

        invoiceitem_list = []
        # First we get all the product invoiceitems
        for product in self.products:  # TODO: SOLVE BUNDLED PRODUCTS!
            item = InvoiceItem()
            # Get the copies for this product, when used on with_copies
            item.copies = product[1]
            # Add the amount of frequency if necessary
            frequency_extra = _("{} months".format(self.frequency)) if self.frequency > 1 else ""
            item.description = product[0].name + frequency_extra
            item.price = product[0].price * self.frequency
            item.amount = item.price * item.copies
            item.product = product[0]
            item.subscription = self
            # TODO: Service from, service to
            invoiceitem_list.append(item)

        # Next, we append all discount invoiceitems
        for discount in self.get_discounts():
            discount_item = InvoiceItem()
            # Add the amount of frequency if necessary
            frequency_extra = _("{} months".format(self.frequency)) if self.frequency > 1 else ""
            discount_item.description = discount["description"] + frequency_extra
            discount_item.amount = discount["amount"] * self.frequency
            discount_item.type_dr = discount["type_dr"]
            discount_item.type = discount["type"]
            discount_item.subscription = self
            invoiceitem_list.append(discount_item)

        return invoiceitem_list

    def product_summary(self, with_pauses=False, exclude_routes=None):
        """
        Takes each product for this subscription and returns a list with the copies for each.

        With `exclude_routes` (route numbers), the products in those routes are left out, and so are the discounts
        that only targeted them: once bundled, a discount whose target product is gone would apply to what is left.
        """
        # products = self.products.filter(type='S')  # TODO: explain the usage of this commented line or remove it
        from .utils import process_products

        if "subscriptionproduct_set" in getattr(self, "_prefetched_objects_cache", {}):
            subscription_products = self._prefetched_objects_cache["subscriptionproduct_set"]
            if with_pauses:
                subscription_products = [sp for sp in subscription_products if sp.active]
        else:
            subscription_products = SubscriptionProduct.objects.filter(subscription=self).select_related("product")
            if with_pauses:
                subscription_products = subscription_products.filter(active=True)

        dict_all_products = {str(sp.product.id): str(sp.copies) for sp in subscription_products if sp.product}
        summary = process_products(dict_all_products)
        if not exclude_routes or not any(sp.route_id in exclude_routes for sp in subscription_products):
            return summary

        kept_products = {
            str(sp.product.id): str(sp.copies)
            for sp in subscription_products
            if sp.product and sp.route_id not in exclude_routes
        }
        kept_summary = process_products(kept_products)
        gone = set(summary) - set(kept_summary)
        if gone:
            orphan_discounts = Product.objects.filter(
                id__in=kept_summary.keys(), type__in=("D", "P"), target_product_id__in=gone
            ).values_list("id", flat=True)
            for product_id in orphan_discounts:
                kept_summary.pop(product_id, None)
        return kept_summary

    def product_summary_list(self, with_pauses=False) -> list:
        summary = self.product_summary(with_pauses)
        filtered_products = Product.objects.filter(pk__in=summary.keys(), type="S")
        return filtered_products

    def render_product_summary(self):
        output = "<ul>"
        for product_id, copies in list(self.product_summary().items()):
            product = Product.objects.get(pk=product_id)
            output += "<li>{}</li>".format(product.name)
        return output + "</ul>"

    @property
    def in_default_currency(self):
        """
        True if the subscription is in the local currency, the one product prices are in. Otherwise the prices the
        CRM calculates (get_price_for_full_period) do not apply to it, and it is not billed by bill_subscription.
        """
        return is_default_currency(self.currency)

    def get_price_for_full_period(self, debug_id=""):
        """Returns the price for a single period on this customer"""
        from .utils import calc_price_from_products

        return calc_price_from_products(self.product_summary(), self.frequency, debug_id)

    def get_price_for_full_period_with_pauses(self, debug_id=""):
        """
        Same as the previous one, but uses the pauses. repeated some code just to use it directly on templates.
        """
        from .utils import calc_price_from_products

        return calc_price_from_products(self.product_summary(with_pauses=True), self.frequency, debug_id)

    def period_start(self):
        if not self.next_billing:
            return None
        return self.next_billing - relativedelta(months=self.frequency)

    def period_end(self):
        return self.next_billing

    def get_current_period(self):
        """
        Returns two values, one for the start and one for the end of the period that's going to be paid on this
        subscription.
        """
        return self.period_start(), self.period_end()

    def price_per_day(self):
        return self.get_price_for_full_period() / (self.period_end() - self.period_start()).days

    def days_elapsed_since_period_start(self):
        period_start = self.period_start()
        if not period_start:
            return 0
        return (date.today() - period_start).days

    def days_remaining_in_period(self):
        period_end = self.period_end()
        if not period_end:
            return 0
        if (period_end - date.today()).days < 0:
            return 0
        return (period_end - date.today()).days

    def amount_already_paid_in_period(self):
        """
        Divides the price of one period between the amount of days (frequency) to get the price for one day of
        this subscription. Then multiplies the value of this single day by the amount of days that have passed since
        the start of the period, giving as a result the amount that the customer has already paid.

        This is useful to add that amount as a discount for the next subscription when selling a new subscription to
        the customer, in the case the new subscription price is greater than the old one.
        """
        assert self.type == "N", _("Subscription must be normal to use this method")
        period_start = self.period_start()
        if not period_start:
            return 0
        days_already_used = (date.today() - period_start).days
        amount = int(self.price_per_day() * days_already_used)
        if amount > self.get_price_for_full_period():
            amount = self.get_price_for_full_period()
        if amount < 0:
            amount = 0
        return amount

    def amount_to_pay_in_period(self):
        """
        Divides the price of one period between the amount of days (frequency) to get the price for one day of
        this subscription. Then multiplies the value of this single day by the amount of days that have passed since
        the start of the period, giving as a result the amount that the customer has yet to pay.
        """
        assert self.type == "N", _("Subscription must be normal to use this method")
        period_start, period_end = self.get_current_period()
        if not period_start or not period_end:
            return 0
        price_per_day = self.get_price_for_full_period() / (period_end - period_start).days
        days_not_used = 30 * self.frequency - (date.today() - period_start).days
        return int(price_per_day * days_not_used) if days_not_used > 0 else 0

    def render_weekdays(self):
        """
        Shows an asterisk depending on which weekdays the subscription has products in. This is used in logistics.
        """
        products = self.products.filter(type="S")
        response = "<table><tr>"
        if products.filter(weekday=1).exists():
            response += "<td>*</td>"
        else:
            response += "<td></td>"
        if products.filter(weekday=2).exists():
            response += "<td>*</td>"
        else:
            response += "<td></td>"
        if products.filter(weekday=3).exists():
            response += "<td>*</td>"
        else:
            response += "<td></td>"
        if products.filter(weekday=4).exists():
            response += "<td>*</td>"
        else:
            response += "<td></td>"
        if products.filter(weekday=5).exists():
            response += "<td>*</td>"
        else:
            response += "<td></td>"
        response += "</tr></table>"
        return response

    def has_monday(self):
        """
        Returns true if the subscription has a Monday product.
        """
        return self.products.filter(type="S", weekday=1).exists()

    def has_tuesday(self):
        """
        Returns true if the subscription has a Tuesday product.
        """
        return self.products.filter(type="S", weekday=2).exists()

    def has_wednesday(self):
        """
        Returns true if the subscription has a Wednesday product.
        """
        return self.products.filter(type="S", weekday=3).exists()

    def has_thursday(self):
        """
        Returns true if the subscription has a Thursday product.
        """
        return self.products.filter(type="S", weekday=4).exists()

    def has_friday(self):
        """
        Returns true if the subscription has a Friday product.
        """
        return self.products.filter(type="S", weekday=5).exists()

    def has_all_days(self):
        return (
            self.has_monday()
            and self.has_tuesday()
            and self.has_wednesday()
            and self.has_thursday()
            and self.has_friday()
        )

    def has_weekend(self):
        """
        Returns true if the subscription has a Weekend product.
        """
        return self.products.filter(type="S", weekday=10).exists()

    def has_no_open_issues(self, category=None):
        """
        Checks if all this subscription's issues are finished, that is, in a terminal status (IssueStatus.is_terminal).
        """
        if category:
            return (
                self.issue_set.exclude(status__is_terminal=True, category=category).count()
                == self.issue_set.all().count()
            )
        else:
            return (
                self.issue_set.exclude(status__is_terminal=True).count()
                == self.issue_set.all().count()
            )

    def show_products_html(self, ul=False, br=True):
        """
        Renders all the products into a list of products.
        """
        output = ""
        if ul:
            output += "<ul>"
        for sp in SubscriptionProduct.objects.filter(subscription=self, product__offerable=True).order_by(
            "product_id"
        ):
            count = self.products.filter(offerable=True).count()
            if ul:
                if sp.label_contact:
                    output += "<li>{} ({})</li>".format(sp.product.name, sp.label_contact.get_full_name())
                else:
                    output += "<li>{}</li>".format(sp.product.name)
            else:
                if sp.label_contact:
                    output += "{} ({})".format(sp.product.name, sp.label_contact.get_full_name())
                else:
                    output += "{}".format(sp.product.name)
                if count > 1:
                    if br:
                        output += "<br>"
                    else:
                        output += "\n"
        if ul:
            output += "</ul>"
        return output

    def get_unsubscription_reason(self):
        """
        Returns the unsubscription reason.
        """
        unsubscription_reasons = dict(settings.UNSUBSCRIPTION_REASON_CHOICES)
        return unsubscription_reasons.get(self.unsubscription_reason, "N/A")

    def get_unsubscription_channel(self):
        """
        Returns the unsubscription reason.
        """
        unsubscription_channels = dict(settings.UNSUBSCRIPTION_CHANNEL_CHOICES)
        return unsubscription_channels.get(self.unsubscription_channel, "N/A")

    def get_payment_type(self):
        """
        Returns the payment type.
        """
        payment_types = dict(settings.SUBSCRIPTION_PAYMENT_METHODS)
        return payment_types.get(self.payment_type, "N/A")

    def get_status(self):
        """
        Returns the status.
        """
        states = dict(SUBSCRIPTION_STATUS_CHOICES)
        return states.get(self.status, "N/A")

    def get_frequency(self):
        """
        Returns the frequency.
        """
        frequencies = dict(FREQUENCY_CHOICES)
        return frequencies.get(self.frequency, format_lazy("{months} months", months=self.frequency))

    def get_copies_for_product(self, product_id):
        try:
            sp = SubscriptionProduct.objects.get(subscription=self, product_id=product_id)
            return sp.copies or 1
        except SubscriptionProduct.DoesNotExist:
            return 1

    def get_message_for_product(self, product_id):
        try:
            sp = SubscriptionProduct.objects.get(subscription=self, product_id=product_id)
            return sp.label_message or ""
        except SubscriptionProduct.DoesNotExist:
            return ""

    def get_address_for_product(self, product_id):
        try:
            sp = SubscriptionProduct.objects.get(subscription=self, product_id=product_id)
            return sp.address
        except SubscriptionProduct.DoesNotExist:
            return None

    def get_instructions_for_product(self, product_id):
        try:
            sp = SubscriptionProduct.objects.get(subscription=self, product_id=product_id)
            return sp.special_instructions or ""
        except SubscriptionProduct.DoesNotExist:
            return ""

    def months_in_invoices_with_product(self, product_slug):
        months = 0
        for invoice in self.invoice_set.filter(invoiceitem__product__slug=product_slug):
            m = diff_month(invoice.service_to, invoice.service_from)
            months += m
        return months

    def get_subscriptionproducts(self, without_discounts=False):
        qs = (
            SubscriptionProduct.objects.filter(subscription=self)
            .select_related("product", "address", "route")
            .order_by("product__billing_priority", "product_id")
        )
        if without_discounts:
            qs = qs.exclude(product__type="D")
        return qs

    def is_obsolete(self):
        return Subscription.objects.filter(updated_from=self).exists()

    def get_updated_subscription(self):
        if self.is_obsolete():
            return Subscription.objects.get(updated_from=self)
        else:
            return None

    def can_be_reactivated(self):
        """
        Check if this subscription can be reactivated.

        Requirements:
        - Must have an end_date (be unsubscribed)
        - Must be a complete unsubscription (unsubscription_type == 1)
        - Must be within 30 days of unsubscription_date

        Returns:
            bool: True if subscription can be reactivated, False otherwise
        """
        from datetime import date

        # Must be unsubscribed
        if not self.end_date:
            return False

        # Must be a complete unsubscription
        if self.unsubscription_type != 1:
            return False

        # Must be within 30 days of unsubscription_date
        if self.unsubscription_date:
            days_since_unsubscription = (date.today() - self.unsubscription_date).days
            if days_since_unsubscription > 30:
                return False

        return True

    def balance_abs(self):
        return abs(self.balance)

    def paused_until(self):
        if self.scheduledtask_set.filter(completed=False, category="PA").exists():
            return (
                self.scheduledtask_set.filter(subscription=self, completed=False, category="PA").first().execution_date
            )
        else:
            return None

    def get_permanency_invoice_set(self):
        invoice_set = self.invoice_set.all()
        subscription = self
        while subscription.updated_from:
            subscription = subscription.updated_from
            invoice_set = invoice_set | subscription.invoice_set.all()
        return invoice_set

    def get_permanency_invoice_count(self):
        invoices_count = 0
        invoices_count += self.invoice_set.count()
        subscription = self
        while subscription.updated_from:
            subscription = subscription.updated_from
            invoices_count += subscription.invoice_set.count()
        return invoices_count

    def get_permanency_months_count(self):
        months_count = 0
        months_count += self.invoice_set.count() * self.frequency
        subscription = self
        while subscription.updated_from:
            subscription = subscription.updated_from
            months_count += subscription.invoice_set.count() * subscription.frequency
        return months_count

    def get_original_start_date(self):
        start_date = self.start_date
        subscription = self
        while subscription.updated_from:
            subscription = subscription.updated_from
            start_date = subscription.start_date
        return start_date

    def has_paused_products(self):
        return self.subscriptionproduct_set.filter(active=False).exists()

    def has_subscriptionproduct_in_special_route(self):
        if not hasattr(self, 'subscriptionproduct_set'):
            return False
        if not hasattr(settings, 'SPECIAL_ROUTES_FOR_SELLERS_LIST'):
            return False
        return self.subscriptionproduct_set.filter(route__pk__in=settings.SPECIAL_ROUTES_FOR_SELLERS_LIST).exists()

    def never_paid_first_invoice(self):
        # Used to check if the user has never paid a single invoice in this subscription and its ancestors
        invoices = self.get_permanency_invoice_set()
        # Check if all invoices are overdue
        return (
            invoices.filter(
                expiration_date__lt=date.today(), paid=False, debited=False, canceled=False, uncollectible=False
            ).count()
            == invoices.count()
        )

    def get_first_seller(self):
        # Used to retrieve the first seller that sold this subscription
        if self.subscriptionproduct_set.filter(seller__isnull=False).exists():
            return self.subscriptionproduct_set.filter(seller__isnull=False).first().seller
        else:
            return None

    def has_sales_record(self):
        return self.salesrecord_set.exists()

    def is_free(self):
        """
        Whether nobody pays for this subscription: a gift or a staff one.

        Same pair of types that `core.forms` already treats as free when it demands to know who asked
        for it. Kept here so the criterion lives in one place: the sales record asks this to decide
        that there is no payment method to report and no commission to pay.
        """
        return self.type in ("F", "S")

    def validate(self, user):
        self.validated = True
        self.validated_by = user
        self.validated_date = timezone.now()
        self.save()

    @property
    def unsubscription_manager_name(self):
        if not self.unsubscription_manager:
            return None
        if self.unsubscription_manager.get_full_name():
            return self.unsubscription_manager.get_full_name()
        else:
            return self.unsubscription_manager.username

    def billing_requirements_met(self):
        pass

    def bill(self, billing_date=None, dpp=10, force_by_date=False, billing_date_override=None):
        from invoicing.utils import bill_subscription

        return bill_subscription(self, billing_date, dpp, force_by_date, billing_date_override)

    @property
    def frequency_days(self):
        if self.frequency == 12:
            return 365
        elif self.frequency == 24:
            return 730
        else:
            return self.frequency * 30

    class Meta:
        verbose_name = _("subscription")
        verbose_name_plural = _("subscriptions")
        permissions = [
            ("can_add_free_subscription", _("Can add free subscription")),
            ("can_add_corporate_subscription", _("Can add corporate subscription")),
            ("can_offer_retention", _("Can offer retention")),
            ("can_activate_in_web", _("Can activate subscriptions in the web")),
            ("can_view_metrics", _("Can view metrics")),
        ]


class Campaign(models.Model):
    """
    Model that controls sales campaigns, in which sellers can call contacts to offer your product.
    """

    class Priorities(models.IntegerChoices):
        HIGHEST = 1, _("1 - Highest")
        HIGH = 2, _("2 - High")
        MID = 3, _("3 - Mid")
        LOW = 4, _("4 - Low")
        LOWEST = 5, _("5 - Lowest")

    name = models.CharField(max_length=255, verbose_name=_("name"))
    active = models.BooleanField(default=True)
    description = models.TextField(blank=True, null=True, verbose_name=_("Description"))
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.SET_NULL)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    priority = models.PositiveSmallIntegerField(
        default=3, blank=True, null=True, verbose_name=_("Priority"), choices=Priorities.choices
    )
    days = models.PositiveSmallIntegerField(default=5, blank=True, null=True)

    def __str__(self):
        return self.name

    def get_not_contacted(self, seller_id):
        """
        Returns the ContactCampaignStatus objects for all Contacts that have not been called yet (status=1)

        lower_priority_contacts are those that have a campaign with a priority lower than the current one

        same_priority_contacts are those that have a campaign with the same priority as the current one

        contacts_with_current_activities are those that have an activity with a campaign that is active and has a
        status of "P" (Pending)

        contacts_with_lower_priority_activities are those that have an activity with a campaign that is active and has
        a priority lower than the current one

        contacts_with_same_priority_activities are those that have an activity with a campaign that is active and has
        the same priority as the current one

        All of those are excluded from the final queryset
        """
        lower_priority_contacts = Contact.objects.filter(
            contactcampaignstatus__campaign__priority__lt=self.priority,
            contactcampaignstatus__campaign__active=True,
            contactcampaignstatus__status=1,
        )
        same_priority_contacts = Contact.objects.filter(
            contactcampaignstatus__campaign__pk__lt=self.pk,
            contactcampaignstatus__campaign__priority=self.priority,
            contactcampaignstatus__campaign__active=True,
            contactcampaignstatus__status=1,
        ).exclude(contactcampaignstatus__campaign__pk=self.pk)
        contacts_with_current_activities = Contact.objects.filter(
            activity__campaign__isnull=False,
            activity__campaign__active=True,
            activity__status="P",
        )
        """
        # TODO: remove or explain why not used
        contacts_with_lower_priority_activities = Contact.objects.filter(
            activity__campaign=self,
            activity__campaign__priority__lt=self.priority,
            activity__campaign__active=True,
        )
        contacts_with_same_priority_activities = Contact.objects.filter(
            activity__campaign=self,
            activity__campaign__priority=self.priority,
            activity__campaign__active=True,
        ).exclude(activity__campaign__pk=self.pk)
        """

        return (
            self.contactcampaignstatus_set.filter(seller_id=seller_id, status__in=[1, 3])
            .exclude(contact__id__in=lower_priority_contacts.values('pk'))
            .exclude(contact__id__in=same_priority_contacts.values('pk'))
            .exclude(contact__id__in=contacts_with_current_activities.values('pk'))
            # TODO: @ prev TODO
            # .exclude(contact__id__in=contacts_with_lower_priority_activities.values('pk'))
            # .exclude(contact__id__in=contacts_with_same_priority_activities.values('pk'))
            .order_by(F('date_assigned').asc(nulls_last=True), 'contact__id')
        )

    def get_not_contacted_count(self, seller_id):
        """
        Returns the count of ContactCampaignStatus objects for all Contacts that have not been called yet (status=1)
        """
        return self.get_not_contacted(seller_id).count()

    def get_successful_count(self, seller_id):
        return self.contactcampaignstatus_set.filter(
            seller_id=seller_id, campaign_resolution__in=SALE_RESOLUTIONS
        ).count()

    class Meta:
        verbose_name = _("campaign")
        verbose_name_plural = _("campaigns")
        ordering = (
            "-active",
            "priority",
            "name",
        )


class ActivityTopic(models.Model):
    """
    Model to store the topics for activities.
    """

    name = models.CharField(max_length=255, unique=True, verbose_name=_("Name"))
    description = models.TextField(blank=True, verbose_name=_("Description"))

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("activity topic")
        verbose_name_plural = _("activity topics")
        ordering = ["name"]


class ActivityResponse(models.Model):
    """
    Model to store the responses for activities.
    """

    name = models.CharField(max_length=255, unique=True, verbose_name=_("Name"))
    description = models.TextField(blank=True, verbose_name=_("Description"))
    topic = models.ForeignKey(ActivityTopic, on_delete=models.CASCADE, verbose_name=_("Topic"), null=True, blank=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("activity response")
        verbose_name_plural = _("activity responses")
        ordering = ["name"]


class Activity(models.Model):
    """
    Model that stores every interaction the company has with Contacts. They range from calls, to emails, in-place
    visits or comments on a website.
    """

    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, null=True, blank=True, verbose_name=_("Contact"))
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, null=True, blank=True, verbose_name=_("Campaign"))
    product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True, blank=True, verbose_name=_("Product"))
    seller = models.ForeignKey(
        "support.Seller", on_delete=models.CASCADE, blank=True, null=True, verbose_name=_("Seller")
    )
    issue = models.ForeignKey(
        "support.Issue", on_delete=models.CASCADE, blank=True, null=True, verbose_name=_("Issue")
    )
    datetime = models.DateTimeField(blank=True, null=True, verbose_name=_("Date"))
    asap = models.BooleanField(default=False, verbose_name=_("ASAP"))
    notes = models.TextField(blank=True, null=True, verbose_name=_("Notes"))

    priority = models.SmallIntegerField(choices=PRIORITY_CHOICES, default=3, verbose_name=_("Priority"))
    activity_type = models.CharField(
        choices=get_activity_types(), max_length=1, null=True, blank=True, verbose_name=_("Type")
    )
    status = models.CharField(
        choices=ACTIVITY_STATUS.choices, default=ACTIVITY_STATUS.PENDING, max_length=1, verbose_name=_("Status")
    )
    direction = models.CharField(
        choices=ACTIVITY_DIRECTION_CHOICES, default="O", max_length=1, verbose_name=_("Direction")
    )
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name=_("Created by")
    )
    topic = models.ForeignKey(ActivityTopic, on_delete=models.SET_NULL, null=True, blank=True, verbose_name=_("Topic"))
    response = models.ForeignKey(
        ActivityResponse, on_delete=models.SET_NULL, null=True, blank=True, verbose_name=_("Response")
    )
    history = HistoricalRecords()
    seller_console_action = models.ForeignKey(
        "support.SellerConsoleAction",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("Seller console action"),
    )
    metadata = models.JSONField(
        blank=True,
        null=True,
        verbose_name=_("Metadata"),
        help_text=_("Structured data for storing additional activity information (e.g., unsubscription data)")
    )

    def __str__(self):
        return str(_("Activity {} for contact {}".format(self.id, self.contact.id)))

    def get_contact_seller(self):
        """
        Returns the seller from the contact this activity is assigned for.
        """
        return self.contact.seller

    def get_priority(self):
        """
        Returns a description of the priority for this activity.
        """
        priorities = dict(PRIORITY_CHOICES)
        return priorities.get(self.priority, "N/A")

    def get_status(self):
        """
        Returns a description of the status for this activity.
        """
        try:
            return ACTIVITY_STATUS(self.status).label
        except ValueError:
            return "N/A"

    def get_direction(self):
        """
        Returns a description of the direction of the activity. That can be In or Out.
        """
        directions = dict(ACTIVITY_DIRECTION_CHOICES)
        return directions.get(self.direction, "N/A")

    def get_activity_type_display(self):
        """
        Returns the display name for the activity type.
        This method is needed because activity_type uses a dynamic function get_activity_types()
        instead of static choices, so Django's automatic get_FOO_display doesn't work.
        """
        activity_types = dict(get_activity_types())
        return activity_types.get(self.activity_type, "N/A")

    def mark_as_sale(self, register_activity, campaign, subscription=None):
        # Update the activity
        self.status = ACTIVITY_STATUS.COMPLETED
        activity_notes = _("Success in sale after scheduling {}\n{}").format(
            datetime.now().strftime("%Y-%m-%d %H:%M"), register_activity
        )
        self.notes = self.notes + "\n" + activity_notes if self.notes else activity_notes
        self.save()

        # Update the related ContactCampaignStatus
        ccs = ContactCampaignStatus.objects.get(campaign=campaign, contact=self.contact)
        ccs.campaign_resolution = "S2"  # success with direct sale
        ccs.status = 4  # Ended with contact
        ccs.save()

        if subscription:
            subscription.campaign = campaign
            subscription.save()

    @property
    def created_by_name(self):
        if self.created_by:
            # Return the full name if it exists, otherwise return the username
            return self.created_by.get_full_name() or self.created_by.username
        # If created_by is None, return an empty string
        return ""

    class Meta:
        verbose_name = _("activity")
        verbose_name_plural = _("activities")
        get_latest_by = "id"
        indexes = [
            # Date range lookups on activities were doing a sequential scan over the whole table.
            models.Index(fields=["datetime"], name="core_activity_datetime_idx"),
            # Matches "the latest activity of a (contact, campaign) pair", i.e. an
            # ORDER BY -datetime, -id LIMIT 1 correlated subquery. Also usable as a prefix index for
            # plain (contact, campaign) lookups.
            models.Index(fields=["contact", "campaign", "-datetime", "-id"], name="core_act_cont_camp_dt_idx"),
        ]


class ContactProductHistory(models.Model):
    """
    Stores the activation and deactivation log (and also other useful changes) history for a contact.
    TODO: This model should be renamed to SubscriptionProductHistory, also the subscription field can be set to None
          when the subscription is deleted (with the on_cascade option).
    """

    contact = models.ForeignKey(Contact, on_delete=models.CASCADE)
    subscription = models.ForeignKey(Subscription, null=True, blank=True, on_delete=models.SET_NULL)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    campaign = models.ForeignKey(Campaign, null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=1, choices=PRODUCTHISTORY_CHOICES)
    seller = models.ForeignKey(
        "support.seller",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )  # To register who was the last seller
    date = models.DateField()

    def get_status(self):
        """
        Returns a description of the status for the history.
        """
        statuses = dict(PRODUCTHISTORY_CHOICES)
        return statuses.get(self.status, "N/A")

    class Meta:
        verbose_name = _("Contact Product History")
        verbose_name_plural = _("Contact Product Histories")
        ordering = ["id"]


class ContactCampaignStatus(models.Model):
    """
    Controls what's the status of a contact inside of a campaign, so we can take statistics of them in the future.
    """

    contact = models.ForeignKey(Contact, on_delete=models.CASCADE)
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE)
    status = models.SmallIntegerField(choices=CAMPAIGN_STATUS.choices, default=1)
    campaign_resolution = models.CharField(choices=CAMPAIGN_RESOLUTION_CHOICES, null=True, blank=True, max_length=2)
    seller = models.ForeignKey("support.Seller", on_delete=models.CASCADE, null=True, blank=True)
    date_created = models.DateField(auto_now_add=True)
    date_assigned = models.DateField(null=True, blank=True)
    last_action_date = models.DateField(auto_now=True)
    times_contacted = models.SmallIntegerField(default=0)
    resolution_reason = models.SmallIntegerField(choices=CAMPAIGN_RESOLUTION_REASONS_CHOICES, null=True, blank=True)
    last_console_action = models.ForeignKey(
        "support.SellerConsoleAction", on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        unique_together = ["contact", "campaign"]
        verbose_name = _("Contact Campaign Status")
        verbose_name_plural = _("Contact Campaign Statuses")
        ordering = ["id"]

    def get_last_activity(self):
        """
        Returns the last activity for the contact, on this exact campaign.
        """
        return Activity.objects.filter(campaign=self.campaign, status="P", contact=self.contact).latest("id")

    def get_status(self):
        """
        Returns a description of the status for this campaign on this contact.
        """
        return CAMPAIGN_STATUS(self.status).label if self.status in CAMPAIGN_STATUS.values else "N/A"

    def get_campaign_resolution(self):
        """
        Returns a description of the resolution for this campaign on this contact.
        """
        campaign_resolutions = dict(CAMPAIGN_RESOLUTION_CHOICES)
        return campaign_resolutions.get(self.campaign_resolution, "N/A")

    def get_resolution_reason(self):
        campaign_resolution_reasons = dict(CAMPAIGN_RESOLUTION_REASONS_CHOICES)
        return campaign_resolution_reasons.get(self.resolution_reason, "N/A")

    def handle_direct_sale(self, register_activity, subscription=None):
        self.campaign_resolution = "S2"  # this is a success with direct sale
        self.status = 4  # Ended with contact
        self.save()

        # Prepare the activity notes
        activity_notes = _("Success in direct sale {}\n{}").format(
            datetime.now().strftime("%Y-%m-%d %H:%M"), register_activity
        )

        # Create the activity
        Activity.objects.create(
            activity_type="C",
            seller=self.seller,
            contact=self.contact,
            status="C",
            direction="O",
            datetime=datetime.now(),
            campaign=self.campaign,
            notes=activity_notes,
        )

        if subscription:
            subscription.campaign = self.campaign
            subscription.save()


class PriceRule(models.Model):
    """
    Turns a subscription's products into what gets priced and invoiced: for instance, the weekday products into one
    bundled product with its own price, or a quantity discount added to the subscription. core.utils.process_products
    applies the active rules in order of priority. How it works, with diagrams and examples: docs/en/price_rules.md
    (it/utopia-crm-ladiaria#230). Every field has a help text: keep them in step with process_products.
    """

    active = models.BooleanField(
        default=False,
        verbose_name=_("Active"),
        help_text=_(
            "Only active rules are applied. Checking or unchecking it changes, from the next invoice, the price of "
            "every subscription the rule applies to, and the prices shown when selling."
        ),
    )

    products_pool = models.ManyToManyField(
        Product,
        limit_choices_to={"offerable": True, "type__in": "DS"},
        related_name="pool",
        verbose_name=_("Products it looks for"),
        help_text=_(
            'The rule counts how many of these products the subscription has. Ignored when "What it counts" is '
            '"Every product of the subscription": then the list is decorative. Only offerable subscription and '
            "discount products can be chosen."
        ),
    )

    # Checked against the subscription's products and against what earlier rules produced.
    products_not_pool = models.ManyToManyField(
        Product,
        limit_choices_to={"type__in": "DSP"},
        related_name="not_pool",
        blank=True,
        verbose_name=_("Products that block it"),
        help_text=_(
            "If the subscription has any of these products, or an earlier rule already produced one of them, this "
            "rule is skipped."
        ),
    )

    amount_to_pick = models.PositiveSmallIntegerField(
        default=0,
        verbose_name=_("How many"),
        help_text=_(
            'How many counted products the rule needs, compared as "Comparison" says. Ignored when "What it counts" is '
            '"One it looks for, plus any other product".'
        ),
    )

    amount_to_pick_condition = models.CharField(
        max_length=2,
        choices=PRICERULE_AMOUNT_TO_PICK_CONDITION_CHOICES,
        default="eq",
        verbose_name=_("Comparison"),
        help_text=_(
            '"Exactly": the rule applies when it counts exactly "How many". "More than": when it counts more (with 2, '
            "three or more)."
        ),
    )

    mode = models.PositiveSmallIntegerField(
        default=1,
        choices=PRICERULE_MODE_CHOICES,
        verbose_name=_("What it does"),
        help_text=_(
            '"Replace them": takes every product it looks for out of the subscription and puts the resulting product '
            "in their place, as the five weekdays become one five-day product. Later rules no longer see them. "
            '"Add": adds the resulting product and leaves the rest, as a quantity discount.'
        ),
    )

    wildcard_mode = models.CharField(
        max_length=12,
        choices=PRICERULE_WILDCARD_MODE_CHOICES,
        blank=True,
        null=True,
        verbose_name=_("What it counts"),
        help_text=_(
            "Empty: only the products it looks for. "
            '"Every product of the subscription": ignores the list and counts every product, for quantity discounts. '
            'It does not count products excluded from general discounts, "Other" products, nor a product that has a '
            "discount targeting it. A product made by an earlier rule, like the five-day product, counts as one. "
            '"One it looks for, plus any other product": adds the resulting product when the subscription has more '
            'than one product and at least one from the list; it ignores "How many" and "What it does".'
        ),
    )

    resulting_product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="resulting_product",
        limit_choices_to={"offerable": False},
        verbose_name=_("Resulting product"),
        help_text=_(
            "What the rule makes, and what gets priced and invoiced: a product with its own price, like the five-day "
            "product, or a discount, like a quantity discount. It takes the copies of one of the subscription's "
            "products. Required: without it the price cannot be calculated. Only products that cannot be offered can "
            "be chosen, since no subscription carries them."
        ),
    )

    notes = models.TextField(
        blank=True,
        null=True,
        verbose_name=_("Notes"),
        help_text=_("For people: why the rule exists, who asked for it. The CRM does not read them."),
    )

    # Will probably be renamed to "order": it is not a billing priority.
    priority = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name=_("Order"),
        help_text=_(
            "Rules are checked from the lowest number to the highest, and each one sees what the earlier ones left. "
            "The rules that bundle products go first, so a bundle counts as one product for the quantity discounts "
            "that come after. Empty goes last."
        ),
    )

    ignore_product_bundle = models.ManyToManyField(
        "core.ProductBundle",
        blank=True,
        verbose_name=_("Bundles that skip it"),
        help_text=_(
            "If the subscription's products are exactly those of one of these bundles, no more and no fewer, this rule "
            "is skipped."
        ),
    )

    # Every change to a rule, with who made it and when (the History button on the admin form).
    history = HistoricalRecords()

    class Meta:
        verbose_name = _("Price Rule")
        verbose_name_plural = _("Price Rules")
        ordering = ["id"]


class DynamicContactFilter(models.Model):
    """
    Class to save contacts to be exported to a list or to dynamically tag for easier campaign management. More
    filtering options will be added in the future.

    Optionally you can synchronize these contacts to a mailtrain list by id
    """

    description = models.CharField(max_length=150, unique=True)

    products = models.ManyToManyField(
        Product,
        limit_choices_to={"offerable": True},
        related_name="products",
        blank=True,
    )
    newsletters = models.ManyToManyField(
        Product, limit_choices_to={"type": "N"}, related_name="newsletters", blank=True
    )
    allow_promotions = models.BooleanField(default=False)
    allow_polls = models.BooleanField(default=False)
    mode = models.PositiveSmallIntegerField(choices=DYNAMIC_CONTACT_FILTER_MODES)
    autosync = models.BooleanField(default=False, help_text=_("Automatically sync with Mailtrain"))
    mailtrain_id = models.CharField(max_length=9, blank=True)
    last_time_synced = models.DateTimeField(null=True, blank=True)
    debtor_contacts = models.PositiveSmallIntegerField(null=True, blank=True, choices=DEBTOR_CONCACTS_CHOICES)

    def __str__(self):
        return self.description

    def get_subscriptions(self):
        if self.mode == 1:  # At least one product must match
            products = self.products.all()
            subscriptions = Subscription.objects.filter(active=True, products__in=products)
        elif self.mode == 2:  # All products must match
            products = self.products.all()
            subscriptions = Subscription.objects.annotate(count=Count("products")).filter(
                active=True, count=products.count()
            )
            for product in products:
                subscriptions = subscriptions.filter(products=product)
        elif self.mode == 3:  # Newsletters
            subscriptions = SubscriptionNewsletter.objects.all()
            for newsletter in self.newsletters.all():
                subscriptions = subscriptions.filter(product=newsletter)
        if self.allow_promotions:
            subscriptions = subscriptions.filter(contact__allow_promotions=True)
        if self.allow_polls:
            subscriptions = subscriptions.filter(contact__allow_polls=True)
        if self.debtor_contacts:
            only_debtors = subscriptions.filter(
                contact__invoice__expiration_date__lt=date.today(),
                contact__invoice__paid=False,
                contact__invoice__debited=False,
                contact__invoice__canceled=False,
                contact__invoice__uncollectible=False,
            ).prefetch_related("contact__invoice_set")
            if self.debtor_contacts == 1:
                subscriptions = subscriptions.exclude(pk__in=only_debtors.values('pk'))
            elif self.debtor_contacts == 2:
                subscriptions = only_debtors
        if self.mode == 1:
            subscriptions = subscriptions.filter(contact__email__isnull=False).distinct("contact")
        else:
            subscriptions = subscriptions.filter(contact__email__isnull=False)

        return subscriptions

    def get_email_count(self):
        return self.get_subscriptions().count()

    def get_contacts(self):
        if self.mode == 1:
            return Contact.objects.filter(subscriptions__in=self.get_subscriptions()).distinct()
        else:
            return Contact.objects.filter(subscriptions__in=self.get_subscriptions())

    def get_emails(self):
        emails = []
        for subscription in self.get_subscriptions():
            if subscription.contact.email:
                emails.append(subscription.contact.email)
        return emails

    def sync_with_mailtrain_list(self):
        # We get all the lists first
        emails_in_filter = self.get_emails()
        emails_in_mailtrain = get_emails_from_mailtrain_list(self.mailtrain_id)

        if settings.DEBUG:
            print(f"DEBUG: synchronizing DCF {self.id} with list {self.mailtrain_id}")

        # First we're going to delete the ones that don't belong to the list
        for email_in_mailtrain in emails_in_mailtrain:
            if email_in_mailtrain not in emails_in_filter:
                delete_email_from_mailtrain_list(email_in_mailtrain, self.mailtrain_id)

        # Then we're going to add the ones that aren't in the list
        for email_in_filter in emails_in_filter:
            if email_in_filter not in emails_in_mailtrain:
                subscribe_email_to_mailtrain_list(email_in_filter, self.mailtrain_id)

        # Finally we'll add "now" as last time synced
        self.last_time_synced = datetime.now()
        self.save()

    def get_mode(self):
        modes = dict(DYNAMIC_CONTACT_FILTER_MODES)
        return modes.get(self.mode, "N/A")

    def get_products(self):
        if self.mode == 3:
            return self.newsletters.all()
        else:
            return self.products.all()

    def get_autosync(self):
        return _("Active") if self.autosync else _("Inactive")

    class Meta:
        verbose_name = _("Dynamic Contact Filter")
        verbose_name_plural = _("Dynamic Contact Filters")
        ordering = ["id"]


class ProductBundle(models.Model):
    products = models.ManyToManyField(Product)

    class Meta:
        verbose_name = _("Product Bundle")
        verbose_name_plural = _("Product Bundles")
        ordering = ["id"]

    def __str__(self):
        return_str = "Bundle: "
        for index, product in enumerate(self.products.all()):
            if index > 0:
                return_str += " + {}".format(product.name)
            else:
                return_str += "{}".format(product.name)
        return return_str


class DoNotCallNumber(models.Model):
    number = models.CharField(max_length=20, primary_key=True)

    @staticmethod
    def delete_all_numbers():
        """
        Empties the table.

        On PostgreSQL it uses TRUNCATE instead of a DELETE: the list holds hundreds of thousands of
        rows and TRUNCATE is orders of magnitude faster. It also takes an ACCESS EXCLUSIVE lock on
        the table, which means two simultaneous uploads are serialized instead of interleaving (an
        interleaving is what produced duplicate key errors right after a delete that had worked).
        """
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute('TRUNCATE TABLE "{}"'.format(DoNotCallNumber._meta.db_table))
        else:
            DoNotCallNumber.objects.all().delete()

    @staticmethod
    def clean_numbers(rows):
        """
        Turn the rows of an uploaded CSV into a list of unique numbers, ready to be inserted.

        The number is expected in the first column of each row. Empty rows, blank values, repeated
        values and values that do not fit in the column are dropped, since any of them would abort
        the whole insert.

        Returns a ``(numbers, discarded)`` tuple.
        """
        max_length = DoNotCallNumber._meta.get_field("number").max_length
        numbers, discarded = {}, 0
        for row in rows:
            value = row[0].strip() if row else ""
            if not value or len(value) > max_length:
                discarded += 1
                continue
            # A dict keeps insertion order and removes duplicates in a single pass.
            numbers[value] = None
        return list(numbers), discarded

    @staticmethod
    def _bulk_create_numbers(numbers, batch_size=5000):
        DoNotCallNumber.objects.bulk_create(
            [DoNotCallNumber(number=number) for number in numbers], batch_size=batch_size
        )

    @staticmethod
    def upload_new_numbers(numbers_list, batch_size=5000):
        """
        Inserts the given rows. Does *not* remove what is already stored: use replace_all_numbers
        for that. Returns a ``(loaded, discarded)`` tuple.
        """
        numbers, discarded = DoNotCallNumber.clean_numbers(numbers_list)
        DoNotCallNumber._bulk_create_numbers(numbers, batch_size=batch_size)
        return len(numbers), discarded

    @staticmethod
    def replace_all_numbers(numbers_list, batch_size=5000):
        """
        Replaces the whole do not call list with the given rows.

        The delete and the insert run inside a single transaction, so the list is never left empty
        or half loaded: either the new list is completely in place, or the previous one survives
        untouched.

        A file that yields no valid number is treated as a broken file and nothing is touched:
        emptying the list would silently make everybody callable again.

        Returns a ``(loaded, discarded)`` tuple.
        """
        numbers, discarded = DoNotCallNumber.clean_numbers(numbers_list)
        if not numbers:
            return 0, discarded
        with transaction.atomic():
            DoNotCallNumber.delete_all_numbers()
            DoNotCallNumber._bulk_create_numbers(numbers, batch_size=batch_size)
        return len(numbers), discarded

    def __str__(self):
        return self.number

    class Meta:
        verbose_name = _("Do Not Call Number")
        verbose_name_plural = _("Do Not Call Numbers")
        ordering = ["number"]
        permissions = [
            ("can_upload_do_not_call_numbers", _("Can upload the do not call list")),
        ]


class EmailReplacement(models.Model):
    domain = models.CharField(max_length=252, unique=True)
    replacement = models.CharField(max_length=252)
    status = models.CharField(max_length=15, choices=EMAIL_REPLACEMENT_STATUS_CHOICES, default="suggested")

    @staticmethod
    def approved():
        return dict(EmailReplacement.objects.filter(status="approved").values_list("domain", "replacement"))

    @staticmethod
    def is_rejected(domain, replacement):
        return EmailReplacement.objects.filter(domain=domain, replacement=replacement, status="rejected").exists()

    def __str__(self):
        return f"{self.domain} -> {self.replacement} ({self.get_status_display()})"

    class Meta:
        verbose_name = _("Email Replacement")
        verbose_name_plural = _("Email Replacements")
        ordering = ("status", "domain")


def update_customer(cust, newmail, field, value):
    # TODO: rename to update_contact or similar, rename cust arg accordingly also
    if settings.DEBUG:
        print("DEBUG: core.models.update_customer(%s[id=%d], %s, %s, %s)" % (cust, cust.id, newmail, field, value))
    if not getattr(cust, 'updatefromweb', False):
        cust.updatefromweb = True
    if field:
        if field in ("newsletters", "area_newsletters", "newsletters_remove", "area_newsletters_remove"):
            # Newsletters are no longer mirrored in the CRM: the CMS is the source of truth and its
            # CMS->CRM newsletter push is disabled (CRM_UPDATE_NEWSLETTERS_ENABLED). These fields are ignored.
            pass
        else:
            mfield = getattr(settings, "WEB_UPDATE_SUBSCRIBER_MAP", {}).get(field, None)
            if mfield:
                # fk treatment
                if mfield == "id_document_type":
                    try:
                        value = IdDocumentType.objects.get(id=value)
                    except IdDocumentType.DoesNotExist:
                        value = None
                if type(getattr(cust, mfield)) is bool:
                    # "True" / "False" as sent by the web; anything that is not a boolean raises ValidationError
                    value = cust._meta.get_field(mfield).to_python(value)
                setattr(cust, mfield, value)
                cust.save()
    else:
        cust.email = newmail or None
        cust.save()


def update_web_user(contact, target_email=None, newsletter_data=None, area_newsletters=False, method="PUT"):
    """
    Sync some fields from contact with the web CMS linked subscriptor target reference.
    If newsletter_data is given, newsletters will be sent to websync.
    @param contact: Contact object
    @param target_email: Email used to set the connection. If not, use given contact's email
    @param newsletter_data: field data for newsletters.
    @param area_newsletters: field name for newsletters.
    """
    if settings.WEB_UPDATE_USER_ENABLED and not getattr(contact, "updatefromweb", False) and contact.id:
        fields_to_update = {}
        try:
            if newsletter_data:
                field = ("area_" if area_newsletters else "") + "newsletters"
                fields_to_update.update({field: newsletter_data})

            # Get previous contact history if available (may not exist for newly created contacts)
            contact_prev = None
            if method == "PUT":
                try:
                    contact_prev = contact.history.latest().get_previous_by_history_date()
                except (contact.history.model.DoesNotExist, AttributeError):
                    # No history exists yet (new contact) or no previous history
                    contact_prev = None
            # TODO: change this 1-field-per-request approach to a new 1-request-only approach with all chanmges
            # NOTE: name and last_name are considered to allways be in the setting, even if not.
            for f in getattr(settings, "WEB_UPDATE_USER_CHECKED_FIELDS", []):
                before_saved_value = getattr(contact_prev, f) if contact_prev else None
                current_saved_value = getattr(contact, f)
                if settings.DEBUG:
                    print(f"DEBUG: update_web_user: {f} before: {before_saved_value}, current: {current_saved_value}")
                if current_saved_value != before_saved_value:
                    if current_saved_value:
                        if f == 'phone':
                            current_saved_value = current_saved_value.as_e164
                        elif f == 'id_document_type':
                            current_saved_value = current_saved_value.id
                    fields_to_update.update({f: current_saved_value})
            # call for sync if there are fields to update
            api_result = updatewebuser(
                contact.id, target_email, contact.email, contact.name, contact.last_name, fields_to_update, method
            )
        except RequestException as e:
            raise ValidationError("{}: {}".format(_("CMS sync error"), e))
        except Contact.DoesNotExist:
            pass
        else:
            if api_result in ("TIMEOUT", "ERROR"):
                contact.sync_error = api_result  # TODO: try to get more info from the error


class MailtrainList(models.Model):
    """
    Stores Mailtrain lists to use when updating contacts in the Mailtrain system. This is also used in the CMS
    and should be synced to the model in the CMS.

    In the future this could be used to sync the lists to Mailtrain, but for now it's only used to store the list id.
    """

    cid = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("Mailtrain List")
        verbose_name_plural = _("Mailtrain Lists")


class TermsAndConditions(models.Model):
    version = models.CharField(max_length=255, verbose_name=_("Version"), blank=True, null=True)
    date = models.DateField(verbose_name=_("Date"))
    code = models.CharField(
        max_length=255,
        verbose_name=_("Description code"),
        blank=True,
        null=True,
        help_text=_("Description for internal use"),
    )
    pdf_file = models.FileField(upload_to="terms_and_conditions", null=True, blank=True, verbose_name=_("PDF File"))
    text = models.TextField(verbose_name=_("Text"))

    def __str__(self) -> str:
        return f"T&C {self.code} ({self.date})"

    class Meta:
        verbose_name = _("Terms and Conditions")
        verbose_name_plural = _("Terms and Conditions")


class TermsAndConditionsProduct(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name=_("Product"))
    terms_and_conditions = models.ForeignKey(
        TermsAndConditions, on_delete=models.CASCADE, verbose_name=_("Terms and Conditions")
    )
    date = models.DateField(verbose_name=_("Date"))

    def __str__(self) -> str:
        return f"T&C {self.terms_and_conditions.code} ({self.date}) for {self.product.name}"

    class Meta:
        verbose_name = _("Terms and Conditions Product")
        verbose_name_plural = _("Terms and Conditions Products")


class BusinessEntityType(models.Model):
    name = models.CharField(max_length=255, verbose_name=_("Name"))
    description = models.TextField(blank=True, verbose_name=_("Description"))

    def __str__(self) -> str:
        return self.name

    class Meta:
        verbose_name = _("Business Entity Type")
        verbose_name_plural = _("Business Entity Types")


class PersonType(models.Model):
    name = models.CharField(max_length=255, verbose_name=_("Name"))
    description = models.TextField(blank=True, verbose_name=_("Description"))

    def __str__(self) -> str:
        return self.name

    class Meta:
        verbose_name = _("Person Type")
        verbose_name_plural = _("Person Types")


class PaymentMethod(models.Model):
    """
    Payment methods are the ways in which the customer can pay for the subscription. These are a higher level of
    categorization than payment types.

    This model will save the payment methods that are used in the subscription, for example:
    - Cash
    - Credit Card
    - Debit Card
    - Bank Transfer
    - etc.
    """

    name = models.CharField(max_length=255, verbose_name=_("Name"))
    description = models.TextField(blank=True, verbose_name=_("Description"))
    active = models.BooleanField(default=True, verbose_name=_("Active"))

    class Meta:
        verbose_name = _("Payment Method")
        verbose_name_plural = _("Payment Methods")
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class PaymentType(models.Model):
    """
    Subcategorization of payment methods. They don't necessarily depend on the payment method.

    This model will save the payment types that are used in the payment methods, for example:
    - American Express
    - Visa
    - Mastercard
    - etc.
    """

    name = models.CharField(max_length=255, verbose_name=_("Name"))
    description = models.TextField(blank=True, verbose_name=_("Description"))
    active = models.BooleanField(default=True, verbose_name=_("Active"))

    class Meta:
        verbose_name = _("Payment Type")
        verbose_name_plural = _("Payment Types")
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class EmailTakeoverRequest(models.Model):
    """
    A queued request to hand a contact's email over to it on the web (CMS), when the CMS says
    that email currently belongs to a different web account.

    Why a queue instead of doing it on the spot: a takeover can *delete* a web account (it moves
    the old account's data into the one being kept and drops the old one), and the CRM cannot tell
    whether two email addresses belong to the same person. So the operator who edits the contact
    never executes it: saving the contact enqueues a request here, leaving the email untouched, and
    someone holding ``can_takeover_email`` reviews the preview and approves or rejects it.

    ``preview_detail`` stores the CMS preview (``confirm=0``) taken at enqueue time: which account
    would be kept, which would be dropped, its newsletters and readings, and what the cascade would
    delete. It is a snapshot for the reviewer, not the source of truth -- the CMS is re-asked when
    the request is approved, because the accounts may have changed in the meantime.
    """

    PENDING, APPROVED, REJECTED = "pending", "approved", "rejected"
    STATUS_CHOICES = (
        (PENDING, _("Pending")),
        (APPROVED, _("Approved")),
        (REJECTED, _("Rejected")),
    )

    # Where the request came from. Not every origin is resolved the same way, and the reviewer
    # needs to know whether an operator typed the email or it came from a self-service flow.
    ORIGIN_EDIT_CONTACT = "edit_contact"
    ORIGIN_NEW_SUBSCRIPTION = "new_subscription"
    ORIGIN_CREATE_CONTACT = "create_contact"
    ORIGIN_OTHER = "other"
    ORIGIN_CHOICES = (
        (ORIGIN_EDIT_CONTACT, _("Contact edit")),
        (ORIGIN_NEW_SUBSCRIPTION, _("New subscription")),
        (ORIGIN_CREATE_CONTACT, _("Contact creation")),
        (ORIGIN_OTHER, _("Other")),
    )

    contact = models.ForeignKey(
        "core.Contact", on_delete=models.CASCADE, related_name="takeover_requests", verbose_name=_("Contact")
    )
    requested_email = LowercaseEmailField(verbose_name=_("Requested email"))
    status = models.CharField(
        max_length=10, choices=STATUS_CHOICES, default=PENDING, db_index=True, verbose_name=_("Status")
    )
    origin = models.CharField(max_length=20, choices=ORIGIN_CHOICES, default=ORIGIN_OTHER, verbose_name=_("Origin"))
    preview_detail = models.JSONField(default=dict, blank=True, verbose_name=_("Preview detail"))
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("Requested by"),
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name=_("Resolved by"),
    )
    resolution_note = models.TextField(blank=True, verbose_name=_("Resolution note"))
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_("Created at"))
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name=_("Resolved at"))

    class Meta:
        verbose_name = _("email takeover request")
        verbose_name_plural = _("email takeover requests")
        ordering = ["-created_at"]
        permissions = [
            ("can_takeover_email", _("Can approve and execute email takeovers")),
        ]
        constraints = [
            # One open request per (contact, email). The literal matches PENDING: a Meta inner
            # class cannot see the outer class attributes.
            models.UniqueConstraint(
                fields=["contact", "requested_email"],
                condition=Q(status="pending"),
                name="unique_pending_email_takeover_request",
            ),
        ]

    def __str__(self):
        return "%s -> %s (%s)" % (self.contact_id, self.requested_email, self.get_status_display())

    @property
    def is_pending(self):
        return self.status == self.PENDING

    @property
    def takeover_mode(self):
        """
        What the CMS said it would do, from the stored preview. Two very different decisions:

        - ``attach_only``: the contact has no web account of its own, so the orphan account is
          simply linked to it. Nothing is merged and nothing is deleted.
        - ``merge``: the old account's data is moved into the kept one and the old one is deleted.
        - ``fix_email_only``: the email already lives on the contact's own account, only normalized.
        - ``release_social_auth``: on the web the email is only the Google login of another account,
          registered under another address. That login is removed from it; no account is deleted.
        """
        return (self.preview_detail or {}).get("mode")

    @property
    def released_social_auth(self):
        """The web accounts that lose their Google login when this request is approved: their email,
        subscriber, contact and whether they hold an active subscription, as the CMS reported them."""
        return (self.preview_detail or {}).get("released_social_auth") or []

    @property
    def deletes_an_account(self):
        """True when approving this request would delete a web account."""
        return self.takeover_mode == "merge"

    @property
    def released_contact_id(self):
        """The CRM contact left WITHOUT a web account by this takeover, when there is one.

        It appears in the everyday call center case: the same person entered twice in the CRM, one
        web account per contact. The account that survives is the one holding the subscription --
        the contact's own -- and the duplicate's account is absorbed, so the duplicate contact ends
        up with no web account at all. That contact is almost certainly the one to merge or drop in
        the CRM, and the reviewer has no way of guessing its id: this is where they read it.
        """
        return (self.preview_detail or {}).get("released_contact_id")

    # Why the CMS keeps the account it keeps (`keep_reason` in the preview, CRM-69). Older requests have no reason.
    KEEP_REASONS = {
        "email": _("It is the account that has the requested address."),
        "subscription": _("It is the account with the active subscription."),
        "edited_contact": _(
            "Neither account has an active subscription, so the one of the contact being edited stays."
        ),
    }

    @property
    def keep_reason_display(self):
        """Why this web account is the one that stays, in words for the reviewer, or "" when the CMS did not say."""
        return self.KEEP_REASONS.get((self.preview_detail or {}).get("keep_reason"), "")

    @property
    def password_moved(self):
        """True when the kept account also gets the password of the deleted one. It happens when the kept account
        is the contact's own: the person signs in with the requested address and the password they had for it,
        which belonged to the deleted account. Before CRM-69 they lost it and had to reset it."""
        return bool((self.preview_detail or {}).get("password_moved"))

    @property
    def orphan_contact_id(self):
        """Which contact owns the web account holding the requested address, when the CMS knows.
        Present on refusals too, where it is the only handle the reviewer has to act on."""
        return (self.preview_detail or {}).get("orphan_contact_id")

    # What the CMS's move_data() carries over to the surviving account before deleting the old one
    # (thedaily/utils.py). The cascade inventory in the preview is Django's Collector answering
    # "what would deleting this account destroy", and it is computed BEFORE the move -- so without
    # this split the reviewer reads "newsletters: 2" under a heading that says deleted, and
    # concludes the person loses them. They do not: they are merged into the kept account.
    # El CMS manda la lista de lo que mueve en el preview (`cascade_moves`), y cuando viene manda
    # ella. Esta copia a mano es sólo el respaldo para las solicitudes guardadas antes de que el
    # CMS la mandara: se desfasaba con cada modelo que el CMS volvía movible (pasó con
    # `midarticlenoticestate` y después con ocho más), y la pantalla le decía al supervisor que se
    # perdía algo que en realidad se muda.
    MOVED_ON_TAKEOVER = (
        "subscriber_newsletters",
        "subscriber_category_newsletters",
        "articleviewedby",
        "follow",
        "favorite",
        "subscriberevent",
        "audiostatistics",
        "user_user_permissions",
        "user_groups",
        # OneToOne: si la cuenta que queda ya tiene el suyo, gana el de ella y el de la vieja se
        # descarta. Va igual de este lado: es lo mismo que pasa con las lecturas o los follows
        # repetidos, y el titulo se lee como "lo que se intenta mover".
        "midarticlenoticestate",
        "sentmail",
        "noticesetting",
        "userreaderid",
    )

    def _split_cascade(self):
        """(moved, gone) from the stored cascade inventory. `User` and `Subscriber` are the account
        rows themselves, so they are neither: they are what the takeover deletes on purpose."""
        detail = self.preview_detail or {}
        cascade = detail.get("cascade_would_delete") or {}
        cms_moves = detail.get("cascade_moves")
        # When the surviving account is the contact's own (the call center case, the one that
        # leaves a contact without a web account), the CMS moves over the Google login of the
        # claimed address: that account ends up carrying exactly that email, so the binding stays
        # consistent and the person keeps signing in with Google. Listing it as lost there would
        # tell the reviewer the opposite of what happens.
        moved_models = tuple(m.lower() for m in cms_moves) if cms_moves is not None else self.MOVED_ON_TAKEOVER
        moved_models += ("usersocialauth",) if self.released_contact_id else ()
        moved, gone = {}, {}
        for model, amount in cascade.items():
            key = model.lower()
            if key in ("user", "subscriber"):
                continue
            (moved if key in moved_models else gone)[model] = amount
        return moved, gone

    @property
    def cascade_moved(self):
        """What travels to the account that survives. Newsletters live here."""
        return self._split_cascade()[0]

    @property
    def cascade_lost(self):
        """What the deletion actually takes with it. This is the part worth hesitating over."""
        return self._split_cascade()[1]
