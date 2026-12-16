from datetime import date, timedelta, datetime
import csv

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import permission_required
from django.shortcuts import get_object_or_404, render
from django.http import Http404, HttpResponseRedirect, HttpResponse
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage
from django.utils import timezone

from core.models import Contact, Activity, SubscriptionProduct, Address
from support.models import ScheduledTask
from support.forms import NewPauseScheduledTaskForm, NewAddressChangeScheduledTaskForm, PartialPauseTaskForm
from support.filters import ScheduledTaskFilter
from support.services.pauses import (
    PAUSE_STARTS,
    PauseError,
    cancel_pause,
    change_pause_end,
    get_pause,
    preview_cancel,
)


def execute_due(*tasks):
    """
    Runs now, in order, the tasks whose date is today or earlier, so a task for today does not wait for the nightly
    run (CRM-61). Returns True if it ran any.
    """
    due = [task for task in tasks if task.execution_date <= date.today()]
    for task in due:
        task.execute()
    return bool(due)


@staff_member_required
def new_scheduled_task_total_pause(request, contact_id):
    contact = get_object_or_404(Contact, pk=contact_id)
    if request.POST:
        form = NewPauseScheduledTaskForm(request.POST)
        if form.is_valid():
            date1 = form.cleaned_data.get("date_1")
            date2 = form.cleaned_data.get("date_2")
            days = (date2 - date1).days
            subscription = form.cleaned_data.get("subscription")
            subscription.next_billing = subscription.next_billing + timedelta(days)
            subscription.save()
            start_task = ScheduledTask.objects.create(
                contact=contact,
                subscription=subscription,
                execution_date=date1,
                category="PD",  # Deactivation
            )
            end_task = ScheduledTask.objects.create(
                contact=contact,
                subscription=subscription,
                execution_date=date2,
                category="PA",  # Activation
                ends=start_task,
            )
            Activity.objects.create(
                datetime=datetime.now(),
                contact=contact,
                notes=_("Scheduled task for pause"),
                activity_type=form.cleaned_data["activity_type"],
                status="C",  # completed
                direction="I",
            )
            if execute_due(start_task, end_task):
                messages.success(request, _("The pause starts today: it was applied when saving."))
            return HttpResponseRedirect(reverse("contact_detail", args=[contact.id]))
    else:
        form = NewPauseScheduledTaskForm(
            initial={
                "activity_type": "C",
                "date_1": timezone.now().date().strftime("%Y-%m-%d"),
                "date_2": (timezone.now().date() + timedelta(days=1)).strftime("%Y-%m-%d"),
            }
        )
    form.fields["subscription"].queryset = contact.subscriptions.filter(active=True)
    breadcrumbs = [
        {"label": _("Contact list"), "url": reverse("contact_list")},
        {
            "label": contact.get_full_name(),
            "url": reverse("contact_detail", args=[contact.id]),
        },
        {"label": _("New total pause"), "url": ""},
    ]
    return render(
        request,
        "new_scheduled_task_total_pause.html",
        {
            "contact": contact,
            "form": form,
            "breadcrumbs": breadcrumbs,
        },
    )


