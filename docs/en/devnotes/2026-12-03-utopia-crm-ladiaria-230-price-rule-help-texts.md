# Price rules: help texts on every field, a sectioned form and a link to how they work

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#230
- **Type:** UX Improvement
- **Component:** Core Models, Core Admin, Documentation
- **Impact:** Price rule admin

## 🎯 Summary

Price rules decide the price of every subscription with weekday products or more than one product, but nobody who had
not read `process_products` could predict what a rule does: no field had a help text, the labels were the field
names ("Products pool", "Wildcard mode") and the choices were cryptic ("Pool OR Any"). The algorithm was written down
nowhere. This change gives every `PriceRule` field a label that says what it does and a help text checked against
`core.utils.process_products`, renames the choices, splits the admin form into sections with a short explanation and
a link to the documentation, and adds that documentation: `docs/en/price_rules.md` and `docs/es/reglas_de_precio.md`,
with diagrams and worked examples. Rules behave exactly as before.

## ✨ Changes

### 1. Labels and help texts

**File:** `core/models.py` → `PriceRule`

| Field | Label | What the help text says |
|---|---|---|
| `active` | Active | Only active rules apply; toggling changes prices from the next invoice and when selling |
| `priority` | Order | Lowest first; each rule sees what the earlier ones left; bundling rules first; empty last |
| `notes` | Notes | For people; the CRM does not read them |
| `wildcard_mode` | What it counts | Empty: only the list. Every product: ignores the list, what does not count. One plus any: ignores amount and mode |
| `products_pool` | Products it looks for | What it counts; decorative with "Every product" |
| `amount_to_pick_condition` | Comparison | Exactly / More than |
| `amount_to_pick` | How many | Ignored with "One it looks for, plus any other product" |
| `mode` | What it does | Replace them / Add; "Replace one" does not work |
| `resulting_product` | Resulting product | What gets priced; copies of one product; required in practice |
| `products_not_pool` | Products that block it | Skips the rule if present or made by an earlier rule |
| `ignore_product_bundle` | Bundles that skip it | Skips the rule on an exact match |
| `choose_one_product` | Product to replace | Only for "Replace one"; leave it empty |

The `TODO: describe this field` comments and the outdated comments are replaced by the help texts. The help text of
`Product.has_implicit_discount` named the old choice ("Pool OR Any"); it now says "price rules that count every
product".

### 2. Choices

**File:** `core/choices.py`

| Old | New |
|---|---|
| Replace all | Replace them with the resulting product |
| Replace one | Replace one (does not work) |
| Add new | Add the resulting product |
| Pool OR Any | Every product of the subscription (ignores the list) |
| Pool AND Any | One it looks for, plus any other product |
| Equal than | Exactly |
| Greater than | More than |

The stored values do not change.

### 3. Admin form

**Files:** `core/admin.py` → `PriceRuleAdmin`, `settings.py`

- Sections: general (active, order, notes), "What it looks for", "What it does", "When it is skipped" (collapsed) and
  "Not in use" (collapsed).
- The first section's description explains price rules in two sentences and links to `settings.PRICE_RULES_HELP_URL`,
  which defaults to `docs/en/price_rules.md` on GitHub. An installation points it to its own manual.
- The list also shows "What it counts" and "Comparison".

### 4. Documentation

**Files:** `docs/en/price_rules.md`, `docs/es/reglas_de_precio.md`

The real algorithm, step by step, with a Mermaid flowchart; where `process_products` is called; the one-percentage-
discount-per-invoice effect in `calc_price_from_products`; every field; la diaria's six rules as an example; worked
examples checked by running `process_products`; and the pitfalls.

### 5. Translations

**File:** `locale/es/LC_MESSAGES/django.po`

33 entries added by hand (`makemessages -l es` rewrites thousands of lines), one replaced and the seven old choice
labels removed: nothing else used them.

## 📁 Files Modified

- **`core/models.py`** — labels and help texts of `PriceRule`; the help text of `has_implicit_discount`
- **`core/choices.py`** — the price rule choices
- **`core/admin.py`** — sections, description and link, list columns
- **`settings.py`** — `PRICE_RULES_HELP_URL`
- **`locale/es/LC_MESSAGES/django.po`** — the translations
- **`CHANGELOG.md`** — the entry

## 📁 Files Created

- **`core/migrations/0137_pricerule_help_texts.py`** — labels, help texts and choices only, no SQL
- **`tests/test_pricerule_help_texts.py`** — every editable field is on the form, each one has a help text, and the
  form links to the setting's URL
- **`docs/en/price_rules.md`**, **`docs/es/reglas_de_precio.md`** — how price rules work

## 📚 Technical Details

Found while reading `process_products`, and documented instead of fixed (it/utopia-crm-ladiaria#231):

- **Mode 2 is broken:** `products_in_list_and_pool[0][1]` indexes a `Product` and raises `TypeError` when such a rule
  matches. No rule in la diaria's production uses it.
- **`pool_and_any`, `products_not_pool`, `ignore_product_bundle` and `choose_one_product`** are not used in production
  either (counted on 2026-12-03).
- **With `pool_or_any`, `products_pool` is ignored**, and a `D`/`P` product without a target counts as a product.
- **In la diaria's data, one rule is redundant** ("more than 3" adds the same product as "more than 2").

## 🧪 Manual Testing

1. **The form explains itself:**
   - Open any price rule in the admin, in Spanish.
   - **Verify:** every field shows its help text, the form is in sections, and the description at the top links to
     the documentation.
2. **The link follows the setting:**
   - Set `PRICE_RULES_HELP_URL` in `local_settings.py` and reload the form.
   - **Verify:** the link points to the new URL.
3. **Nothing else changes (edge case):**
   - Save a rule without touching anything, then check the price of a subscription with five weekdays.
   - **Verify:** it saves as before and the price is the same.

## 📝 Deployment Notes

- Migration `0137`: labels, help texts and choices only (`sqlmigrate` prints no SQL).
- Compile the translations (`compilemessages`).
- Optional: `PRICE_RULES_HELP_URL` in `local_settings.py`.

## 🚀 Future Improvements

- Remove what is not used, and mode 2, which does not work (it/utopia-crm-ladiaria#231).
- Rename `priority` to `order`: it is not related to the product's billing priority.

---

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** utopia-crm-ladiaria-230-ayuda-reglas-de-precio
- **Type:** UX Improvement
- **Modules affected:** core, locale, docs
