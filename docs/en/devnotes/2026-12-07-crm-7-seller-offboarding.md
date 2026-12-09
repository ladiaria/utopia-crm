# Offboard a seller: release open contacts, reassign agendas, and lock internal in admin

- **Date:** 2026-12-07
- **Author:** Tanya Tree + Gemini
- **Ticket:** CRM-7 (Plane)
- **Type:** Enhancement
- **Component:** Support, Campaigns, Admin
- **Impact:** Campaign Management, Data Integrity, Security

## 🎯 Summary

When a seller leaves, their pending campaign contacts and scheduled calls need to go back into circulation. Previously, the "Release seller contacts" screen released on a `GET` request with only `@login_required`, skipped shift-switch statuses (`6` and `7`), listed only sellers with status `1` contacts, ignored pending agendas (`Activity`), and unchecking `internal` in Django Admin deactivated the seller without freeing anything. This change turns that screen into **Offboard seller** (restricted to `Admins` and superusers): it previews what will move per active campaign, requires an active replacement seller when pending agendas exist, executes atomically on `POST`, locks `internal` on active sellers in `SellerAdmin`, and keeps sales credit, finished records, and inactive campaigns untouched.

## ✨ Changes

### 1. Releasable statuses and closed campaign resolutions

**File:** `core/choices.py`

Added `RELEASABLE_CAMPAIGN_STATUSES` (`OPEN_CAMPAIGN_STATUSES + [CAMPAIGN_STATUS.CONTACTED]`, i.e., statuses `1`, `2`, `3`, `6`, `7`) and `CLOSED_CAMPAIGN_RESOLUTIONS` (`SALE_RESOLUTIONS + REJECT_RESOLUTIONS + ("UN", "CW", "LS", "EP")`). In-progress resolutions (`None`, `""`, `"CL"`, `"NF"`, `"SC"`, `"SP"`) remain open and releasable, while sales and terminal resolutions are always preserved even if a row carries an open status.

### 2. Seller offboarding service

**File:** `support/services/seller_offboarding.py`

Implemented the business logic independently of HTTP requests:

```python
def seller_offboarding_preview(seller):
    """Return what offboarding this seller would move across active campaigns, without modifying anything."""


@transaction.atomic
def offboard_seller(seller, agenda_seller=None, done_by=None):
    """Release open contacts without agendas, reassign pending agendas and their contacts, and set internal=False."""
```

- `seller_offboarding_preview(seller)` aggregates per active campaign (`campaign__active=True`) how many open `ContactCampaignStatus` rows return to the pool (`to_release`), how many stay paired with a pending/delayed agenda (`with_agenda`), and how many pending/delayed `Activity` records (`agendas`) exist, plus `open_issues_count` (non-terminal issues assigned to `seller.user`).
- `offboard_seller` snapshots `agenda_ids`, `reassigned_ccs_ids`, and `released_ccs_ids` before performing any `update()`, validates `agenda_seller` (required when pending agendas exist, distinct from `seller`, and `internal=True`), executes bulk `.update()` calls inside `@transaction.atomic`, sets `internal=False`, and writes an audit `logger.info` entry with all affected IDs and the operator.
- `release_seller_campaign_contacts` handles single-campaign release for an active campaign, moving only open contacts without a pending agenda to `seller=None` while leaving agendas and `seller.internal` intact.

### 3. Views, form, URLs, and distribution counter

**Files:** `support/forms.py`, `support/views/seller_offboarding.py`, `support/views/all_views.py`, `support/urls.py`

- Added `SellerOffboardingForm` in `support/forms.py`, listing active internal sellers excluding the seller being offboarded and requiring a choice when pending agendas exist.
- Replaced the old function-based views in `support/views/all_views.py` with `SellerOffboardingListView`, `SellerOffboardingConfirmView`, and `ReleaseSellerContactsByCampaignView` in `support/views/seller_offboarding.py`, all inheriting `AdminsOnlyMixin` (`is_superuser` or `Admins` group) and `BreadcrumbsMixin`.
- `ReleaseSellerContactsByCampaignView` rejects `GET` on the execution URL (`405 Method Not Allowed`) and only runs on `POST`. Existing URL paths and names in `support/urls.py` are preserved.
- Updated `list_campaigns_with_no_seller` in `support/views/all_views.py` so its `count` column includes unassigned open contacts carrying in-progress resolutions (`CL`, `NF`, etc.) rather than filtering `campaign_resolution=None`.

### 4. `SellerAdmin` protection

**File:** `support/admin.py`

Overrode `get_readonly_fields` and `get_fieldsets` on `SellerAdmin` so `internal` is read-only whenever `obj` exists and `obj.internal` is `True`, displaying a fieldset description with a direct link to `release_seller_contacts` for that seller. Adding a new seller or reactivating an inactive seller (`internal=False`) keeps `internal` editable.

### 5. Templates and Spanish translations

**Files:** `templates/components/sidebar_items/_campaign_management.html`, `support/templates/campaign_management_menu.html`, `support/templates/release_seller_contacts.html`, `support/templates/seller_offboarding_confirm.html`, `support/templates/release_seller_contacts_by_campaign.html`, `locale/es/LC_MESSAGES/django.po`

