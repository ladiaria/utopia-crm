# coding=utf-8
from django.conf import settings
from django.db.models import Exists, OuterRef, Prefetch
from django.utils.translation import gettext_lazy as _
from support.models import Issue, IssueSubcategory, IssueStatus, ScheduledTask


def pending_address_changes():
    """
    The address changes that have not run yet and that logistics can route in advance: the ones with an address (one
    whose address was deleted cannot run) and at least one paper product (digital products never get a route).
    """
    paper_products = ScheduledTask.subscription_products.through.objects.filter(
        scheduledtask_id=OuterRef("pk"),
        subscriptionproduct__product__type="S",
        subscriptionproduct__product__digital=False,
    )
    return ScheduledTask.objects.filter(category="AC", completed=False, address__isnull=False).filter(
        Exists(paper_products)
    )


def _address_text(address):
    """An address as RouteChange.old_address stores it."""
    return "{} {}".format(address.address_1, address.address_2 or "")


def previous_routes(products_by_task, tasks):
    """
    The route each product had at the address of its address change, to go back to it when the change runs without a
    route assigned in advance: the way back from the beach house gets the routes of home, product by product.

    products_by_task is {task id: [SubscriptionProduct]} and tasks is {task id: ScheduledTask}. A product that is
    still at that address keeps its current route; otherwise its latest RouteChange from that address gives the old
    one. RouteChanges older than RouteChange.address are matched by the address text. Special and inactive routes are
    never given back: those go through Assign routes, which creates their issue.

    Returns {task id: {SubscriptionProduct id: Route}}, only with the products that have one.
    """
    from logistics.models import RouteChange

    special_routes_list = getattr(settings, "SPECIAL_ROUTES_FOR_SELLERS_LIST", [])
    contact_ids = {task.contact_id for task in tasks.values()}
    product_ids = {sp.product_id for sps in products_by_task.values() for sp in sps}
    latest = {}
    if contact_ids and product_ids:
        route_changes = (
            RouteChange.objects.filter(contact_id__in=contact_ids, product_id__in=product_ids)
            .select_related("old_route")
            .order_by("dt", "id")
        )
        for rc in route_changes:
            if rc.address_id:
                latest[(rc.contact_id, rc.product_id, rc.address_id)] = rc.old_route
            else:
                latest[(rc.contact_id, rc.product_id, rc.old_address or "", rc.old_city or "")] = rc.old_route

    def usable(route):
        return route is not None and route.active and route.number not in special_routes_list

    result = {}
    for task_id, sps in products_by_task.items():
        task = tasks[task_id]
        if task.address is None:
            continue
        routes = {}
        for sp in sps:
            if sp.address_id == task.address_id:
                route = sp.route
            else:
                route = latest.get((task.contact_id, sp.product_id, task.address_id)) or latest.get(
                    (task.contact_id, sp.product_id, _address_text(task.address), task.address.city or "")
                )
            if usable(route):
                routes[sp.pk] = route
        result[task_id] = routes
    return result


def with_paper_products(tasks):
    """
    The address changes with their paper products in `paper_products`. Each product carries `task_row`, its
    ScheduledTaskProduct, whose route is the one assigned in advance, and `back_route`, the route it goes back to when
    it has none assigned (see previous_routes). A change is `routed` when every paper product has one or the other.
    Returns a list.
    """
    from support.models import ScheduledTaskProduct

    tasks = list(
        tasks.select_related("contact", "address", "issue").prefetch_related(
            Prefetch(
                "product_rows",
                queryset=ScheduledTaskProduct.objects.filter(
                    subscriptionproduct__product__type="S", subscriptionproduct__product__digital=False
                )
                .select_related(
                    "subscriptionproduct__product",
                    "subscriptionproduct__route",
                    "subscriptionproduct__address",
                    "subscriptionproduct__subscription",
                    "route",
                )
                .order_by("subscriptionproduct__product__weekday", "subscriptionproduct__product__name", "id"),
                to_attr="paper_rows",
            )
        )
    )
    for task in tasks:
        task.paper_products = []
        for row in task.paper_rows:
            sp = row.subscriptionproduct
            sp.task_row = row
            task.paper_products.append(sp)
    without_route = {task.pk: [sp for sp in task.paper_products if sp.task_row.route is None] for task in tasks}
    back_routes = previous_routes(without_route, {task.pk: task for task in tasks})
    for task in tasks:
        for sp in task.paper_products:
            sp.back_route = back_routes.get(task.pk, {}).get(sp.pk)
        # The way back from the beach house is routed, though nobody routed it: its products go back to their routes
        task.routed = all(sp.task_row.route or sp.back_route for sp in task.paper_products)
    return tasks


