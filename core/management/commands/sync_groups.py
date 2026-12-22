from django.core.management.base import BaseCommand

from core.groups import sync_groups


class Command(BaseCommand):
    """
    Create the default groups and give them their permissions, as declared in each app's `group_permissions.py`.

    Run it by hand after `migrate`, on a new database and on every deploy that adds a permission to a group. It is safe
    to run again: it only adds what is missing. It is not hooked to `post_migrate` on purpose, so that test databases
    start without groups.

    Usage:
        python manage.py sync_groups --dry-run            # show what it would do
        python manage.py sync_groups
        python manage.py sync_groups --strict --dry-run   # also show what --strict would take away
    """

    help = "Create the default groups and add the permissions they lack"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Show the changes without saving them")
        parser.add_argument(
            "--strict",
            action="store_true",
            help="Also remove from the declared groups the permissions that are not declared",
        )

    def handle(self, *args, **options):
        strict, dry_run = options["strict"], options["dry_run"]
        result = sync_groups(strict=strict, dry_run=dry_run)

        for changes in result:
            lines = [f"  + {permission}" for permission in changes.added]
            if strict:
                lines += [f"  - {permission}" for permission in changes.extra]
            if changes.created or lines:
                self.stdout.write(f"{changes.name}{' (new group)' if changes.created else ''}")
                for line in lines:
                    self.stdout.write(line)

        for permission in sorted({permission for changes in result for permission in changes.missing}):
            groups = ", ".join(changes.name for changes in result if permission in changes.missing)
            self.stderr.write(self.style.WARNING(f"Permission {permission} does not exist, skipped ({groups})"))

        created = sum(changes.created for changes in result)
        added = sum(len(changes.added) for changes in result)
        extra = sum(len(changes.extra) for changes in result)
        summary = f"{created} groups created, {added} permissions added"
        if strict:
            summary += f", {extra} removed"
        elif extra:
            summary += f", {extra} not declared and kept"
        self.stdout.write(self.style.SUCCESS(f"{'Dry run, nothing saved: ' if dry_run else ''}{summary}"))