- Gated the sidebar item and Campaign Management menu card to `Admins`, renamed to "Offboard seller".
- Updated the list view template to show all active internal sellers with their open contacts and pending agendas counts.
- Added `seller_offboarding_confirm.html` with the per-campaign breakdown table, replacement seller select, warning alert with a link to `community_manager_overview` when the seller's user has open issues, and notice about called/contacted statistics.
- Removed inline `confirm()` JavaScript alerts in favor of explicit `POST` forms and added Uruguayan Spanish translations in `locale/es/LC_MESSAGES/django.po` (without compiling `.mo` files into git).

## 📁 Files Modified

- **`core/choices.py`** — Added `RELEASABLE_CAMPAIGN_STATUSES` and `CLOSED_CAMPAIGN_RESOLUTIONS`
- **`support/forms.py`** — Added `SellerOffboardingForm`
- **`support/views/all_views.py`** — Removed old release views and updated `list_campaigns_with_no_seller` open-contact count filter
- **`support/urls.py`** — Wired `SellerOffboardingListView`, `SellerOffboardingConfirmView`, and `ReleaseSellerContactsByCampaignView`
- **`support/admin.py`** — Made `SellerAdmin.internal` read-only when `True` with a link to the offboarding screen
- **`templates/components/sidebar_items/_campaign_management.html`** — Restricted link to `Admins` and updated label/icon
- **`support/templates/campaign_management_menu.html`** — Restricted card to `Admins` and updated copy
- **`support/templates/release_seller_contacts.html`** — Rebuilt as AdminLTE active-seller list with contact and agenda counts
- **`support/templates/release_seller_contacts_by_campaign.html`** — Switched per-campaign release to `POST` forms with agenda counts
- **`locale/es/LC_MESSAGES/django.po`** — Added Spanish translations for all new/updated strings
- **`docs/es/plans/2026-12-04-crm-7-dar-de-baja-vendedor.md`** — Updated with production verification results and final scope

## 📁 Files Created

- **`support/services/__init__.py`** — Package marker for `support.services`
- **`support/services/seller_offboarding.py`** — Offboarding preview, atomic execution, and single-campaign release service
- **`support/views/seller_offboarding.py`** — `AdminsOnlyMixin` and offboarding CBVs
- **`support/templates/seller_offboarding_confirm.html`** — Offboarding confirmation screen
- **`tests/test_seller_offboarding.py`** — Unit and integration tests for service, views, permissions, distribution counter, and `SellerAdmin`

## 📚 Technical Details

- **Production verification before implementation:** Querying production (read-only) showed that nearly all open contacts in statuses `2` and `3` carry in-progress resolutions (`CL`, `NF`, `SC`, `SP`), so filtering `campaign_resolution__isnull=True` would have skipped them. It also showed only 3 status-`2` contacts (`SC`) without a pending agenda in active campaigns, confirming they can keep status `2` on release.
- **Query ordering inside `offboard_seller`:** `agenda_ids`, `reassigned_ccs_ids`, and `released_ccs_ids` are evaluated before any `.update()` executes so updating `Activity.seller` does not alter the `Exists` subquery used to pair contacts with agendas.
- **Avoiding Cartesian counts:** `SellerOffboardingListView` computes open contacts and pending agendas with two separate grouped `Count("id")` queries keyed by `seller_id` instead of joining two reverse relations in one queryset.

## 🧪 Manual Testing

1. **Full offboarding happy path (Admin user):**
   - Open Campaign Management › Offboard seller and select an active seller who has open contacts (statuses `1`, `2`, `3`, `6`, `7` with `None`/`CL`/`NF`), pending agendas, and open issues on their user.
   - **Verify:** `GET` shows the per-campaign table, the open issues warning linking to `community_manager_overview`, and the replacement seller dropdown without changing any database rows.
   - Submit without selecting a replacement seller; **verify** the form rejects submission and nothing changes.
   - Select an active replacement seller and confirm; **verify** open contacts without agendas have `seller=None` (and appear in "Assign contacts to sellers"), pending agendas and their paired campaign contacts belong to the replacement seller, the seller has `internal=False`, and `SubscriptionProduct.seller`, `SalesRecord`, closed campaign statuses, and inactive campaigns remain untouched.
2. **Permissions and `SellerAdmin` edge cases:**
   - Log in as a non-Admin staff user and visit `/support/release_seller_contacts/`; **verify** `403 Forbidden`.
   - Open an active seller in Django Admin (`internal=True`); **verify** `internal` is read-only and displays the link to the offboarding screen, while adding a new seller or editing an `internal=False` seller still allows editing `internal`.

## 📝 Deployment Notes

- No database migrations are required.
- Compile translations (`python manage.py compilemessages`) on deployment so the new Spanish strings take effect.
- Related follow-up tasks stay separate: `CRM-8` (releasing open issues from the community manager overview) and WhatsApp seller deactivation (`VendedorWhatsApp`) in `utopia-crm-ladiaria`.

## 🎓 Design Decisions

- **Active campaigns only:** Only `campaign__active=True` contacts and agendas are touched so historical inactive campaigns remain unchanged.
- **Exclusion list for resolutions:** Excluding `CLOSED_CAMPAIGN_RESOLUTIONS` rather than filtering `campaign_resolution__isnull=True` ensures contacts with `CL`, `NF`, `SC`, or `SP` are properly returned to the pool or reassigned with their agendas.

---

- **Date:** 2026-12-07
- **Author:** Tanya Tree + Gemini
- **Branch:** crm-7-dar-de-baja-vendedor
- **Type:** Enhancement
- **Modules affected:** Core, Support