@staff_member_required
def new_scheduled_task_address_change(request, contact_id):
    contact = get_object_or_404(Contact, pk=contact_id)
    if request.POST:
        form = NewAddressChangeScheduledTaskForm(request.POST)
        if form.is_valid():
            if form.cleaned_data.get("new_address"):
                # Typing an address the contact already has must not load it twice
                address, created = Address.find_same_or_create(
                    contact,
                    form.cleaned_data.get("new_address_1"),
                    form.cleaned_data.get("new_address_2"),
                    form.cleaned_data.get("new_address_city"),
                    form.cleaned_data.get("new_address_state"),
                    notes=form.cleaned_data.get("new_address_notes"),
                )
                if not created:
                    messages.info(request, _("The contact already had this address: that one was used."))
            else:
                address = form.cleaned_data.get("contact_address")
            date1 = form.cleaned_data.get("date_1")
            scheduled_task = ScheduledTask.objects.create(
                contact=contact,
                execution_date=date1,
                category="AC",
                address=address,
                special_instructions=form.cleaned_data.get("new_special_instructions"),
                label_message=form.cleaned_data.get("new_label_message"),
            )
            Activity.objects.create(
                datetime=datetime.now(),
                contact=contact,
                notes=_("Scheduled task for address change"),
                activity_type=form.cleaned_data["activity_type"],
                status="C",  # completed
                direction="I",
            )
            for key, value in list(request.POST.items()):
                if key.startswith("sp"):
                    subscription_product_id = key[2:]
                    subscription_product = SubscriptionProduct.objects.get(pk=subscription_product_id)
                    scheduled_task.subscription_products.add(subscription_product)
            if execute_due(scheduled_task):
                messages.success(request, _("The address change is for today: it was applied when saving."))
            return HttpResponseRedirect(reverse("contact_detail", args=[contact.id]))
    else:
        form = NewAddressChangeScheduledTaskForm(
            initial={
                "new_address_type": "physical",
                "activity_type": "C",
                "date_1": timezone.now().date().strftime("%Y-%m-%d"),
            }
        )
    form.fields["contact_address"].queryset = contact.addresses.all()
    breadcrumbs = [
        {"label": _("Contact list"), "url": reverse("contact_list")},
        {
            "label": contact.get_full_name(),
            "url": reverse("contact_detail", args=[contact.id]),
        },
        {"label": _("New address change"), "url": ""},
    ]
    return render(
        request,
        "new_scheduled_task_address_change.html",
        {
            "contact": contact,
            "form": form,
            "subscriptions": contact.subscriptions.filter(active=True),
            "breadcrumbs": breadcrumbs,
        },
    )


@staff_member_required
def new_scheduled_task_partial_pause(request, contact_id):
    contact = get_object_or_404(Contact, pk=contact_id)
    if request.POST:
        form = PartialPauseTaskForm(request.POST)
        if form.is_valid():
            date1 = form.cleaned_data.get("date_1")
            date2 = form.cleaned_data.get("date_2")
            start_task = ScheduledTask.objects.create(
                contact=contact,
                execution_date=date1,
                category="PS",  # Deactivation
            )
            end_task = ScheduledTask.objects.create(
                contact=contact,
                execution_date=date2,
                category="PE",  # Activation
                ends=start_task,
            )
            for key, value in list(request.POST.items()):
                if key.startswith("sp"):
                    subscription_product_id = key[2:]
                    subscription_product = SubscriptionProduct.objects.get(pk=subscription_product_id)
                    start_task.subscription_products.add(subscription_product)
                    end_task.subscription_products.add(subscription_product)
            Activity.objects.create(
                datetime=datetime.now(),
                contact=contact,
                notes=_("Scheduled task for pause"),
                activity_type=form.cleaned_data["activity_type"],
                status="C",  # completed
                direction="I",
            )
            if execute_due(start_task, end_task):
                messages.success(request, _("The pause starts today: it was applied when saving."))
            return HttpResponseRedirect(reverse("contact_detail", args=[contact.id]))
    else:
        form = PartialPauseTaskForm(
            initial={
                "activity_type": "C",
                "date_1": timezone.now().date().strftime("%Y-%m-%d"),
                "date_2": (timezone.now().date() + timedelta(days=1)).strftime("%Y-%m-%d"),
            }
        )
    breadcrumbs = [
        {"label": _("Contact list"), "url": reverse("contact_list")},
        {
            "label": contact.get_full_name(),
            "url": reverse("contact_detail", args=[contact.id]),
        },
        {"label": _("New partial pause"), "url": ""},
    ]
    return render(
        request,
        "new_scheduled_task_partial_pause.html",
        {
            "contact": contact,
            "form": form,
            "subscriptions": contact.subscriptions.filter(active=True),
            "breadcrumbs": breadcrumbs,
        },
    )


