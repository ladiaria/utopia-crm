# Bulk Delete Campaign Status: Skip Worked and Successful Contacts, Confirm Before Deleting

- **Date:** 2026-11-30
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#209
- **Type:** Enhancement
- **Component:** Support — Campaign Management
- **Impact:** Data Integrity, Campaign Statistics, User Experience

## 🎯 Summary

`BulkDeleteCampaignStatusView` deleted every `ContactCampaignStatus` of the CSV contacts in the chosen campaign,
whatever state they were in. The filter was only `contact_id__in` plus the campaign, so contacts already called, and
the ones whose resolution was a sale (`S1`, `S2`), were removed too, together with what the campaign statistics said
about them. The distribution team asked to be able to choose.

The tool now works in two steps. The first one reads the CSV and shows a summary of what would be deleted and what
would be skipped, without deleting anything. The second one, a confirmation, deletes. A new scope field picks which
contacts are removed, and by default it is only the ones not worked yet.

## ✨ Changes

### 1. Three scopes, each including the one before

**Files:** `support/choices.py`, `support/views/campaign_management.py`

`BULK_DELETE_CAMPAIGN_STATUS_SCOPE` has three values:

| Value | Deletes |
| --- | --- |
| `not_worked` (default) | Contacts still "Not yet contacted" with no resolution |
| `not_successful` | Also the worked ones, except those with a sale resolution |
| `all` | Everything, as before |

The two conditions live in the view module as `Q` objects, and `campaign_statuses_in_scope()` applies them:

```python
NOT_WORKED_Q = Q(status=CAMPAIGN_STATUS.NOT_YET_CONTACTED) & (
    Q(campaign_resolution__isnull=True) | Q(campaign_resolution="")
)
SUCCESSFUL_Q = Q(campaign_resolution__in=SALE_RESOLUTIONS)
```

"Successful" reuses `SALE_RESOLUTIONS`, the same tuple that protects sales from automated closes.

### 2. Summary step

**Files:** `support/views/campaign_management.py`,
`support/templates/campaign_management/bulk_delete_campaign_status_confirm.html`

`form_valid()` no longer deletes. It reads the CSV (now in `read_contact_ids()`, which also drops repeated IDs), counts
the statuses in one `aggregate()` and renders the confirmation page with:

- the three groups (not worked, worked but not successful, successful), with their count and whether they are
  deleted or skipped;
- how many CSV IDs are not in the campaign;
- how many open activities (pending or delayed) of the removed contacts will be deleted too.

The page carries the campaign, the scope and the contact IDs to the next step in `BulkDeleteCampaignStatusConfirmForm`,
as hidden fields. When nothing would be deleted, the delete button is not shown.

### 3. Confirmation step

**File:** `support/views/campaign_management.py`

A POST with `confirm` goes to `confirm()`. It recomputes the scope instead of trusting the summary, and locks the rows
it deletes:

```python
ccs_to_delete = list(
    campaign_statuses_in_scope(statuses, form.cleaned_data["scope"])
    .select_related("contact")
    .select_for_update(of=("self",))
)
```

A contact a seller works between the summary and the confirmation is therefore skipped, not deleted. The open
activities deleted are only those of the removed contacts. Before, they were those of every CSV contact. The skipped
contacts stay in the campaign, so their schedules stay too. The `LogEntry` per deleted status is unchanged, and a new
info message reports how many contacts were skipped.

### 4. Form and texts

**Files:** `support/forms.py`, `support/templates/campaign_management/bulk_delete_campaign_status.html`,
`locale/es/LC_MESSAGES/django.po`

The scope is a radio group under the CSV and campaign fields, with a help text defining "not worked" and "successful".
The submit button now reads "Review before deleting", and the instructions describe the two steps. The Spanish
translations were added by hand at the end of the `.po`, as `makemessages` would reorder the whole file.

## 📁 Files Created

- **`support/templates/campaign_management/bulk_delete_campaign_status_confirm.html`** — the summary and confirmation
  page
- **`tests/test_bulk_delete_campaign_status.py`** — scopes, summary, confirmation and a contact worked in between

## 📁 Files Modified

- **`support/choices.py`** — `BULK_DELETE_CAMPAIGN_STATUS_SCOPE`
- **`support/forms.py`** — `scope` field; new `BulkDeleteCampaignStatusConfirmForm`
- **`support/views/campaign_management.py`** — two-step view, scope filtering, activities only of the removed
  contacts
- **`support/templates/campaign_management/bulk_delete_campaign_status.html`** — scope radios, instructions, button
- **`tests/test_csv_uploads.py`** — the CSV parsing tests go through both steps
- **`locale/es/LC_MESSAGES/django.po`** — Spanish translations

## 🎓 Design Decisions

- **A radio group instead of two checkboxes.** "Also the worked ones" and "also the successful ones" are nested: the
  second implies the first. Three exclusive options cannot express the impossible combination, so no JavaScript is
  needed to disable a checkbox.
- **The contact IDs travel as a hidden field**, not in the session. The confirmation does not depend on server state,
  and two tabs can preview different files without stepping on each other. The confirmation validates the IDs and
  recomputes everything, so a tampered value can only delete what the same user could delete by uploading a CSV.

## 🧪 Manual Testing

1. **Default scope (happy path):**
   - Prepare a CSV with every contact of an active campaign that has contacts not worked, worked and successful, plus
     an ID that is not in the campaign.
   - Upload it with the default scope and click "Review before deleting".
   - **Verify:** the table shows the three groups with their counts. Only "Not worked yet" is marked as deleted, and
     the IDs not in the campaign are listed apart. Nothing was deleted yet.
   - Confirm. **Verify:** the success message reports the deleted statuses and activities, and an info message
     reports the skipped contacts.

2. **All, including the successful (happy path):**
   - Same CSV, scope "All contacts, also the successful ones".
   - **Verify:** the three groups are marked as deleted, and confirming removes them all.

3. **Nothing to delete (edge case):**
   - Upload a CSV with only worked contacts and the default scope.
   - **Verify:** the page says there is nothing to delete and shows no delete button.

4. **Contact worked in between (edge case):**
   - Show the summary, then call one of the "not worked" contacts from the seller console, and confirm.
   - **Verify:** that contact stays in the campaign.

## 📝 Deployment Notes

- No database migrations required.
- Compile the translations (`compilemessages`).
- After deploying, update the CRM rules page in the wiki (`areas/crm`) with what the tool removes by default.

---

- **Date:** 2026-11-30
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** gl209-bulk-delete-campaign-status-levels
- **Type:** Enhancement
- **Modules affected:** Support (Campaign Management), Core (ContactCampaignStatus, Activity)
