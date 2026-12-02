# "Other" products never count toward quantity discounts

- **Date:** 2026-12-02
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#90
- **Type:** Bug Fix
- **Component:** Core Utils (price rules), Core Models
- **Impact:** Billing, Product admin

## 🎯 Summary

Quantity discounts are price rules in "Pool OR Any" mode: they count every product of the subscription that is not
"Excluded from general discounts" (`has_implicit_discount`). An "Other" product (a book, a donation) is charged apart,
per copy, with no discounts, yet it was counted unless someone remembered to check that box. A book added without it
turned a one-product subscription into a "two products" one and gave it the quantity discount. Now `process_products`
never counts an "Other" product in that mode, checked or not.

## ✨ Changes

### 1. Price rules in "Pool OR Any" mode

**File:** `core/utils.py` → `process_products`

```python
if pricerule.wildcard_mode == "pool_or_any":
    if not input_product.has_implicit_discount and input_product.type != Product.ProductTypeChoices.OTHER:
        ...
```

The other modes, which count the products in the rule's own pool, are unchanged: a rule that names an "Other" product
in its pool still counts it.

### 2. Help texts

**Files:** `core/models.py`, `core/migrations/0135_product_type_help_text.py`, `locale/es/LC_MESSAGES/django.po`

- **Type:** an "Other" product is never counted toward discounts for several products.
- **Excluded from general discounts:** asks to check it on one-shot *subscription* products, like a course, which
  still count unless checked; it says that "Other" products behave like this already, checked or not.

## 📁 Files Modified

- **`core/utils.py`** — the condition in `process_products`
- **`core/models.py`** — the two help texts
- **`locale/es/LC_MESSAGES/django.po`** — their translations, by hand

## 📁 Files Created

- **`core/migrations/0135_product_type_help_text.py`** — help texts only, no SQL
- **`tests/test_quantity_discount_other_products.py`** — a hand-built "exactly 2, any product" rule: two subscription
  products get it, a subscription product plus a book does not, and a book does not turn two products into three.
  The last two fail without the change

## 📚 Technical Details

- **Who changes price:** a subscription that got a quantity discount only because of an "Other" product without the
  box loses it from its next invoice. In la diaria's production on 2026-12-02 there was one active "Other" product
  without the box, and no active subscription had it.
- `calc_price_from_products` already charged "Other" products apart, with no discounts: this makes the rule count
  agree with the price.

## 🧪 Manual Testing

1. **A book does not trigger the discount:**
   - On a subscription with a single subscription product, add an "Other" product without "Excluded from general
     discounts".
   - **Verify:** the price is the sum of both, with no quantity discount.
2. **Two subscription products (edge case, unchanged):**
   - Add a second subscription product.
   - **Verify:** the quantity discount appears, and the book is still not discounted.

## 📝 Deployment Notes

- Migration `0135`: help texts only.
- Compile the translations (`compilemessages`).
- Goes with la diaria's MR on the same branch (a test with the real price rules); no code dependency.

## 🚀 Future Improvements

- Rename the `has_implicit_discount` column (it/utopia-crm-ladiaria#90, step 2).

---

- **Date:** 2026-12-02
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** utopia-crm-ladiaria-90-otro-no-cuenta-por-cantidad
- **Type:** Bug Fix
- **Modules affected:** core, locale
