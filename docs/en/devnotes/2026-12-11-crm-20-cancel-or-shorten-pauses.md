# Pauses: cancel or end them earlier from the contact detail, without leaving half a pause

- **Date:** 2026-12-11
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-20 (Plane)
- **Type:** Enhancement and fix
- **Component:** Support (scheduled tasks)
- **Impact:** Call center, Billing

## 🎯 Summary

A pause is two scheduled tasks: the start (`PD` total, `PS` partial) and the end (`PA`, `PE`), which points to the
start through `ScheduledTask.ends`. When a total pause is loaded, `new_scheduled_task_total_pause` moves the
subscription's `next_billing` forward by the days of the pause; a partial pause does not touch billing.

Until now the only way to cancel a pause was deleting its tasks in the admin, one by one. Deleting one half left the
other loose (`ends` was `SET_NULL`): a start without an end leaves the subscription or its products off forever. And a
cancelled total pause left the next billing moved anyway.

Martín's answer (2026-12-09): cancelling the start of a pause deletes its end too, and cancelling an end early means
moving the end of the pause earlier. Billing by prorating the days instead of moving the next billing is a second stage,
waiting on his answers.

## ✨ Changes

### 1. Service

**New file:** `support/services/pauses.py`

- `get_pause(start)`: the `Pause` (start and end) that `start` begins. `PauseError` if it is not a pause start or has
  no single end: loose halves are not handled here, since how much they moved the billing is not known.
- `cancel_pause(pause, user)`: only if the start has not run. Deletes the start, which takes the end. A total pause
  moves `next_billing` back by the days between start and end.
- `change_pause_end(pause, new_date, user)`: the new end must be after the start, today or later and earlier than the
  current end. A total pause moves `next_billing` back by the days it no longer lasts. If the pause has started and the
  new end is today, the end runs now (the subscription or its products are active again). The end is reloaded before
  running it, so `execute()` does not save the subscription as it was before the billing moved.
- `preview_cancel` / `preview_change_end`: what each would do to `next_billing`, without doing it.
- Both actions leave an internal activity on the contact, with the dates and the billing change.
- `is_paired_pause_half(task)`: true for a start or an end that has its other half.

### 2. Screen

**Files:** `support/views/scheduled_tasks.py` (`edit_pause`), `support/urls.py`, `support/templates/edit_pause.html`,
`support/templates/contact_detail/tabs/_tasks.html`

- `support/pause/<start_id>/edit/`: summary of the pause and its subscription's next billing, "End the pause earlier"
  (a date between the first possible day and the day before the current end) and, if it has not started, "Cancel the
  pause" with the date the next billing goes back to. Both confirm by POST.
- Requires `support.change_scheduledtask`: in production, Support, Finances, Managers and Admins. No new permission.
- The contact detail's Scheduled tasks tab shows **Change** on pauses with both halves that have not finished.

### 3. No more loose halves

**Files:** `support/models.py`, `support/migrations/0050_scheduledtask_ends_cascade.py`, `support/admin.py`

- `ScheduledTask.ends` is now `CASCADE`: deleting the start takes the end.
- Admin: a half that has its other half cannot be deleted, neither from its page (`has_delete_permission`) nor with
  "delete selected" (`get_deleted_objects` adds it to the permissions needed, which blocks the deletion). Loose halves
  can still be deleted, to clean them up.
- Removed dead code in `ScheduledTask._execute`: it moved the billing when running a `PD` with `ends`, but a start
  never has `ends`.

### 4. Translations and tests

- `locale/es/LC_MESSAGES/django.po`: the new strings, in voseo.
- `tests/test_pauses.py`: cancelling a pending total pause (billing back) and partial one (billing unchanged); a started
  pause is not cancelled; a loose start is not a pause; ending a started total pause today (reactivated, billing back)
  and a partial one (products reactivated); shortening a pending pause; invalid dates; a finished pause; the cascade;
  the admin with paired and loose halves; the view (403 without permission, GET, POST cancel, bad date, link from the
  contact detail).
- `tests/test_scheduled_task_rows.py`: the loose end is now built as the ones left before this change (`ends` set to
  null). The subscription is created as normal: the factory picked the type at random, and an affiliate without a
  parent broke the contact detail once every few runs.

## 📁 Files

- `support/services/pauses.py` (new)
- `support/views/scheduled_tasks.py`, `support/views/__init__.py`, `support/urls.py`
- `support/templates/edit_pause.html` (new), `support/templates/contact_detail/tabs/_tasks.html`
- `support/models.py`, `support/migrations/0050_scheduledtask_ends_cascade.py`, `support/admin.py`
- `support/services/scheduled_task_rows.py` (docstring)
- `locale/es/LC_MESSAGES/django.po`
- `tests/test_pauses.py` (new), `tests/test_scheduled_task_rows.py`
- `docs/es/plans/2026-12-11-crm-20-cancelar-pausas.md`

## 🧪 Manual testing

On a contact with an active subscription, load a total pause starting in a few days. In the Scheduled tasks tab, press
**Change**: cancel it and check that both tasks are gone and the next billing went back. Load another one starting
today, run it, and end it earlier today: the subscription is active again and the next billing moved back.

## 📝 Deployment

- Requires a migration (`support.0050`, only changes `on_delete`: no data changes).
- Compile the translations.
- Loose halves already in production are not touched: what to do with them is pending (stage 2).
