# Assigning a special route creates the "not delivered" issue, with a required reason

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-1 (Plane)
- **Type:** Feature
- **Component:** Logistics (assign routes)
- **Impact:** User Experience, Data Integrity

## 🎯 Summary

Rerouting a subscription to a special route (`SPECIAL_ROUTES_FOR_SELLERS_LIST`) already created a "not delivered"
service issue: while it is open the paper is not delivered on purpose, and a "did not arrive" logistics issue is
blocked. The two screens that assign a route for the first time, `assign_routes` and `assign_routes_future`, only saved
the route, so a subscription could go to a special route with no issue. Now they create it too, one per subscription,
with a reason that is required.

The reason is asked in a confirmation modal that is part of the same form. Asking it on a second page, after saving,
would leave a hole whichever way it went: if the routes are saved first, closing the second page leaves the issues
without a reason; if the issues are created on the second page, closing it leaves the special route without an issue.
With the modal, routes, reasons and issues go in one submit, inside one transaction: all or nothing.

## ✨ Changes

### 1. One save for both views, all or nothing

**File:** `logistics/views.py`

`assign_routes` and `assign_routes_future` had the same body copied. Now each one only builds its queryset and calls
`_assign_routes_page`, which handles the POST, the product filter and the render. The POST goes to
`_save_assigned_routes`:

1. It reads every `sp-<id>` with a value, loading the subscription products and the routes in one query each.
2. It validates before writing: a route that does not exist, or a subscription going to a special route without
   `issue-notes-<subscription id>`, is an error.
3. With no errors, it saves the routes and calls `create_issue_for_special_route` once per subscription with all its
   special route numbers, inside `transaction.atomic()`. If the helper returns `None` (the issue status or subcategory
   from the settings does not exist), it raises `_SpecialRouteIssueNotCreated` and everything is rolled back: this
   screen must not leave a special route without its issue.

On error nothing is saved and the page is rendered again with what was typed (`form_route`, `form_message`,
`form_instructions` on each row, and the reasons in `issue_notes`), and the modal opens again. On success it redirects
to `request.get_full_path()`, which fixes `assign_routes_future` (it redirected to `assign_routes`) and keeps the
product filter.

The "Route does not exist" message used to wrap an already formatted string in `_()`, so it was never translated; now
it formats the translated string.

### 2. The reasons modal

**File:** `logistics/templates/assign_routes.html`

- Each row carries `data-subscription-id`, `data-contact-name` and `data-product-name`; the route input has the
  `route-input` class.
- On submit, if any row has a special route, the JS groups those rows by subscription, builds one required textarea
  per subscription (`issue-notes-<id>`) inside the form, and opens the modal instead of submitting. "Confirm and save"
  checks the form with `reportValidity()` and submits it; "Back" or closing the modal saves nothing.
- The list is rebuilt on every submit, keeping what was typed: a required textarea left in the form for a row that no
  longer goes to a special route would block the submit.
- For long lists: the modal is `modal-dialog-scrollable` (header and buttons stay in view), its title shows how many
  subscriptions there are, and a "Same reason for all of them" field copies its text into the empty reasons.
- A warning above the table says that a special route creates the issue and asks for the reason.

### 3. Translations

**File:** `locale/es/LC_MESSAGES/django.po`

Ten new entries, added by hand (`makemessages -l es` rewrites thousands of lines). Three existing strings are reused:
the success messages and "Route does not exist".

## 📁 Files Modified

- **`logistics/views.py`** — `_save_assigned_routes`, `_assign_routes_page`; the two views use them
- **`logistics/templates/assign_routes.html`** — row data, the modal and its JS, the warning
- **`locale/es/LC_MESSAGES/django.po`** — the translations
- **`CHANGELOG.md`** — the entry

## 📁 Files Created

- **`tests/test_assign_routes_special_routes.py`** — eight tests: normal route, one issue per subscription, missing
  reason, route that does not exist, missing subcategory, the future view, the product filter, the row data

## 🧪 Manual Testing

1. **Happy path:**
   - In "Assign routes", type a special route in the two rows of a subscription and a normal route in another one.
     Click "Send".
   - **Verify:** the modal lists that subscription once, with both products. Write a reason and confirm. The routes are
     saved, the message lists the special routes, and the contact has one "not delivered" issue, unassigned, with the
     reason as its notes.
2. **Closing the modal (edge case):**
   - Type a special route, click "Send" and close the modal.
   - **Verify:** nothing is saved; the page still has what was typed.
3. **Empty reason (edge case):**
   - Confirm with a reason empty.
   - **Verify:** the browser points at the empty field and nothing is sent.
4. **Many rows:**
   - Type a special route in 50 rows, click "Send", write in "Same reason for all of them" and copy it.
   - **Verify:** the buttons stay in view, the title shows 50, and only the empty reasons are filled.
5. **Future subscriptions:**
   - Do the happy path in "Route future subscriptions".
   - **Verify:** after saving it comes back to the same page.

## 📝 Deployment Notes

- No migrations. Compile the translations.
- The issue uses `ISSUE_SUBCATEGORY_NOT_DELIVERED` and `ISSUE_STATUS_UNASSIGNED`. If an installation lacks either
  slug, assigning a special route now fails with an error and saves nothing, instead of saving the route without an
  issue. Rerouting (`change_route`, `change_subscription_routes`) still skips the issue silently in that case.
- Rerouting keeps its reason optional, with an automatic note. Making it required too is a separate decision.

## 🎓 Design Decisions

- **Ask before saving, in the same submit.** Any two-step flow can be abandoned between the steps. A modal inside the
  form plus a server-side check gives one atomic save with no intermediate state.
- **The server does not trust the modal.** If the JS fails or the form is posted by hand, the required reason is
  checked again and nothing is saved without it.
- **One issue per subscription.** Each weekday is a row, so one issue per row would give five issues to a five-day
  subscription; this matches `change_subscription_routes`.

---

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-1-incidencia-rutas-especiales-al-asignar
- **Type:** Feature
- **Modules affected:** logistics, locale
