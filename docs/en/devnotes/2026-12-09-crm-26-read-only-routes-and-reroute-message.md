# Routes: only Logistics reroutes, orders and prints; community managers list read-only; rerouting saves the message

- **Date:** 2026-12-09
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-26 (Plane)
- **Type:** Enhancement and fix
- **Component:** Logistics
- **Impact:** Logistics, Community management, Security

## 🎯 Summary

Requested by Martín for the **Routes** page (`/logistics/routes/`) and the **Reroute** screen (`change_route`):

1. The special routes alert behaves in two ways: Logistics and Admins see **Reroute** and the editable screen; community
   managers ("Administradores GDC") see **List** and the same screen read-only (name, product, address, complement,
   message, instructions and route), with a button to schedule an address change.
2. On the Routes page, users outside Logistics and Admins no longer see Print, Order or Reroute: they see **List**, which
   opens the route list without the print button.
3. On the Reroute screen, the **Message** column "saved nothing": `change_route` only saved the message and the
   instructions of rows whose route changed. Editing the message while keeping the route lost the edit silently. Now
   every row whose route, message or instructions changed is saved.

`change_route`, `order_route` and `order_route_list` only required a login: anyone with the URL could reroute or order
routes. The server now checks it, not just the template.

## ✨ Changes

### 1. Who can do what

**File:** `logistics/views.py`

- `_can_reroute(user)`: `in_group(user, "Logistics")`, which is also true for Admins and superusers.
- `_can_list_route(user)`: `_can_reroute` or `in_group(user, "Administradores GDC")`.
- `change_route`: 403 without `_can_list_route`; a POST without `_can_reroute` is also a 403. It passes `can_reroute`
  to the template, and the middle breadcrumb points to "All routes" when read-only.
- `order_route` and `order_route_list`: 403 without `_can_reroute`.
- `list_routes` passes `can_reroute` and `can_list_route`; `list_routes_detailed` passes `can_reroute`;
  `print_routes_simple` passes `can_print` (= `_can_reroute`).

### 2. Saving the Reroute screen

**File:** `logistics/views.py`

- The POST loop moves to `_save_changed_routes(request, route_object)`. For each `sp-<id>`:
  - a value that is not a whole number gives the CRM-2 error, and a route that does not exist gives its error; either
    way the row is left alone;
  - `message-<id>` is compared with `label_message` and `instructions-<id>` with `special_instructions` (`None` and `""`
    are the same; values are stripped and an empty one is saved as `None`);
  - if the route, the message or the instructions changed, the row is saved. Only a route change clears the order and
    creates the special route issue, as before.
- After saving it redirects to the same URL, keeping the product filter (`request.get_full_path()`).
- The "Route does not exist" message was translated with `_("...".format(...))`, which never finds the translation; it
  is now `_("...").format(...)`.
- The list query adds `product` and `route` to `select_related` (the template shows both on every row).

### 3. Templates

**Files:** `logistics/templates/change_route.html`, `list_routes.html`, `list_routes_detailed.html`,
`print_routes_simple.html`

- Read-only `change_route.html`: "Route N" title, the message, the instructions and the route as text (added the same
  day, as Martín asked), no Issue notes column, an Actions column with **Address change** (`new_scheduled_task_address_change`) and no Send button. The name still links
  to the contact.
- `list_routes.html`: in the alert, "Reroute" for `can_reroute` and "List" for the rest of `can_list_route`; in the
  table, Print, Order and Reroute for `can_reroute` and only "List" (to `print_routes_simple`) for everyone else. Support
  used to see Print too.
- `list_routes_detailed.html`: the Order and Reroute links, only for `can_reroute`.
- `print_routes_simple.html`: the Print button, only for `can_print`.

### 4. Translations and tests

**Files:** `locale/es/LC_MESSAGES/django.po`, `tests/test_routes_access.py`

- `List` → "Listar", `Subscription products in route` and the text pointing to scheduling an address change.
- 13 tests: message and instructions saved without changing the route, clearing them, route change clearing the order,
  missing route, redirect keeping the filter, read-only for community managers (GET, and POST 403), Support getting 403
  on reroute and order, and the Routes page and list buttons for each group. The CRM-2 and CRM-10 tests still pass.

## 🧪 Manual Testing

1. **As Logistics:** on Routes, the alert says "Rerutear" and the table shows Imprimir, Orden and Rerutear. On a route's
   Reroute screen, change only one row's message and send. **Verify:** it is still there after the redirect.
2. **As a community manager outside Admins and Logistics:** the alert says "Listar"; the screen has no inputs or Send
   button, and **Cambio de dirección** opens the form for that contact.
3. **As Support (not Logistics):** the table only shows "Listar"; the list has no Print button. Open
   `/logistics/change_route/<n>/` or `/logistics/order_route/<n>/` by hand. **Verify:** 403.

## 📝 Deployment Notes

- No migrations. Compile translations (`python manage.py compilemessages`).
- Anyone rerouting or ordering routes today without being in Logistics or Admins loses access: check the groups first.

## 🎓 Design Decisions

- **By group, not permission:** the page already chose its buttons with `in_group:"Logistics"`, and in production
  `logistics.change_route` belongs only to Logistics and Admins; community managers have no route permission at all. Using the same
  groups keeps the template and the server in agreement.
- **Listing without printing does not stop the browser from printing:** the button is gone, as Martín asked, but Ctrl+P
  still works. It is not blocked because the list is information that person can already see.

---

- **Date:** 2026-12-09
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-26-rutas-especiales-solo-lectura
- **Change type:** Enhancement and fix
- **Modules affected:** Logistics
