# Lighter AGENTS.md: test and UI detail moved to docs

- **Date:** 2026-12-14
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-51 (Plane)
- **Type:** Refactor
- **Component:** Documentation for coding agents
- **Impact:** Token usage of agent sessions; no change to the application

## 🎯 Summary

`AGENTS.md` is sent with every request of every coding agent session, so its size is paid on every message. At 11.7 KB
(about 2,900 tokens) it carried detail that only matters for some tasks: what each test factory builds, the AdminLTE
conventions and the template blocks for customization packages. That detail now lives in `docs/en/` and `AGENTS.md`
keeps every rule in short form, pointing to the doc to read before the task that needs it. It goes down to 6.3 KB.
Follows CRM-50, which did the same for `utopia-crm-ladiaria`.

## ✨ Changes

### 1. Test detail moved to the testing doc

**File:** `docs/en/testing.md`

New «Writing tests» section with «Fixtures first», the fixtures/factories rule, the factories table and
`TEST_CONTACT_ID_SECURE_LIMIT`, moved as they were. `AGENTS.md` keeps the rules and the names of the factories.

### 2. UI guide in its own doc

**File:** `docs/en/ui.md`

The AdminLTE conventions, the template block order, the breadcrumbs rule and the template blocks a customization
package fills (contact detail tabs and actions, subscription card sections, seller console actions), moved as they were.

### 3. Compact AGENTS.md

**File:** `AGENTS.md`

Same sections and rules, shorter, plus a «Detail on demand» list. Nothing was dropped.

## 📁 Files Modified

- **`AGENTS.md`** — Rules in short form, with pointers to the detail docs
- **`docs/en/testing.md`** — New «Writing tests» section

## 📁 Files Created

- **`docs/en/ui.md`** — UI and template guide for agents and developers

## 🧪 Manual Testing

1. **An agent writes a test:**
   - Start a session in `utopia-crm` and ask for a new test
   - **Verify:** the agent reads `docs/en/testing.md` and uses fixtures for the catalogue and factories for the case

2. **An agent extends a base template from a package:**
   - Ask for a new button in the contact detail from a customization package
   - **Verify:** the agent reads `docs/en/ui.md` and fills `extra_actions` instead of copying the `content` block

## 📝 Deployment Notes

- No database migrations required
- Documentation only

---

- **Date:** 2026-12-14
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-51-agents-md-liviano
- **Type:** Refactor
- **Modules affected:** Documentation
