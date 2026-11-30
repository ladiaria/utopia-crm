# Translate the "Paid on" invoice status

- **Date:** 2026-11-30
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#208
- **Type:** Bug fix
- **Component:** Invoicing
- **Impact:** Invoice status text

## 🎯 Summary

`Invoice.get_status()` built its "paid" text as `_("Paid on {}".format(self.payment_date))`. The date was formatted
into the string **before** the translation lookup, so the lookup searched for `Paid on 2026-11-28`, found no
`msgid`, and returned the English text. The `Paid on {}` entry in the `.po` was never used.

It showed up in a report from the data team: invoices collected by MercadoPago (or any automatic debit) always have a
`payment_date`, so they read "Paid on AAAA-MM-DD", while paid invoices without a date read «Pago». They looked like two
different states, and that made a separate bug in a ladiaria CSV report (which counted only `paid`, not `debited`)
look like a status problem.

## ✨ Changes

### 1. Translate first, then format

**File:** `invoicing/models.py`

```python
return _("Paid on {}").format(self.payment_date)
```

### 2. Spanish wording

**File:** `locale/es/LC_MESSAGES/django.po`

`Paid on {}` is translated as «Pago el {}» instead of «Pago en {}»: with a date, «el» is the natural Spanish
preposition.

## 📁 Files Modified

- **`invoicing/models.py`**: `Invoice.get_status()`
- **`locale/es/LC_MESSAGES/django.po`**: the `Paid on {}` translation
- **`CHANGELOG.md`**: entry for this change

## 🧪 Manual Testing

1. **Happy path:**
   - Compile messages (`python manage.py compilemessages -l es`) and open a contact with an invoice collected by
     MercadoPago
   - **Verify:** its status reads «Pago el AAAA-MM-DD»
2. **Edge case:**
   - Open a paid invoice with no payment date
   - **Verify:** its status still reads «Pago»
3. **Status unchanged:**
   - Canceled, uncollectible, overdue and pending invoices
   - **Verify:** they read as before

## 📝 Deployment Notes

- No migrations
- Compile the translations on deploy, as with any `.po` change

## 🎓 Design Decisions

- **Only this string:** the base has other `_("...".format(...))` calls with the same problem (e.g. `"{} months"` in
  `core/models.py`, messages in `support/views/seller_console.py`). They are left for a separate change so this one
  stays small.

---

- **Date:** 2026-11-30
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** gl208-paid-on-traduccion
- **Type:** Bug fix
- **Modules affected:** invoicing, locale
