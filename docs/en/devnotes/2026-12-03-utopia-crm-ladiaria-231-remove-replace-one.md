# Remove the "Replace one" price rule mode

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#231
- **Type:** Refactor (dead code)
- **Component:** Core Models, Core Utils (price rules), Core Admin
- **Impact:** Price rule admin, data model (one column dropped)

## 🎯 Summary

Documenting price rules (it/utopia-crm-ladiaria#230) showed that mode 2, "Replace one", never worked:
`process_products` did `products_in_list_and_pool[0][1]` on a `Product`, which raised `TypeError` as soon as such a rule
matched, and it put `choose_one_product` in the output instead of a resulting product. No rule in la diaria's
production used it. This change removes the mode, its `choose_one_product` field and its branch in `process_products`,
with a migration that stops instead of dropping data if an installation has a rule that uses them.

The other unused options (`pool_and_any`, `products_not_pool`, `ignore_product_bundle`) stay: they work as documented.

## ✨ Changes

### 1. Model, choices and admin

**Files:** `core/models.py`, `core/choices.py`, `core/admin.py`

- `PriceRule.choose_one_product` is gone.
- `PRICERULE_MODE_CHOICES` keeps 1 ("Replace them") and 3 ("Add"); a comment says 2 is not to be reused.
- The help text of `mode` no longer mentions "Replace one".
- The "Not in use" section of the admin form is gone.

### 2. Price calculation

**File:** `core/utils.py` → `process_products`

The `mode == 2` branch is gone. Modes 1 and 3 are unchanged, so no price changes.

### 3. Migration

**File:** `core/migrations/0138_remove_pricerule_replace_one.py`

A `RunPython` first raises `RuntimeError`, listing the rule ids, if any rule has `mode=2` or a `choose_one_product`.
Then it drops the column from `PriceRule` and from its history table, and updates the `mode` choices.

### 4. Docs and translations

**Files:** `docs/en/price_rules.md`, `docs/es/reglas_de_precio.md`, `locale/es/LC_MESSAGES/django.po`

The docs drop mode 2 from the flowchart, the steps and the fields, and show la diaria's rules after the data change
of the same day (see Deployment Notes). Four translation entries are removed and the `mode` help text is shortened.

## 📁 Files Modified

- **`core/models.py`** — `choose_one_product` removed; `mode` help text
- **`core/choices.py`** — mode 2 removed from the choices
- **`core/utils.py`** — the mode 2 branch removed from `process_products`
- **`core/admin.py`** — the "Not in use" section removed
- **`locale/es/LC_MESSAGES/django.po`** — the translations
- **`tests/test_pricerule_help_texts.py`** — mode 2 and `choose_one_product` are gone
- **`docs/en/price_rules.md`**, **`docs/es/reglas_de_precio.md`** — the docs
- **`CHANGELOG.md`** — the entry

## 📁 Files Created

- **`core/migrations/0138_remove_pricerule_replace_one.py`** — the guard and the column removal

## 🧪 Manual Testing

1. **Nothing changes for the rules in use:**
   - Open a subscription with five weekdays and another with two products.
   - **Verify:** the prices are the same as before.
2. **The guard stops the migration (edge case):**
   - In a test database, set `mode=2` on a rule and run `migrate core 0138`.
   - **Verify:** it stops with `RuntimeError` naming the rule, and nothing is dropped.

## 📝 Deployment Notes

- Migration `0138`: drops `choose_one_product_id` from `core_pricerule` and `core_historicalpricerule` (empty in la
  diaria's production, checked on 2026-12-03).
- Same day, in la diaria's production data (no code): rule 11 ("more than 3 → quantity discount from 3") was
  deactivated, since rule 13 adds the same product whenever 11 matches, and the decorative lists of rules 12 and 13
  were emptied. A script compared the price of every active subscription before and after: none changed.
- la diaria's `core_pricerule` fixture follows both changes (it/utopia-crm-ladiaria MR).

---

- **Date:** 2026-12-03
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** utopia-crm-ladiaria-231-sacar-reemplaza-uno
- **Type:** Refactor
- **Modules affected:** core, locale, docs
