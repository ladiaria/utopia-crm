# One-shot texts no longer say the product is not delivered

- **Date:** 2026-12-02
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#227
- **Type:** UX Improvement
- **Component:** Core Models, Core Admin, Subscriptions
- **Impact:** Product admin, Free subscription form

## 🎯 Summary

it/utopia-crm-ladiaria#224 and #482 explained why a one-shot product needs no address with "it is not delivered".
That holds for a course, not for a book or a magazine sold as one-shot: those are delivered once, apart from the
subscription's deliveries, and their address will live in a future shipment model, not in the subscription product.
The behaviour does not change; the texts now say that a one-shot product asks no address **in the subscription**, and
that its delivery, if any, is arranged separately.

## ✨ Changes

### 1. Texts

**Files:** `core/admin.py`, `core/models.py`, `support/templates/free_subscription_form.html`

| Where | Before | Now |
|---|---|---|
| "Needs an address" (product admin) | "No: one-shot, not delivered" | "Not in the subscription: one-shot. If it is delivered, like a magazine, the address goes separately" |
| `edition_frequency` help text | "It is not delivered on paper: it never asks for an address" | "It asks no address in the subscription: if it has to be delivered, like a magazine, the delivery is arranged separately" |
| Free subscription form | "Not delivered, needs no address" | "Needs no address in the subscription" |

### 2. Docstrings

**Files:** `core/models.py` (`Product.needs_address`), `core/choices.py`

`needs_address` means "needs an address in the subscription". A one-shot product is either not delivered (a course)
or delivered apart (a book, a magazine).

## 📁 Files Modified

- **`core/admin.py`**, **`core/models.py`**, **`core/choices.py`** — texts and docstrings
- **`support/templates/free_subscription_form.html`** — the one-shot product label
- **`locale/es/LC_MESSAGES/django.po`** — the three strings, by hand
- **`tests/test_product_admin_needs_address.py`** — the new text

## 📁 Files Created

- **`core/migrations/0133_product_edition_frequency_help_text.py`** — help text only

## 🧪 Manual Testing

1. **A one-shot product in the admin:**
   - Open a product with edition frequency "One-shot".
   - **Verify:** "Needs an address" reads "No en la suscripción: es de «Única vez»…" and the edition frequency help
     says the delivery is arranged separately.
2. **A paper product (edge case, unchanged):**
   - Open a weekday product.
   - **Verify:** "Needs an address" still reads "Sí: se entrega en papel".

## 📝 Deployment Notes

- Migration `0133`: help text only, no table change.
- Compile the translations (`compilemessages`).
- Goes with la diaria's MR on the same branch (its own texts); merge this one first only for consistency, there is
  no code dependency.

---

- **Date:** 2026-12-02
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** utopia-crm-ladiaria-227-texto-unica-vez
- **Type:** UX Improvement
- **Modules affected:** core, support, locale
