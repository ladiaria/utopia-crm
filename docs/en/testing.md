# Testing

1. Database setup

    When running tests, Django will try to create a new database for testing purposes and create the `postgis` extension on it, this will fail if the Postgres user is the default unprivileged user created using the `INSTALL.md` steps. To solve this issue you have to follow [these instructions](https://stackoverflow.com/a/59074119/2292933) and choose one of the methods described there.

2. Running included tests

    With the virtualenv activated, execute the script `runtests.sh`.

## Writing tests

`AGENTS.md` has the short rules; this section has the detail. Read it before writing or changing a test.

### Fixtures first

**Prefer existing fixtures over building objects by hand in `setUpTestData`.** Hand-rolled objects
drift from the real catalogue: they get the slugs, prices, priorities and FKs that the test author
guessed, not the ones production actually has, so a test can pass against a fantasy and still break
in production. Declare them on the test class:

```python
fixtures = ["core_product", "core_productbundle", "core_pricerule", "logistics_route"]
```

**The only reason to build objects by hand** is when the test needs data that must *not* behave like
production — an edge case that doesn't exist in the catalogue, a deliberately malformed row, a
product with a price chosen to make an assertion readable. That is a real exception, not an excuse:
if fixture data would do, use the fixture.

Fixtures shipped with this repo live in `fixtures/`: `email_replacements`. A customization package may ship the
catalogue ones (products, price rules, routes).

**Groups with their real permissions** don't come from a fixture: call `sync_groups(app_labels=["core"])` (from
`core.groups`) in `setUpTestData`. `app_labels` leaves out what an installed customization package adds. See
[`groups.md`](groups.md).

### Fixtures for the catalogue, factories for the case

- **Catalogue → fixtures** (products, price rules, routes, issue subcategories and statuses): as above. A factory for
  catalogue data invents slugs and prices, which is exactly what fixtures avoid. That includes `ProductFactory` and
  `RouteFactory`: use them only for the deliberate exceptions above.
- **The data of the case → factory_boy** (users, contacts, subscriptions, issues, invoices, activities), when the test
  has to build it. Pass only the fields the test is about; the factory fills the rest.
- **Nothing new in `tests/factory.py`** (the old helper functions): new factories go in `tests/factories/`. When you
  touch a test, move it to factories if that makes it clearer, but don't rewrite passing tests just to migrate them.

Factories in `tests/factories/` (import them from `tests.factories`):

| Factory | Builds |
| --- | --- |
| `UserFactory` | A staff user; `groups=["Managers"]` puts it in those groups, creating them if missing |
| `ContactFactory`, `AddressFactory` | A contact; an address for a new contact |
| `SubscriptionFactory` | A subscription for a new contact (random type, status and payment type: set them) |
| `CampaignFactory`, `ActivityFactory` | A campaign; a pending activity for a new contact, dated now |
| `SellerFactory` | A seller with its own staff user (`user__groups=["Sellers"]`, or `user=None`) |
| `IssueFactory` | An issue for a new contact, without category or status |
| `InvoiceFactory`, `InvoiceItemFactory` | An unpaid invoice; an invoice item |
| `ProductFactory`, `RouteFactory` | Catalogue: prefer the fixtures |

### `TEST_CONTACT_ID_SECURE_LIMIT`

Opt-in (e.g. `999` in `local_test_settings.py`), only when the tests talk to a running CMS. `test9_update_contact`
then fails if the contact id goes over it, so it cannot collide with a real `Subscriber.contact_id`. With `--keepdb`
the id sequence keeps growing between runs: recreate the test db by running once without `--keepdb`.
