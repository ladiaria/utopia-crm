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

After logistics tried it on the test server (2026-12-07), two more things:

- **Special route:** on this screen it creates an "address change with error" service issue (not "not delivered": the
  contact does not receive at that address yet), with an optional reason. If it is still open when the change runs, it
  becomes "not delivered"; a resolved one stays as it is.
- **Ways back:** a change without a route sends each product back to the route it had at that address. Those changes
  count as routed.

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

The `RouteChange` with the old route is still logged. The admin gets `route` in `raw_id_fields`. Without a route, the
product goes back to the route it had at that address (section 5), or is left without one as before.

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
- Errors: not a whole number, a route that does not exist, or a change that already ran.
- With any error nothing is saved and the page comes back with what was typed.

The route input reuses CRM-2's `digits-only` input and `digits_only.js`.

### 4. Special route: "address change with error"

**Files:** `settings.py`, `support/models.py`, `support/migrations/0047_scheduledtask_issue.py`, `logistics/utils.py`,
`logistics/views.py`

- New setting, `ISSUE_SUBCATEGORY_ADDRESS_CHANGE_ERROR` (default `address-change-error`): the issue's service
  subcategory.
- `create_issue_for_special_route` takes `subcategory_slug` and `address`; without them it does what it always did
  (CRM-1).
- Saving a special route, `_save_address_change_routes` creates the issue with `address` = the new address and keeps it
  in `ScheduledTask.issue` (new FK, `SET_NULL`, `related_name="+"`). Its notes start with an automatic description (new
  address, start date, route) and, if a reason was typed (`reason-<id>`), add it below. The reason field shows up only
  when the route typed is special.
- A change that already has its issue open does not get another. If the issue can't be created (missing subcategory or
  status), no row is saved.
- When the change runs (`ScheduledTask._issue_to_not_delivered`): if the route is still special and the issue has no
  terminal status, it becomes `ISSUE_SUBCATEGORY_NOT_DELIVERED` with a dated note. A resolved one, or the one of a change
  whose route was later changed to a regular one, stays as it is.
- It does not get in the way of "not delivered": `ISSUE_BLOCK_LOGISTICS_IF_NOT_DELIVERED_OPEN` only looks at that
  subcategory, and "Assign routes" still creates "not delivered" for the addresses where the contact already receives.

### 5. Ways back: the route the product had at that address

**Files:** `logistics/models.py`, `logistics/migrations/0016_routechange_address.py`, `logistics/utils.py`,
`logistics/admin.py`, `core/models.py`

- `RouteChange.address` (new FK to `core.Address`, `SET_NULL`): the address the product had with the old route. Filled
  when an address change runs. It used to be kept only as text (`old_address`, `old_city`).
- `previous_routes(products_by_task, tasks)`: for each product of a change, the route it had at the change's address. If
  the product is still at that address, its current route; otherwise the `old_route` of the latest `RouteChange` of that
  contact and product from that address. `RouteChange`s older than the FK are matched by the address text. Special and
  inactive routes are never given back: those go through "Assign routes", which creates their issue. One query for the
  whole page.
- `_execute` uses it when the change has no route of its own: a typed route wins. The order stays empty all the same.
- `with_paper_products(tasks)` builds the changes with their paper products, their way-back routes and `routed` (it has
  a route, or all its products have a way-back route). The screen shows "previous route N" next to each product, and by
  default lists only the unrouted ones. `unrouted_address_changes()` is the same for la diaria's counter.
- Merging addresses (`Address.merge_other_address_into_this`) also moves `RouteChange.address`; otherwise the way back
  to the address that stays would not find the route.

## 📁 Files Modified

- **`settings.py`** — `ISSUE_SUBCATEGORY_ADDRESS_CHANGE_ERROR`
- **`support/models.py`** — `ScheduledTask.route` and `issue`; `_execute` uses them, `_issue_to_not_delivered`
- **`support/admin.py`** — `route` and `issue` in `raw_id_fields`
- **`logistics/models.py`** — `RouteChange.address`
- **`logistics/admin.py`** — `address` in `raw_id_fields`
- **`logistics/utils.py`** — `pending_address_changes`, `previous_routes`, `with_paper_products`,
  `unrouted_address_changes`; `create_issue_for_special_route` takes a subcategory and an address
