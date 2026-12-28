# UI / frontend

Detail for agents and developers writing or changing templates. `AGENTS.md` has the short rules.

The interface is built on **AdminLTE** with **Bootstrap**. When writing or modifying templates:

- Follow AdminLTE conventions: use its built-in components (cards/boxes, alerts, navbars, sidebars,
  data tables, form layouts) rather than rolling custom equivalents.
- Use Bootstrap utility classes and the grid system consistently — avoid inline styles.
- Keep forms and tables within AdminLTE's `box`/`card` wrappers.
- Prefer AdminLTE's color and icon conventions (`text-primary`, `bg-warning`, Font Awesome icons).
- New pages should feel visually consistent with the rest of the CRM, not like a separate design.
- **Always check `static/admin-lte/plugins/` first** before adding any new JS dependency — run
  `ls static/admin-lte/plugins/` to see what is already bundled.
- **Datepickers**: prefer HTML5 `<input type="date/datetime-local">`. If a richer picker is needed,
  use `tempusdominus-bootstrap-4` (already bundled). A CDN or a new package is a last resort.

## AdminLTE template block order

jQuery loads at the end of `<body>` via `{% block javascript %}` in `templates/adminlte/base.html`.
Block order:

1. `{% block stylesheets %}` — in `<head>`. CSS and `<link>` tags only. **Never put JavaScript
   here** — `$` is not defined yet.
2. `{% block javascript %}` — loads jQuery + AdminLTE libs. Do not override.
3. `{% block extra_js %}` — **all custom JavaScript goes here**.
4. `{% block extra_foot %}` — general use after scripts.

**Select a form or a submit button by id or class**, never with a bare `form` or `button[type=submit]`: every page already
has the logout forms of the header and the sidebar, and the first one of the page is one of those.

**Breadcrumbs**: use `BreadcrumbsMixin` in class-based views and pass the context directly in
function-based views. Never override the breadcrumbs block in the template.

## Template blocks for customization packages

A customization package extends a base template and fills its empty blocks; it never copies the `content` block.

- **Extra contact detail tabs**: a package's `contact_detail/detail.html` (extending the base one) fills the empty
  `extra_tabs` and `extra_tab_panes` blocks.
- **Extra contact detail actions**: a package's `contact_detail/detail.html` fills the empty `extra_actions` block,
  at the end of the button bar above the tabs (New Activity, New Issue…). Each button checks its own permission.
- **Extra subscription card sections**: a package's `contact_detail/tabs/includes/_subscription_card.html` (extending
  the base one) fills the empty `extra_sections` block, full width under the subscription details. `extra_information`
  sits in a quarter-width column: use it only for a line or two.
- **Extra seller console actions**: a package's `seller_console.html` (extending the base one) fills the empty
  `extra_sale_actions` block, under the sale buttons. It sits outside `consoleForm`, so it can hold its own forms.
- **Extra takeover queue actions**: a package's `email_takeovers/queue.html` (extending the base one) fills the empty
  `duplicate_actions` block, in the last column of each approved request whose duplicate contact is still to merge. It
  is inside the loop: `req.contact_id` is the contact that stays and `req.duplicate_contact` the one to merge into it.
