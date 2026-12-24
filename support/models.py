# coding=utf-8
from datetime import date, timedelta
from decimal import Decimal

from django.db import models, transaction
from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext, gettext_lazy as _
from django.utils.safestring import mark_safe
from autoslug import AutoSlugField

from core.choices import ACTIVITY_STATUS, CAMPAIGN_RESOLUTION_CHOICES, CAMPAIGN_STATUS
from core.models import Campaign

from simple_history.models import HistoricalRecords

from support.managers import IssueSubcategoryManager
from support.choices import (
    get_issue_categories,
    ISSUE_ANSWERS,
    ISSUE_DISTRIBUTOR_ROLES,
    ISSUE_SUBCATEGORIES,
    SCHEDULED_TASK_CATEGORIES,
)


class Shift(models.Model):
    name = models.CharField(max_length=50, verbose_name=_("Name"))
    start_time = models.TimeField(verbose_name=_("Start time"))
    end_time = models.TimeField(verbose_name=_("End time"))

    def __str__(self):
        return f"{self.name} ({self.start_time}–{self.end_time})"

    def contains(self, moment):
        """
        Whether the time of `moment` falls in this shift. It compares by the minute and the end is inclusive, so there
        is no gap between shifts whether the end is set as 14:59 or as 14:59:59.
        """
        def to_minute(t):
            return t.replace(second=0, microsecond=0)

        return to_minute(self.start_time) <= to_minute(moment.time()) <= to_minute(self.end_time)

    @classmethod
    def switch_status_at(cls, moment):
        """
        The campaign status that moves a contact to the other shift at `moment`: SWITCH_TO_AFTERNOON during the morning
        shift and SWITCH_TO_MORNING during the afternoon one. The morning shift is the first by start time and the
        afternoon one the second. None outside both shifts, or unless there are exactly two shifts.
        """
        shifts = list(cls.objects.order_by("start_time")[:3])
        if len(shifts) != 2:
            return None
        morning, afternoon = shifts
        if morning.contains(moment):
            return CAMPAIGN_STATUS.SWITCH_TO_AFTERNOON
        if afternoon.contains(moment):
            return CAMPAIGN_STATUS.SWITCH_TO_MORNING
        return None

    class Meta:
        verbose_name = _("shift")
        verbose_name_plural = _("shifts")
        ordering = ["start_time"]


class Seller(models.Model):
    """
    Stores information about the sellers. An user should be assigned to them so that user can access their own seller
    dashboard.
    """

    name = models.CharField(max_length=40, verbose_name=_("Name"))
    internal = models.BooleanField(default=False, verbose_name=_("Is internal?"))
    call_center = models.BooleanField(default=False, verbose_name=_("Works in call center?"))
    shift = models.ForeignKey(
        "Shift",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        verbose_name=_("Shift"),
    )
    user = models.OneToOneField(User, blank=True, null=True, on_delete=models.SET_NULL)
    old_pk = models.PositiveIntegerField(blank=True, null=True, db_index=True)

    def __str__(self):
        return self.name

    def get_contact_count(self):
        return self.contact_set.all().count()

    def get_all_campaigns(self):
        seller_campaigns = Campaign.objects.filter(
            contactcampaignstatus__seller=self,
            contactcampaignstatus__status__lt=4,
        ).distinct()
        return seller_campaigns

    def get_active_campaigns(self):
        seller_campaigns = Campaign.objects.filter(
            active=True,
            contactcampaignstatus__seller=self,
            contactcampaignstatus__status__lt=4,
        ).distinct()
        return seller_campaigns

    def get_campaigns_with_activities(self):
        seller_campaigns = Campaign.objects.filter(
            activity__seller=self,
            activity__status="P",
            activity__activity_type="C",
            activity__datetime__lte=timezone.now(),
        ).distinct()
        return seller_campaigns

    def get_pending_campaigns(self):
        seller_campaigns = Campaign.objects.filter(
            contactcampaignstatus__seller=self,
            contactcampaignstatus__status__lt=4,
        ).distinct()
        return seller_campaigns

    def get_campaigns_by_status(self, status):
        seller_campaigns = Campaign.objects.filter(
            active=True,
            contactcampaignstatus__seller=self,
            contactcampaignstatus__status__in=status,
        ).distinct()
        return seller_campaigns

    def upcoming_activity(self):
        """The next scheduled call. Overdue ones are left out: total_pending_activities_count() counts those."""
        return (
            self.activity_set.filter(
                status="P",
                activity_type="C",
                datetime__gt=timezone.now(),
            )
            .order_by("datetime", "id")
            .first()
        )

    def total_pending_activities(self):
        return self.activity_set.filter(
            status__in=(ACTIVITY_STATUS.PENDING, ACTIVITY_STATUS.EXPIRED),
            activity_type="C",
        ).order_by("datetime")

    def total_pending_activities_count(self):
        activity_qs = self.activity_set.filter(
            status__in=(ACTIVITY_STATUS.PENDING, ACTIVITY_STATUS.EXPIRED),
            activity_type="C",
            datetime__lte=timezone.now(),
        )

        return activity_qs.count()

    class Meta:
        verbose_name = _("seller")
        verbose_name_plural = _("sellers")
        ordering = ["name"]
        permissions = [
            ("can_offboard_seller", _("Can offboard sellers and release their contacts")),
        ]


