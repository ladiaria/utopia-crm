"""
A contact's scheduled tasks as the contact detail shows them: each pause is one row, with its start and end together.

Only presentation: it does not change how the tasks run. A pause is two tasks, the end pointing to the start through
`ScheduledTask.ends`. Until CRM-20, deleting one of them left the other alone (`ends` was SET_NULL), so a row can be
missing either half: it is shown flagged, not hidden. A pause is now cancelled or shortened from the contact detail
(`support/services/pauses.py`), and deleting the start takes the end.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional

from django.db.models import Prefetch

from core.models import SubscriptionProduct
from support.models import ScheduledTask, ScheduledTaskProduct

PAUSE_STARTS = {"PD": "total", "PS": "partial"}
PAUSE_ENDS = {"PA": "total", "PE": "partial"}

PENDING, ONGOING, DONE = "pending", "ongoing", "done"
# Ongoing pauses first, then what is still to run, then what already ran
STATUS_ORDER = {ONGOING: 0, PENDING: 1, DONE: 2}


@dataclass
class ScheduledTaskRow:
    kind: str  # "address_change" or "pause"
    status: str  # PENDING, ONGOING (pauses only) or DONE
    pause_type: Optional[str] = None  # "total" or "partial"
    task: Optional[ScheduledTask] = None  # the address change
    start: Optional[ScheduledTask] = None  # the start of a pause
    end: Optional[ScheduledTask] = None  # the end of a pause
    product_rows: List[ScheduledTaskProduct] = field(default_factory=list)

    @property
    def tasks(self):
        return [t for t in (self.task, self.start, self.end) if t is not None]

    @property
    def date(self) -> date:
        """The date the row is sorted by: the address change, or the start of the pause when it has one."""
        return (self.task or self.start or self.end).execution_date

    @property
    def creation_date(self):
        return min(t.creation_date for t in self.tasks)

    @property
    def subscription(self):
        return next((t.subscription for t in self.tasks if t.subscription_id), None)

    @property
    def subscription_products(self):
        """What a total pause stops: every product of the subscription."""
        subscription = self.subscription
        return list(subscription.subscriptionproduct_set.all()) if subscription else []

    @property
    def product_names(self):
        """The products a pause stops, by weekday: all the subscription's for a total one, the chosen for a partial."""
        if self.pause_type == "total":
            return [sp.product.name for sp in self.subscription_products]
        return [row.subscriptionproduct.product.name for row in self.product_rows]

    @property
    def products_by_route(self):
        """The products of an address change grouped by the route each gets, as (route, names); unrouted last."""
        groups = {}
        for row in self.product_rows:
            groups.setdefault(row.route, []).append(row.subscriptionproduct.product.name)
        return sorted(groups.items(), key=lambda item: (item[0] is None, item[0].number if item[0] else 0))

    @property
    def missing_start(self):
        return self.kind == "pause" and self.start is None

    @property
    def missing_end(self):
        return self.kind == "pause" and self.end is None


def _pause_status(start, end):
    if end is not None and end.completed:
        return DONE
    if start is not None and start.completed:
        return ONGOING
    return PENDING


def scheduled_task_rows(contact):
    """The rows of the contact detail's «Scheduled tasks» tab, ongoing and pending ones first."""
    tasks = list(
        ScheduledTask.objects.filter(contact=contact)
        .select_related("address__state", "address__country", "address__city_fk", "subscription")
        .prefetch_related(
            Prefetch(
                "product_rows",
                queryset=ScheduledTaskProduct.objects.select_related("subscriptionproduct__product", "route").order_by(
                    "subscriptionproduct__product__weekday", "subscriptionproduct__product__name", "id"
                ),
            ),
            Prefetch(
                "subscription__subscriptionproduct_set",
                queryset=SubscriptionProduct.objects.select_related("product").order_by(
                    "product__weekday", "product__name", "id"
                ),
            ),
        )
        .order_by("execution_date", "id")
    )

    # The end of each pause, by the id of its start
    end_of = {t.ends_id: t for t in tasks if t.category in PAUSE_ENDS and t.ends_id}
    paired_ends = set()
    rows = []
    for task in tasks:
        if task.category in PAUSE_STARTS:
            end = end_of.get(task.id)
            if end is not None:
                paired_ends.add(end.id)
            rows.append(
                ScheduledTaskRow(
                    kind="pause",
                    pause_type=PAUSE_STARTS[task.category],
                    start=task,
                    end=end,
                    status=_pause_status(task, end),
                    product_rows=list(task.product_rows.all()),
                )
            )
        elif task.category == "AC":
            rows.append(
                ScheduledTaskRow(
                    kind="address_change",
                    task=task,
                    status=DONE if task.completed else PENDING,
                    product_rows=list(task.product_rows.all()),
                )
            )

    for task in tasks:
        if task.category in PAUSE_ENDS and task.id not in paired_ends:
            # An end whose start was deleted, or points to another contact's task
            rows.append(
                ScheduledTaskRow(
                    kind="pause",
                    pause_type=PAUSE_ENDS[task.category],
                    end=task,
                    status=_pause_status(None, task),
                    product_rows=list(task.product_rows.all()),
                )
            )

    # Within ongoing and pending, the soonest first; within done, the latest first
    rows.sort(key=lambda r: (STATUS_ORDER[r.status], r.date.toordinal() * (-1 if r.status == DONE else 1)))
    return rows
