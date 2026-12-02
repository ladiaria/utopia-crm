# One-shot products need no address

- **Date:** 2026-12-02
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#224
- **Type:** Enhancement
- **Component:** Core Models, Subscriptions
- **Impact:** Product sale forms, Billing data, Product admin

## 🎯 Summary

The forms that book products onto a subscription asked for an address for every product with `digital=False`. A
subscription product with the one-shot edition frequency (a course, for instance) is not digital, but it is not
delivered either, so the forms asked for an address nobody would use. Billing already sent those invoices to the
contact's email (`edition_frequency == 4 or digital` in `get_billing_data_by_priority`), so the rule "which products
are delivered on paper" was written in several places, each one its own way.

The rule now lives in one place: `Product.needs_address`, true when the product is neither digital nor one-shot, with
`Product.objects.needs_address()` for querysets. Every form that asks for an address and the billing data ask it. The
`digital` and `edition_frequency` fields get help texts that say what they decide.

## ✨ Changes

### 1. One rule for "delivered on paper"

**Files:** `core/choices.py`, `core/models.py`, `core/managers.py`

```python
PRODUCT_EDITION_FREQUENCY_ONE_SHOT = 4


class Product(models.Model):
    @property
    def needs_address(self):
        return not self.digital and self.edition_frequency != PRODUCT_EDITION_FREQUENCY_ONE_SHOT
```

`ProductManager.needs_address()` is the queryset version: `filter(digital=False).exclude(edition_frequency=4)`.
`exclude` keeps the products with no edition frequency, as the property does. The named constant replaces the bare
`4` where this change touches it.

### 2. Billing data

**File:** `core/models.py` → `Subscription.get_billing_data_by_priority`

`if (sp.product.edition_frequency == 4 or sp.product.digital)` becomes `if not sp.product.needs_address`. Same
behaviour; the TODO asking to explain the hardcoded `4` goes away.

### 3. The forms that ask for an address

**Files:** `support/views/subscriptions.py`, `support/templates/new_product_address.html`,
`support/templates/add_retention_discount.html`, `support/templates/book_additional_product.html`,
`support/templates/book_product_change.html`, `support/templates/free_subscription_form.html`

- `new_products_from_post` (additional product, product change, retention) and
  `FreeSubscriptionMixin.collect_products_from_post` ask `product.needs_address` instead of `not product.digital`.
- The templates render the address selector and `data-needs-address` from the same property.
- The free subscription form shows "Not delivered, needs no address" for a one-shot product, next to the existing
  "Delivered by email, needs no address" for a digital one. Its JS class `digital_product` becomes
  `no_address_product`, since it now marks both.
- What only *displays* "digital" (the subscription icons, the sales record screens, the logistics product filter)
  still reads `digital`.

### 4. Help texts

**Files:** `core/models.py`, `core/migrations/0132_product_digital_edition_frequency_help_text.py`,
`locale/es/LC_MESSAGES/django.po`

- **Digital:** delivered to the email, never asks for an address, and when it is the first product by billing
  priority the invoice goes to the email.
- **Edition frequency:** a one-shot product is billed once and removed from the subscription after that invoice; it is
  not delivered on paper, never asks for an address, and its invoice goes to the email.

The Spanish translations were added to the `.po` by hand: `makemessages -l es` rewrites thousands of lines and pulls
in strings from other branches. The rest of the product fields get their help texts in it/utopia-crm-ladiaria#226.

## 📁 Files Modified

- **`core/choices.py`** — `PRODUCT_EDITION_FREQUENCY_ONE_SHOT`
- **`core/managers.py`** — `ProductManager.needs_address()`
- **`core/models.py`** — `Product.needs_address`, help texts, `get_billing_data_by_priority`
- **`support/views/subscriptions.py`** — the two functions that read products and addresses from the POST
- **`support/templates/new_product_address.html`**, **`add_retention_discount.html`**,
  **`book_additional_product.html`**, **`book_product_change.html`**, **`free_subscription_form.html`** — selector
  and `data-needs-address` from the property
- **`locale/es/LC_MESSAGES/django.po`** — three new strings
- **`tests/test_retention_address.py`**, **`tests/test_subscription_validation.py`** — a one-shot product in the
  retention and free subscription forms

## 📁 Files Created

- **`core/migrations/0132_product_digital_edition_frequency_help_text.py`** — help texts only, no table change
- **`tests/test_product_needs_address.py`** — the property, the queryset and the billing address

## 📚 Technical Details

- **Why a property and not a field:** today every subscription product with the one-shot frequency is a course, and
  what is one-shot *and* delivered (books, magazines) is an "other" product sold through other screens. A field
  ("delivered to an address") would add a third flag that could contradict `digital` and `edition_frequency`. If a
  delivered one-shot subscription product ever appears, the property becomes a field and the callers do not change.
- **Customization packages** that decided "needs an address" with `digital` should ask `needs_address` too (la
  diaria's package does it in the same change).

## 🧪 Manual Testing

1. **A course in Agregar producto / retention:**
   - On a subscription, check a subscription product with edition frequency "One-shot".
   - **Verify:** no address selector appears, the form submits, and the new subscription product has no address.
2. **Paper still needs its address:**
   - Check a paper product next to the course and leave its address empty.
   - **Verify:** the form does not submit, and the error names the paper product.
3. **Free subscription:**
   - Open the free subscription form for a contact with addresses.
   - **Verify:** the course reads "Not delivered, needs no address"; a digital product still reads "Delivered by email".
4. **Product admin:**
   - Open any product.
   - **Verify:** "Digital" and "Edition frequency" show their help texts (in Spanish once translations are compiled).

## 📝 Deployment Notes

- **Migration required** (`0132`): it only alters the help texts, no table change.
- **Compile the translations** (`compilemessages`) for the Spanish help texts.
- Goes together with the la diaria package change for it/utopia-crm-ladiaria#224, which uses
  `Product.objects.needs_address()` and `PRODUCT_EDITION_FREQUENCY_ONE_SHOT`: **merge this one first**.

## 🚀 Future Improvements

- Help texts for every product field (it/utopia-crm-ladiaria#226).
- Other bare `edition_frequency == 4` checks (the one-shot tag in `core/models.py`, discounts in `core/utils.py`,
  invoicing) could use the named constant.

---

- **Date:** 2026-12-02
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** utopia-crm-ladiaria-224-cursos-sin-direccion
- **Type:** Enhancement
- **Modules affected:** core, support, locale
