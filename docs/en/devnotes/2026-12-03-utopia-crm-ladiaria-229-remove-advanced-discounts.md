# Remove advanced discounts

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#229
- **Type:** Removal (dead code)
- **Component:** Core Models, Core Utils (price rules), Core Admin, Support (retention, sales records)
- **Impact:** Product admin, data model (two tables dropped)

## 🎯 Summary

The `AdvancedDiscount` model and the "Advanced discount" product type (`"A"`) came in as "WIP advanced discount" in
March 2022 and were never finished. Billing never applied them: `calc_price_from_products` collected type `"A"`
products in `advanced_discount_list` and never used that list; the only code that applied them lived in
`archive/tests/old_bill_subscription.py`. A product of that type discounted nothing. This removes the model, its admin,
the product type and every place that checked for it, with a migration that stops instead of deleting data if an
installation has any.

## ✨ Changes

### 1. Model, admin and choices

**Files:** `core/models.py`, `core/admin.py`, `core/choices.py`

- `AdvancedDiscount` and its admin registration are gone.
- `DISCOUNT_VALUE_MODE_CHOICES` and `DISCOUNT_PRODUCT_MODE_CHOICES` are gone: only that model used them.
- `Product.ProductTypeChoices.ADVANCED_DISCOUNT` is gone, and so is the sentence of the "Type" help text that named it.
- `PriceRule.products_not_pool` limited its choices to types `"DSAP"`; now `"DSP"`.

### 2. Billing

**File:** `core/utils.py` → `calc_price_from_products`

The unused `advanced_discount_list`, its debug print and the `elif product.type == 'A'` branch are gone. Discounts are
`('D', 'P')`. Prices do not change: the removed branch did nothing.

### 3. Retention and sales records

**Files:** `support/views/subscriptions.py`, `support/templates/validate_subscription_sales_record.html`,
`support/templates/sales_record_create.html`, `support/templates/contact_detail/tabs/includes/_subscription_icons.html`

- The retention discount list filters `type__in=["D", "P"]`.
- The three templates showed the "Discount" wallet icon for `"D"` or `"A"`. They now show it for `"D"` or `"P"`: a
  percentage discount was shown as a "Paper product".

### 4. Migration

**File:** `core/migrations/0136_remove_advanced_discount.py`

```python
def check_no_advanced_discounts(apps, schema_editor):
    ...
    if products or advanced_discounts:
        raise RuntimeError("Advanced discounts are being removed, but this database still has ...")
```

It runs first, then alters `Product.type` and `PriceRule.products_not_pool` (no SQL) and deletes the model, which drops
`core_advanceddiscount` and `core_advanceddiscount_find_products`.

## 📁 Files Modified

- **`core/models.py`** — model, product type, help text, `products_not_pool`
- **`core/admin.py`** — admin registration
- **`core/choices.py`** — the two discount mode choices
- **`core/utils.py`** — `calc_price_from_products`
- **`support/views/subscriptions.py`** — retention discount list
- **`support/templates/…`** — the three discount icons
- **`locale/es/LC_MESSAGES/django.po`** — removed the unused strings and updated the "Type" help text, by hand

## 📁 Files Created

- **`core/migrations/0136_remove_advanced_discount.py`**

## 🗑️ Files Removed

- **`archive/tests/old_bill_subscription.py`** — the old billing function, the only code that applied advanced
  discounts. Nothing imports it. `archive/tests/helpers.py` stays.

## 📚 Technical Details

- **Data checked before removing:** in la diaria's production on 2026-12-02 there were 0 type `"A"` products, 0 in
  subscriptions, 0 invoice items, 0 price rules producing them and 0 `AdvancedDiscount` rows.
- **Not the same `"A"`:** `Subscription.type == "A"` is an affiliate subscription and `card_type == "A"` is Amex. Only
  the **product** type `"A"` is removed.
- The old devnotes that mention `["D", "P", "A"]` are left as they were: they describe the code at the time.

## 🧪 Manual Testing

1. **Migrate a clean database (happy path):**
   - Run `python manage.py migrate core`.
   - **Verify:** `0136` applies, and the product admin no longer offers "Advanced discount" as a type.
2. **Migrate with data (edge case):**
   - Before migrating, create a product of type `"A"`.
   - **Verify:** the migration fails with a message naming the product ids, and nothing is deleted. After changing the
     product's type, it applies.
3. **Percentage discount icon:**
   - Open a contact with a subscription that has a percentage discount.
   - **Verify:** the discount shows the wallet icon, not the newspaper one.

## 📝 Deployment Notes

- **Upgrade note for other installations:** before migrating, change the type of any product of type "Advanced
  discount" and delete the `AdvancedDiscount` rows. Otherwise migration `0136` stops with a message, and nothing is
  deleted.
- Compile the translations (`compilemessages`).
- Goes with la diaria's MR on the same branch, which removes `"A"` from its own discount lists. Deploy both together.

---

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** utopia-crm-ladiaria-229-sacar-descuentos-avanzados
- **Type:** Removal (dead code)
- **Modules affected:** core, support, locale, archive
