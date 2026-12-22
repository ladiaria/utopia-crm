# AGENTS.md

Guidance for coding agents (Claude Code, Codex, Cursor and others) in this repository. `CLAUDE.md` only imports it, so
Claude Code loads it too: edit this file, not that one. It is sent with every request, so keep it to the rules that
always apply and link the detail (see «Detail on demand»).

## What this repository is

`utopia-crm` is the open-source base Django CRM app: contacts, subscriptions, billing, logistics and call-center
support. It contains `manage.py`, all settings files and the core Django apps.

It is designed to be **extended without being modified**: a deployment installs a private customization package in the
same virtualenv (`pip install -e`) and registers it from `local_settings.py`. When a behaviour looks missing or
hardcoded, the answer is usually a hook (see «Extension patterns»), not a patch to this repo.

## Common commands

```bash
python manage.py runserver
python -W ignore manage.py test --settings=test_settings --keepdb tests.test_contact   # one test module
python manage.py makemigrations --settings=migration_settings [app]   # never with local_settings
python manage.py migrate
python manage.py check   # loads local_settings automatically
```

## Settings hierarchy

| File | Purpose |
| --- | --- |
| `settings.py` | Base settings for all environments |
| `local_settings.py` | Local/prod overrides, gitignored: **never stage or commit it**. Registers the customization package in `INSTALLED_APPS` and sets `URLS_CUSTOM_MODULE` |
| `migration_settings.py` (+ optional `local_migration_settings.py`) | For `makemigrations`: with `local_settings` loaded, migrations get contaminated with local configuration |
| `test_settings.py` (+ optional `local_test_settings.py`) | Imports `settings` + `local_settings`, overrides `ALLOWED_HOSTS` and language |
| `ci_test_settings.py` | CI-only test settings |

## Django apps

`core` (contacts, subscriptions, products, campaigns, price rules, discounts, email replacements; DRF serializers and
router, Mailtrain, web-user sync: `updatewebuser`, signals), `invoicing` (billing cycles, invoices, MercadoPago data),
`support` (issues, scheduled tasks, sellers, sales records), `logistics` (delivery routes), `community`,
`advertisement`.

## Extension patterns

- **Custom URLs**: `URLS_CUSTOM_MODULE` (e.g. `'mypackage.urls'`) in `local_settings.py` prepends the package's URL
  patterns to the base ones, so it can override any base URL.
- **Custom validation**: `WEB_UPDATE_USER_VALIDATION_MODULE`, a module with validation functions.
- **ID document validation**: `CONTACT_ID_DOCUMENT_VALIDATOR`, dotted path of a callable
  `(id_document, id_document_type)` that raises `ValidationError`; `ContactAdminForm` and `ContactUpdateForm` call it on
  clean. Without it nothing is validated.
- **Which open "not delivered" issues block logistics ones**: `ISSUE_NOT_DELIVERED_BLOCK_FILTER`, dotted path of a
  callable that receives their queryset and returns the ones that block.
- **Template blocks**: a package extends a base template and fills its empty blocks (contact detail tabs and actions,
  subscription card sections, seller console actions). Never copy the `content` block. The list is in
  [`docs/en/ui.md`](docs/en/ui.md).
- **Groups and permissions**: each app declares them in `group_permissions.py` and `manage.py sync_groups` applies them.
  **A new permission, or a group that needs one more, is added to that list in the same PR**: no fixtures, no data
  migrations, not only in the admin. See [`docs/en/groups.md`](docs/en/groups.md).
- **Feature flags**: many behaviours are toggled via settings (e.g. `WEB_UPDATE_USER_ENABLED`, `EFACTURA_ENABLED`,
  `MERCADOPAGO_ENABLED`, `REQUIRE_ROUTE_FOR_BILLING`).

A customization package is **not** in the base `INSTALLED_APPS`: `local_settings.py` adds it. Not finding it in this
repo is expected.

## Tests

- In `tests/`, prefixed `test_`. Always `-W ignore`, `--settings=test_settings` and `--keepdb`; exclude `broken` with
  `--exclude-tag broken`. Transactional tests run in isolation.
- **Fixtures for the catalogue** (products, price rules, routes, issue statuses), never hand-built: hand-rolled catalogue
  drifts from production. Build by hand only data that must *not* behave like production.
- **factory_boy for the data of the case**, from `tests.factories`: `UserFactory`, `ContactFactory`, `AddressFactory`,
  `SubscriptionFactory`, `CampaignFactory`, `ActivityFactory`, `SellerFactory`, `IssueFactory`, `InvoiceFactory`,
  `InvoiceItemFactory` (`ProductFactory` and `RouteFactory` are catalogue: prefer fixtures). Nothing new in the old
  `tests/factory.py`.
- **Read [`docs/en/testing.md`](docs/en/testing.md) before writing a test**: what each factory builds, the fixtures,
  and `TEST_CONTACT_ID_SECURE_LIMIT` for tests that talk to a running CMS.

## UI / frontend

AdminLTE + Bootstrap: use their components and utility classes, no inline styles, and check `static/admin-lte/plugins/`
before adding any JS dependency. **Custom JavaScript goes in `{% block extra_js %}`, never in `stylesheets`** (jQuery is
not loaded yet). Breadcrumbs via `BreadcrumbsMixin` or the view context, never by overriding the block. **Read
[`docs/en/ui.md`](docs/en/ui.md) before writing or changing a template.**

## Code style

- **Black, line length 120**, written Black-compatible by hand. **Never run `black` on an existing file** just because
  you touched it: much of the repo isn't Black-formatted, and the real change gets lost in noise. Only on new files.
- **flake8** with `--max-line-length=120` (no config file; the default 79 reports false positives).
- **djlint** for templates: `djlint --check --indent 2 --profile django <file>`.

## Known gotchas

- **Payment method**: only `Subscription.payment_type` (choices from `settings.SUBSCRIPTION_PAYMENT_METHODS`) is in use;
  `payment_method_fk` and `payment_type_fk` are not wired up in billing, filters or forms.
- **Bulk contact updates**: never `save()` per `Contact` (each save triggers the web-user sync); use `email__in` plus
  `bulk_update` (minutes versus under a second on real data).

## Key integrations

- **Web system sync** (`utopia-cms` / ldsocial): HTTP subscriber sync via `LDSOCIAL_URL` (enough on its own: the
  endpoint URIs derive from it) and the `WEB_UPDATE_*` settings.
- **GeoDjango**: PostGIS, GDAL and GEOS are required; on macOS set `GDAL_LIBRARY_PATH` and `GEOS_LIBRARY_PATH` in
  `local_settings.py`.

## Detail on demand

Read these only when the task needs them; don't import them with `@`:

- [`docs/en/testing.md`](docs/en/testing.md): test database setup, fixtures, factories.
- [`docs/en/ui.md`](docs/en/ui.md): AdminLTE conventions, template block order, blocks for customization packages.
- [`docs/en/price_rules.md`](docs/en/price_rules.md): how price rules work.
