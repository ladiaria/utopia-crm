# The next address change helper moves to logistics utils

- **Date:** 2026-12-07
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-14 (Plane)
- **Type:** Refactor
- **Component:** Logistics
- **Impact:** None on screen; enables a customization package feature

## 🎯 Summary

la diaria's route sheets (in its customization package) now show the address changes that have not run yet, with the
date of each one's next change (CRM-14). The base already computed that next change for "Route address changes", in a
private helper of `logistics/views.py`. It moves to `logistics/utils.py` as a public function, next to
`pending_address_changes` and `with_paper_products`, so the package does not import a private function from a view.

## ✨ Changes

### 1. `next_address_changes`

**Files:** `logistics/utils.py`, `logistics/views.py`

`_next_address_changes(tasks)` becomes `next_address_changes(tasks)` in `logistics/utils.py`, unchanged: for each
address change, the next pending one of the same contact, on a later date, that shares at least one product.
`assign_routes_address_changes` imports it from there. The unused imports left in the view (`Prefetch`,
`ScheduledTask`) are removed.

### 2. `with_paper_products` brings each product's address and subscription

**File:** `logistics/utils.py`

The `product_rows` prefetch adds `subscriptionproduct__address` and `subscriptionproduct__subscription` to its
`select_related`. The route sheets need both per row; without them it would be one query per product.

## 📁 Files Modified

- `logistics/utils.py`
- `logistics/views.py`
- `CHANGELOG.md`

## 🧪 Manual Testing

1. **Happy path:** open "Route address changes" with a change and its way back pending: the "Next change" column still
   shows the way back's date.
2. **Edge case:** a change with no later change for the same products shows no next change.

`tests.test_address_change_routes` (34 tests) passes. la diaria's route sheet tests cover the new use.

## 📝 Deployment Notes

- No migrations required.
- Merge before la diaria's CRM-14 MR, which imports `next_address_changes`.

---

- **Date:** 2026-12-07
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-14-cambios-direccion-planillas
- **Type:** Refactor
- **Modules affected:** logistics