def next_address_changes(tasks):
    """
    For each address change, the next pending one of the same contact, on a later date, that changes at least one of
    the same products: usually the way back (from the beach house, say). Returns {task id: next task or None}.
    """
    from core.models import SubscriptionProduct

    candidates = list(
        ScheduledTask.objects.filter(
            category="AC", completed=False, contact_id__in={task.contact_id for task in tasks}
        )
        .select_related("address")
        .prefetch_related(Prefetch("subscription_products", queryset=SubscriptionProduct.objects.only("id")))
        .order_by("execution_date", "id")
    )
    products = {candidate.pk: {sp.pk for sp in candidate.subscription_products.all()} for candidate in candidates}
    next_changes = {}
    for task in tasks:
        next_changes[task.pk] = next(
            (
                candidate
                for candidate in candidates
                if candidate.contact_id == task.contact_id
                and candidate.execution_date > task.execution_date
                and products[candidate.pk] & products.get(task.pk, set())
            ),
            None,
        )
    return next_changes


def unrouted_address_changes():
    """The pending address changes that will leave some product without a route when they run."""
    return [task for task in with_paper_products(pending_address_changes()) if not task.routed]


def products_in_excluded_routes():
    """
    The products of active subscriptions in a route of EXCLUDE_ROUTES_FROM_BILLING_LIST: they are not delivered and
    not billed until logistics moves them to a real route.
    """
    from core.models import SubscriptionProduct

    return SubscriptionProduct.objects.filter(
        route_id__in=getattr(settings, "EXCLUDE_ROUTES_FROM_BILLING_LIST", []), subscription__active=True
    )


def excluded_routes_summary():
    """Each route of EXCLUDE_ROUTES_FROM_BILLING_LIST with how many products are in it, in route order."""
    from django.db.models import Count, Q

    from logistics.models import Route

    return Route.objects.filter(number__in=getattr(settings, "EXCLUDE_ROUTES_FROM_BILLING_LIST", [])).annotate(
        products_count=Count(
            "subscriptionproduct", filter=Q(subscriptionproduct__subscription__active=True), distinct=True
        )
    ).order_by("number")


def create_issue_for_special_route(
    subscription,
    route_number=None,
    user=None,
    custom_notes=None,
    route_numbers=None,
    subcategory_slug=None,
    address=None,
):
    """
    Creates an Issue when a subscription product is changed to a special route.

    The set of special routes is controlled by the SPECIAL_ROUTES_FOR_SELLERS_LIST setting.
    Can be called with a single route_number (original behavior) or with a list of
    route_numbers to create a single issue covering multiple route changes.

    Args:
        subscription: The Subscription object
        route_number: A single route number (for backward compatibility)
        user: The user who made the change (optional, will be set as manager)
        custom_notes: Custom notes for the issue (optional; without them, an automatic message that names the user)
        route_numbers: A list of route numbers to create a single issue for multiple changes
        subcategory_slug: The issue subcategory (optional, ISSUE_SUBCATEGORY_NOT_DELIVERED by default)
        address: The address the issue is about (optional)

    Returns:
        Issue object if created, None otherwise
    """
    special_routes_list = getattr(settings, "SPECIAL_ROUTES_FOR_SELLERS_LIST", [])

    # Build the list of special route numbers to include in the issue
    if route_numbers is not None:
        special_routes = [r for r in route_numbers if r in special_routes_list]
    elif route_number is not None:
        if route_number not in special_routes_list:
            return None
        special_routes = [route_number]
    else:
        return None

    if not special_routes:
        return None

    try:
        # Get the subcategory from settings
        subcategory_slug = subcategory_slug or getattr(settings, 'ISSUE_SUBCATEGORY_NOT_DELIVERED', 'not-delivered')
        subcategory = IssueSubcategory.objects.get(slug=subcategory_slug)
    except IssueSubcategory.DoesNotExist:
        # If subcategory doesn't exist, we can't create the issue
        return None

    try:
        # Get the status from settings
        status_slug = getattr(settings, 'ISSUE_STATUS_UNASSIGNED', 'unassigned')
        status = IssueStatus.objects.get(slug=status_slug)
    except IssueStatus.DoesNotExist:
        # If status doesn't exist, we can't create the issue
        return None

    # Use custom notes if provided, otherwise use automatic message
    if custom_notes and custom_notes.strip():
        notes = custom_notes.strip()
    else:
        unique_routes = sorted(set(special_routes))
        route_str = ", ".join(str(r) for r in unique_routes)
        if len(unique_routes) == 1:
            notes = _("Generated automatically for change of route to special route (route {})").format(route_str)
        else:
            notes = _("Generated automatically for change of routes to special routes ({})").format(route_str)
        if user is not None:
            # Without a reason, the notes at least say who sent the subscription to the special route
            user_name = user.get_full_name() or user.get_username()
            notes = _("{notes}. Changed by {user}").format(notes=notes, user=user_name)

    # Create the issue
    issue = Issue.objects.create(
        contact=subscription.contact,
        subscription=subscription,
        category="S",  # Service category
        sub_category=subcategory,
        status=status,
        manager=user,
        assigned_to=None,  # Not assigned to anyone
        notes=notes,
        address=address,
    )

    return issue
