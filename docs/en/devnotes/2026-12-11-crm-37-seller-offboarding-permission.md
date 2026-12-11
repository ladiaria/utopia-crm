# Seller offboarding: dedicated permission instead of hardcoded Admins group

- **Date:** 2026-12-11
- **Author:** Tanya Tree + Gemini
- **Ticket:** CRM-37 (Plane)
- **Type:** Enhancement
- **Component:** Support (seller offboarding), Permissions
- **Impact:** Access control, Campaign Management UI

## 🎯 Summary

Replaced the hardcoded `Admins` group check on the seller offboarding and per-campaign contact release views (`release_seller_contacts` and `release_seller_contacts_by_campaign`, introduced in `CRM-7`) with a dedicated Django permission, `support.can_offboard_seller`. This allows granting the tool to `Managers` and `Admins` (or individual users) via standard Django permissions while keeping automatic access for active superusers.

## ✨ Changes

### 1. Custom permission on `Seller`

**Files:** `support/models.py`, `support/migrations/0051_alter_seller_options.py`, `locale/es/LC_MESSAGES/django.po`

- Added `("can_offboard_seller", _("Can offboard sellers and release their contacts"))` to `Seller.Meta.permissions`.
- Generated schema migration `support/migrations/0051_alter_seller_options.py` using `--settings=migration_settings`.
- Added the Spanish translation (`"Puede dar de baja vendedores y liberar sus contactos"`) in `locale/es/LC_MESSAGES/django.po`.

### 2. Permission-based views

**File:** `support/views/seller_offboarding.py`

- Added `SellerOffboardingPermissionMixin(LoginRequiredMixin, PermissionRequiredMixin)` with `permission_required = "support.can_offboard_seller"`.
- Switched `SellerOffboardingListView`, `SellerOffboardingConfirmView`, and `ReleaseSellerContactsByCampaignView` to inherit from `SellerOffboardingPermissionMixin` instead of `AdminsOnlyMixin`.
- Left `AdminsOnlyMixin` intact in the module because `community_manager_release.py`, `issue_release_log.py`, and `issue_history.py` still import it.

```python
class SellerOffboardingPermissionMixin(LoginRequiredMixin, PermissionRequiredMixin):
    permission_required = "support.can_offboard_seller"
```

### 3. Sidebar and Campaign Management menu visibility

**Files:** `templates/components/sidebar_items/_campaign_management.html`, `support/templates/campaign_management_menu.html`

- Replaced `request.user|in_group_exclusive:"Admins"` with `perms.support.can_offboard_seller` on both the sidebar link and the "Offboard seller" card in the Campaign Management menu.

### 4. Default groups fixture and tests

**Files:** `fixtures/default_groups.json`, `tests/test_seller_offboarding.py`, `tests/test_access_checks.py`

- Added `["can_offboard_seller", "support", "seller"]` to the `Managers` and `Admins` groups in `fixtures/default_groups.json`.
- Updated `SellerOffboardingViewsTestCase` to verify anonymous users receive `302`, staff users without the permission receive `403`, and `Admins`, `Managers`, users with the direct permission, and superusers receive `200` (and see the card in Campaign Management when allowed into the menu).
- Added coverage in `TestCampaignManagementSidebar` for sidebar and menu-card visibility with and without `support.can_offboard_seller` and for superusers.

## 📁 Files Modified

- **`support/models.py`** — Added `can_offboard_seller` permission on `Seller.Meta`
- **`support/views/seller_offboarding.py`** — Replaced `AdminsOnlyMixin` with `SellerOffboardingPermissionMixin` on the three offboarding views
- **`templates/components/sidebar_items/_campaign_management.html`** — Checked `perms.support.can_offboard_seller` for the sidebar link
- **`support/templates/campaign_management_menu.html`** — Checked `perms.support.can_offboard_seller` for the "Offboard seller" card
- **`fixtures/default_groups.json`** — Granted `support.can_offboard_seller` to `Managers` and `Admins`
- **`locale/es/LC_MESSAGES/django.po`** — Translated the new permission label into Spanish
- **`tests/test_seller_offboarding.py`** — Updated view and menu access tests for the new permission
- **`tests/test_access_checks.py`** — Added sidebar and menu-card tests for `can_offboard_seller` and superusers
- **`CHANGELOG.md`** — Documented the change under `v0.5.1`

## 📁 Files Created

- **`support/migrations/0051_alter_seller_options.py`** — Schema migration adding the `can_offboard_seller` permission to `Seller`
- **`docs/en/devnotes/2026-12-11-crm-37-seller-offboarding-permission.md`** — This English devnote
- **`docs/es/devnotes/2026-12-11-crm-37-permiso-dar-de-baja-vendedor.md`** — Spanish translation of this devnote

## 📚 Technical Details

- **Superuser access:** Django's `PermissionRequiredMixin` (and `perms.support.can_offboard_seller` in templates) delegates to `user.has_perm(...)`, which always returns `True` for active superusers without requiring explicit group or permission rows.
- **`AdminsOnlyMixin` compatibility:** Other views (`CommunityManagerReleaseIssuesView`, `IssueReleaseLogPermissionMixin`, `IssueHistoryView`) continue to use `AdminsOnlyMixin`, so it was preserved unchanged.
- **No group data migration:** Because base `utopia-crm` does not manage installation groups via migrations (and `post_migrate` creates `auth.Permission` rows only after all migrations finish), group assignment is handled via `fixtures/default_groups.json` for fresh installs and via Django admin on existing deployments.

## 🧪 Manual Testing

1. **Authorized user (`Managers` / `Admins` with permission, or superuser):**
   - Log in as a user in `Managers` (or `Admins`) that has `support.can_offboard_seller`, or as a superuser.
   - Open Campaign Management and the sidebar menu.
   - **Verify:** The "Offboard seller" card and sidebar entry are visible, and `/support/release_seller_contacts/`, `/support/release_seller_contacts/<id>/`, and `/support/release_seller_contacts_by_campaign/<id>/` load with `200 OK`.

2. **Unauthorized staff user / anonymous user (edge case):**
   - Log in as a staff user without `support.can_offboard_seller` (even if in `Admins` or `Managers` before assigning the permission).
   - Open Campaign Management and visit `/support/release_seller_contacts/` directly.
   - **Verify:** The card and sidebar link are hidden, and visiting any offboarding URL returns `403 Forbidden` (`302` to login when unauthenticated).

## 📝 Deployment Notes

- Run `python manage.py migrate` to apply `support.0051_alter_seller_options` (creates `support.can_offboard_seller` on `post_migrate`).
- Run `python manage.py compilemessages` so the Spanish permission label is compiled.
- In Django admin, assign `support | seller | Puede dar de baja vendedores y liberar sus contactos` (`can_offboard_seller`) to the `Managers` and `Admins` groups.
- Follow-up after merge: update `ladiaria_groups.json` and `usuarios_y_permisos.py` in `utopia-crm-ladiaria`.

---

- **Date:** 2026-12-11
- **Author:** Tanya Tree + Gemini
- **Branch:** `crm-37-permiso-dar-de-baja-vendedor`
- **Type:** Enhancement
- **Modules affected:** `support`, `templates`, `fixtures`, `locale`, `tests`
