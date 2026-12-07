# Corporate subscriptions: born corporate, affiliates follow their parent, and a list of them

- **Date:** 2026-12-07
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-11 (Plane)
- **Type:** Enhancement
- **Component:** Subscriptions, Core Models, Support
- **Impact:** Data Integrity, User Experience
- **Follows:** [2025-12-16-t988-corporate-affiliate-subscriptions.md](2025-12-16-t988-corporate-affiliate-subscriptions.md)

## 🎯 Summary

A corporate subscription (`type="C"`) is a contract that pays for **several** subscriptions at once: one parent
subscription in the name of whoever pays, and one affiliate (`type="A"`, `parent_subscription`) per person who uses it.
Looking at production data for CRM-11 showed the type being used for something else: 17 of the 20 active corporate
subscriptions had been switched from Normal to Corporate in the admin, almost all with one seat and no affiliates. On
top of that, affiliates did not depend on their parent at all: each one had its own mandatory end date (start plus
`Product.duration_months`), nothing ended them with the parent, and ended affiliates kept taking up seats. This change
makes a corporate subscription be born corporate, makes affiliates last exactly as long as their parent, and adds a
list of every corporate subscription with its seats and affiliates. Whether nightly billing should take corporate
subscriptions is left for a second phase, pending an answer from la diaria's finance team.

## ✨ Changes

### 1. An existing subscription can't become corporate or affiliate

**File:** `core/forms.py`

`SubscriptionAdminForm.clean_corporate_type_change()`, called from `clean()`, only looks at type **changes** on an
existing subscription:

- changing to `C` or `A` is an error: a corporate subscription is created as such from the contact, and its affiliates
  from it;
- a `C` with active affiliates can't change to another type, since it would leave them without a parent;
- any other change, and editing a subscription without changing its type, works as before. Subscriptions that are
  already `C` stay as they are.

The error goes on the `type` field. If the new optional setting `CORPORATE_SUBSCRIPTION_DOCS_URL` is set, the message
gets a link to that page (built with `format_html`, so the message is escaped). Without it, the message has no link.

### 2. Affiliates follow their corporate subscription

**Files:** `core/models.py`, `core/signals.py`

A `pre_save` on `Subscription` stores how a `C` was (`end_date`, `active`) in `instance._corporate_before`, and a
`post_save` that only acts on `type="C"` calls `Subscription.sync_affiliates_with_parent()`:

- **the parent becomes inactive** → its active affiliates are deactivated;
- **the parent gets an end date, or it changes** → active affiliates get the same one, unless they already end earlier
  (and did not have the previous parent end date);
- **the parent's end date is removed** (the unsubscription was cancelled) → affiliates that had that same date lose it.

Each affiliate is saved with `save()`, not `update()`, so its own signals run: product history and the web user sync
that removes access. A corporate subscription has only a few affiliates.

### 3. Corporate and affiliate subscriptions can only be fully unsubscribed

**Files:** `support/views/subscriptions.py`,
`support/templates/contact_detail/tabs/includes/_overview_subscription_list_item.html`,
`support/templates/book_unsubscription.html`

The replacement flows (`partial_unsubscription`, `product_change`, `book_additional_product`,
`add_retention_discount`) set an end date on the old subscription and create a new one with `updated_from`. On a
corporate subscription that would leave the affiliates hanging from the old one, which now ends them (change 2). Until
someone needs those operations on a corporate contract, they are not allowed: to change its products, it is
unsubscribed and a new one is created.

- `corporate_replacement_redirect(request, subscription)` returns, for `type` `C` or `A`, a redirect to the contact
  with an error message, and `None` otherwise. The four views call it right after loading the subscription.
  Customization packages call it from their own versions of these flows.
- The subscription card hides "Offer retention" and "Add" for `C` and `A`, and the unsubscription screen hides the
  "Partial unsubscription", "Product change" and "Add product" tabs. The seller console buttons are left as they are:
  the view stops them.