@staff_member_required
def scheduled_task_filter(request):
    """
    Shows a very basic list of Scheduled Tasks.
    """
    st_queryset = ScheduledTask.objects.all().order_by("-creation_date", "-execution_date", "-id")
    st_filter = ScheduledTaskFilter(request.GET, queryset=st_queryset)
    page_number = request.GET.get("p")
    paginator = Paginator(st_filter.qs, 100)
    if request.GET.get("export"):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="scheduled_tasks_export.csv"'
        writer = csv.writer(response)
        header = [
            _("Contact ID"),
            _("Contact name"),
            _("Category"),
            _("Creation date"),
            _("Execution date"),
            _("Completed"),
        ]
        writer.writerow(header)
        for st in st_filter.qs.all():
            writer.writerow(
                [
                    st.contact.id,
                    st.contact.get_full_name(),
                    st.get_category_display(),
                    st.creation_date,
                    st.execution_date,
                    st.completed,
                ]
            )
        return response
    try:
        page = paginator.page(page_number)
    except PageNotAnInteger:
        # If page is not an integer, deliver first page.
        page = paginator.page(1)
    except EmptyPage:
        # If page is out of range (e.g. 9999), deliver last page of results.
        page = paginator.page(paginator.num_pages)
    return render(
        request,
        "scheduled_task_filter.html",
        {"page": page, "paginator": paginator, "st_filter": st_filter, "count": st_filter.qs.count()},
    )


@staff_member_required
@permission_required("support.change_scheduledtask", raise_exception=True)
def edit_pause(request, start_id):
    """
    Cancels a pause that has not started, or ends it earlier (CRM-20). A total pause gives back to the next billing the
    days it no longer lasts.
    """
    start = get_object_or_404(ScheduledTask.objects.select_related("contact", "subscription"), pk=start_id)
    if start.category not in PAUSE_STARTS:
        raise Http404
    contact = start.contact
    contact_url = reverse("contact_detail", args=[contact.id])
    try:
        pause = get_pause(start)
    except PauseError as error:
        messages.error(request, str(error))
        return HttpResponseRedirect(contact_url)

    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "cancel":
                change = cancel_pause(pause, user=request.user)
                messages.success(request, _("The pause was cancelled."))
            elif action == "change_end":
                new_end = _parse_date(request.POST.get("new_end"))
                change = change_pause_end(pause, new_end, user=request.user)
                messages.success(
                    request, _("The pause now ends on {date}.").format(date=new_end.strftime("%d/%m/%Y"))
                )
            else:
                raise PauseError(_("Unknown action."))
        except PauseError as error:
            messages.error(request, str(error))
            return HttpResponseRedirect(reverse("edit_pause", args=[start.id]))
        if change.moved_billing:
            messages.info(
                request,
                _("Next billing moved from {before} to {after}.").format(
                    before=change.next_billing_before.strftime("%d/%m/%Y"),
                    after=change.next_billing_after.strftime("%d/%m/%Y"),
                ),
            )
        return HttpResponseRedirect(contact_url + "#tasks")

    today = date.today()
    min_end = max(today, start.execution_date + timedelta(days=1))
    breadcrumbs = [
        {"label": _("Contact list"), "url": reverse("contact_list")},
        {"label": contact.get_full_name(), "url": contact_url},
        {"label": _("Change pause"), "url": ""},
    ]
    return render(
        request,
        "edit_pause.html",
        {
            "contact": contact,
            "pause": pause,
            "cancel_preview": preview_cancel(pause) if pause.can_cancel else None,
            "min_end": min_end,
            "max_end": pause.end.execution_date - timedelta(days=1),
            "can_end_earlier": min_end < pause.end.execution_date,
            "today": today,
            "breadcrumbs": breadcrumbs,
        },
    )


def _parse_date(value):
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        raise PauseError(_("Choose a valid date."))
