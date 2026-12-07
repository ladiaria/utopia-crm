# Only admins and managers can remove a contact's email, also on the edit screen

- **Date:** 2026-12-04
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-5
- **Type:** Bug fix
- **Component:** Core Forms (contact forms)
- **Impact:** Contact edit screen, contact admin

## 🎯 Summary

Since October 2025, `ContactAdminForm` only lets superusers and the `Managers` and `Admins` groups remove the email
from a contact that already has one. In December 2025 the contact edit screen (`ContactUpdateView`) moved from that
form to `ContactUpdateForm`, which did not have the rule, so any staff user could remove an email there.

That is how sellers worked around the duplicated email check: a new contact of a person who already had an older one
could not get that person's email, so they removed it from the older contact and gave it to the new one, instead of
asking for the merge. The result is two contacts for the same person, and the web account stays linked to the older
one, because removing an email is not sent to the web system. In la diaria that made the instant activation on the web
fail when the sale was validated, until the nightly batch fixed the link the next day.

This change moves the rule to a mixin that both contact forms use, and makes both messages say what to do instead:
ask an admin to merge the two contacts.

## ✨ Changes

### 1. `EmailRemovalMixin`

**File:** `core/forms.py`

The roles list (`ROLES_ALLOWED_TO_REMOVE_EMAIL`) and the check move from `ContactAdminForm` to a new
`EmailRemovalMixin`:

- `user_can_remove_email()`: superuser, or member of one of the allowed roles. Reads the user from `self.request`;
  without a request, nobody can.
- `validate_email_removal(cleaned_data)`: adds the error to `email` when the contact is saved, had an email and the
  new one is empty, and the user cannot remove it.

The check reads `self.instance.email` inside `clean()`, before `_post_clean()` copies the form data to the instance,
so it is still the stored value.

### 2. Both contact forms use it

**File:** `core/forms.py`

- `ContactAdminForm` (admin and contact creation): same behaviour as before, now through the mixin.
- `ContactUpdateForm` (edit screen, through `ContactAdminFormWithNewsletters`): gets the rule. The view already passed
  `request` to the form.

### 3. Messages that ask for the merge

**Files:** `core/forms.py`, `locale/es/LC_MESSAGES/django.po`

- Removing without permission: "Only admins and managers can remove the email from a contact that already has one.
  If this contact and another one are the same person, do not move the email from one to the other: ask an admin to
  merge them." Until now this message had no Spanish translation.
- Email already in another contact (`ContactUpdateForm.clean_email`): the message adds "If it is the same person, do
  not remove the email from that contact: ask an admin to merge both contacts", before the link to the other contact.

## 📁 Files Modified

- **`core/forms.py`** — `EmailRemovalMixin`, both forms use it, the duplicated email message
- **`locale/es/LC_MESSAGES/django.po`** — the two messages
- **`CHANGELOG.md`** — the entry

## 📁 Files Created

- **`tests/test_contact_email_removal.py`** — the edit screen (seller cannot remove, manager can, a seller still edits
  the rest and saves a contact that never had an email, the duplicated email message asks for the merge) and the roles
  of the admin form

## 🧪 Manual Testing

1. **A seller cannot remove the email:**
   - Log in as a user in `Sellers` only, open a contact with an email and edit it.
   - Empty the email and save.
   - **Verify:** the form shows the error under the email, asking for the merge, and the contact keeps its email.
2. **A manager can:**
   - Same steps as a user in `Managers`.
   - **Verify:** the contact is saved without an email.
3. **An email that another contact has (edge case):**
   - As a seller, put on a contact the email of another one.
   - **Verify:** the error names the other contact, asks for the merge and links to it.
4. **A contact without an email (edge case):**
   - As a seller, edit the name of a contact that never had an email and save.
   - **Verify:** it saves; the rule only applies when removing an existing email.

## 📝 Deployment Notes

- No migrations.
- Compile the translations (`compilemessages`).
- Who can remove an email is still set in `EmailRemovalMixin.ROLES_ALLOWED_TO_REMOVE_EMAIL`. In la diaria, merging
  contacts is a permission of "Administradores GDC"; the supervisors who have it are also in `Managers`.

## 🎓 Design Decisions

- **A mixin, not a copy.** The rule was lost once because it lived in one form; having both forms use the same code
  keeps it from happening again.
- **The message says what to do.** Blocking alone would push sellers to the next workaround. The way out is the merge,
  which only some users can do, so the message says to ask for it.

---

- **Date:** 2026-12-04
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-5-vaciar-email-solo-managers
- **Type:** Bug fix
- **Modules affected:** core, locale