### 4. Affiliates without an end date, and only active ones take a seat

**Files:** `support/forms.py`, `support/views/subscriptions.py`,
`support/templates/subscriptions/affiliate_subscriptions.html`, `core/models.py`,
`core/migrations/0139_alter_product_duration_months.py`

- `AffiliateSubscriptionForm` drops `end_date`; `AffiliateSubscriptionCreateView.get_initial()` no longer proposes one
  from `Product.duration_months`. The screen explains in a callout that the affiliate lasts as long as the corporate
  subscription.
- `get_used_affiliate_slots()` and `get_available_affiliate_slots()` count only active affiliates. The view uses them
  instead of counting every affiliate by hand.
- An inactive corporate subscription can't get new affiliates (`dispatch` redirects with an error).
- `Product.duration_months` loses the corporate part of its `help_text`, which is why there is a migration.

The base `CorporateSubscriptionCreateView` needed no change: its form inherits from `NewSubscriptionForm`, which does
not require an end date.

### 5. Corporate subscriptions list and detail

**Files:** `support/views/corporate_subscriptions.py`, `support/urls.py`, `support/views/__init__.py`,
`support/templates/subscriptions/corporate_subscription_list.html`,
`support/templates/subscriptions/corporate_subscription_detail.html`,
`templates/components/sidebar_items/_support.html`

A new entry in the Support menu, "Corporate subscriptions", with the same permission as creating one
(`core.can_add_corporate_subscription`):

- **List** (`corporate_subscription_list`, `/support/corporate-subscriptions/`): info boxes with the totals of the
  active ones (corporate subscriptions, contracted seats, active affiliates, free slots); a table with contact,
  products, start, end ("No end date"), frequency, price (`override_price` or "By products"), payment type, next billing
  (red when overdue), contracted, active affiliates, free slots and status. Filters: active (default) or all, and search
  by contact name. Paginated by 50.
- **Detail** (`corporate_subscription_detail`): the subscription's data, its active affiliates, and apart the ones that
  already ended.

Counts come from an annotation (`Count` filtered by `active`), so the list runs a fixed number of queries whatever the
number of rows.

### 6. Translations

**File:** `locale/es/LC_MESSAGES/django.po`

The new strings, added by hand at the end (running `makemessages` renumbers the whole file).

## 📁 Files Modified

- **`core/forms.py`** — `clean_corporate_type_change` in `SubscriptionAdminForm`
- **`core/models.py`** — `sync_affiliates_with_parent`, slots count only active affiliates,
  `duration_months` help text
- **`core/signals.py`** — `pre_save` and `post_save` for corporate subscriptions
- **`support/templates/contact_detail/tabs/includes/_overview_subscription_list_item.html`**,
  **`support/templates/book_unsubscription.html`** — no replacement buttons for corporate and affiliate subscriptions
- **`support/forms.py`** — `AffiliateSubscriptionForm` without `end_date`
- **`support/views/subscriptions.py`** — `corporate_replacement_redirect` in the four replacement flows;
  `AffiliateSubscriptionCreateView`: no proposed end date, no affiliates on an
  inactive corporate subscription, slots through the model methods
- **`support/templates/subscriptions/affiliate_subscriptions.html`** — no end date field, explanatory callout
- **`support/urls.py`**, **`support/views/__init__.py`** — the two new views
- **`templates/components/sidebar_items/_support.html`** — menu entry
- **`tests/test_retention_address.py`** — its subscription is `type="N"`: the factory picks a random type, and retention
  is no longer allowed on `C` and `A`
- **`locale/es/LC_MESSAGES/django.po`**, **`CHANGELOG.md`**

## 📁 Files Created

