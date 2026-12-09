# Contact detail «Tasks» tab: each pause as one row, address changes with address and routes

- **Date:** 2026-12-08
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-4 (Plane)
- **Type:** UX Improvement
- **Component:** Support (contact detail)
- **Impact:** User Experience

## 🎯 Summary

The «Tasks» tab of the contact detail listed every `ScheduledTask` as a row: category, creation date, execution date,
`True`/`False` for completed, a «Linked task» button and a «View» button, both to the admin. It did not say what a
task does, and a pause showed up as two unrelated rows (start and end), sorted by a creation date that is the same for
both. Now each pause is one row with its two dates, what it stops and its status; a half left alone is flagged; address
changes show the new address and the route each product will get. Only presentation: how the tasks run is not touched.
Cancelling a whole pause, preventing loose halves and the billing shift of total pauses moved to CRM-20.

## ✨ Changes

### 1. Rows built from the tasks

**File:** `support/services/scheduled_task_rows.py`

`scheduled_task_rows(contact)` returns a list of `ScheduledTaskRow`:

- **Pauses** (`PD`/`PA` total, `PS`/`PE` partial): the end points to the start through `ScheduledTask.ends`, so each
  start is paired with the end whose `ends_id` is its id. An end whose start was deleted (or points to another
  contact's task) becomes its own row. `missing_start` / `missing_end` flag them.
- **Status:** `done` when the end ran, `ongoing` when only the start ran, `pending` otherwise. Address changes are
  `pending` or `done`.
- **What it stops:** `product_names` is every product of the subscription for a total pause, the chosen products for a
  partial one, ordered by weekday.
- **Address changes:** `products_by_route` groups the products by the route assigned in advance (CRM-3), routes by
  number and «no route» last.
- **Order:** ongoing first, then pending (soonest first), then done (latest first).

Everything is fetched in a fixed number of queries: `select_related` for the address (with state, country and city)
and subscription, and `Prefetch` for the product rows and the subscription's products.

### 2. The tab

**Files:** `support/templates/contact_detail/tabs/_tasks.html`, `support/views/contacts.py`,
`support/templates/contact_detail/detail.html`

Columns: Type (with «Loaded on …»), Dates, Details, Status, and the admin buttons («View» for an address change,
«Start» / «End» for a pause).

- Pause dates read «Stops receiving on 10/12/2026 / Receives again on 20/12/2026». Tasks run the night before their
  date (`run_scheduled_tasks` takes `execution_date <= tomorrow`), so both dates are days with the new state: the first
  without the paper, the first with it again.
- A missing half shows a badge instead of the date: «No end scheduled» (red, with a tooltip saying nothing will
  reactivate it) or «No start».
- Status is a badge: Scheduled / In progress / Finished for pauses, Pending / Executed for address changes. They use
  `context` in `{% trans %}` because Spanish needs the feminine form and the existing msgids are masculine.
- The view passes `scheduled_task_rows` instead of `all_scheduled_tasks`. The tab badge counts rows
  (`scheduled_task_rows|length`) instead of `contact.get_total_scheduledtask_count`, so it matches the table.

## 📁 Files Modified

- **`support/views/contacts.py`** — `scheduled_task_rows` in the context instead of `all_scheduled_tasks`
- **`support/templates/contact_detail/tabs/_tasks.html`** — rewritten over the rows
- **`support/templates/contact_detail/detail.html`** — the tab badge counts rows
- **`locale/es/LC_MESSAGES/django.po`** — the new strings
- **`CHANGELOG.md`**

## 📁 Files Created

- **`support/services/scheduled_task_rows.py`** — pairs the pauses and builds the rows
- **`tests/test_scheduled_task_rows.py`** — pairing, statuses, loose halves, address change routes, order, constant
  number of queries, and the rendered tab

## 📚 Technical Details

- `Contact.get_total_scheduledtask_count` is no longer used by the template; it stays, since removing it is outside
  the scope.
- On a copy of production, the contact detail does slightly fewer queries than before (592 vs 605 on a contact with 79
  rows): the old template read `task.ends` on each row and counted the tasks in a query of its own.
- Existing data has loose halves (on the 17/11 dump: 18 total and 10 partial starts without an end, 11 total and 4
  partial ends without a start). They are shown flagged, not fixed: that is CRM-20.

## 🧪 Manual Testing

1. **Total pause:** on a contact, «Total pause» from the 10th to the 20th. **Verify:** one row «Total pause»,
   «Stops receiving on 10/…», «Receives again on 20/…», the subscription and its products, status «Scheduled», and
   the tab badge counts it once.
2. **Address change with routes:** schedule an address change and assign a route to one of its products in Logistics
   › «Route address changes». **Verify:** the row shows the new address, that product under its route and the rest
   under «No route».
3. **Loose half:** delete the end of a pause in the admin. **Verify:** the row stays with «No end scheduled» in red
   instead of the second date. Delete the start of another one instead: **verify** «No start».

## 📝 Deployment Notes

- No database migrations required.
- Compile the translations.

## 🚀 Future Improvements

- CRM-20: cancel a whole pause from the contact detail (undoing the billing shift), prevent deleting one half alone,
  and fix the loose halves in production.

---

- **Date:** 2026-12-08
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-4-tareas-programadas-ficha
- **Type:** UX Improvement
- **Modules affected:** Support
