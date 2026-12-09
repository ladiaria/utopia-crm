# Release a user's open issues from the community manager overview

- **Date:** 2026-12-08
- **Author:** Tanya Tree + Gemini
- **Ticket:** CRM-8 (Plane)
- **Type:** Enhancement
- **Component:** Support, Community Management
- **Impact:** Community Management, Data Integrity, Security

## 🎯 Summary

When a community management operator is deactivated in Django Admin or loses the `can_access_community_console` permission, their open issues used to disappear from the team overview (which only queries active users with that permission) and never returned to the unassigned pool in the community manager dashboard (which only counts issues with `assigned_to__isnull=True`). This change adds a **"Release issues"** action on `/support/community_manager/overview/` for `Admins` (and superusers) with `support.can_manage_community_console`, plus an **"Open issues of people outside the team"** card listing inactive or unpermitted users who still hold open issues. Clicking **"Release issues"** opens a confirmation screen showing the user's open issues grouped by category and subcategory—all checked by default, with optional deselection to release only specific categories/subcategories—and atomically unassigns the selected non-terminal issues on `POST` while recording per-issue history.

## ✨ Changes

### 1. Community issues release service

**Files:** `support/services/community_issues.py`, `support/services/seller_offboarding.py`

Extracted the shared queries and atomic release logic into a dedicated service module:

```python
@transaction.atomic
def release_user_issues(user, done_by=None, selected_pairs=None):
    """Unassign open (non-terminal) issues for a user, optionally filtered by (category, sub_category_id)."""
```

- `get_gdc_users()` returns active users holding `can_access_community_console` directly or via a group.
- `open_issues_assigned_to(user)` matches `assigned_to=user` excluding `status__is_terminal=True` (including issues with `status=None`). Reused in `support/services/seller_offboarding.py` (`seller_offboarding_preview`) for the CRM-7 open-issues warning.
- `build_user_issues_breakdown(user_issues, today=None, category_dict=None)` aggregates a user's open issues by `category` and `sub_category` in a single grouped query, returning date-bucket totals and `selection_key` identifiers (`"<category_key>:<sub_category_id_or_empty>"`).
- `outside_team_open_issues(gdc_user_ids, today=None)` aggregates open issues assigned to any user not in `gdc_user_ids` in a single grouped query, including `is_active` and `is_staff`.
- `parse_category_subcategory_selections()` and `filter_issues_by_pairs()` validate and filter `(category_key, sub_category_id)` selections, handling uncategorized (`None` / `""`) and `sub_category=None` issues.
- `release_user_issues()` locks matching rows with `select_for_update(of=("self",))`, sets `assigned_to = None`, writes per-issue history via `bulk_update_with_history` (`default_user=done_by`, truncated `default_change_reason`), and logs the operation with `logger.info`.

### 2. Team overview and outside-team block

**Files:** `support/views/all_views.py`, `support/templates/community_manager_overview.html`

- Updated `CommunityManagerOverviewView` to compute each team member's breakdown via `build_user_issues_breakdown`, fetch `outside_team_data` and `outside_team_totals`, and expose `can_release_issues = is_admin(self.request.user)`.
- Added an **Actions** column with a **"Release issues"** button in the team table (visible only when `can_release_issues` is true and `member.total > 0`). Because it is a plain `<a>` link, the existing row-collapse click handler already lets it navigate directly.
- Added the **"Open issues of people outside the team"** warning card outside `{% if team_data %}` (so it still appears even if zero active GDC users remain), showing each outside user, reason badge (**Inactive** or **No console permission**), date-bucket counts, and the **"Release issues"** button for Admins.

### 3. Confirmation screen with category/subcategory selection

**Files:** `support/views/community_manager_release.py`, `support/urls.py`, `support/templates/community_manager_release_confirm.html`

- Added `CommunityManagerReleaseIssuesView` at `community_manager/release/<int:user_id>/` (`community_manager_release_issues`), inheriting `AdminsOnlyMixin`, `PermissionRequiredMixin` (`support.can_manage_community_console`), and `BreadcrumbsMixin`.
- `GET` renders the category/subcategory breakdown without modifying data; all checkboxes start checked so full offboarding release stays a single confirmation click.
- `POST` reads `selection_mode` and `selection` values. Unchecking categories or subcategories updates live footer totals, category indeterminate states, and the **"Confirm release (N)"** counter via jQuery; empty or malformed selections re-render the screen with a validation error without touching the database.
- Terminal issues, `Issue.manager`, unselected categories/subcategories, and Django user/group/permission records remain untouched.

### 4. Spanish translations and tests

**Files:** `locale/es/LC_MESSAGES/django.po`, `tests/test_community_manager_release.py`

- Added Rioplatense Spanish translations (singular/plural messages, labels, confirmation guidance, and validation errors) in `locale/es/LC_MESSAGES/django.po` without committing `.mo` files.
- Added 17 tests in `tests/test_community_manager_release.py` covering the service, `Issue.history` entries, partial selection, uncategorized/null-subcategory handling, 302/403/200 permission checks, `GET` vs `POST`, dashboard pool recovery, empty-team rendering, and constant query count on the outside-team block.

