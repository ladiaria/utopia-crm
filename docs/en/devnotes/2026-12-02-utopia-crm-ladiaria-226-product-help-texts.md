# Help texts on every product field

- **Date:** 2026-12-02
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#226, it/utopia-crm-ladiaria#90 (step 1)
- **Type:** UX Improvement
- **Component:** Core Models
- **Impact:** Product admin

## 🎯 Summary

The product form could not be used without knowing the CRM beforehand: most fields had no help text, and what each
one decides lived only in la diaria's internal wiki. Every field on the form now says what it decides and, where it
matters, what happens when it is changed on a product that is already sold. Every text was checked against the code
before writing it.

`has_implicit_discount` also gets the first step of it/utopia-crm-ladiaria#90: its label said something other than
what it does, so it is now shown as **"Excluded from general discounts"**, with a help text. The column keeps its
name; renaming it is a separate, costlier step.

## ✨ Changes

### 1. Help texts

**File:** `core/models.py` → `Product`

| Field | What the help text says |
|---|---|
| `name` | Shown on invoices and lists; issued invoices keep the old name |
| `slug` | Code and other systems find the product by it: changing it disconnects the product |
| `active` | Some screens only show active products; it does not take the product off invoices; to stop offering it, uncheck "Allow offer" |
| `price` | Per month (multiplied by the months billed together in "Per frequency" mode); per copy, with no discounts, in "Other"; applies from the next invoice |
| `type` | What each type is; advanced discounts are not applied by billing |
| `weekday` | The delivery day; logistics lists each day's deliveries with it |
| `offerable` | The screens that list it, and the sales statistics; independent from "Active" |
| `has_implicit_discount` | See section 2 |
| `billing_priority` | The invoice takes address and route from the lowest number; no ties between active billing products |
| `temporary_discount_months` | Removed by itself after being billed that many months |
| `target_product` | Adds: without one, a percentage discount applies to the whole subscription, except excluded products |
| `cms_subscription_type` | Rewritten: the website plan's name; only the MercadoPago product sync reads it |
| `internal_code` | For your own use; searchable in the list, nothing else reads it |
| `billing_days`, `renewal_type`, `subscription_period` | Informative: the subscription's values are the ones that count |
| `duration_months` | Corporate subscriptions' end date; MercadoPago plan frequency when product sync is on |
| `discount_category` | Adds: the retention screen offers the active "Retention" discounts |

`offerable`'s old text ("shown in the new subscription forms") was outdated: the product also shows up when editing
a subscription and when adding or changing products.

### 2. "Excluded from general discounts"

**File:** `core/models.py` → `Product.has_implicit_discount`

What the field does, verified in `core/utils.py`:

- `process_products`: in price rules with `wildcard_mode="pool_or_any"` (quantity discounts), a product with the field
  does not count.
- `calc_price_from_products`: a subscription product with the field goes to `total_affectable`, so a percentage
  discount without `target_product` (applied to `total_non_affectable`) does not reach it. Discounts that target it
  and the multi-month discount still apply.

### 3. Translations

**File:** `locale/es/LC_MESSAGES/django.po`

Nineteen entries added by hand (`makemessages -l es` rewrites thousands of lines), in the voseo of the rest of the
new UI, naming the labels as the admin shows them («Por Periodicidad», «Descuento por porcentaje»). The five
replaced entries were removed.

## 📁 Files Modified

- **`core/models.py`** — help texts and the new label of `has_implicit_discount`
- **`locale/es/LC_MESSAGES/django.po`** — the translations

## 📁 Files Created

- **`core/migrations/0134_product_help_texts.py`** — help texts and label only, no SQL
- **`tests/test_product_help_texts.py`** — every model field on the product form has a help text, and the new label

## 🧪 Manual Testing

1. **The form explains itself:**
   - Open any product in the admin, in Spanish.
   - **Verify:** every field shows its help text, and "Fuera de los descuentos generales" appears where "Tiene un
     descuento implícito" was.
2. **Nothing else changes (edge case):**
   - Save a product without touching anything.
   - **Verify:** it saves as before; prices and invoices do not change.

## 📝 Deployment Notes

- Migration `0134`: help texts and label only (`sqlmigrate` prints no SQL).
- Compile the translations (`compilemessages`).

## 🚀 Future Improvements

- Rename the `has_implicit_discount` column (it/utopia-crm-ladiaria#90, step 2), and make "Other" products never count
  toward quantity discounts regardless of the checkbox.
- The terms and conditions inline has no explanation yet.

---

- **Date:** 2026-12-02
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** utopia-crm-ladiaria-226-ayuda-ficha-producto
- **Type:** UX Improvement
- **Modules affected:** core, locale