class Issue(models.Model):
    """
    Description: Contains data about things that our contacts want from us.
    """

    date_created = models.DateField(auto_now_add=True)
    date_modified = models.DateTimeField(auto_now=True, null=True, blank=True, verbose_name=_("Date modified"))
    contact = models.ForeignKey("core.Contact", on_delete=models.CASCADE, verbose_name=_("Contact"))
    date = models.DateField(default=date.today, verbose_name=_("Date"), help_text=_("Date of the issue"))
    category = models.CharField(
        verbose_name=_("Category"), max_length=1, blank=True, null=True, choices=get_issue_categories()
    )
    subcategory = models.CharField(
        verbose_name=_("Subcategory"), max_length=3, blank=True, null=True, choices=ISSUE_SUBCATEGORIES
    )
    inside = models.BooleanField(verbose_name=_("Inside"), default=True)
    notes = models.TextField(verbose_name=_("Notes"), blank=True, null=True)
    manager = models.ForeignKey(
        "auth.User",
        verbose_name=_("Manager"),
        blank=True,
        null=True,
        related_name="issue_manager",
        on_delete=models.SET_NULL,
    )  # User who created the issue. Non-editable
    assigned_to = models.ForeignKey(
        "auth.User",
        verbose_name=_("Assigned to"),
        blank=True,
        null=True,
        related_name="issue_assigned",
        on_delete=models.SET_NULL,
    )  # Editable, assigned to which user
    progress = models.TextField(verbose_name=_("Progress"), blank=True, null=True)
    answer_1 = models.CharField(verbose_name=_("Answer 1"), max_length=2, blank=True, null=True, choices=ISSUE_ANSWERS)
    answer_2 = models.TextField(verbose_name=_("Answer 2"), blank=True, null=True)
    status = models.ForeignKey(
        "support.IssueStatus", verbose_name=_("Status"), blank=True, null=True, on_delete=models.SET_NULL
    )
    sub_category = models.ForeignKey(
        "support.IssueSubcategory", verbose_name=_("Subcategory"), blank=True, null=True, on_delete=models.SET_NULL
    )
    end_date = models.DateField(verbose_name=_("End date"), blank=True, null=True)
    next_action_date = models.DateField(verbose_name=_("Next action date"), blank=True, null=True)
    closing_date = models.DateField(verbose_name=_("Closing date"), blank=True, null=True)
    copies = models.PositiveSmallIntegerField(verbose_name=_("Copies"), default=0)
    # Optional attributes
    subscription_product = models.ForeignKey(
        "core.SubscriptionProduct",
        verbose_name=_("Subscription product"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    subscription = models.ForeignKey(
        "core.Subscription", verbose_name=_("Subscription"), on_delete=models.SET_NULL, null=True, blank=True
    )
    product = models.ForeignKey(
        "core.Product", verbose_name=_("Product"), on_delete=models.CASCADE, null=True, blank=True
    )
    address = models.ForeignKey(
        "core.Address", verbose_name=_("Address"), on_delete=models.SET_NULL, null=True, blank=True
    )
    envelope = models.BooleanField(default=False, verbose_name=_("Envelope"), null=True)
    resolution = models.ForeignKey(
        "support.IssueResolution", verbose_name=_("Resolution"), blank=True, null=True, on_delete=models.SET_NULL
    )
    distributor = models.ForeignKey(
        "logistics.Distributor",
        verbose_name=_("Distributor"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    distributor_role = models.CharField(
        verbose_name=_("Distributor role"),
        max_length=1,
        blank=True,
        default="",
        choices=ISSUE_DISTRIBUTOR_ROLES.choices,
    )
    history = HistoricalRecords()

    class Meta:
        verbose_name = _("Issue")
        verbose_name_plural = _("Issues")
        permissions = [
            ("can_access_community_console", _("Can access community management console")),
            ("can_manage_community_console", _("Can manage community console (assign issues)")),
        ]

    def save(self, *args, **kwargs):
        """
        The closing date always goes with the status: a terminal status keeps the date it has or gets today's, so
        moving between terminal statuses does not change it, and any other status has none.

        bulk_update and queryset.update() do not get here, so they have to keep this rule themselves.
        """
        if self.has_terminal_status():
            self.closing_date = self.closing_date or date.today()
        else:
            self.closing_date = None
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "status" in update_fields:
            kwargs["update_fields"] = {*update_fields, "closing_date"}
        super().save(*args, **kwargs)

    def get_category(self):
        categories = dict(get_issue_categories())
        return categories.get(self.category, "N/A")

    def get_subcategory(self):
        return self.sub_category or ""

    def get_status(self):
        if self.status:
            return self.status.name
        else:
            return None

    def has_terminal_status(self):
        """True when the issue's status is marked as terminal."""
        return bool(self.status) and self.status.is_terminal

    def get_address(self):
        if self.subscription_product and self.subscription_product.address:
            return self.subscription_product.address.address_1
        elif self.subscription:
            return self.subscription.get_address_by_priority()
        else:
            return None

    def mark_solved(self, answer_2):
        self.status = IssueStatus.objects.get(slug=settings.ISSUE_STATUS_SOLVED)
        if answer_2:
            if self.answer_2:
                self.answer_2 = f"{self.answer_2}\n\n{answer_2}"
            else:
                self.answer_2 = answer_2
        self.save()

    def set_status(self, slug):
        try:
            self.status = IssueStatus.objects.get(slug=slug)
        except IssueStatus.DoesNotExist:
            return None
        else:
            self.save()

    def apply_status_change(self, new_status):
        """
        Change the issue's status: if the new status is NOT terminal and next_action_date is missing or in the past,
        set next_action_date to tomorrow. The closing date follows the status in save().

        This does not save the instance; the caller is responsible for persisting the changes via save(). Returns the
        list of field names that were modified, to pass as update_fields.
        """
        old_status = self.status
        self.status = new_status

        changed_fields = ["status"]
        if old_status == new_status:
            return changed_fields

        today = date.today()
        if not (new_status and new_status.is_terminal):
            if not self.next_action_date or self.next_action_date <= today:
                self.next_action_date = today + timedelta(days=1)
                changed_fields.append("next_action_date")

        return changed_fields

    def activity_count(self):
        return self.activity_set.count()

    def get_assigned_to(self):
        if self.assigned_to:
            return self.assigned_to.username
        else:
            return None

    def get_answer_1(self):
        answers = dict(ISSUE_ANSWERS)
        return answers.get(self.answer_1, "N/A")

    @staticmethod
    def create_issue(contact_id, subcategory_id, notes):
        # Factory method to create an issue
        from core.models import Contact
        from support.models import IssueSubcategory

        if not Contact.objects.filter(id=contact_id).exists():
            raise ValueError("Contact does not exist")

        if not IssueSubcategory.objects.filter(slug=subcategory_id).exists():
            raise ValueError("Subcategory does not exist")

        if not hasattr(settings, 'ISSUE_STATUS_NEW'):
            raise ValueError("Not properly configured")

        subcategory_obj = IssueSubcategory.objects.get(slug=subcategory_id)
        category = subcategory_obj.category
        return Issue(
            contact_id=contact_id,
            category=category,
            sub_category=subcategory_obj,
            notes=notes,
            status=IssueStatus.objects.get(slug=settings.ISSUE_STATUS_NEW),
        )

    def __str__(self):
        return str(
            _(
                "Issue of category {category} for {contact} with status {status}".format(
                    category=self.get_category(), contact=self.contact.get_full_name(), status=self.get_status()
                )
            )
        )


class IssueReleaseLog(models.Model):
    """
    One row per release of a user's open issues back to the unassigned pool (community manager overview), so it can
    be checked later which issues were released, when and by whom.
    """

    date = models.DateTimeField(auto_now_add=True, verbose_name=_("Date"))
    done_by = models.ForeignKey(
        User,
        verbose_name=_("Released by"),
        null=True,
        blank=True,
        related_name="+",
        on_delete=models.SET_NULL,
    )
    released_user = models.ForeignKey(
        User,
        verbose_name=_("Released from"),
        null=True,
        blank=True,
        related_name="+",
        on_delete=models.SET_NULL,
    )
    # Kept as text too, so the log still says whose issues they were if the user is deleted.
    released_username = models.CharField(max_length=150, verbose_name=_("Released from (username)"))
    issues = models.ManyToManyField(Issue, related_name="release_logs", verbose_name=_("Issues"))
    issue_count = models.PositiveIntegerField(default=0, verbose_name=_("Issue count"))
    # [[category, sub_category_id], ...] when only some categories/subcategories were released; null means all.
    selected_pairs = models.JSONField(null=True, blank=True, verbose_name=_("Selected categories"))

    class Meta:
        verbose_name = _("Issue release")
        verbose_name_plural = _("Issue releases")
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"{self.date:%Y-%m-%d %H:%M} {self.released_username} ({self.issue_count})"


class ScheduledTaskMissingAddress(Exception):
    """
    An address change whose address was deleted (Issue and ScheduledTask keep the row with address=None). Raised by
    ScheduledTask.execute() before it touches any product, so nothing is left without an address or a route.
    """


class ScheduledTask(models.Model):
    """
    Description: This is used to execute certain tasks in the future, it replaces events
    """

    contact = models.ForeignKey("core.Contact", on_delete=models.CASCADE, verbose_name=_("Contact"))
    category = models.CharField(max_length=2, choices=SCHEDULED_TASK_CATEGORIES, verbose_name=_("Type"))
    address = models.ForeignKey(
        "core.Address", on_delete=models.SET_NULL, verbose_name=_("Address"), null=True, blank=True
    )
    completed = models.BooleanField(default=False, verbose_name=_("Completed"))
    execution_date = models.DateField(verbose_name=_("Date of execution"))

    subscription = models.ForeignKey("core.Subscription", on_delete=models.CASCADE, blank=True, null=True)
    subscription_products = models.ManyToManyField("core.SubscriptionProduct", through="ScheduledTaskProduct")

    creation_date = models.DateField(auto_now_add=True, verbose_name=_("Creation date"))
    modification_date = models.DateField(auto_now=True, verbose_name=_("Modification date"), blank=True, null=True)
    # The end of a pause points to its start. Deleting the start takes the end with it: a pause is never left half
    ends = models.ForeignKey("support.ScheduledTask", blank=True, null=True, on_delete=models.CASCADE)
    label_message = models.CharField(max_length=40, blank=True, null=True)
    special_instructions = models.TextField(blank=True, null=True)
    issue = models.ForeignKey(
        "support.Issue",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("Issue"),
        help_text=_(
            "Address changes only: the 'address change with error' issue created when a special route was assigned in "
            "advance. If it is still open when the change runs, it becomes 'not delivered'."
        ),
    )
    history = HistoricalRecords()

    def get_category(self):
        categories = dict(SCHEDULED_TASK_CATEGORIES)
        return categories.get(self.category, "N/A")

    def clean(self):
        errors = {}
        if self.category in ('PD', 'PA') and not self.subscription_id:
            errors['subscription'] = _("A subscription is required for this category.")
        if self.category == 'AC' and not self.address_id:
            errors['address'] = _("An address is required for this category.")
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def execute(self, debug=False, verbose=False):
        """Execute the scheduled task based on its category"""
        if self.category == 'AC' and not self.address_id:
            raise ScheduledTaskMissingAddress(
                _("Address change {id} has no address: its address was deleted.").format(id=self.id)
            )
        # A failure halfway must not leave products half changed
        with transaction.atomic():
            self._execute(debug)

        if debug:
            print(f"DEBUG: Task {self.id} completed successfully.")
        if verbose:
            return _(
                "Task {id} of type {category} for contact {contact} completed successfully.".format(
                    id=self.id, category=self.get_category(), contact=self.contact.get_full_name()
                )
            )
        else:
            return None

    def _execute(self, debug=False):
        from core.models import SubscriptionProduct, ContactProductHistory
        from logistics.models import RouteChange

        if debug:
            print(_(f"DEBUG: Executing {self.get_category_display()} for contact {self.contact.id}"))

        if self.category in ('PD', 'PA'):  # Total pause start/end
            self.subscription.active = self.category == 'PA'

            if self.category == 'PD':  # Start of pause
                # The next billing was already moved when the pause was loaded
                self.subscription.status = 'PA'
            else:  # End of pause
                self.subscription.status = 'OK'
                # Create new contact product histories
                for sp in SubscriptionProduct.objects.filter(subscription=self.subscription):
                    ContactProductHistory.objects.create(
                        contact=self.contact,
                        subscription=self.subscription,
                        product=sp.product,
                        status='A',
                        date=date.today(),
                    )

            self.subscription.save()

        elif self.category in ('PS', 'PE'):  # Partial pause start/end
            for sp in self.subscription_products.all():
                sp.active = self.category == 'PE'
                sp.save()

        elif self.category == 'AC':  # Address change
            from logistics.utils import previous_routes

            rows = list(
                self.product_rows.select_related(
                    "subscriptionproduct__address",
                    "subscriptionproduct__product",
                    "subscriptionproduct__route",
                    "route",
                )
            )
            # Each product without a route assigned in advance goes back to the route it had at this address, if any
            without_route = [row.subscriptionproduct for row in rows if row.route is None]
            back_routes = previous_routes({self.pk: without_route}, {self.pk: self}).get(self.pk, {})
            for row in rows:
                sp = row.subscriptionproduct
                if "logistics" not in getattr(settings, "DISABLED_APPS", []) and sp.route:
                    rc = RouteChange(product=sp.product, old_route=sp.route, contact=self.contact)
                    if sp.address:
                        rc.address = sp.address
                        rc.old_address = u"{} {}".format(sp.address.address_1, sp.address.address_2 or '')
                        rc.old_city = sp.address.city or ''
                    rc.save()

                sp.address = self.address
                # The route logistics assigned in advance or the one it had here before, if any. The order is never
                # known before: it stays empty
                sp.route = row.route or back_routes.get(sp.pk)
                sp.order = None
                sp.label_message = self.label_message
                sp.special_instructions = self.special_instructions
                sp.save()
            self._issue_to_not_delivered([row.route for row in rows if row.route])

        self.completed = True
        self.save()

    def _issue_to_not_delivered(self, routes):
        """
        The 'address change with error' issue of an address change that runs with some product on a special route
        (`routes` are the ones assigned in advance) becomes 'not delivered': the products are at that address from now
        on. Only while it is open: a resolved one stays as it is.
        """
        special_routes_list = getattr(settings, "SPECIAL_ROUTES_FOR_SELLERS_LIST", [])
        issue = self.issue
        if not issue or issue.has_terminal_status():
            return
        if not any(route.number in special_routes_list for route in routes):
            return
        subcategory_slug = getattr(settings, "ISSUE_SUBCATEGORY_NOT_DELIVERED", "not-delivered")
        subcategory = IssueSubcategory.objects.filter(slug=subcategory_slug).first()
        if subcategory is None:
            return
        issue.sub_category = subcategory
        note = gettext("Became 'not delivered' when the address change ran on {}.").format(
            date.today().strftime("%d/%m/%Y")
        )
        issue.notes = f"{issue.notes}\n{note}" if issue.notes else note
        issue.save()

    class Meta:
        verbose_name = _("Scheduled task")
        verbose_name_plural = _("Scheduled tasks")
        ordering = ["execution_date"]


class ScheduledTaskProduct(models.Model):
    """
    A product of a scheduled task. For address changes, it can also hold the route the product gets when the change
    runs, assigned in advance by logistics: the products of one change can go to different routes, even though the
    address is a single one. The order stays empty.

    It is the table Django created for ScheduledTask.subscription_products, made explicit to add the route.
    """

    scheduledtask = models.ForeignKey(ScheduledTask, on_delete=models.CASCADE, related_name="product_rows")
    subscriptionproduct = models.ForeignKey("core.SubscriptionProduct", on_delete=models.CASCADE)
    route = models.ForeignKey(
        "logistics.Route",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("Route"),
        help_text=_("Address changes only: the route the product gets when the change runs. The order stays empty."),
    )

    class Meta:
        db_table = "support_scheduledtask_subscription_products"
        unique_together = [("scheduledtask", "subscriptionproduct")]
        verbose_name = _("Scheduled task product")
        verbose_name_plural = _("Scheduled task products")


class IssueStatus(models.Model):
    name = models.CharField(max_length=60)
    # The slug is set only on creation: code and settings look statuses up by slug, so renaming must not change it.
    slug = AutoSlugField(populate_from="name", always_update=False, null=True, blank=True)
    category = models.CharField(max_length=2, blank=True, null=True, choices=get_issue_categories())
    is_terminal = models.BooleanField(
        _("Terminal"),
        default=False,
        help_text=_("Issues in a terminal status are closed: they get a closing date and leave the open lists."),
    )

    def __str__(self):
        return self.name

    def natural_key(self):
        return (self.name, self.slug)

    class Meta:
        ordering = ["category", "name"]
        verbose_name = _("Issue Status")
        verbose_name_plural = _("Issue Statuses")
        permissions = [("change_issuestatus_terminal", _("Can change whether an issue status is terminal"))]

    def issues_to_close(self):
        """The issues of this status without a closing date, the ones close_issues() updates."""
        return self.issue_set.filter(closing_date__isnull=True)

    def close_issues(self, user=None):
        """
        Give today's closing date to the issues that have none, after marking this status as terminal. There is no way
        back: a status that has issues cannot be unmarked (IssueStatusAdminForm).

        Uses bulk_update_with_history, so each issue's history records who closed it. Returns the number of issues
        updated.
        """
        from simple_history.utils import bulk_update_with_history

        today = date.today()
        issues = list(self.issues_to_close())
        reason = gettext("Status «{}» marked as terminal").format(self.name)
        for issue in issues:
            issue.closing_date = today
        if issues:
            bulk_update_with_history(
                issues, Issue, ["closing_date"], batch_size=500, default_user=user, default_change_reason=reason[:100]
            )
        return len(issues)


class IssueSubcategory(models.Model):
    name = models.CharField(max_length=60)
    # Set only on creation, like IssueStatus.slug: renaming must not change it.
    slug = AutoSlugField(populate_from="name", always_update=False, null=True, blank=True)
    category = models.CharField(max_length=2, blank=True, null=True, choices=get_issue_categories())

    objects = IssueSubcategoryManager()

    def __str__(self):
        return self.name

    def natural_key(self):
        return (self.name, self.slug)

    class Meta:
        ordering = ["category", "name"]
        verbose_name = _("Issue Subcategory")
        verbose_name_plural = _("Issue Subcategories")


class IssueResolution(models.Model):
    subcategory = models.ForeignKey("support.IssueSubcategory", on_delete=models.CASCADE, verbose_name=_("Subcategory"))
    name = models.CharField(verbose_name=_("Name"), max_length=100)
    slug = models.SlugField(verbose_name=_("Slug"), max_length=100)
    description = models.TextField(verbose_name=_("Description"), blank=True, null=True)

    class Meta:
        verbose_name = _("Issue Resolution")
        verbose_name_plural = _("Issue Resolutions")
        ordering = ["subcategory", "name"]

    def __str__(self):
        return self.name

    def natural_key(self):
        return (self.name, self.slug)


class SalesRecord(models.Model):
    """
    Description: This model is used to store the sales records of the contacts, and the seller who made the sale.
    It stores all the products that were sold to the contact, the seller, the date of the sale, and
    the subscription.
    """

    class SALE_TYPE(models.TextChoices):
        FULL = "F", _("Full")
        PARTIAL = "P", _("Partial")
        PRODUCT_CHANGE = "C", _("Product Change")
        RETENTION = "R", _("Retention")

    seller = models.ForeignKey(
        "support.Seller", on_delete=models.CASCADE, verbose_name=_("Seller"), null=True, blank=True
    )
    subscription = models.ForeignKey("core.Subscription", on_delete=models.CASCADE, verbose_name=_("Subscription"))
    date_time = models.DateTimeField(auto_now_add=True, verbose_name=_("Date and time"))
    products = models.ManyToManyField("core.Product", verbose_name=_("Products"))
    # This is the price at the moment of the sale, because it can change in the future.
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name=_("Price"), null=True, blank=True)
    sale_type = models.CharField(max_length=1, choices=SALE_TYPE.choices, default=SALE_TYPE.FULL)
    campaign = models.ForeignKey("core.Campaign", on_delete=models.CASCADE, verbose_name=_("Campaign"), null=True)
    commission_for_payment_type = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name=_("Commission for payment type"), default=0
    )
    commission_for_products_sold = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name=_("Commission for products sold"), default=0
    )
    commission_for_subscription_frequency = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name=_("Commission for subscription frequency"), default=0
    )
    total_commission_value = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name=_("Total commission value"), default=0
    )
    can_be_commissioned = models.BooleanField(default=True, verbose_name=_("Can be commissioned"))
    # Whether `total_commission_value` was typed in by hand at validation time instead of computed.
    # Without this the only trace of an override is that the stored value no longer matches the sum
    # of the components — which is also what a price change after the fact looks like, so the panel
    # could not tell the two apart and had to stay silent about both.
    commission_overridden = models.BooleanField(default=False, verbose_name=_("Commission overridden"))

    class Meta:
        verbose_name = _("Sales record")
        verbose_name_plural = _("Sales records")
        ordering = ["-date_time"]

    def __str__(self):
        contact_name = (
            self.subscription.contact.get_full_name() if self.subscription and self.subscription.contact else ""
        )
        return f"{self.seller} - {contact_name} - {self.date_time}"

    def show_products(self):
        return ", ".join([p.name for p in self.products.filter(type="S")])

    show_products.short_description = _("Products")

    def show_products_per_line(self):
        # Show an html list of products
        return mark_safe("<br>".join([p.name for p in self.products.all()]))

    def get_contact(self):
        return self.subscription.contact

    get_contact.short_description = _("Contact")

    def set_generic_seller(self):
        # TODO: try to remove this "generic" required data
        try:
            self.seller = Seller.objects.get(name=getattr(settings, "GENERIC_SELLER_NAME", "Generic Seller"))
        except Seller.DoesNotExist:
            pass
        else:
            self.save()

    def add_products(self) -> None:
        product_list = self.subscription.product_summary_list()
        self.products.add(*product_list)

    def max_products_count(self):
        if hasattr(settings, "SELLER_COMMISSION_PRODUCTS_COUNT"):
            products_count = self.products.filter(type="S").count()
            if hasattr(settings, "SPECIAL_PRODUCT_FOR_COMMISSION_SLUG"):
                special_product_slug = settings.SPECIAL_PRODUCT_FOR_COMMISSION_SLUG
                if self.products.filter(slug=special_product_slug).exists():
                    products_count += 1
            max_count = max(settings.SELLER_COMMISSION_PRODUCTS_COUNT.keys())
            if products_count > max_count:
                products_count = max_count
            return products_count
        return self.subscription.subscriptionproduct_set.filter(product__type="S").count()

    def calculate_specific_products_commission(self, return_value=False):
        # For type of products sold. The commissions per product should be saved in the setting
        # SELLER_COMMISSION_PRODUCTS_SLUGS
        if hasattr(settings, "SELLER_COMMISSION_PRODUCTS_SLUGS"):
            # We need to iterate over all the products that have been sold and sum the commissions if they exist
            commission = 0
            for product in self.products.all():
                if product.slug in settings.SELLER_COMMISSION_PRODUCTS_SLUGS:
                    commission += settings.SELLER_COMMISSION_PRODUCTS_SLUGS[product.slug]
            if return_value:
                return commission
            self.commission_for_products_sold = commission
        else:
            if return_value:
                return 0
            self.commission_for_products_sold = 0

    def calculate_products_count_commission(self, return_value=False):
        # For amount of products sold. Doesn't save unless specified
        if hasattr(settings, "SELLER_COMMISSION_PRODUCTS_COUNT"):
            products_count = self.max_products_count()
            commission = settings.SELLER_COMMISSION_PRODUCTS_COUNT.get(products_count, 0)
            if return_value:
                return commission
            self.commission_for_amount_of_products_sold = commission
        else:
            if return_value:
                return 0
            self.commission_for_amount_of_products_sold = 0

    def calculate_payment_type_commission(self, return_value=False):
        # For payment type
        if hasattr(settings, "SELLER_COMMISSION_PAYMENT_METHODS") and self.sale_type == self.SALE_TYPE.FULL:
            payment_type = self.subscription.payment_type
            commission = settings.SELLER_COMMISSION_PAYMENT_METHODS.get(payment_type, 0)
            if return_value:
                return commission
            self.commission_for_payment_type = commission
        else:
            if return_value:
                return 0
            self.commission_for_payment_type = 0

    def calculate_frequency_commission(self, return_value=False):
        # For subscription frequency
        if hasattr(settings, "SELLER_COMMISSION_SUBSCRIPTION_FREQUENCY"):
            frequency = self.subscription.frequency
            commission = settings.SELLER_COMMISSION_SUBSCRIPTION_FREQUENCY.get(frequency, 0)
            if return_value:
                return commission
            self.commission_for_subscription_frequency = commission
        else:
            if return_value:
                return 0
            self.commission_for_subscription_frequency = 0

    def is_free_subscription(self):
        """
        Whether there is no money behind this record: a gift or staff subscription.

        Those still get a sales record — somebody inside the CRM created the subscription and a
        manager has to validate it before the reader is activated — but there is no payment method
        to report and no commission to pay, so both read as N/A and 0, the same way a partial sale
        already does.
        """
        return bool(self.subscription and self.subscription.is_free())

    def set_commissions(self, force=False) -> None:
        if self.is_free_subscription():
            # Nothing to commission, not even when a manager forces the calculation at validation
            # time. Written explicitly (instead of just skipping) so the stored value can never drift
            # away from what the panel shows.
            self.total_commission_value = 0
            self.save()
            return
        if (force or self.sale_type == self.SALE_TYPE.FULL) and self.can_be_commissioned:
            self.calculate_products_count_commission()
            self.calculate_payment_type_commission()
            self.calculate_frequency_commission()
            self.calculate_specific_products_commission()
            self.total_commission_value = (
                self.commission_for_amount_of_products_sold
                + self.commission_for_payment_type
                + self.commission_for_subscription_frequency
                + self.commission_for_products_sold
            )
            self.commission_overridden = False
            self.save()

    def has_special_product(self):
        if hasattr(settings, "SPECIAL_PRODUCT_FOR_COMMISSION_SLUG"):
            special_product_slug = settings.SPECIAL_PRODUCT_FOR_COMMISSION_SLUG
            if self.products.filter(slug=special_product_slug).exists():
                return True
        return False

    def get_payment_type(self):
        if self.sale_type == self.SALE_TYPE.FULL and not self.is_free_subscription():
            return self.subscription.get_payment_type_display()
        else:
            return _("N/A")

    def is_settled(self):
        """
        Whether the commission is no longer a forecast.

        Validating is the moment the sale becomes real, and `set_commissions` writes
        `total_commission_value` right then. From that point on the stored value is what the seller
        gets paid, and recomputing the components can legitimately give something else: a manager
        may have overridden the amount, forced a partial sale to commission, or the price of a
        product may have changed since.
        """
        return bool(self.subscription and self.subscription.validated)

    def get_commission_value(self):
        """
        The commission figure to show anywhere in the UI: the settled amount once the sale is
        validated, the forecast before that.
        """
        if self.is_settled():
            return self.total_commission_value
        return self.calculate_total_commission()

    def get_commission_note(self):
        """
        Why the commission is the figure it is, when the figure alone does not say it.

        Returns None when the breakdown speaks for itself. Everything reported here is something the
        record actually knows: a stored flag or a rule, never a guess made by comparing numbers.
        """
        if self.is_free_subscription():
            return _("A free subscription pays no commission.")
        if not self.can_be_commissioned:
            return _("Marked as not commissionable: it does not enter the seller's liquidation.")
        if not self.is_settled():
            if self.sale_type != self.SALE_TYPE.FULL:
                return _(
                    "A partial sale pays no commission unless whoever validates it decides otherwise."
                )
            return None
        if self.commission_overridden:
            return _("Amount entered by hand at validation time: it does not come from the breakdown.")
        if Decimal(str(self.sum_commission_components())) != self.total_commission_value:
            # Compared against the components on screen, not against `calculate_total_commission()`:
            # that one applies the "only full sales commission" rule and returns 0 for a partial
            # sale, which would flag every commissioned partial sale as unexplained while its
            # breakdown adds up perfectly.
            return _(
                "Settled at validation time. The components below are today's and no longer add up "
                "to it: prices or commission rules changed since."
            )
        return None

    def get_commission_breakdown(self):
        """
        What the commission is made of, as a readable line, with no total attached.

        The total is deliberately left out: once a sale is validated the components can legitimately
        stop adding up to what is paid — a manager may have overridden the amount, or a price may
        have changed since — so whoever shows this is expected to show `get_commission_value()`
        alongside it rather than glue an "=" between the two.
        """
        if self.is_free_subscription():
            # Showing the breakdown here would read as "0 (None) + 150 (2 products) + ...": each
            # component computed on its own, none of them applicable. Say why instead.
            return _("Free subscription: no commission")
        payment_type_commission = (
            f"{self.calculate_payment_type_commission(return_value=True)} "
            f"({self.subscription.get_payment_type_display()})"
        )
        products_count_commission = (
            f"{self.calculate_products_count_commission(return_value=True)} "
            f"({self.max_products_count()} {_('products')})"
        )
        frequency_commission = (
            f"{self.calculate_frequency_commission(return_value=True)} " f"({self.subscription.frequency})"
        )
        specific_products_commission = (
            f"{self.calculate_specific_products_commission(return_value=True)} " f"({_('specific products')})"
        )
        try:
            return (
                f"{payment_type_commission} + {products_count_commission} + "
                f"{frequency_commission} + {specific_products_commission}"
            )
        except Exception as e:
            return f"Error: {e}"

    def calculate_commission(self):
        """
        Breakdown and total in a single line, kept for callers outside the panel: the validation
        screen shows the two apart so it can give the total its own weight.
        """
        if self.is_free_subscription():
            return _("Free subscription: no commission")
        # Show all commission components in separate lines with labels
        breakdown = self.get_commission_breakdown()
        # Error catching
        try:
            if not self.is_settled():
                return f"{breakdown} = {self.calculate_total_commission()}"
            # The sale is settled. Leading with the forecast here is how a validated partial sale
            # ends up reading "... + 105 (specific products) = 0" while the list and the seller's
            # liquidation both say 105: the components are recomputed as if nothing had been
            # decided yet. Lead with what was actually paid, and only spell the components out
            # separately when they no longer add up to it.
            settled = self.total_commission_value
            if Decimal(str(self.sum_commission_components())) == settled:
                return f"{breakdown} = {settled}"
            return _("%(settled)s (settled) — components today: %(breakdown)s") % {
                "settled": settled,
                "breakdown": breakdown,
            }
        except Exception as e:
            return f"Error: {e}"

    def sum_commission_components(self):
        """
        What the components shown in the breakdown add up to, with no rule applied on top.

        Different from `calculate_total_commission()`, which answers "what would be paid if this
        were validated right now" and therefore returns 0 for anything that is not a full sale. To
        ask whether a breakdown explains a settled figure, this is the sum to compare against: the
        one the reader can do by hand from what is on screen.
        """
        return (
            self.calculate_payment_type_commission(return_value=True)
            + self.calculate_products_count_commission(return_value=True)
            + self.calculate_frequency_commission(return_value=True)
            + self.calculate_specific_products_commission(return_value=True)
        )

    def calculate_total_commission(self):
        if self.sale_type == self.SALE_TYPE.FULL and not self.is_free_subscription():
            return self.sum_commission_components()
        return 0


