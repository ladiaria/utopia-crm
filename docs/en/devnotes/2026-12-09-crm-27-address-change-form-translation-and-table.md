# Address change: translated form, products in a table, and "State" becomes "Departamento"

- **Date:** 2026-12-09
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-27 (Plane)
- **Type:** UX Improvement
- **Component:** Support (scheduled tasks), Translations
- **Impact:** User Experience

## 🎯 Summary

The **New issue → Change address** screen (`new_scheduled_task_address_change`) showed most of its labels in English
("Activity type", "Contact address", "New address 1", "New label message"…), because the fields of
`NewAddressChangeScheduledTaskForm` had no `label` and Django built one from the field name. The product list at the
bottom was one line of text per product and did not show the label message or the special instructions each product
currently has, which are exactly what the operator may want to change. This change gives every field a translatable
label, turns the product list into a table with those columns, and, as Tanya decided, translates "State" as
"Departamento" across the whole CRM instead of "Estado".

## ✨ Changes

### 1. Translatable labels on the form

**File:** `support/forms.py`

Every field of `NewAddressChangeScheduledTaskForm` now has a `label=_(...)`. They reuse msgids that already had a
translation (`Date`, `Activity type`, `Address 1`, `Address 2`, `City`, `State`, `Notes`, `Address type`,
`Label message`, `Special instructions`). The only new one is `Existing address` for `contact_address`, which is the
alternative to ticking "New address".

### 2. Products in a table

**File:** `support/templates/new_scheduled_task_address_change.html`

Each subscription card holds a `table table-sm table-hover` with the columns: checkbox, Product (with the label contact
in small grey text below), Copies, Current address, Route (with the order in brackets), Label message and Special
instructions. Empty values show "—"; special instructions keep their line breaks (`linebreaksbr`). The checkbox keeps
its `sp-checkbox` class, `name` and `id`, so the view and the JavaScript that enables the Send button are unchanged; the
product name is a `<label for>` of the checkbox, so clicking it ticks the row.

### 3. Two labels pointing at the wrong field

**File:** `support/templates/new_scheduled_task_address_change.html`

The `<label for>` of "Label message" pointed at `id_new_address_city` and the one of "Special instructions" at
`id_new_address_state`. They now point at `id_new_label_message` and `id_new_special_instructions`.

### 4. "State" → "Departamento"

**File:** `locale/es/LC_MESSAGES/django.po`

- `State` → "Departamento", `state` → "departamento", `states` → "departamentos".
- Every use was checked and all are geographic: `Address.state_fk` (`core.State`), the `core.State` model in the admin,
  `Route.state` and `Resort.state` in logistics, the contact detail and contact list, the contact CSV column, the route
  details table and the address comparison when merging contacts.
- New: `Existing address` → "Dirección existente", `Current address` → "Dirección actual".

## 📁 Files Modified

- **`support/forms.py`** — labels on every field of `NewAddressChangeScheduledTaskForm`
- **`support/templates/new_scheduled_task_address_change.html`** — product table and fixed `<label for>` attributes
- **`locale/es/LC_MESSAGES/django.po`** — "Departamento" and the two new strings
- **`CHANGELOG.md`** — entry for CRM-27

## 🧪 Manual Testing

1. **Form in Spanish with the product table:**
   - Open a contact with an active subscription that has products with a label message or special instructions.
   - Go to New issue → Change address and tick "Nueva dirección".
   - **Verify:** every label is in Spanish ("Fecha", "Tipo de actividad", "Dirección existente", "Departamento"…), and
     the table shows each product with its copies, current address, route, label message and special instructions.

2. **Selecting products:**
   - With no product ticked, the Send button is disabled.
   - Click a product name.
   - **Verify:** its checkbox is ticked and Send is enabled; submitting schedules the change only for the ticked
     products, as before.

3. **Empty values:**
   - Use a contact whose products have no route, label message or instructions.
   - **Verify:** those cells show "—" and the table keeps its layout.

4. **"Departamento" elsewhere:**
   - Open a contact's detail, the contact list filter and the route details.
   - **Verify:** the field reads "Departamento", not "Estado".

## 📝 Deployment Notes

- No database migrations required.
- Run `python manage.py compilemessages` (the `.mo` file is not versioned).

---

- **Date:** 2026-12-09
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-27-cambio-direccion-tabla-traduccion
- **Type:** UX Improvement
- **Modules affected:** Support, Translations
