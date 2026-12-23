import csv

from django.contrib import messages
from django.contrib.admin.models import DELETION, LogEntry
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views.generic import FormView, TemplateView

from core.choices import SALE_RESOLUTIONS
from core.mixins import BreadcrumbsMixin
from core.models import ContactCampaignStatus
from core.utils import read_uploaded_csv
from support.choices import BULK_DELETE_CAMPAIGN_STATUS_SCOPE as SCOPE
from support.forms import AddContactsToCampaignForm, BulkDeleteCampaignStatusConfirmForm, BulkDeleteCampaignStatusForm
from support.services.campaign_contacts import add_contacts_to_campaign, show_result
from support.services.campaign_statuses import NOT_WORKED_Q, open_campaign_activities


SUCCESSFUL_Q = Q(campaign_resolution__in=SALE_RESOLUTIONS)


def campaign_statuses_in_scope(statuses, scope):
    """Narrows a ContactCampaignStatus queryset to the ones the bulk delete removes with this scope."""
    if scope == SCOPE.NOT_WORKED:
        return statuses.filter(NOT_WORKED_Q)
    if scope == SCOPE.NOT_SUCCESSFUL:
        return statuses.exclude(SUCCESSFUL_Q)
    return statuses


class CampaignManagementMenuView(UserPassesTestMixin, TemplateView):
    template_name = "campaign_management_menu.html"

    def test_func(self):
        user = self.request.user
        return user.is_superuser or user.groups.filter(name__in=["Managers", "Admins"]).exists()


campaign_management_menu = login_required(CampaignManagementMenuView.as_view())


class AddContactsToCampaignView(BreadcrumbsMixin, UserPassesTestMixin, FormView):
    """
    Adds the contacts of a CSV of contact IDs to a campaign, and tags them in the same step (CRM-122).

    Access: the same as the campaign management menu, where its link is.
    """

    template_name = "campaign_management/add_contacts_to_campaign.html"
    form_class = AddContactsToCampaignForm
    success_url = reverse_lazy("add_contacts_to_campaign")

    def test_func(self):
        user = self.request.user
        return user.is_superuser or user.groups.filter(name__in=["Managers", "Admins"]).exists()

    def breadcrumbs(self):
        return [
            {"url": reverse("home"), "label": _("Home")},
            {"url": reverse("campaign_management"), "label": _("Campaign Management")},
            {"url": reverse("add_contacts_to_campaign"), "label": _("Assign contacts with a CSV")},
        ]

    def form_valid(self, form):
        campaign = form.cleaned_data["campaign"]
        result = add_contacts_to_campaign(
            form.contact_ids,
            campaign,
            tag_name=form.cleaned_data["tag"],
            ignore_in_active_campaign=form.cleaned_data["ignore_in_active_campaign"],
            ignore_debtors=form.cleaned_data["ignore_debtors"],
        )
        show_result(self.request, result, campaign)
        if form.unreadable_rows:
            messages.warning(
                self.request, _("Rows without a valid contact ID, skipped: %(count)d") % {"count": form.unreadable_rows}
            )
        return super().form_valid(form)


