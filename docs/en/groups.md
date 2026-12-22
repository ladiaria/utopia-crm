# Groups and permissions

The default groups and their permissions are declared in code and applied by `manage.py sync_groups`. Spanish version:
[grupos.md](../es/grupos.md).

## Where they are declared

Any installed app can have a `group_permissions.py` module:

```python
GROUP_PERMISSIONS = {
    "Managers": ["core.can_merge_contacts", "support.can_offboard_seller"],
    "Sellers": [],
}
```

The base ones are in `core/group_permissions.py`. The command finds the module of every app in `INSTALLED_APPS` and adds
them all up, so a customization package declares only what it adds, without any setting.

## The command

```bash
python manage.py sync_groups --dry-run   # show what it would do
python manage.py sync_groups
```

- It creates the groups that don't exist and gives each one the declared permissions it lacks.
- It **never takes away** a permission given by hand in the admin, unless `--strict`. Try `--strict --dry-run` first: it
  lists what it would remove. Groups that nobody declares are never touched.
- A declared permission that doesn't exist (a typo, a removed model, `migrate` not run yet) is reported and skipped.
- It runs by hand, after `migrate`: Django creates the permissions at the end of `migrate`, so a data migration in the
  same run doesn't find them. It is not hooked to `post_migrate`, so test databases start without groups.

## Changing who has a permission

- **To give it to a group:** add it to the list, deploy, `migrate`, `sync_groups`. No data migration.
- **To take it away:** remove it from the list **and** from the group in the admin. If it is removed only in the admin,
  the next run gives it back.
