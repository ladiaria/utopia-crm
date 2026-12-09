# Readable issue history and a log of issue releases

- **Date:** 2026-12-09
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-25 (Plane)
- **Type:** Enhancement
- **Component:** Support, Community Management
- **Impact:** Community Management, Auditability, User Experience

## 🎯 Summary

After a user's open issues were released with the CRM-8 action, there was no easy way to check what had happened. The Django admin history of an issue (`/admin/support/issue/<id>/history/`) has the record, but `templates/admin/object_history.html` applies DataTables without an order, so rows are sorted alphabetically by their first column, and simple-history renders an emptied foreign key as `Deleted usuario (pk=None)`. Nothing listed which issues a given release had touched either. This change adds a **readable history screen** for one issue (newest first, before → after with readable values, and the change reason) linked from the issue page, and an **`IssueReleaseLog`** model written by `release_user_issues()`, with list and detail screens (plus CSV) reachable from the team overview. Both are for `Admins` and superusers; the release log screens also require `support.can_manage_community_console`, like the release itself.

## ✨ Changes

### 1. Issue history service and screen

**Files:** `support/services/issue_history.py`, `support/views/issue_history.py`, `support/templates/issue_history.html`, `support/urls.py`

- `issue_history_entries(issue)` reads `issue.history` once (ordered by `history_date`, `history_id`), diffs each record against the previous one **in memory**, and returns the entries newest first:

```python
{"date": ..., "user": "Full Name (username)" or None, "type": "+" | "~" | "-",
 "reason": record.history_change_reason, "changes": [{"field", "old", "new", "long_text"}]}
```

- Every concrete field of `Issue` is tracked except `id`, `date_created` and `date_modified` (the last one changes on every save).
- Values are made readable: foreign keys are resolved with **one `in_bulk` query per related model** (users as `Full Name (username)`, a missing row as `#<id> (deleted)`), choices show their label, booleans Yes/No, dates in `SHORT_DATE_FORMAT`.
- `""` and `None` are treated as the same value, so a field going from `None` to `""` is not reported as a change.
- A creation (`+`) lists the values the issue was created with. A save that changed no tracked field shows "Saved without changes".
- Long text fields (`progress`, `notes`, `answer_2`) show the new text in full and the previous text inside a collapsed `<details>`.
- `IssueHistoryView` (`view_issue/<int:issue_id>/history/`, name `issue_history`) uses `AdminsOnlyMixin`: Admins and superusers only.

### 2. History button on the issue page

**Files:** `support/views/all_views.py`, `support/templates/view_issue.html`

- `IssueDetailView` exposes `can_view_history = is_admin(request.user)`, and the header bar shows a **History** button when it is true.

### 3. Issue release log

**Files:** `support/models.py`, `support/migrations/0049_issuereleaselog.py`, `support/services/community_issues.py`

- New model `IssueReleaseLog`: `date`, `done_by`, `released_user` (both `SET_NULL`), `released_username` (kept as text in case the user is deleted), `issues` (M2M to `Issue`, `related_name="release_logs"`), `issue_count` and `selected_pairs` (JSON, `null` when everything was released).
- `release_user_issues()` creates the log inside its existing `transaction.atomic` block, right after `bulk_update_with_history`, only when something was released. Its return value is unchanged.
- `describe_selected_pairs(pairs)` turns the stored `[[category, sub_category_id], ...]` into "Category / Subcategory" labels.

### 4. Release log screens

**Files:** `support/views/issue_release_log.py`, `support/templates/issue_release_log_list.html`, `support/templates/issue_release_log_detail.html`, `support/templates/community_manager_overview.html`, `support/urls.py`

- `IssueReleaseLogListView` (`community_manager/releases/`, name `issue_release_log_list`): every release, newest first, 50 per page (`?p=`), with whose issues they were, who released them, how many and the selection.
- `IssueReleaseLogDetailView` (`community_manager/releases/<int:release_log_id>/`, name `issue_release_log_detail`): the released issues with their **current** status, assignee and next action date, and how many were already assigned again. `?format=csv` downloads the same list.
- Both views use `AdminsOnlyMixin` + `PermissionRequiredMixin` (`support.can_manage_community_console`), the same checks as `CommunityManagerReleaseIssuesView`.
- The team overview header shows an **Issue releases** button when `can_release_issues` is true.

