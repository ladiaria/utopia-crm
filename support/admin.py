# coding=utf-8


import json

from django.contrib import admin, messages
from django.contrib.admin.models import LogEntry
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _, ngettext

from simple_history.admin import SimpleHistoryAdmin

from .forms import IssueStatusAdminForm, IssueSubcategoryAdminForm, SellerForm
from .models import (
    ScheduledTask,
    ScheduledTaskProduct,
    Issue,
    Seller,
    IssueStatus,
    IssueSubcategory,
    SalesRecord,
    SellerConsoleAction,
    IssueResolution,
    Shift,
    AbsenceReason,
    AttendanceRecord,
    SellerAttendance,
)
from .services.pauses import is_paired_pause_half


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ["name", "start_time", "end_time"]
    ordering = ["start_time"]


@admin.register(Seller)
class SellerAdmin(admin.ModelAdmin):
    list_display = ["name", "internal", "call_center", "shift", "user"]
    ordering = ["-internal", "name"]
    list_filter = ["internal", "call_center", "shift"]
    search_fields = ["name", "user__username"]
    raw_id_fields = ["user"]
    form = SellerForm

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.internal:
            fields.append("internal")
        return fields

    def get_fieldsets(self, request, obj=None):
        fields = self.get_fields(request, obj)
        description = None
        if obj is not None and obj.internal:
            offboard_url = reverse("release_seller_contacts", args=[obj.pk])
            link = format_html('<a href="{}">{}</a>', offboard_url, _("Offboard seller"))
            description = format_html(
                _(
                    "Active internal sellers cannot be deactivated here. To offboard this seller and release "
                    "their open contacts and pending agendas, use the {link} screen."
                ),
                link=link,
            )
        return [(None, {"fields": fields, "description": description})]


@admin.register(Issue)
class IssueAdmin(SimpleHistoryAdmin):
    date_hierarchy = "date"
    list_display = ["id", "date", "contact", "status", "category", "sub_category", "distributor", "distributor_role"]
    list_editable = ["distributor_role"]
    list_select_related = ["contact", "status", "sub_category", "distributor"]
    raw_id_fields = [
        "contact",
        "subscription",
        "manager",
        "assigned_to",
        "product",
        "subscription_product",
        "address",
        "distributor",
    ]
    exclude = ["subcategory"]
    list_filter = ["category", "subcategory", "status", "distributor_role"]


class ScheduledTaskProductInline(admin.TabularInline):
    """The products of the task and, for address changes, the route each one gets when it runs."""

    model = ScheduledTaskProduct
    extra = 0
    raw_id_fields = ["subscriptionproduct", "route"]


@admin.register(ScheduledTask)
class ScheduledTaskAdmin(SimpleHistoryAdmin):
    list_display = ["contact", "execution_date", "category", "completed"]
    ordering = ["-execution_date"]
    raw_id_fields = ["address", "ends", "contact", "subscription", "issue"]
    inlines = [ScheduledTaskProductInline]

    # Half of a pause that has its other half is not deleted here: the other half would be left loose and the next
    # billing moved. The pause is cancelled from the contact detail (CRM-20). A loose half can be deleted.
    def has_delete_permission(self, request, obj=None):
        if obj is not None and is_paired_pause_half(obj):
            return False
        return super().has_delete_permission(request, obj)

    def get_deleted_objects(self, objs, request):
        deleted_objects, model_count, perms_needed, protected = super().get_deleted_objects(objs, request)
        if any(is_paired_pause_half(obj) for obj in objs):
            perms_needed = set(perms_needed) | {_("half of a pause (cancel the pause from the contact detail)")}
        return deleted_objects, model_count, perms_needed, protected