class BulkDeleteCampaignStatusView(BreadcrumbsMixin, UserPassesTestMixin, FormView):
    """
    View for bulk deleting ContactCampaignStatus records, in two steps.

    The first step uploads a CSV file with contact IDs, a campaign and a scope, and shows a summary of what would be
    deleted and what would be skipped. Nothing is deleted until the second step confirms it. By default only the
    contacts not worked yet in the campaign are removed: the worked ones, and above all the successful ones, carry the
    campaign's results.

    Access: superusers and the 'Admins' group.
    """

    template_name = "campaign_management/bulk_delete_campaign_status.html"
    confirm_template_name = "campaign_management/bulk_delete_campaign_status_confirm.html"
    form_class = BulkDeleteCampaignStatusForm
    success_url = reverse_lazy("bulk_delete_campaign_status")

    def test_func(self):
        user = self.request.user
        return user.is_superuser or user.groups.filter(name="Admins").exists()

    def breadcrumbs(self):
        return [
            {"url": reverse("home"), "label": _("Home")},
            {"url": reverse("campaign_management"), "label": _("Campaign Management")},
            {
                "label": _("Bulk Delete Campaign Status"),
                "url": reverse("bulk_delete_campaign_status"),
            },
        ]

    def get(self, request, *args, **kwargs):
        """Handle GET requests, including CSV template download."""
        if request.GET.get("download_template"):
            return self.download_template()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if "confirm" in request.POST:
            return self.confirm()
        return super().post(request, *args, **kwargs)

    def download_template(self):
        """Generate and return a CSV template file."""
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="bulk_delete_campaign_status_template.csv"'

        writer = csv.writer(response)
        writer.writerow(["contact_id"])
        writer.writerow(["123"])
        writer.writerow(["456"])
        writer.writerow(["789"])

        return response

    def read_contact_ids(self, csv_file):
        """The contact IDs of the CSV, without repeating any, or None (after warning) if a row has no contact ID."""
        contact_ids = []
        csv_reader, _delimiter = read_uploaded_csv(csv_file)

        # Try to find the contact_id column (case-insensitive)
        for row in csv_reader:
            # Look for common column names
            contact_id = None
            for key in row.keys():
                if key.lower().strip() in [
                    "contact_id",
                    "id",
                    "contact id",
                    "contactid",
                ]:
                    try:
                        contact_id = int(row[key].strip())
                        contact_ids.append(contact_id)
                        break
                    except (ValueError, AttributeError):
                        continue

            if contact_id is None:
                messages.warning(
                    self.request,
                    _(
                        "Could not find contact_id column in CSV. Expected column names: "
                        "'contact_id', 'id', 'contact id', or 'contactid'"
                    ),
                )
                return None

        return list(dict.fromkeys(contact_ids))

    def form_valid(self, form):
        """First step: read the CSV and show what would be deleted, without deleting anything."""
        campaign = form.cleaned_data["campaign"]
        scope = form.cleaned_data["scope"]

        contact_ids = self.read_contact_ids(form.cleaned_data["csv_file"])
        if contact_ids is None:
            return redirect(self.success_url)
        if not contact_ids:
            messages.warning(self.request, _("No valid contact IDs found in the CSV file."))
            return redirect(self.success_url)

        statuses = ContactCampaignStatus.objects.filter(contact_id__in=contact_ids, campaign=campaign)
        counts = statuses.aggregate(
            found=Count("id"), not_worked=Count("id", filter=NOT_WORKED_Q), successful=Count("id", filter=SUCCESSFUL_Q)
        )
        groups = [
            {"label": _("Not worked yet"), "count": counts["not_worked"], "deleted": True},
            {
                "label": _("Already worked, not successful"),
                "count": counts["found"] - counts["not_worked"] - counts["successful"],
                "deleted": scope != SCOPE.NOT_WORKED,
            },
            {"label": _("Successful (sale)"), "count": counts["successful"], "deleted": scope == SCOPE.ALL},
        ]
        to_delete = sum(group["count"] for group in groups if group["deleted"])
        deleted_contact_ids = campaign_statuses_in_scope(statuses, scope).values("contact_id")

        confirm_form = BulkDeleteCampaignStatusConfirmForm(
            initial={"campaign": campaign.pk, "scope": scope, "contact_ids": ",".join(map(str, contact_ids))}
        )
        context = self.get_context_data(
            form=form,
            confirm_form=confirm_form,
            campaign=campaign,
            scope_label=SCOPE(scope).label,
            groups=groups,
            total=len(contact_ids),
            not_in_campaign=len(contact_ids) - counts["found"],
            to_delete=to_delete,
            skipped=counts["found"] - to_delete,
            activities_to_delete=open_campaign_activities(deleted_contact_ids, campaign).count(),
        )
        return TemplateResponse(self.request, self.confirm_template_name, context)

    def confirm(self):
        """Second step: delete the statuses the summary showed, along with their open activities."""
        form = BulkDeleteCampaignStatusConfirmForm(self.request.POST)
        if not form.is_valid():
            messages.error(self.request, _("The confirmation was not valid. Please upload the CSV file again."))
            return redirect(self.success_url)
        campaign = form.cleaned_data["campaign"]
        contact_ids = form.cleaned_data["contact_ids"]
        statuses = ContactCampaignStatus.objects.filter(contact_id__in=contact_ids, campaign=campaign)

        # Delete the ContactCampaignStatus records in scope, along with the activities that are still open for the
        # same contacts on the same campaign. Activities point directly to the campaign, so leaving them behind keeps
        # the contact in the seller console queue for a campaign they are no longer part of. The skipped contacts
        # stay in the campaign, so their activities stay too. The rows are locked so that a contact a seller works
        # in the meantime is not deleted under a scope that would have skipped it.
        with transaction.atomic():
            found = statuses.count()
            ccs_to_delete = list(
                campaign_statuses_in_scope(statuses, form.cleaned_data["scope"])
                .select_related("contact")
                .select_for_update(of=("self",))
            )
            deleted_contact_ids = [ccs.contact_id for ccs in ccs_to_delete]
            deleted_activities, _unused = open_campaign_activities(deleted_contact_ids, campaign).delete()
            deleted_count, _unused = ContactCampaignStatus.objects.filter(
                pk__in=[ccs.pk for ccs in ccs_to_delete]
            ).delete()

        # Log each deletion via Django admin LogEntry (persisted in DB, visible in admin)
        ccs_content_type = ContentType.objects.get_for_model(ContactCampaignStatus)
        for ccs in ccs_to_delete:
            LogEntry.objects.log_action(
                user_id=self.request.user.pk,
                content_type_id=ccs_content_type.pk,
                object_id=ccs.pk,
                object_repr=str(ccs.contact),
                action_flag=DELETION,
                change_message=_(
                    "Bulk delete via CSV by {user} — campaign: {campaign} (ID {campaign_id}), "
                    "contact ID: {contact_id}"
                ).format(
                    user=self.request.user.username,
                    campaign=campaign.name,
                    campaign_id=campaign.pk,
                    contact_id=ccs.contact_id,
                ),
            )

        # Show success message
        messages.success(
            self.request,
            _(
                "Successfully deleted {count} ContactCampaignStatus record(s) and {activities} open "
                "activity(ies) for campaign '{campaign}' with {total} contact ID(s) from CSV."
            ).format(
                count=deleted_count,
                activities=deleted_activities,
                campaign=campaign.name,
                total=len(contact_ids),
            ),
        )
        skipped = found - deleted_count
        if skipped:
            messages.info(
                self.request,
                _("{skipped} contact(s) already worked in the campaign were skipped and remain in it.").format(
                    skipped=skipped
                ),
            )

        return redirect(self.success_url)

    def form_invalid(self, form):
        """Handle invalid form submission."""
        messages.error(self.request, _("Please correct the errors below."))
        return super().form_invalid(form)


bulk_delete_campaign_status = BulkDeleteCampaignStatusView.as_view()