- **`logistics/views.py`** — the view, `_save_address_change_routes`, `_next_address_changes`
- **`logistics/urls.py`** — the URL
- **`core/models.py`** — merging addresses moves `RouteChange.address`
- **`templates/components/sidebar_items/_logistics.html`** — the menu entry
- **`locale/es/LC_MESSAGES/django.po`** — the entries, added by hand
- **`CHANGELOG.md`** — the entry

## 📁 Files Created

- **`support/migrations/0046_scheduledtask_route.py`**
- **`support/migrations/0047_scheduledtask_issue.py`**
- **`logistics/migrations/0016_routechange_address.py`**
- **`logistics/templates/assign_routes_address_changes.html`**
- **`tests/test_address_change_routes.py`** — running with and without a route, which changes are listed, the next
  change, saving, removing, untouched rows, wrong values, a change that already ran, the special route issue (created,
  reason, no duplicates, missing subcategory, becoming "not delivered", resolved, route no longer special) and the ways
  back (before and after the way there, typed route, special route, old `RouteChange`s by text, a new address, merging
  addresses)

## 🧪 Manual Testing

1. **Happy path:**
   - Create an address change for next week on a contact with paper products, and another one later (the way back).
   - Open Logistics › "Route address changes", type a route in the first one and click "Send".
   - **Verify:** "Routes updated: 1"; the row leaves the list; with "All" it shows the route. The next change column
     shows the way back's date and address.
   - Run it from the admin or with `run_scheduled_tasks` on its date. **Verify:** the products have the new address,
     that route and no order.
2. **Special route:**
   - Type a route from `SPECIAL_ROUTES_FOR_SELLERS_LIST` in a row. **Verify:** the reason field shows up.
   - Send without a reason. **Verify:** the message says how many issues were created; the contact has an "address
     change with error" service issue, with the new address and the automatic description; with "All", the row links
     to the issue.
   - Run the change. **Verify:** the issue became "not delivered". Repeat closing it first: it stays as it is.
3. **Way back:**
   - A contact with routed products at home, a way to the beach with a route and a way back home without one.
   - **Verify:** the way back is not in "Without route"; in "All" it shows "previous route N" per product.
   - Run the way there and then the way back. **Verify:** each product goes back to the route it had at home.
4. **Without a route, to a new address:**
   - Let a change without a route run. **Verify:** the products have no route, as before.

## 📝 Deployment Notes

- **Migrations required** (`support.0046` and `0047`, `logistics.0016`: three nullable columns). Compile the
  translations.
- **Set `ISSUE_SUBCATEGORY_ADDRESS_CHANGE_ERROR`** to the slug of an existing service subcategory. Without it, saving a
  special route on this screen fails and saves nothing.
- Changes run the night before their start date (`run_scheduled_tasks` takes `execution_date <= today + 1`): routes for
  a change starting on the 14th must be in by the 13th.
- The branch is stacked on CRM-2 (which contains CRM-1): the three go out together.

## 🎓 Design Decisions

- **One route per change, not per product.** A route is geographic and the change has a single address. Per product
  would have meant a through model on `subscription_products`.
- **Special route: issue when routing, not when running.** Logistics wants to know before sending the paper to an
  address with problems; the happy path is that it gets solved before the date. It is another subcategory and not "not
  delivered" because the contact does not receive there yet: both can coexist, an urgent one (the current address) and
  a future one.
- **The way-back route is computed, not stored in the change.** It can differ per product (in production, about 500 of
  13,000 addresses have products on more than one route), and `ScheduledTask.route` is a single one. It comes from
  `RouteChange`, which already logs each product's old route; the FK to the address avoids comparing texts.
- **`original-<id>` instead of locking.** Logistics may have the page open for a while; only touched rows are saved.

---

- **Date:** 2026-12-04
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-3-rutas-cambios-direccion
- **Type:** Feature
- **Modules affected:** support, logistics, core, templates, locale
