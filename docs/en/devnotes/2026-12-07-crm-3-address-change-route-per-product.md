# Route address changes: each product gets its own route

- **Date:** 2026-12-07
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-3 (Plane)
- **Type:** Improvement
- **Component:** Logistics, Scheduled tasks
- **Impact:** Logistics workflow
- **Follows:** [2026-12-04-crm-3-route-address-changes-in-advance.md](2026-12-04-crm-3-route-address-changes-in-advance.md)

## 🎯 Summary

"Route address changes" assigned one route per address change (`ScheduledTask.route`), for all its products, on the
grounds that the new address is a single one. Logistics sent it back on the day it went to production: products at the
same address can go to different routes (in production, one of the 13 pending changes already had its products on two
routes). The route moves to each product of the change, on the M2M's through table, and the screen shows one row per
paper product, as "Assign subscriptions to routes" does.

## ✨ Changes

### 1. `ScheduledTaskProduct`: the through model, with the route

**Files:** `support/models.py`, `support/migrations/0048_scheduledtaskproduct_route.py`

`ScheduledTask.subscription_products` gets an explicit through model, `ScheduledTaskProduct`, on the table Django had
already created for it (`support_scheduledtask_subscription_products`). The migration follows Django's docs for
"changing a ManyToManyField to use a through model": a `SeparateDatabaseAndState` that only changes the state, so the
table and its rows are not touched. Then:

- `ScheduledTaskProduct.route` (FK to `logistics.Route`, `SET_NULL`, `related_name="+"`) is added.
- A `RunPython` copies each `ScheduledTask.route` to the paper products of its change (`type="S"`, not digital): the
  routes already assigned in production are kept. Going back, a change keeps the route of its first product.
- `ScheduledTask.route` is removed, also from the historical model.

The FK to the task has `related_name="product_rows"`. `subscription_products.add()` keeps working: the route is
nullable. Every other through row (pauses, digital products) has no route.

### 2. Running the change

**File:** `support/models.py`

`_execute` for `AC` walks the `product_rows`: each product gets the route of its row or, without one, the route it had
at that address (`previous_routes`, only for the products without a route). A product with a route typed and another
going back can live in the same change. `_issue_to_not_delivered` receives the routes typed and turns the issue into
"not delivered" when any of them is special.

Digital products used to get `ScheduledTask.route` too when the change had one; now they get none (nobody routes them
on this screen, and la diaria's `pre_save` signal still forces their route).

### 3. The screen

**Files:** `logistics/utils.py`, `logistics/views.py`, `logistics/templates/assign_routes_address_changes.html`

- `with_paper_products` prefetches the `product_rows` of the paper products (one query) and leaves on each product
  `task_row` (its row, with the route typed) and `back_route`. `routed` is now: every paper product has a route typed or
  a way back. `unrouted_address_changes` no longer filters by `route__isnull` in SQL: it is all in Python, for a handful
  of pending changes.
- One row per paper product. The cells of the change (name, address, city, department, start, next change, issue) have
  `rowspan` over its products. The listing still filters by change: an unrouted change shows all its products.
- The inputs are `route-<task id>-<product id>` and `original-<task id>-<product id>`; the reason stays one per change,
  `reason-<task id>`, in the issue column, and shows up while any product of the change has a special route.
- `tabindex` runs product by product, computed in the view.

### 4. Saving and the special route issue

**File:** `logistics/views.py`

`_save_address_change_routes` saves `ScheduledTaskProduct.route` row by row, all or nothing as before. It only finds
rows of pending changes and paper products: anything else is "it already ran or no longer exists". The error messages
name the contact and the product.

The issue is still one per change: the special rows of a change are grouped and `create_issue_for_special_route` gets
their `route_numbers`. The automatic description lists product and route ("Diario martes 51"). A change with an open
issue does not get another.

### 5. Admin

**File:** `support/admin.py`

`ScheduledTaskAdmin` loses `route` from `raw_id_fields` and the read-only `subscription_products`, and gets a
`ScheduledTaskProductInline` with `raw_id_fields` on the product and the route.

### 6. Translations

**File:** `locale/es/LC_MESSAGES/django.po`

The new and changed strings, edited by hand (running `makemessages` rewrites thousands of references). It also drops a
duplicated entry ("Reason for the special route (optional)") left by merging CRM-1 and CRM-3, which made `msgfmt` fail.

## 📁 Modified files

- **`support/models.py`** — `ScheduledTaskProduct`; `ScheduledTask.route` removed; `_execute` and
  `_issue_to_not_delivered` per product
- **`support/admin.py`** — the products inline
- **`logistics/utils.py`** — `with_paper_products`, `unrouted_address_changes`
- **`logistics/views.py`** — `_special_route_reason`, `_save_address_change_routes`, `assign_routes_address_changes`
- **`logistics/templates/assign_routes_address_changes.html`** — one row per product
- **`tests/test_address_change_routes.py`** — adapted to the route per product, plus: products of one change on
  different routes, one row per paper product, a change with a product without route is not routed, a product going back
  next to one with a route typed, a digital product is not routed here, one issue for several special routes, a special
  route on one product turns the issue into "not delivered"
- **`locale/es/LC_MESSAGES/django.po`**, **`CHANGELOG.md`**

## 📁 Created files

- **`support/migrations/0048_scheduledtaskproduct_route.py`**

## 🧪 Manual testing

1. **Different routes:** an address change with two paper products. On the screen, write a different route on each and
   send. **Verify:** "Routes updated: 2"; with "All", each product shows its route. Run it: each product has the new
   address, its route and an empty order.
2. **Half routed:** write a route on one product only. **Verify:** the change is still listed in "Without route".
3. **Special route on one product:** **verify** the reason shows up, a single "address change with error" issue is
   created naming that product, and it becomes "not delivered" when the change runs.
4. **Migration:** before migrating, a pending change with a route and paper and digital products. **Verify:** after
   `migrate`, its paper products have that route and the digital one has none.

## 📝 Deployment notes

- **Requires a migration** (`support.0048`): run `migrate` right after the merge. Until then the screen and the nightly
  `run_scheduled_tasks` fail, because the code looks for a column that does not exist yet.
- Compile the translations.

## 🎓 Design decisions

- **The route on the through table, not on a separate model.** A route belongs to a product *of a change*: if the
  product is taken out of the change, its route goes with it. A separate table could keep routes of products no longer
  in the change.
- **Always one row per product,** not one row per change that can be split: logistics asked for the simplest option,
  and it is the same layout as "Assign subscriptions to routes".
- **One issue per change,** as before: the issue is about the new address, which is still one.
