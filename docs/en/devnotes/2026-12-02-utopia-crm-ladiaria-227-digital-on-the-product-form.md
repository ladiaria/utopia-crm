# "Digital" and "Needs an address" on the product form

- **Date:** 2026-12-02
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#227
- **Type:** UX Improvement
- **Component:** Core Admin
- **Impact:** Product admin

## 🎯 Summary

A gap left by it/utopia-crm-ladiaria#224. Whether a product needs an address is decided by `Product.needs_address`
(neither digital nor one-shot), but the product form did not show it, and `ProductAdmin` never had `digital` in its
`fieldsets`: a product could not be marked as digital from the admin, and the help text added to `digital` in #224
was never shown. The form now shows "Digital" and a read-only "Needs an address" that states the result and why.

## ✨ Changes

### 1. "Digital" on the form

**File:** `core/admin.py` → `ProductAdmin`

`digital` goes into the "Information" fieldset, after `type`, and into `list_filter`. Customization packages that
build their fieldsets from `ProductAdmin.fieldsets` (la diaria's `LadiariaProductAdmin`) get it as well.

### 2. "Needs an address", read-only

**File:** `core/admin.py` → `ProductAdmin.needs_address_display`

A read-only field right after "Digital", with the reason in the value, since Django shows no help text for read-only
callables:

| Product | Shows |
|---|---|
| Not saved yet | "Calculated when the product is saved" |
| Delivered on paper | "Yes: delivered on paper" |
| Digital | "No: digital, delivered to the email" |
| One-shot | "No: one-shot, not delivered" |

It shows what is saved: changing "Digital" or "Edition frequency" updates it after saving.

### 3. Translations

**File:** `locale/es/LC_MESSAGES/django.po`

Five new strings, added by hand (`makemessages -l es` rewrites thousands of lines).

## 📁 Files Modified

- **`core/admin.py`** — `digital` in the fieldsets and the list filter; `needs_address_display`
- **`locale/es/LC_MESSAGES/django.po`** — the five strings

## 📁 Files Created

- **`tests/test_product_admin_needs_address.py`** — "Digital" on the form, the three reasons, and the add page

## 🧪 Manual Testing

1. **A course:**
   - Open a product with edition frequency "One-shot".
   - **Verify:** "Digital" is unchecked and "Needs an address" reads "No: one-shot, not delivered".
2. **Changing Digital:**
   - On a paper product, check "Digital" and save.
   - **Verify:** "Needs an address" changes from "Yes" to "No: digital, delivered to the email".
3. **New product:**
   - Open "Add product".
   - **Verify:** "Needs an address" reads "Calculated when the product is saved".

## 📝 Deployment Notes

- No database migrations required.
- Compile the translations (`compilemessages`).

---

- **Date:** 2026-12-02
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** utopia-crm-ladiaria-227-digital-en-la-ficha
- **Type:** UX Improvement
- **Modules affected:** core (admin), locale
