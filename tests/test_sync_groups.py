from io import StringIO
from unittest import mock

from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from core.groups import declared_groups, sync_groups


def permission(name):
    app_label, codename = name.split(".")
    return Permission.objects.get(content_type__app_label=app_label, codename=codename)


def names(group_name):
    permissions = Group.objects.get(name=group_name).permissions.select_related("content_type")
    return {f"{p.content_type.app_label}.{p.codename}" for p in permissions}


def declare(groups):
    """Replace what the installed apps declare."""
    return mock.patch("core.groups.declared_groups", return_value={name: set(perms) for name, perms in groups.items()})


class TestDeclaredGroups(SimpleTestCase):
    def _declared(self, **modules):
        """Declarations of the given apps, as if each one had that `GROUP_PERMISSIONS`."""

        def fake_import(path):
            return mock.Mock(GROUP_PERMISSIONS=modules[path.split(".")[0]])

        with (
            mock.patch("core.groups.module_has_submodule", return_value=True),
            mock.patch("core.groups.import_module", side_effect=fake_import),
        ):
            return declared_groups(app_labels=list(modules))

    def test_the_apps_add_up(self):
        declared = self._declared(
            core={"Managers": ["core.view_contact"]},
            support={"Managers": ["support.view_issue"], "Extra": []},
        )
        self.assertEqual(declared, {"Managers": {"core.view_contact", "support.view_issue"}, "Extra": set()})

    def test_a_malformed_declaration_fails(self):
        for value in ("core.view_contact", ["view_contact"]):
            with self.subTest(value=value), self.assertRaises(ImproperlyConfigured):
                self._declared(core={"Managers": value})


class TestBaseDeclaration(TestCase):
    def test_every_permission_exists(self):
        """A typo or a removed model in `core/group_permissions.py` shows up here."""
        for changes in sync_groups(app_labels=["core"], dry_run=True):
            self.assertEqual(changes.missing, [], changes.name)


class TestSyncGroups(TestCase):
    def test_creates_the_group_with_its_permissions(self):
        with declare({"Managers": ["core.view_contact"], "Empty": []}):
            sync_groups()
        self.assertEqual(names("Managers"), {"core.view_contact"})
        self.assertEqual(names("Empty"), set())

    def test_keeps_what_was_given_by_hand(self):
        Group.objects.create(name="Managers").permissions.add(permission("core.delete_contact"))
        with declare({"Managers": ["core.view_contact"]}):
            sync_groups()
        self.assertEqual(names("Managers"), {"core.view_contact", "core.delete_contact"})

    def test_a_second_run_changes_nothing(self):
        with declare({"Managers": ["core.view_contact"]}):
            sync_groups()
            changes = sync_groups()[0]
        self.assertFalse(changes.created)
        self.assertEqual(changes.added, [])

    def test_strict_removes_only_in_declared_groups(self):
        for name in ("Managers", "By hand"):
            Group.objects.create(name=name).permissions.add(permission("core.delete_contact"))
        with declare({"Managers": ["core.view_contact"]}):
            sync_groups(strict=True)
        self.assertEqual(names("Managers"), {"core.view_contact"})
        self.assertEqual(names("By hand"), {"core.delete_contact"})

    def test_dry_run_saves_nothing(self):
        Group.objects.create(name="Managers").permissions.add(permission("core.delete_contact"))
        with declare({"Managers": ["core.view_contact"], "New": []}):
            sync_groups(strict=True, dry_run=True)
        self.assertEqual(names("Managers"), {"core.delete_contact"})
        self.assertFalse(Group.objects.filter(name="New").exists())

    def test_a_missing_permission_is_reported_and_the_rest_is_applied(self):
        out, err = StringIO(), StringIO()
        with declare({"Managers": ["core.view_contact", "core.does_not_exist"]}):
            call_command("sync_groups", stdout=out, stderr=err)
        self.assertEqual(names("Managers"), {"core.view_contact"})
        self.assertIn("core.does_not_exist", err.getvalue())
        self.assertIn("(Managers)", err.getvalue())

    def test_the_output_says_what_it_adds_and_removes(self):
        Group.objects.create(name="Managers").permissions.add(permission("core.delete_contact"))
        out = StringIO()
        with declare({"Managers": ["core.view_contact"]}):
            call_command("sync_groups", "--strict", "--dry-run", stdout=out)
        self.assertIn("+ core.view_contact", out.getvalue())
        self.assertIn("- core.delete_contact", out.getvalue())
        self.assertIn("nothing saved", out.getvalue())