- **`core/migrations/0139_alter_product_duration_months.py`** — `help_text` change only
- **`support/views/corporate_subscriptions.py`** — `CorporateSubscriptionListView`, `CorporateSubscriptionDetailView`
- **`support/templates/subscriptions/corporate_subscription_list.html`**
- **`support/templates/subscriptions/corporate_subscription_detail.html`**
- **`tests/test_corporate_subscriptions.py`** — 19 tests: admin type changes and the docs link, affiliates following
  the parent's end date and deactivation, the four replacement flows sending corporate and affiliate subscriptions
  back (and a normal one still getting in), slots, list permission, totals,
  fixed query count, detail, and no affiliates on an inactive corporate subscription

## 📚 Technical Details

- **Why signals and not the save of each flow:** a corporate subscription is ended from many places (the admin, the
  unsubscription flows, scheduled tasks, customization packages). The `post_save` catches all of them. Only `type="C"`
  pays the extra query in `pre_save`.
- **Existing affiliates keep their end date.** Nothing migrates their data: they follow the parent from its next end
  date or deactivation. In la diaria's production no corporate subscription had active affiliates.
- **`QuerySet.update()` does not run signals:** a corporate subscription ended with `update()` does not end its
  affiliates.

## 🧪 Manual Testing

1. **The parent ends, the affiliates follow:**
   - Create a corporate subscription with 3 seats and add two affiliates. The affiliate screen has no end date.
   - In the admin, give the corporate subscription an end date.
   - **Verify:** both affiliates have the same end date. Remove it: **verify** they lose it. Deactivate the corporate
     subscription: **verify** both affiliates are inactive.

2. **Type change blocked:**
   - In the admin, open a Normal subscription and change its type to Corporate.
   - **Verify:** the form does not save and the error is on the type field; with `CORPORATE_SUBSCRIPTION_DOCS_URL` set,
     it has the link. Changing the type of a corporate subscription with active affiliates gives the other error.

3. **Seats:**
   - Fill every seat of a corporate subscription, then deactivate one affiliate.
   - **Verify:** "Add affiliate" works again and the list shows one free slot.

4. **Only full unsubscription:**
   - On the contact of a corporate subscription, and of one of its affiliates, look at the subscription card, then open
     `/support/product_change/<id>/` by hand.
   - **Verify:** no "Add" or "Offer retention" buttons, the unsubscription screen has only the "Unsubscription" tab,
     and the URL sends back to the contact with the error message.

5. **List:**
   - Open Support › Corporate subscriptions with a user without `can_add_corporate_subscription`: **verify** 403 and no
     menu entry. With the permission: **verify** the totals and that an overdue next billing shows in red.

## 📝 Deployment Notes

- **Requires a migration** (`core.0139`): it only changes a `help_text`, it does not touch data.
- Compile the translations.
- Optional setting `CORPORATE_SUBSCRIPTION_DOCS_URL`: the page the admin error links to. la diaria points it to its
  wiki page on corporate subscriptions.
- Goes together with la diaria's customization package MR for CRM-11 (the corporate subscription creation screen).

## 🎓 Design Decisions

- **Block only the change, not the current type.** The subscriptions that already became corporate are left alone until
  finance decides what they are; blocking the current type would make them uneditable.
- **Block `A` too:** an affiliate only makes sense created from its corporate subscription, with `parent_subscription`.
- **Only full unsubscriptions (Tanya, 07/12):** moving affiliates and seats to a replacement subscription is code
  nobody asked for yet, and the price of a corporate contract may need renegotiating anyway. Unsubscribing and creating
  a new one is explicit.
- **No end date means recurring.** A corporate subscription used to be "billed once" (mandatory end date); without an
  end date it is now a contract that goes on until it is ended, and its affiliates with it.

## 🚀 Future Improvements

- Nightly billing for corporate subscriptions (phase 2 of CRM-11, after finance answers).
- If product changes or partial unsubscriptions on corporate contracts are ever needed, the new subscription must take
  over the active affiliates (`parent_subscription`), the seats and probably `override_price`.

---

- **Date:** 2026-12-07
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-11-corporativas
- **Type:** Enhancement
- **Modules affected:** Core, Support, Subscriptions
