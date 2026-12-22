"""
Default groups and permissions, declared in code and applied by the `sync_groups` command.

Every installed app can have a `group_permissions.py` module with a `GROUP_PERMISSIONS` dict that maps a group name to a
list of permissions as `app_label.codename`. The declarations of all the apps are added up, so a customization package
extends the base groups without repeating or replacing them. See docs/en/groups.md.
"""

from dataclasses import dataclass, field
from importlib import import_module

from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils.module_loading import module_has_submodule

MODULE_NAME = "group_permissions"


@dataclass
class GroupChanges:
    """What a sync did, or would do in a dry run, to one group. `extra` are permissions it has but nobody declares."""

    name: str
    created: bool = False
    added: list = field(default_factory=list)
    extra: list = field(default_factory=list)
    missing: list = field(default_factory=list)


def declared_groups(app_labels=None):
    """`{group name: set of "app_label.codename"}`, adding up every installed app (or only `app_labels`)."""
    declared = {}
    for app_config in apps.get_app_configs():
        if app_labels is not None and app_config.label not in app_labels:
            continue
        if not module_has_submodule(app_config.module, MODULE_NAME):
            continue
        module_path = f"{app_config.name}.{MODULE_NAME}"
        for group_name, permissions in import_module(module_path).GROUP_PERMISSIONS.items():
            # A lone string would be read letter by letter
            if isinstance(permissions, str) or any(permission.count(".") != 1 for permission in permissions):
                raise ImproperlyConfigured(f"{module_path}: '{group_name}' must be a list of 'app_label.codename'")
            declared.setdefault(group_name, set()).update(permissions)
    return declared


@transaction.atomic
def sync_groups(strict=False, dry_run=False, app_labels=None):
    """
    Create the declared groups that don't exist and give each one the declared permissions it lacks. Permissions given
    by hand stay, unless `strict`. Groups that nobody declares are never touched. Returns a `GroupChanges` per group.
    """
    existing = {}
    for permission in Permission.objects.select_related("content_type"):
        existing.setdefault(f"{permission.content_type.app_label}.{permission.codename}", set()).add(permission)

    result = []
    for name, declared in sorted(declared_groups(app_labels).items()):
        group = Group.objects.filter(name=name).first()
        changes = GroupChanges(name=name, created=group is None)
        current = set(group.permissions.all()) if group else set()
        wanted = set().union(*(existing.get(permission, set()) for permission in declared))
        to_add, extra = wanted - current, current - wanted
        changes.missing = sorted(declared - existing.keys())
        changes.added = sorted(f"{p.content_type.app_label}.{p.codename}" for p in to_add)
        changes.extra = sorted(f"{p.content_type.app_label}.{p.codename}" for p in extra)
        result.append(changes)
        if dry_run:
            continue
        if group is None:
            group = Group.objects.create(name=name)
        group.permissions.add(*to_add)
        if strict:
            group.permissions.remove(*extra)
    return result
