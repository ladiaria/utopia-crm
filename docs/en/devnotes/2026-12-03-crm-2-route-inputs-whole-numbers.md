# Route and order inputs take only whole numbers

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-2 (Plane)
- **Type:** Bug Fix
- **Component:** Logistics (assign, change and order routes)
- **Impact:** User Experience, Data Integrity

## 🎯 Summary

A route or an order typed with a comma, a dot or a minus sign reached the server and `int(value)` raised `ValueError`
in `change_route`, `order_route` and `change_subscription_routes`: a 500. It does not happen often, but it happens. The
route and order inputs now take only digits, both in the browser and on the server. While at it, `order_route`'s
"Instructions" input, which was `type="number"`, is a text input again: text instructions showed empty and were wiped
when the order of that row changed.

## ✨ Changes

### 1. The inputs

**Files:** `static/js/digits_only.js`, `logistics/templates/assign_routes.html`, `logistics/templates/change_route.html`,
`logistics/templates/order_route.html`

The route inputs of `assign_routes` and `change_route`, and the order input of `order_route`, go from
`type="number"` to:

```html
<input class="form-control digits-only" type="text" inputmode="numeric" pattern="[0-9]*" title="..." autocomplete="off">
```

- `pattern="[0-9]*"` makes the browser refuse to submit the form while a field is wrong, pointing at it with the
  `title` ("Only whole numbers, without commas, dots or signs").
- `digits_only.js` adds `is-invalid` (red border) as soon as the value has anything but digits.
- `inputmode="numeric"` keeps the numeric keyboard on phones and tablets.

The value is never changed silently. Dropping the bad characters looked simpler, but "50,5" would become "505": another
route, or another valid order.

`type="number"` was not enough: depending on the browser and its language it accepts commas, dots, signs and
exponents.

### 2. The server

**File:** `logistics/views.py`

`_not_a_whole_number(sp, value)` builds the error for a row. `order_route`, `change_route` and
`change_subscription_routes` show it and skip that row instead of crashing; `_save_assigned_routes` (CRM-1) adds it to
its errors, so `assign_routes` saves nothing and shows the page again.

### 3. Instructions in `order_route`

**File:** `logistics/templates/order_route.html`

`instructions-<id>` was `type="number"`. A browser empties a number input whose value is not a number, so text
instructions showed empty and the POST sent `""`, which overwrote them when the order of the row changed. It is
`type="text"` now.

## 📁 Files Modified

- **`logistics/views.py`** — `_not_a_whole_number`; the checks in four views
- **`logistics/templates/assign_routes.html`**, **`logistics/templates/change_route.html`** — the route input
- **`logistics/templates/order_route.html`** — the order input; instructions as text
- **`locale/es/LC_MESSAGES/django.po`** — two entries, added by hand
- **`CHANGELOG.md`** — the entry

## 📁 Files Created

- **`static/js/digits_only.js`** — the red border for `input.digits-only`
- **`tests/test_route_inputs_whole_numbers.py`** — `50,5`, `50.5`, `-3` and `5e1` in the four views, and the
  instructions input

## 🧪 Manual Testing

1. **Happy path:**
   - In "Change route", type `51` in a row and save.
   - **Verify:** the route changes.
2. **A comma (edge case):**
   - Type `50,5` and click "Send".
   - **Verify:** the field is red, the browser points at it with the message, and nothing is sent.
3. **Instructions:**
   - In "Order route", find a row with text instructions, change its order and save.
   - **Verify:** the instructions are still there.

## 📝 Deployment Notes

- No migrations. Compile the translations; `collectstatic` picks up the new JS (the deploy hook runs it).
- `change_subscription_routes` uses a select, so it only gets the server check.

---

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-2-rutas-solo-enteros
- **Type:** Bug Fix
- **Modules affected:** logistics, static, locale