class SellerConsoleAction(models.Model):
    """
    Model to store which actions the seller has done in the console. It is stored in the activity.
    """

    class ACTION_TYPES(models.TextChoices):
        SUCCESS = "S", _("Success")
        DECLINED = "D", _("Declined")
        PENDING = "P", _("Pending")
        NO_CONTACT = "N", _("No contact")
        SCHEDULED = "C", _("Scheduled")
        CALL_LATER = "L", _("Call later")
        NOT_FOUND = "F", _("Not found")

    slug = models.SlugField(max_length=100, primary_key=True)
    name = models.CharField(max_length=100, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    action_type = models.CharField(max_length=1, choices=ACTION_TYPES.choices, blank=True, null=True)
    campaign_status = models.PositiveSmallIntegerField(
        choices=CAMPAIGN_STATUS.choices,
        null=True,
        blank=True,
        help_text=_("Campaign status to set when this action is performed"),
    )
    campaign_resolution = models.CharField(
        max_length=2,
        choices=CAMPAIGN_RESOLUTION_CHOICES,
        null=True,
        blank=True,
        help_text=_("Campaign resolution to set when this action is performed"),
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("Seller Console Action")
        verbose_name_plural = _("Seller Console Actions")
        ordering = ("name",)


class AbsenceReason(models.Model):
    name = models.CharField(max_length=100, verbose_name=_("Name"))
    description = models.TextField(blank=True, verbose_name=_("Description"))
    justified = models.BooleanField(verbose_name=_("Justified"))
    active = models.BooleanField(default=True, verbose_name=_("Active"))

    def __str__(self):
        label = _("Justified") if self.justified else _("Unjustified")
        return f"{self.name} ({label})"

    class Meta:
        verbose_name = _("absence reason")
        verbose_name_plural = _("absence reasons")
        ordering = ["name"]


ATTENDANCE_STATUS_PRESENT = "P"
ATTENDANCE_STATUS_ABSENT = "A"
ATTENDANCE_STATUS_CHOICES = [
    (ATTENDANCE_STATUS_PRESENT, _("Present")),
    (ATTENDANCE_STATUS_ABSENT, _("Absent")),
]


class AttendanceRecord(models.Model):
    date = models.DateField(unique=True, verbose_name=_("Date"))

    def __str__(self):
        return str(self.date)

    class Meta:
        verbose_name = _("attendance record")
        verbose_name_plural = _("attendance records")
        ordering = ["-date"]


class SellerAttendance(models.Model):
    record = models.ForeignKey(AttendanceRecord, on_delete=models.CASCADE, related_name="attendances")
    seller = models.ForeignKey(Seller, on_delete=models.CASCADE, verbose_name=_("Seller"))
    status = models.CharField(max_length=1, choices=ATTENDANCE_STATUS_CHOICES, verbose_name=_("Status"))
    absence_reason = models.ForeignKey(
        AbsenceReason,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        verbose_name=_("Absence reason"),
    )
    shift_start = models.TimeField(verbose_name=_("Shift start"))
    shift_end = models.TimeField(verbose_name=_("Shift end"))

    class Meta:
        unique_together = [("record", "seller")]
        verbose_name = _("seller attendance")
        verbose_name_plural = _("seller attendances")
