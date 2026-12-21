# Documenting a Change

These instructions define how to document work done in the **utopia-crm** project.

## Where each thing goes

Every ticket leaves:

1. **A short entry in `CHANGELOG.md`** (project root) for the people who use the CRM. It is published as written, and
   a long text is not read.
2. **The why in the commit body**, in two or three lines: it travels with the code, and `git log` or `git blame` find
   it without access to the issue tracker.
3. **The detail in the pull request description**: how it was tested, cases, discussed decisions.
4. **Lasting rules** (how something works and why) in the topic's doc under `docs/`.

No devnotes are written. The ones in `docs/en/devnotes/` and `docs/es/devnotes/` stay as an archive.

---

## CHANGELOG.md Entry

### Format

Insert below the current version heading at the top of `CHANGELOG.md` (e.g. `## v0.5.1`):

```markdown
## YYYY-MM-DD — <TICKET> Short description of change

- What changed and why (user/operator-facing language)
- Second notable change
- Deployment: migrations required / no migrations required
- **Author:** Name (+ AI model if applicable)
```

`<TICKET>` is the identifier of wherever the task came from (e.g. `CRM-83`; a GitLab issue as
`it/utopia-crm-ladiaria#N`, never a bare `#N`). Without a ticket, use the branch name.

### Rules

- 3–5 bullet points maximum, one sentence each
- Plain language — no code snippets, no file paths
- Always include whether migrations are required

### Releasing a version

When asked to cut a version, add the release date to the current heading (e.g. `## v0.5.1 (2026-12-21)`), prepend a
new version heading above it for future entries, and update the version string in
`templates/components/_footer.html` (the `{% block version %}` block).

## Author Detection

```bash
git config user.name
```

- Working solo: `**Author:** Jane Smith`
- Working with AI: `**Author:** Jane Smith + <AI model actually in use>` — the session's own model name, never a fixed
  example