## 📁 Files Modified

- **`support/services/seller_offboarding.py`** — Reused `open_issues_assigned_to()` in `seller_offboarding_preview()`
- **`support/views/all_views.py`** — Updated `CommunityManagerOverviewView` to use the new service helpers and supply `outside_team_data`, `outside_team_totals`, and `can_release_issues`
- **`support/urls.py`** — Registered `community_manager_release_issues` (`community_manager/release/<int:user_id>/`)
- **`support/templates/community_manager_overview.html`** — Added per-row "Release issues" button for Admins, the "Open issues of people outside the team" card, and legend note
- **`locale/es/LC_MESSAGES/django.po`** — Added Spanish translations for all new UI and service strings

## 📁 Files Created

- **`support/services/community_issues.py`** — GDC user lookup, issue breakdown, outside-team aggregation, selection parser, and atomic release with `simple_history`
- **`support/views/community_manager_release.py`** — `CommunityManagerReleaseIssuesView` (Admins + `can_manage_community_console`)
- **`support/templates/community_manager_release_confirm.html`** — Confirmation screen with category/subcategory checkboxes, live totals, and explanation callout
- **`tests/test_community_manager_release.py`** — Service and view test suite for CRM-8

## 📚 Technical Details

- **Row locking with nullable FK:** `open_issues_assigned_to(user)` joins nullable `support_issuestatus` via `.exclude(status__is_terminal=True)`, so `release_user_issues` uses `.select_for_update(of=("self",))` to avoid PostgreSQL `FOR UPDATE` errors on outer joins.
- **History tracking:** `Issue` uses `SimpleHistoryAdmin` (`HistoricalRecords`). Using `bulk_update_with_history(..., ["assigned_to"], default_user=done_by, default_change_reason=reason[:100])` records each unassignment in `HistoricalIssue` while slicing the reason to the 100-character column limit.
- **Outside-team filter links:** `IssueFilter.assigned_to` restricts its choices to `is_staff=True`, so `community_manager_overview.html` links issue counts to `list_issues` only when `member.is_staff` is true and renders plain counts otherwise.
- **Constant query count:** `outside_team_open_issues()` executes one grouped `Issue` query regardless of how many outside-team users exist, verified by `test_outside_team_uses_constant_query_count`.

## 🧪 Manual Testing

1. **Full release of an inactive or unpermitted user (Admin + `can_manage_community_console`):**
   - Deactivate a GDC user with open and closed issues in Django Admin (or remove their console permission), then open `/support/community_manager/overview/`.
   - **Verify:** The user appears in **"Open issues of people outside the team"** with the **Inactive** (or **No console permission**) badge; clicking **Release issues** opens the confirmation screen with all checkboxes checked and does not change any issue on `GET`.
   - Click **Confirm release (N)**; **verify** the user disappears from the outside-team block, the success message displays the released count, the open issues appear unassigned in `/support/community_manager/`, and closed issues plus `Issue.manager` remain unchanged.

2. **Partial category/subcategory release of an active team member:**
   - Open `/support/community_manager/overview/` and click **Release issues** on an active team member with issues across multiple categories.
   - Uncheck one category and one subcategory inside another category; **verify** the parent category checkbox shows the indeterminate state, unchecked rows dim, and **Total to release** / **Confirm release (N)** update live.
   - Confirm; **verify** only the checked categories/subcategories return to the unassigned pool while unchecked ones remain assigned to that user.

3. **Permissions and empty-selection validation:**
   - Log in as a GDC manager who is not in `Admins` (and not a superuser) and open `/support/community_manager/overview/`; **verify** the outside-team block is visible without any **Release issues** button, and visiting `/support/community_manager/release/<user_id>/` returns `403 Forbidden`.
   - As an Admin, uncheck all subcategories on the confirmation screen; **verify** the submit button disables, and submitting an empty `selection_mode=1` `POST` re-renders with a validation error without releasing any issue.

## 📝 Deployment Notes

- No database migrations are required.
- Compile translations (`python manage.py compilemessages`) on deployment so the new Spanish strings take effect.
- Independent from `CRM-7` (though `CRM-7` links to `community_manager_overview` when an offboarded seller's user has open issues).

## 🚀 Future Improvements

- Optionally add filtering by next-action date bucket (e.g., releasing only overdue issues) or by issue status if the community management team later needs finer-grained releases.

## 🎓 Design Decisions

- **Reusing existing permissions:** Restricted release to `Admins` (and superusers) who also have `support.can_manage_community_console`, matching `BulkReassignIssueStatusView` without introducing a new permission or migration.
- **Category/subcategory checkboxes over a date/status matrix:** Selecting by category and subcategory defaults to everything checked (preserving one-click full offboarding) while supporting partial workload balancing without cluttering the confirmation table with a multi-dimensional matrix.
- **No changes to Django `UserAdmin`:** User deactivation remains in Django Admin, while the outside-team overview block ensures orphaned open issues are always visible and recoverable.

---

- **Date:** 2026-12-08
- **Author:** Tanya Tree + Gemini
- **Branch:** crm-8-liberar-incidencias-overview
- **Type:** Enhancement
- **Modules affected:** Support
