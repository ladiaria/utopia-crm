# Price rules

Price rules (`core.models.PriceRule`) turn the products a subscription **carries** into the products that get
**priced and invoiced**. They do two kinds of things:

- **Bundle products into another one with its own price.** A subscription carries one product per weekday; when it has
  exactly 2, 3 or 5 of them, a rule replaces them with a "2 days", "3 days" or "5 days" product, which is what gets
  priced. No subscription carries the bundled product itself.
- **Add a product, usually a discount.** A rule counts how many products the subscription has and adds a percentage
  discount for quantity.

The rules are applied by `core.utils.process_products`. Every field of the admin form has a help text; this page is
the full algorithm, with diagrams and worked examples. Spanish version: [reglas_de_precio.md](../es/reglas_de_precio.md).

## Where they are applied

`process_products(input_product_dict)` receives `{str(product_id): copies}` and returns `{product_id: copies}` (the
keys come back as integers). It is called by:

| Caller | What for |
|---|---|
| `Subscription.product_summary` | Billing (`calc_price_from_products`) and every screen that shows a subscription's price |
| `support.views.api_dynamic_prices` | The price shown while selling or changing products |

So a change to a rule applies **from the next invoice of every subscription it touches**, and immediately to the
prices shown while selling. Issued invoices do not change.

## The algorithm

```mermaid
flowchart TD
    start(["Products the subscription carries"]) --> loop{"Next active rule,<br/>by priority (lowest first)"}
    loop -- "no rules left" --> rest["Append every product<br/>no rule took out"] --> out(["Products to price"])
    loop --> block{"Does the subscription have a product<br/>from 'Products that block it',<br/>or did an earlier rule make one?"}
    block -- yes --> loop
    block -- no --> bundle{"Are the subscription's products<br/>exactly one of the<br/>'Bundles that skip it'?"}
    bundle -- yes --> loop
    bundle -- no --> count["Count products<br/>(depends on 'What it counts')"]
    count --> wild{"'What it counts'"}
    wild -- "One it looks for, plus any other" --> any{"More than one product,<br/>and at least one<br/>from the list?"}
    any -- yes --> add["Add the resulting product"] --> loop
    any -- no --> loop
    wild -- "empty, or every product" --> cmp{"Count matches<br/>'Comparison' + 'How many'?"}
    cmp -- no --> loop
    cmp -- yes --> mode{"'What it does'"}
    mode -- "Replace them" --> replace["Take out every product it looks for,<br/>put the resulting product instead"] --> loop
    mode -- "Add" --> add
    mode -- "Replace one" --> crash["Error: the price<br/>cannot be calculated"]
```

Step by step, for each active rule in ascending `priority` (rules with no priority go last: PostgreSQL sorts `NULL`
last):

1. **Blocked?** If any product in `products_not_pool` is among the subscription's remaining products, or among the
   products earlier rules already put in the output, the rule is skipped.
2. **Bundle to skip?** If the subscription's remaining products are exactly (as a multiset) the products of one of the
   `ignore_product_bundle` bundles, the rule is skipped.
