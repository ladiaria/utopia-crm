# Another seller's console only for Managers; factories for the tests

- **Date:** 2026-12-10
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#237 (GitLab)
- **Type:** Security fix and test tooling
- **Component:** Support (seller console), tests
- **Impact:** Sellers, Managers, developers and coding agents

## 🎯 Summary

1. `seller_console_list_campaigns` with a `seller_id` (URL `seller_console_list_campaigns_manager`) opens another
   seller's console. Its check was `not is_staff and not in Managers`, but the view is `@staff_member_required`, so the
   condition was never true: any staff user, a seller included, could open any other seller's console by changing the
   id in the URL. la diaria fixed it in its own override of the view (CRM-24, `!424`); this brings the fix to the base,
   where every other installation still had it open.
2. New factory_boy factories for the data the tests build by hand most often: `UserFactory` (with `groups=[...]`, moved
   from la diaria's package), `SellerFactory`, `IssueFactory` and `ActivityFactory`.
3. `AGENTS.md` now says when to use fixtures (catalogue) and when to use factories (the data of the case), and lists the
   available factories.

## ✨ Changes

### 1. Another seller's console

**File:** `support/views/seller_console.py`

- The check is now `in_group(request.user, "Managers")` (from `core.templatetags.core_tags`), which is also true for
  Admins and superusers, like the campaign management menu. Anyone else is redirected to `home` with the same error
  message as before.
- A seller opening their own console (no `seller_id`) is unchanged.

### 2. Factories

**Files:** `tests/factories/auth_factories.py`, `tests/factories/support_factories.py`,
`tests/factories/core_factories.py`, `tests/factories/__init__.py`

- `UserFactory`: a staff user with password `x` by default. `groups=["Finances"]` adds it to those groups by name,
  creating any that are missing. It comes from `utopia_crm_ladiaria/tests/factories.py` (CRM-24), where the argument was
  called `grupos`.
- `SellerFactory`: a seller with its own `UserFactory` user. `user__groups=["Sellers"]` puts that user in a group and
  `user=None` leaves the seller without one.
- `IssueFactory`: an issue for a new contact. Category, subcategory and status are left empty on purpose: they are
  catalogue, so they come from fixtures.
- `ActivityFactory`: a pending outgoing activity for a new contact, dated now.
- All of them are exported from `tests.factories`.

### 3. The rule in `AGENTS.md`

**File:** `AGENTS.md`

New section "Fixtures for the catalogue, factories for the case", next to "Fixtures first":

- catalogue (products, price rules, routes, issue subcategories and statuses) → fixtures; `ProductFactory` and
  `RouteFactory` only for the deliberate exceptions;
- the data of the case (users, contacts, subscriptions, issues, invoices, activities) → factory_boy;
- nothing new in the old `tests/factory.py`; tests move to factories when they are touched, not in a mass rewrite;
- a table with every factory in `tests/factories/`.

## 📁 Files Created

- `tests/factories/auth_factories.py`
- `tests/factories/support_factories.py`
- `tests/test_seller_console_other_seller.py`

## 📁 Files Modified

- `support/views/seller_console.py`
- `tests/factories/core_factories.py`
- `tests/factories/__init__.py`
- `AGENTS.md`
- `CHANGELOG.md`

## 📚 Technical Details

`tests/test_seller_console_other_seller.py` calls the view function directly with `RequestFactory` instead of going
through the URL: a customization package can override `seller_console_list_campaigns_manager` through
`URLS_CUSTOM_MODULE` (la diaria does), and then the client would test the package's view, not the base's. It also
overrides `SPECIAL_ROUTES_FOR_SELLERS_LIST` to `[]`, because those route ids belong to each installation.

The four tests: a seller cannot open another seller's console (redirect to `home`), a seller opens their own, and a
Manager and an Admin open another seller's. The first one fails without the fix.

## 🧪 Manual Testing

1. **Happy path:** log in as a user in Managers and open `/support/seller_console_manager/<seller id>/`. The other
   seller's console opens.
2. **Edge case:** log in as a staff user who is only in Sellers and open the same URL with another seller's id. You are
   sent to the home page with "You are not authorized to see this page".
3. **Unchanged:** the same seller opens `/support/seller_console/` and sees their own console.

## 📝 Deployment Notes

- No migrations required.
- No new translations (the error message already existed).
- Any staff user who is not in Managers or Admins and used another seller's console loses access to it.

## 🎓 Design Decisions

- **`in_group` rather than `groups.filter(name="Managers")`:** it also lets Admins and superusers in, as the rest of
  the campaign management tools do.
- **No catalogue in the new factories:** an issue factory with an invented subcategory, or an activity with an
  invented topic, would bring back the drift that "Fixtures first" avoids.
- **No mass migration of the old tests:** rewriting passing tests adds no coverage, makes the diff unreviewable and can
  make a test stop testing what it tested.

---

- **Date:** 2026-12-10
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** `utopia-crm-ladiaria-237-factories`
- **Type:** Security fix and test tooling
- **Modules affected:** `support`, `tests/factories`
