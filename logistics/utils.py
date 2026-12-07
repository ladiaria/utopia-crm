# coding=utf-8
from django.conf import settings
from django.db.models import Exists, OuterRef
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


def create_issue_for_special_route(subscription, route_number=None, user=None, custom_notes=None, route_numbers=None):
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
        subcategory_slug = getattr(settings, 'ISSUE_SUBCATEGORY_NOT_DELIVERED', 'not-delivered')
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
    )

    return issue