### 5. Translations and tests

**Files:** `locale/es/LC_MESSAGES/django.po`, `tests/test_issue_history.py`, `tests/test_issue_release_log.py`

- Spanish translations added by hand. `Created`, `Deleted` and `Current status` already had translations that do not fit here ("Creado", "Se borran", "Contacto actual"), so the new screens use their own msgids (`Issue created`, `Issue deleted`, `Status now`).
- 7 tests for the history (diff, creation, `""`/`None`, long text, permissions, button) and 6 for the release log (log contents, partial selection, nothing released, list/detail, CSV, permissions). The 17 CRM-8 tests still pass.

## 📁 Files Modified

- **`support/models.py`** — `IssueReleaseLog` model
- **`support/services/community_issues.py`** — Writes the release log; `describe_selected_pairs()`
- **`support/views/all_views.py`** — `can_view_history` in `IssueDetailView`
- **`support/templates/view_issue.html`** — History button
- **`support/templates/community_manager_overview.html`** — Issue releases button
- **`support/urls.py`** — `issue_history`, `issue_release_log_list`, `issue_release_log_detail`
- **`locale/es/LC_MESSAGES/django.po`** — Spanish translations

## 📁 Files Created

- **`support/services/issue_history.py`** — Readable diff of an issue's historical records
- **`support/views/issue_history.py`** — `IssueHistoryView`
- **`support/templates/issue_history.html`** — History screen
- **`support/views/issue_release_log.py`** — Release log list, detail and CSV
- **`support/templates/issue_release_log_list.html`** — Release list
- **`support/templates/issue_release_log_detail.html`** — Issues of one release
- **`support/migrations/0049_issuereleaselog.py`** — Creates `IssueReleaseLog`
- **`tests/test_issue_history.py`**, **`tests/test_issue_release_log.py`** — Tests

## 📚 Technical Details

- **No N+1 on the history:** one query for the historical records (with `history_user`), then one `in_bulk` per related model that actually appears in them.
- **Release log and history are complementary:** the history keeps the per-issue trail (`history_change_reason` "Open issues released from <username>"), the log answers "which issues did this release include" with a single M2M query.
- **Earlier releases are not backfilled:** they can still be found in each issue's history, by its change reason.

## 🧪 Manual Testing

1. **Release and check it (happy path):**
   - As an Admin with `can_manage_community_console`, release the open issues of a user from **Team overview**.
   - Click **Issue releases** in the overview header. **Verify:** the release is first in the list with the right user, count and "All open issues".
   - Open **See issues**. **Verify:** every released issue is listed as unassigned; assign one from the dashboard and reload: it shows the new assignee and "Already assigned again: 1". **Download CSV** gives the same rows.
   - Open one of those issues and click **History**. **Verify:** the newest row shows who released it, "Assigned to: <user> → (empty)" and the reason.

2. **Edge cases:**
   - Release only one subcategory. **Verify:** the log shows "Category / Subcategory" in **Selection**.
   - Release a user with no open issues. **Verify:** no log is created.
   - Log in as a GDC manager who is not in Admins. **Verify:** no History button on the issue page, no Issue releases button, and the three new URLs answer 403.
   - Open the history of an issue whose progress text was edited. **Verify:** the new text is shown and the previous one is under "Before".

## 📝 Deployment Notes

- **Migration required:** `python manage.py migrate` (`support.0049_issuereleaselog`). Until it runs, releasing issues fails because the log table does not exist.
- Compile translations (`python manage.py compilemessages`).

## 🚀 Future Improvements

- Use the same history screen for other models that have `HistoricalRecords` (subscriptions, contacts).
- Log the CRM-7 seller offboarding (released campaign contacts and reassigned agendas) the same way.

## 🎓 Design Decisions

- **A CRM screen instead of fixing the admin history:** the admin page is generic and its rows are rendered by simple-history; a dedicated screen can show readable values, the reason and long texts without patching the package templates.
- **A model instead of searching the history by reason:** the reason is stored translated and truncated to 100 characters, so grouping historical records by it to rebuild a release would be fragile.

---

- **Date:** 2026-12-09
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-25-historial-incidencia
- **Type:** Enhancement
- **Modules affected:** Support
