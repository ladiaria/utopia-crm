# Issue Distributor and Role on Logistics and Special Delivery Issues

- **Date:** 2026-12-16
- **Author:** Tanya Tree + Gemini 4 Neon
- **Ticket:** CRM-15
- **Type:** Feature
- **Component:** Support (Issues, Filters, CSV Export), Logistics
- **Impact:** Issue Creation/Editing, Issue List & CSV Export, Issue History

## 🎯 Summary

Added optional `distributor` and `distributor_role` (`Titular` / `Substitute`) fields to `support.Issue` so operators can record which distributor handled a delivery on Logistics (`L`) issues and configured Service (`S`) subcategories (such as special deliveries). Both fields are filterable in the issue list, included in the exported CSV, and tracked in issue history.

## ✨ Changes

### 1. Model fields, choices, and setting

**Files:** `support/choices.py`, `support/models.py`, `settings.py`, `support/migrations/0052_historicalissue_distributor_and_more.py`

- Added `ISSUE_DISTRIBUTOR_ROLES` (`"T"` for Titular, `"S"` for Substitute) in `support/choices.py`.
- Added `ISSUE_DISTRIBUTOR_SUBCATEGORIES = ["special-delivery", "envio-especial"]` in `settings.py` to configure which Service (`S`) subcategories expose the distributor fields.
- Added `distributor` (`ForeignKey("logistics.Distributor", null=True, blank=True, on_delete=models.SET_NULL)`) and `distributor_role` (`CharField`, blank by default) to `Issue`, and generated migration `support.0052`. Using `SET_NULL` ensures deleting a distributor never cascades to issues.

```python
distributor = models.ForeignKey(
    "logistics.Distributor",
    verbose_name=_("Distributor"),
    null=True,
    blank=True,
    on_delete=models.SET_NULL,
)
```

### 2. Forms, validation, and admin

**Files:** `support/forms.py`, `support/admin.py`

- Added `issue_allows_distributor`, `_configure_distributor_field`, and `_clean_distributor_fields` helpers so `IssueStartForm` and `IssueChangeForm` share queryset and cleanup rules.
- `IssueStartForm` lists only active distributors; `IssueChangeForm` lists active distributors plus the issue's existing distributor even if later deactivated.
- Both forms clear `distributor` and `distributor_role` whenever the category/subcategory does not allow them, and clear `distributor_role` when no distributor is selected.
- Added `"distributor"` to `IssueAdmin.raw_id_fields`, exposed `distributor` and `distributor_role` in `IssueAdmin.list_display` (with `list_select_related` and `distributor_role` in `list_filter`), and enabled `list_editable = ["distributor_role"]` to edit roles directly from the admin list.

### 3. Views, filters, templates, and translations

**Files:** `support/views/all_views.py`, `support/filters.py`, `support/templates/new_issue.html`, `support/templates/view_issue.html`, `support/templates/list_issues.html`, `locale/es/LC_MESSAGES/django.po`

- Passed `show_distributor_section` and `distributor_subcategory_ids_json` from `NewIssueView` and `IssueDetailView` so the distributor section is shown for `L` issues and dynamically toggled for `S` subcategories matching `ISSUE_DISTRIBUTOR_SUBCATEGORIES`, with `Choices.js` search and role field disabled until a distributor is picked.
- Added `distributor` and `distributor_role` filters to `IssueFilter` (when `logistics` is installed), displayed the distributor column in `list_issues.html`, and appended `Distributor` and `Distributor role` columns to `IssueListView.export_csv` using `select_related("distributor")`.
- Added Spanish translations for `"Titular"`, `"Substitute"`, and `"Distributor role"` in `locale/es/LC_MESSAGES/django.po`, and fixed the fuzzy singular/plural translations for `Distributor` (`"distribuidor"` / `"distribuidores"`).

## 📁 Files Modified

- **`settings.py`** — Added `ISSUE_DISTRIBUTOR_SUBCATEGORIES` default setting
- **`support/choices.py`** — Added `ISSUE_DISTRIBUTOR_ROLES` choices
- **`support/models.py`** — Added `distributor` and `distributor_role` fields to `Issue`
- **`support/forms.py`** — Integrated distributor and role fields, querysets, and `clean()` validation in `IssueStartForm` and `IssueChangeForm`
- **`support/views/all_views.py`** — Added distributor context in issue creation/detail views, `select_related("distributor")` in list queryset, and CSV export columns
- **`support/filters.py`** — Added `distributor` and `distributor_role` filters to `IssueFilter`
- **`support/admin.py`** — Added `"distributor"` to `IssueAdmin.raw_id_fields`, exposed `distributor` and `distributor_role` in `list_display`/`list_filter`, and made `distributor_role` editable in the changelist
- **`support/templates/new_issue.html`** — Added distributor section and client-side toggling/search
- **`support/templates/view_issue.html`** — Added distributor section and client-side toggling/search
- **`support/templates/list_issues.html`** — Added distributor/role filters and distributor table column
- **`locale/es/LC_MESSAGES/django.po`** — Added Spanish translations for distributor role labels and fixed fuzzy `distributor`/`distributors` verbose names
- **`tests/factories/logistics_factories.py`** — Added `DistributorFactory`
- **`tests/factories/__init__.py`** — Exported `DistributorFactory`
- **`CHANGELOG.md`** — Added entry for CRM-15

## 📁 Files Created

- **`support/migrations/0052_historicalissue_distributor_and_more.py`** — Schema migration for `Issue` and `HistoricalIssue`
- **`tests/test_issue_distributor.py`** — Automated tests covering form visibility, validation, inactive distributor preservation, `SET_NULL` safety, list filters, CSV export, and issue history
- **`docs/en/devnotes/2026-12-16-crm-15-issue-distributor.md`** — This English devnote
- **`docs/es/devnotes/2026-12-16-crm-15-distribuidor-en-incidencias.md`** — Spanish translation of this devnote

## 🧪 Manual Testing

1. **Logistics or Special Delivery issue creation and edit:**
   - Open "New issue" for Logistics (`L`) or Service (`S`) selecting `envio-especial` / `special-delivery`, pick a distributor and `Titular` or `Substitute`, and save.
   - **Verify:** Both values persist on the issue view, appear in `list_issues`, and appear in the exported `issues_export.csv`.

2. **Edge cases (optionality and subcategory change):**
   - Create a Logistics issue leaving Distributor empty, or switch a Service issue away from `envio-especial` in `view_issue`.
   - **Verify:** Creating without a distributor succeeds, the role select remains disabled when no distributor is chosen, and switching away from an enabled Service subcategory clears both fields on save.

## 📝 Deployment Notes

- Run `python manage.py migrate` to apply `support.0052_historicalissue_distributor_and_more`.
- Run `python manage.py compilemessages` to compile the new Spanish translations.
- No manual `local_settings.py` edits are required for `envio-especial`, since it is included in `ISSUE_DISTRIBUTOR_SUBCATEGORIES` by default.

---

- **Date:** 2026-12-16
- **Author:** Tanya Tree + Gemini 4 Neon
- **Branch:** `crm-15-distribuidor-en-incidencias`
- **Type:** Feature
- **Modules affected:** `support`, `logistics`, `locale`, `tests`