3. **Count.** What is counted depends on `wildcard_mode`:
   - **Empty:** the remaining products that are in `products_pool`.
   - **`pool_or_any` ("Every product of the subscription")**: `products_pool` is **ignored**. It counts every remaining
     product except:
     - products with `has_implicit_discount` ("Excluded from general discounts");
     - products of type "Other" (`O`), checked or not (it/utopia-crm-ladiaria#90);
     - a discount (`D` or `P`) with a `target_product`: the discount itself does not count, and it takes its target
       out of the count. If the target is not among the remaining products but an earlier rule made it (a discount on
       the "5 days" product), the count goes down by one.

     It then adds one for every product made by an earlier "Replace them" rule whose resulting product is not a
     discount and not excluded from general discounts: a bundle counts as **one** product.
   - **`pool_and_any` ("One it looks for, plus any other product")**: if the subscription carried more than one product
     (counted before any rule) and at least one of the remaining ones is in the list, the resulting product is added,
     with the copies of the first product the subscription carries. `amount_to_pick`,
     `amount_to_pick_condition` and `mode` are ignored. Go to the next rule.
4. **Compare.** `eq` ("Exactly"): count == `amount_to_pick`. `gt` ("More than"): count > `amount_to_pick`. If it does
   not match, go to the next rule.
5. **Act**, by `mode`:
   - **1, "Replace them"**: puts `resulting_product` in the output, with the copies of the first counted product, and
     takes **every** product of `products_pool` out of the remaining products, so later rules do not see them.
   - **3, "Add"**: puts `resulting_product` in the output, with the copies of the first product the subscription
     carries. Nothing is taken out.
   - **2, "Replace one"**: **broken.** It indexes a `Product` as if it were a tuple (`products_in_list_and_pool[0][1]`)
     and raises `TypeError` as soon as such a rule matches. Do not use it.
6. After the last rule, every remaining product is appended to the output.

The output is a dict: if two rules make the same resulting product, it is there once.

## What happens next: one percentage discount per invoice

`calc_price_from_products` prices the output. For percentage discounts (`P`) without a target, it keeps **only the
last one found**, and the rule outputs come before the remaining products. So when a subscription already carries
its own untargeted percentage discount, that one wins and the quantity discount a rule added is not applied.

## Fields

| Field | Admin label | What it does |
|---|---|---|
| `active` | Active | Only active rules are applied |
| `priority` | Order | Order of evaluation, lowest first; empty goes last. Not related to the product's billing priority |
| `notes` | Notes | For people; the code does not read them |
| `wildcard_mode` | What it counts | Empty, `pool_or_any` or `pool_and_any`: see step 3 |
| `products_pool` | Products it looks for | What is counted when "What it counts" is empty; ignored with `pool_or_any` |
| `amount_to_pick_condition` | Comparison | `eq` (Exactly) or `gt` (More than) |
| `amount_to_pick` | How many | The number compared against |
| `mode` | What it does | 1 Replace them, 3 Add; 2 Replace one is broken |
| `resulting_product` | Resulting product | What the rule makes. Required for modes 1 and 3: without it, `process_products` fails |
| `products_not_pool` | Products that block it | Step 1 |
| `ignore_product_bundle` | Bundles that skip it | Step 2 |
| `choose_one_product` | Product to replace | Only for mode 2, which is broken |

## Example: a newspaper's rules

The rules la diaria runs (six, all active). Weekday products are `mon` … `fri`; the bundles are `2-days`, `3-days`
and `5-days`; the quantity discounts are `qty-2` (8 %) and `qty-3+` (10 %).

| Order | What it counts | Products it looks for | Condition | What it does | Resulting product |
|---|---|---|---|---|---|
| 1 | Empty | `mon` … `fri` | Exactly 5 | Replace them | `5-days` |
| 2 | Empty | `mon` … `fri` | Exactly 3 | Replace them | `3-days` |
| 3 | Empty | `mon` … `fri` | Exactly 2 | Replace them | `2-days` |
| 4 | Every product | (none) | More than 3 | Add | `qty-3+` |
| 5 | Every product | (decorative) | Exactly 2 | Add | `qty-2` |
| 6 | Every product | (decorative) | More than 2 | Add | `qty-3+` |

Rule 4 is redundant: whenever it matches (4 or more), rule 6 (3 or more) matches too and adds the same product.

```mermaid
flowchart LR
    subgraph carries["The subscription carries"]
        mon & tue & wed & thu & fri
        digital
    end
    subgraph bundle["Rules 1–3: bundle the weekdays"]
        five["5-days"]
    end
    subgraph qty["Rules 4–6: count products"]
        c["5-days + digital<br/>= 2 products"]
    end
    mon & tue & wed & thu & fri --> five
    five --> c
    digital --> c
    c --> res(["Priced: 5-days, digital, qty-2 (8 %)"])
```

Worked examples, checked by running `process_products` on these rules:

| The subscription carries | Rule that matches | Priced |
|---|---|---|
| `mon`, `thu` | 3 | `2-days` |
| `mon`, `wed`, `fri` | 2 | `3-days` |
| `mon` … `fri` | 1 | `5-days` |
| `thu` | none (1 weekday) | `thu` at its own price |
| `mon` … `thu` | none of 1–3 (4 weekdays); 4 and 6 count 4 products | each weekday at its own price, plus `qty-3+` |
| `digital` | none | `digital` |
| `digital`, `weekend` | 5 | both, plus `qty-2` |
| `mon` … `fri`, `digital`, `slow-journalism` | 1, then 6 (3 products: not more than 3, so 4 does not) | `5-days`, both, plus `qty-3+` |
| `digital`, `weekend`, discount targeting `digital` | none: `digital` does not count, 1 product | both, plus the discount |
| `mon` … `fri`, `digital`, discount targeting `5-days` | 1; `5-days` does not count, 1 product | `5-days`, `digital`, the discount |
| `digital`, a product excluded from general discounts | none: 1 product | both |

A single weekday, or four, matches no bundling rule: each weekday is priced on its own, so their own prices matter.

## Pitfalls

- **Order matters.** The quantity rules must come after the bundling rules: before them, five weekdays would count as
  five products.
- **`products_pool` is decorative with `pool_or_any`.** The admin still shows it; the help text says so.
- **An untargeted discount counts as a product with `pool_or_any`**, unless it is excluded from general discounts.
  Since only one untargeted percentage discount applies per invoice, it usually does not change the price.
- **Copies.** The resulting product takes the copies of one product (the first counted, or the first carried), not a
  sum.
- **`resulting_product` is nullable but required in practice** for modes 1 and 3.
- **Unused in la diaria** (counted in production, 2026-12-03): mode 2, `pool_and_any`, `choose_one_product`,
  `products_not_pool` and `ignore_product_bundle`. They are documented here as the code behaves, not as recommended
  options.
