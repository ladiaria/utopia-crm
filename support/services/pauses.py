"""
Cancel a pause or end it earlier (CRM-20).

A pause is two scheduled tasks: the start (PD total, PS partial) and the end (PA, PE), which points to the start through
`ScheduledTask.ends`. When a total pause is loaded, the subscription's next billing moves forward by the days of the
pause (`new_scheduled_task_total_pause`); a partial pause does not touch billing. So cancelling or shortening a total
pause gives those days back, and a partial one only changes its tasks.

A loose half (a start without an end or an end without a start) is not handled here: how much it moved the billing is
not known.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

from django.db import transaction
from django.utils.translation import gettext as _

from core.models import Activity
from support.models import ScheduledTask

PAUSE_STARTS = ("PD", "PS")
PAUSE_ENDS = ("PA", "PE")


class PauseError(Exception):
    """The pause cannot be changed that way. The message is shown to whoever tried."""


@dataclass
class Pause:
    start: ScheduledTask
    end: ScheduledTask

    @property
    def is_total(self) -> bool:
        return self.start.category == "PD"

    @property
    def subscription(self):
        """The paused subscription: the task's for a total pause, the products' for a partial one."""
        if self.start.subscription_id:
            return self.start.subscription
        row = self.start.product_rows.select_related("subscriptionproduct__subscription").first()
        return row.subscriptionproduct.subscription if row else None

    @property
    def started(self) -> bool:
        return self.start.completed

    @property
    def finished(self) -> bool:
        return self.end.completed

    @property
    def can_cancel(self) -> bool:
        return not self.started

    @property
    def can_change_end(self) -> bool:
        return not self.finished


@dataclass
class PauseChange:
    """What a change did to the next billing: both dates are the same when it did not move."""

    next_billing_before: Optional[date]
    next_billing_after: Optional[date]

    @property
    def moved_billing(self) -> bool:
        return self.next_billing_before != self.next_billing_after


def is_paired_pause_half(task: ScheduledTask) -> bool:
    """
    True if `task` is the start or the end of a pause that has its other half. Deleting it alone would leave the other
    one loose: the pause is cancelled from the contact detail instead.
    """
    if task.category in PAUSE_ENDS:
        return task.ends_id is not None
    if task.category in PAUSE_STARTS:
        return ScheduledTask.objects.filter(ends=task, category__in=PAUSE_ENDS).exists()
    return False


def get_pause(start: ScheduledTask) -> Pause:
    """The pause that `start` begins. PauseError if it is not the start of a pause or has no single end."""
    if start.category not in PAUSE_STARTS:
        raise PauseError(_("This task is not the start of a pause."))
    ends = list(ScheduledTask.objects.filter(ends=start, category__in=PAUSE_ENDS)[:2])
    if len(ends) != 1:
        raise PauseError(_("This pause has no end scheduled: it can't be changed from here."))
    return Pause(start=start, end=ends[0])


def _move_billing(pause: Pause, days: int) -> PauseChange:
    """Moves a total pause's next billing back by `days`. A partial pause did not move it."""
    change = _preview(pause, days)
    if change.moved_billing:
        subscription = pause.subscription
        subscription.next_billing = change.next_billing_after
        subscription.save(update_fields=["next_billing"])
    return change


def _register_activity(pause: Pause, user, notes: str):
    Activity.objects.create(
        contact=pause.start.contact,
        activity_type="N",  # Internal - system-generated activity
        datetime=datetime.now(),
        status="C",
        direction="O",
        created_by=user,
        notes=notes,
    )


def preview_cancel(pause: Pause) -> PauseChange:
    """What cancelling would do to the next billing, without doing it."""
    days = (pause.end.execution_date - pause.start.execution_date).days
    return _preview(pause, days)


def preview_change_end(pause: Pause, new_date: date) -> PauseChange:
    """What ending the pause on `new_date` would do to the next billing, without doing it."""
    return _preview(pause, (pause.end.execution_date - new_date).days)


def _preview(pause: Pause, days: int) -> PauseChange:
    subscription = pause.subscription
    before = subscription.next_billing if subscription else None
    after = before - timedelta(days=days) if pause.is_total and before and days else before
    return PauseChange(next_billing_before=before, next_billing_after=after)


def cancel_pause(pause: Pause, user=None) -> PauseChange:
    """
    Cancels a pause that has not started: deletes its start and its end. A total pause gives back the days it moved the
    next billing.
    """
    if not pause.can_cancel:
        raise PauseError(_("This pause has already started: it can't be cancelled, only ended earlier."))
    start, end = pause.start, pause.end
    notes = _("Pause from {start} to {end} cancelled.").format(
        start=start.execution_date.strftime("%d/%m/%Y"), end=end.execution_date.strftime("%d/%m/%Y")
    )
    with transaction.atomic():
        change = _move_billing(pause, (end.execution_date - start.execution_date).days)
        _register_activity(pause, user, _with_billing(notes, change))
        # The end goes with the start (ScheduledTask.ends is CASCADE)
        start.delete()
    return change


def validate_new_end(pause: Pause, new_date: date, today: Optional[date] = None):
    """PauseError if the pause can't end on `new_date`: it must be after the start, today or later, and earlier."""
    today = today or date.today()
    if not pause.can_change_end:
        raise PauseError(_("This pause has already finished."))
    if new_date <= pause.start.execution_date:
        raise PauseError(_("The pause must end after it starts."))
    if new_date < today:
        raise PauseError(_("The pause can't end in the past."))
    if new_date >= pause.end.execution_date:
        raise PauseError(_("The new end must be earlier than the current one."))


def change_pause_end(pause: Pause, new_date: date, user=None, today: Optional[date] = None) -> PauseChange:
    """
    Ends the pause earlier, on `new_date`. A total pause gives back the days it no longer lasts. If the pause has
    started and the new end is today, the end runs now: the subscription or its products are active again.
    """
    today = today or date.today()
    validate_new_end(pause, new_date, today)
    end = pause.end
    notes = _("Pause end moved from {before} to {after}.").format(
        before=end.execution_date.strftime("%d/%m/%Y"), after=new_date.strftime("%d/%m/%Y")
    )
    with transaction.atomic():
        change = _move_billing(pause, (end.execution_date - new_date).days)
        # Fresh, so running it does not save the subscription as it was before the billing moved
        end = ScheduledTask.objects.get(pk=end.pk)
        end.execution_date = new_date
        end.save()
        if pause.started and new_date == today:
            end.execute()
        _register_activity(pause, user, _with_billing(notes, change))
    return change


def _with_billing(notes: str, change: PauseChange) -> str:
    if not change.moved_billing:
        return notes
    return "{} {}".format(
        notes,
        _("Next billing moved from {before} to {after}.").format(
            before=change.next_billing_before.strftime("%d/%m/%Y"),
            after=change.next_billing_after.strftime("%d/%m/%Y"),
        ),
    )