@admin.register(IssueStatus)
class IssueStatusAdmin(admin.ModelAdmin):
    form = IssueStatusAdminForm
    # is_terminal is not list_editable on purpose: the changelist would skip the form's checks and confirmation.
    list_editable = ["category"]
    list_display = ["name", "slug", "category", "is_terminal"]
    list_filter = ["is_terminal", "category"]
    readonly_fields = ["slug"]

    def can_change_terminal(self, request):
        return request.user.has_perm("support.change_issuestatus_terminal")

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if not self.can_change_terminal(request):
            fields.append("is_terminal")
        return fields

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        if obj is None or not self.can_change_terminal(request):
            fields = [field for field in fields if field != "confirm_terminal_change"]
        return fields

    def construct_change_message(self, request, form, formsets, add=False):
        message = super().construct_change_message(request, form, formsets, add)
        if add or not form.affected_issues_count:
            return message
        # The LogEntry already records who changed is_terminal and when; this adds how many issues it closed.
        text = LogEntry(change_message=json.dumps(message)).get_change_message()
        extra = ngettext("Closed %(count)d issue.", "Closed %(count)d issues.", form.affected_issues_count)
        return f"{text} {extra % {'count': form.affected_issues_count}}"

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and "is_terminal" in form.changed_data and obj.is_terminal:
            count = obj.close_issues(user=request.user)
            if count:
                msg = ngettext("%(count)d issue was closed.", "%(count)d issues were closed.", count)
                self.message_user(request, msg % {"count": count}, messages.WARNING)


@admin.register(IssueSubcategory)
class IssueSubcategoryAdmin(admin.ModelAdmin):
    form = IssueSubcategoryAdminForm
    list_editable = ["category"]
    list_display = ["name", "slug", "category"]
    readonly_fields = ["slug"]


@admin.register(IssueResolution)
class IssueResolutionAdmin(admin.ModelAdmin):
    list_editable = ["subcategory"]
    list_display = ["name", "slug", "subcategory"]


@admin.register(SalesRecord)
class SalesRecordAdmin(admin.ModelAdmin):
    list_display = [
        "date_time",
        "seller",
        "get_contact",
        "sale_type",
        "price",
        "total_commission_value",
        "can_be_commissioned",
        "campaign",
        "show_products",
    ]
    list_filter = ["sale_type", "can_be_commissioned", "seller", "campaign"]
    raw_id_fields = ["subscription"]
    search_fields = ["subscription__contact__name", "subscription__contact__id", "seller__name"]
    date_hierarchy = "date_time"
    ordering = ["-date_time"]
    list_per_page = 50
    list_max_show_all = 200
    readonly_fields = ["date_time", "products", "price", "seller", "subscription", "show_products_per_line"]
    fieldsets = [
        (None, {"fields": ["seller", "subscription", "date_time", "campaign", "sale_type"]}),
        (_("Products & price"), {"fields": ["show_products_per_line", "price"]}),
        (
            _("Commissions"),
            {
                "fields": [
                    "can_be_commissioned",
                    "commission_for_payment_type",
                    "commission_for_products_sold",
                    "commission_for_subscription_frequency",
                    "total_commission_value",
                ]
            },
        ),
    ]
    save_on_top = True


@admin.register(SellerConsoleAction)
class SellerConsoleActionAdmin(admin.ModelAdmin):
    list_display = ["slug", "name", "action_type", "campaign_status", "campaign_resolution"]
    list_display_links = ["slug"]
    list_editable = ["name", "action_type", "campaign_status", "campaign_resolution"]


@admin.register(AbsenceReason)
class AbsenceReasonAdmin(admin.ModelAdmin):
    list_display = ["name", "justified", "active"]
    list_filter = ["justified", "active"]
    search_fields = ["name"]


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ["date"]
    date_hierarchy = "date"


@admin.register(SellerAttendance)
class SellerAttendanceAdmin(admin.ModelAdmin):
    list_display = ["record", "seller", "status", "absence_reason", "shift_start", "shift_end"]
    list_filter = ["status", "seller"]
    raw_id_fields = ["seller"]
