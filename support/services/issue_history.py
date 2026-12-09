from collections import defaultdict

from django.contrib.auth.models import User
from django.db import models
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from support.models import Issue

# Fields that change on every save or are not meaningful to the people reading the history.
IGNORED_FIELDS = {"id", "date_modified", "date_created"}

LONG_TEXT_FIELDS = (models.TextField,)


def tracked_fields():
    return [field for field in Issue._meta.concrete_fields if field.name not in IGNORED_FIELDS]


def _normalize(value):
    """Treat empty strings like None, so None -> "" does not show up as a change."""
    return None if value == "" else value


def user_label(user):
    if user is None:
        return None
    full_name = user.get_full_name()
    return f"{full_name} ({user.username})" if full_name else user.username


def _related_labels(records, fields):
    """
    Resolve every foreign key id found in ``records`` with one query per related model.
    Returns {field.name: {pk: label}}.
    """
    ids_by_field = defaultdict(set)
    for record in records:
        for field in fields:
            if field.is_relation:
                value = getattr(record, field.attname)
                if value is not None:
                    ids_by_field[field.name].add(value)

    labels = {}
    for field in fields:
        if not field.is_relation:
            continue
        ids = ids_by_field.get(field.name)
        if not ids:
            labels[field.name] = {}
            continue
        objects = field.related_model.objects.in_bulk(ids)
        if field.related_model is User:
            labels[field.name] = {pk: user_label(obj) for pk, obj in objects.items()}
        else:
            labels[field.name] = {pk: str(obj) for pk, obj in objects.items()}
    return labels


def _display(field, value, related_labels):
    if value is None:
        return None
    if field.is_relation:
        label = related_labels.get(field.name, {}).get(value)
        return label if label is not None else _("#%(id)s (deleted)") % {"id": value}
    if field.choices:
        return str(dict(field.flatchoices).get(value, value))
    if isinstance(field, models.BooleanField):
        return _("Yes") if value else _("No")
    if isinstance(field, models.DateTimeField):
        return date_format(value, "SHORT_DATETIME_FORMAT")
    if isinstance(field, models.DateField):
        return date_format(value, "SHORT_DATE_FORMAT")
    return str(value)


def issue_history_entries(issue):
    """
    Return the history of ``issue`` newest first, one entry per historical record, with the fields that changed
    against the previous record as readable before/after values.

    Each entry: ``date``, ``user`` (label or None for changes made by a process), ``type`` (``+``, ``~``, ``-``),
    ``reason`` and ``changes`` (a list of ``field``, ``old``, ``new``, ``long_text``). A creation lists the fields
    it was created with.
    """
    fields = tracked_fields()
    records = list(issue.history.select_related("history_user").order_by("history_date", "history_id"))
    related_labels = _related_labels(records, fields)

    entries = []
    previous = None
    for record in records:
        changes = []
        for field in fields:
            new_value = _normalize(getattr(record, field.attname))
            old_value = _normalize(getattr(previous, field.attname)) if previous is not None else None
            if new_value == old_value:
                continue
            changes.append(
                {
                    "field": str(field.verbose_name),
                    "old": _display(field, old_value, related_labels),
                    "new": _display(field, new_value, related_labels),
                    "long_text": isinstance(field, LONG_TEXT_FIELDS),
                }
            )
        entries.append(
            {
                "date": record.history_date,
                "user": user_label(record.history_user),
                "type": record.history_type,
                "reason": record.history_change_reason,
                "changes": changes,
            }
        )
        previous = record

    entries.reverse()
    return entries
