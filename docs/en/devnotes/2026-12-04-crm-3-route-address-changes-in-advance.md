# Address changes can be routed before they run

- **Date:** 2026-12-04
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-3 (Plane)
- **Type:** Feature
- **Component:** Logistics, Scheduled tasks
- **Impact:** Logistics workflow

## 🎯 Summary

An address change (`ScheduledTask`, category `AC`) used to leave its products with the new address and **no route and
no order** when it ran, so logistics routed them afterwards in "Assign subscriptions to routes". For the beach season
(from 2026-12-14) logistics wants to route them ahead of time. `ScheduledTask` now has an optional `route`; when the
change runs, its products get that route and an empty order (the order can't be known in advance). A new screen,
Logistics › "Route address changes", lists the pending changes with their start date and the date of the next change of
the same products (the way back), and saves the routes typed in.

## ✨ Changes

### 1. `ScheduledTask.route`

**Files:** `support/models.py`, `support/migrations/0046_scheduledtask_route.py`, `support/admin.py`

An optional FK to `logistics.Route`, `on_delete=SET_NULL`, also on the historical model. Only address changes use it.
`_execute` for `AC` now does:

```python
sp.address = self.address
sp.route = self.route  # None unless assigned in advance
sp.order = None
```

Without a route nothing changes: `self.route` is `None`, as `sp.route` was before. The `RouteChange` with the old route
is still logged. The admin gets `route` in `raw_id_fields`.

### 2. Which changes can be routed

**File:** `logistics/utils.py`

`pending_address_changes()` returns the address changes not completed yet, with an address (one whose address was
deleted cannot run) and at least one paper product (`type="S"`, not digital), through an `Exists` on the M2M's through
table. The screen and la diaria's counter use it.

### 3. The screen

**Files:** `logistics/views.py`, `logistics/urls.py`, `logistics/templates/assign_routes_address_changes.html`,
`templates/components/sidebar_items/_logistics.html`

`assign_routes_address_changes` (`/logistics/assign_routes_address_changes/`, `login_required` like `assign_routes`):

- By default it lists the changes without a route; `?show=all` also lists the ones with one, to correct them.
- Columns: name, new address, city, department, paper products, start date (`execution_date`), next change, route.
- **Next change** (`_next_address_changes`): the first pending `AC` of the same contact, on a later date, that shares
  at least one subscription product. One query for all the contacts on the page, then matched in Python.
- One route per address change, for all its products: the new address is a single one.

`_save_address_change_routes` saves all or nothing:

- Each row posts `task-<id>` (the route) and `original-<id>` (the route when the page was loaded). Only rows whose value
  changed are saved, so a page left open does not undo a route someone else assigned meanwhile. An emptied row removes
  the route.
- Errors: not a whole number, a route that does not exist, a special route (`SPECIAL_ROUTES_FOR_SELLERS_LIST`), or a
  change that already ran. Special routes are refused because their "not delivered" issue (CRM-1) belongs to the moment
  the products move: they are assigned in "Assign routes" once the change has run.
- With any error nothing is saved and the page comes back with what was typed.

The route input reuses CRM-2's `digits-only` input and `digits_only.js`.

## 📁 Files Modified

- **`support/models.py`** — `ScheduledTask.route`; `_execute` uses it
- **`support/admin.py`** — `route` in `raw_id_fields`
- **`logistics/utils.py`** — `pending_address_changes`
- **`logistics/views.py`** — the view, `_save_address_change_routes`, `_next_address_changes`
- **`logistics/urls.py`** — the URL
- **`templates/components/sidebar_items/_logistics.html`** — the menu entry
- **`locale/es/LC_MESSAGES/django.po`** — 15 entries, added by hand
- **`CHANGELOG.md`** — the entry

## 📁 Files Created

- **`support/migrations/0046_scheduledtask_route.py`**
- **`logistics/templates/assign_routes_address_changes.html`**
- **`tests/test_address_change_routes.py`** — running with and without a route, which changes are listed, the next
  change, saving, removing, untouched rows, wrong values and a change that already ran

## 🧪 Manual Testing

1. **Happy path:**
   - Create an address change for next week on a contact with paper products, and another one later (the way back).
   - Open Logistics › "Route address changes", type a route in the first one and click "Send".
   - **Verify:** "Routes updated: 1"; the row leaves the list; with "All" it shows the route. The next change column
     shows the way back's date and address.
   - Run it from the admin or with `run_scheduled_tasks` on its date. **Verify:** the products have the new address,
     that route and no order.
2. **Special route (edge case):**
   - Type a route from `SPECIAL_ROUTES_FOR_SELLERS_LIST` in one row and a valid one in another, and send.
   - **Verify:** an error for the special route and nothing saved, not even the valid row.
3. **Without a route:**
   - Let a change without a route run. **Verify:** the products have no route, as before.

## 📝 Deployment Notes

- **Migration required** (`support.0046`, adds a nullable column). Compile the translations.
- Changes run the night before their start date (`run_scheduled_tasks` takes `execution_date <= today + 1`): routes for
  a change starting on the 14th must be in by the 13th.
- The branch is stacked on CRM-2 (which contains CRM-1): the three go out together.

## 🎓 Design Decisions

- **One route per change, not per product.** A route is geographic and the change has a single address. Per product
  would have meant a through model on `subscription_products`.
- **Special routes refused instead of creating the issue when the change runs.** The reason would wait weeks in the
  task, and the issue would be created by a cron instead of a person.
- **`original-<id>` instead of locking.** Logistics may have the page open for a while; only touched rows are saved.

---

- **Date:** 2026-12-04
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-3-rutas-cambios-direccion
- **Type:** Feature
- **Modules affected:** support, logistics, templates, locale
