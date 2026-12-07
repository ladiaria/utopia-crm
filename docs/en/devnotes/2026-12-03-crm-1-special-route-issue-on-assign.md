# Assigning a special route creates the "not delivered" issue, with its reason or who assigned it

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
with the reason typed. The reason is optional: when it is empty, the automatic note says who assigned the route
(decided by logistics on 2026-12-07). That automatic note changes for rerouting too, since it uses the same helper.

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
2. It validates before writing: a route that does not exist is an error.
3. With no errors, it saves the routes and calls `create_issue_for_special_route` once per subscription with all its
   special route numbers and its `issue-notes-<subscription id>`, inside `transaction.atomic()`. If the helper returns `None` (the issue status or subcategory
   from the settings does not exist), it raises `_SpecialRouteIssueNotCreated` and everything is rolled back: this
   screen must not leave a special route without its issue.

On error nothing is saved and the page is rendered again with what was typed (`form_route`, `form_message`,
`form_instructions` on each row, and the reasons in `issue_notes`), and the modal opens again. On success it redirects
to `request.get_full_path()`, which fixes `assign_routes_future` (it redirected to `assign_routes`) and keeps the
product filter.

The "Route does not exist" message used to wrap an already formatted string in `_()`, so it was never translated; now
it formats the translated string.

### 2. The automatic note says who assigned the route

**File:** `logistics/utils.py`

Without a reason, `create_issue_for_special_route` already wrote "Generated automatically for change of route to
special route (route N)". Now, when it gets the user, it appends ". Changed by <full name or username>". The user was
already the issue's `manager`, but it did not show in the notes. The three screens use it: assign routes and both
rerouting screens.

### 3. The reasons modal

**File:** `logistics/templates/assign_routes.html`

- Each row carries `data-subscription-id`, `data-contact-name` and `data-product-name`; the route input has the
  `route-input` class.
- On submit, if any row has a special route, the JS groups those rows by subscription, builds one optional textarea
  per subscription (`issue-notes-<id>`) inside the form, and opens the modal instead of submitting. "Confirm and save"
  submits the form; "Back" or closing the modal saves nothing.
- The list is rebuilt on every submit, keeping what was typed, so a row that no longer goes to a special route does not
  send a reason.
- For long lists: the modal is `modal-dialog-scrollable` (header and buttons stay in view), its title shows how many
  subscriptions there are, and a "Same reason for all of them" field copies its text into the empty reasons.
- A warning above the table says that a special route creates the issue and that a reason can be typed.

### 4. Translations

**File:** `locale/es/LC_MESSAGES/django.po`

Ten new entries, added by hand (`makemessages -l es` rewrites thousands of lines). Three existing strings are reused:
the success messages and "Route does not exist".

## 📁 Files Modified

- **`logistics/views.py`** — `_save_assigned_routes`, `_assign_routes_page`; the two views use them
- **`logistics/utils.py`** — the automatic note names the user
- **`logistics/templates/assign_routes.html`** — row data, the modal and its JS, the warning
- **`locale/es/LC_MESSAGES/django.po`** — the translations
- **`CHANGELOG.md`** — the entry

## 📁 Files Created

- **`tests/test_assign_routes_special_routes.py`** — nine tests: normal route, one issue per subscription, without a
  reason the note names the user (by username and by full name), route that does not exist, missing subcategory, the future view, the product filter, the row data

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
3. **Empty reason:**
   - Confirm with a reason empty.
   - **Verify:** it saves, and the issue's notes are the automatic ones, ending with "Changed by" and the name of who
     assigned it. The same when rerouting to a special route without a reason.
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

## 🎓 Design Decisions

- **Ask before saving, in the same submit.** Any two-step flow can be abandoned between the steps. A modal inside the
  form plus a server-side check gives one atomic save with no intermediate state.
- **Optional reason, but who did it is always known.** It was first required; logistics preferred not to block the
  routing and to record the user when there is no reason. With the new automatic note, assigning and rerouting behave
  the same.
- **One issue per subscription.** Each weekday is a row, so one issue per row would give five issues to a five-day
  subscription; this matches `change_subscription_routes`.

---

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-1-incidencia-rutas-especiales-al-asignar
- **Type:** Feature
- **Modules affected:** logistics, locale, tests
