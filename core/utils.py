from datetime import date, timedelta  # TODO: use django timezone objects instead
import urllib3
import collections
from functools import wraps
import json
import requests
from requests.status_codes import codes
from requests.auth import HTTPBasicAuth
from requests.exceptions import ReadTimeout, RequestException
from typing import Literal
import csv
import html
import io
import logging
import re
import mercadopago
from html2text import html2text

from django.conf import settings
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.core.mail import mail_managers
from django.db.models import Q
from django.utils.html import linebreaks, strip_tags
from django.utils.safestring import mark_safe
from django.utils.timezone import now
from django.utils.translation import gettext as _
from django.utils.text import format_lazy
from rest_framework.decorators import authentication_classes


logger = logging.getLogger(__name__)

# The searches look for the digits anywhere in the number: with few digits they match thousands of contacts
MIN_PHONE_SEARCH_DIGITS = 7
# Only digits and the symbols people use to write a phone number
PHONE_LIKE_RE = re.compile(r"[\d\s+().\-/]*")
# Seconds. The contact edit page waits for Mailtrain every time it is opened
MAILTRAIN_TIMEOUT = 5
# Reading a whole list is the heaviest query, and the one who waits is another system, not a person
MAILTRAIN_LIST_TIMEOUT = 30
# Mailtrain returns this many subscriptions per request when it is not told otherwise
MAILTRAIN_LIST_BATCH_SIZE = 10000


class MailtrainError(Exception):
    """Mailtrain did not answer, or its answer is not the expected one."""


def mailtrain_api_call(endpoint, method='get', data=None, params=None, timeout=MAILTRAIN_TIMEOUT):
    """
    Calls the Mailtrain API and returns the response, or None if it fails. The text of the errors of requests is never
    logged: it includes the URL, with the API key and, in some endpoints, the email of the person.
    """
    try:
        assert getattr(settings, "MAILTRAIN_API_URL", None) and getattr(
            settings, "MAILTRAIN_API_KEY", None
        ), "Mailtrain API URL or API Key is not configured properly."
        url = f"{settings.MAILTRAIN_API_URL}{endpoint}"
        params = {**(params or {}), 'access_token': settings.MAILTRAIN_API_KEY}
        if method == 'get':
            response = requests.get(url, params=params, timeout=timeout)
        elif method == 'post':
            response = requests.post(url, params=params, data=data, timeout=timeout)
        response.raise_for_status()
        return response
    except AssertionError as e:
        logger.error(f"Mailtrain API error: {e}")
    except requests.RequestException as e:
        safe_endpoint = endpoint.split("/")[0] if "@" in endpoint else endpoint
        status = f", status {e.response.status_code}" if e.response is not None else ""
        logger.error(f"Mailtrain API error: {type(e).__name__} in {safe_endpoint}{status}")
    return None


def subscribe_email_to_mailtrain_list(email, mailtrain_list_id):
    if settings.DEBUG:
        logger.debug(f"Sending email {email} to list {mailtrain_list_id}")
    response = mailtrain_api_call(f'subscribe/{mailtrain_list_id}', method='post', data={'EMAIL': email})
    return response.json() if response else None


def delete_email_from_mailtrain_list(email, mailtrain_list_id):
    if settings.DEBUG:
        logger.debug(f"Deleting email {email} from list {mailtrain_list_id}")
    response = mailtrain_api_call(f'delete/{mailtrain_list_id}', method='post', data={'EMAIL': email})
    return response.json() if response else None


def get_mailtrain_lists(email):
    response = mailtrain_api_call(f'lists/{email}')
    if response:
        return [mlist["cid"] for mlist in response.json()["data"] if mlist["status"] == 1]
    return []


def get_emails_from_mailtrain_list(mailtrain_list_id, status=None):
    """
    Returns the emails of a Mailtrain list, only the ones with the given status if there is one. The list is read in
    batches until an empty one, because Mailtrain may not report the total. Raises MailtrainError if any of them fails:
    a partial list would pass for the complete one.
    """
    emails, start = [], 0
    while True:
        response = mailtrain_api_call(
            f'subscriptions/{mailtrain_list_id}',
            params={'start': start, 'limit': MAILTRAIN_LIST_BATCH_SIZE},
            timeout=MAILTRAIN_LIST_TIMEOUT,
        )
        if response is None:
            raise MailtrainError(f"Could not read the list {mailtrain_list_id} from {start}")
        try:
            subscriptions = response.json()['data']['subscriptions']
            emails += [
                subscription['email']
                for subscription in subscriptions
                if not status or subscription['status'] == status
            ]
        except (ValueError, KeyError, TypeError) as e:
            raise MailtrainError(f"Unexpected answer for the list {mailtrain_list_id} from {start}") from e
        if not subscriptions:
            return emails
        start += len(subscriptions)


dnames = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday')


def addMonth(d, n=1):
    """
    Add n+1 months to date then subtract 1 day. To get eom, last day of target month.
    """
    q, r = divmod(d.month + n, 12)
    eom = date(d.year + q, r + 1, 1) - timedelta(days=1)
    if d.month != (d + timedelta(days=1)).month or d.day >= eom.day:
        return eom
    return eom.replace(day=d.day)


def calc_price_from_products(products_with_copies, frequency, debug_id="", create_items=None, subscription=None):
    """
    Returns the prices and optionally creates invoice items if invoice is provided.
    Args:
        products_with_copies: Dictionary of product IDs and their quantities
        frequency: Billing frequency
        debug_id: Debug identifier. If provided, debug messages will be printed when prices are calculated.
        invoice: Optional Invoice object to create items for
        subscription: Optional Subscription object (required if invoice is provided)
    Returns:
        If invoice is None: returns calculated total price
        If invoice is provided: returns (total_price, invoice_items)
    Notes:
        - Affectable: products that are affected by discounts
        - Non-affectable: products that are not affected by discounts
        - Frequency discount: discount applied to the total price based on the frequency
        - One-shot products: products that are not affected by discounts and are not part of a subscription. They're
        usually represented by products of the type "Other" and have an edition frequency of 4 (one-shot products).
        They're affected by copies but not by frequency.
    """
    from core.models import Product
    from invoicing.models import InvoiceItem

    invoice_items = [] if create_items else None
    total_price, discount_pct, frequency = 0, 0, int(frequency)

    percentage_discount, debug = None, getattr(settings, 'DEBUG_PRODUCTS', False)
    if debug and debug_id:
        debug_id += ": "
    # Fetch all Product instances needed in a single query using in_bulk
    products = Product.objects.in_bulk(products_with_copies.keys())
    if debug:
        print(f"DEBUG: calc_price_from_products: products={products}")

    # Create the dictionary with product_id as key and (Product instance, copies) as value
    product_data = {
        product_id: (products[product_id], int(copies))
        for product_id, copies in products_with_copies.items()
        if product_id in products
    }

    subscription_product_list, discount_product_list, other_product_list = [], [], []

    # 1. partition the input by discount products / non discount products
    for product, copies in product_data.values():
        if product.type in ('D', 'P'):  # Discount and Percentage discounts
            discount_product_list.append(product)
        elif product.type == "S":  # Subscription products
            subscription_product_list.append(product)
        elif product.type == "O":  # Other products
            other_product_list.append(product)

    if debug:
        print("Discount products:", discount_product_list)
        print("Subscription products:", subscription_product_list)
        print("Other products:", other_product_list)
    # 2. obtain 2 total cost amounts: affectable/non-affectable by discounts
    total_affectable, total_non_affectable = 0, 0
    for product in subscription_product_list:
        copies = int(products_with_copies[product.id])

        # Create invoice item if needed
        if create_items:
            frequency_extra = (
                _(' {frequency} months'.format(frequency=frequency))
                if frequency > 1
                and product.edition_frequency != 4
                and product.billing_mode == Product.BillingModeChoices.PER_FREQUENCY
                else ''
            )
            price = (
                product.price * frequency
                if product.billing_mode == Product.BillingModeChoices.PER_FREQUENCY
                else product.price
            )
            item = InvoiceItem(
                subscription=subscription,
                invoice=None,  # They will be added to the invoice later
                copies=copies,
                price=price,
                product=product,
                description=format_lazy(
                    '{product_name} {frequency_extra}', product_name=product.name, frequency_extra=frequency_extra
                ),
                type='I',
                amount=price * copies,
            )
            invoice_items.append(item)

        if debug:
            print(
                f"{debug_id}{product.name} {copies}x{'-' if product.type == 'D' else ''}"
                f"{product.price} = {'-' if product.type == 'D' else ''}{product.price * copies}"
            )

        # Check if this product is affected to any of the discounts first. This also needs to create the invoice item.
        affectable = False
        for discount_product in [d for d in discount_product_list if d.target_product == product]:
            affectable_delta = product.price * copies
            if product.billing_mode == Product.BillingModeChoices.PER_FREQUENCY:
                affectable_delta *= frequency
            discount_copies = int(products_with_copies[discount_product.id])
            if discount_product.type == "D":
                discount_amount = discount_product.price * discount_copies
                if discount_product.billing_mode == Product.BillingModeChoices.PER_FREQUENCY:
                    discount_amount *= frequency
                affectable_delta -= discount_amount
            elif discount_product.type == "P":
                affectable_delta_discount = (affectable_delta * discount_product.price) / 100
                affectable_delta -= affectable_delta_discount
            total_affectable += affectable_delta
            # We also need to create a product item for the discount
            if create_items:
                frequency_extra = (
                    _(' {frequency} months'.format(frequency=frequency))
                    if frequency > 1
                    and discount_product.edition_frequency != 4
                    and discount_product.billing_mode == Product.BillingModeChoices.PER_FREQUENCY
                    else ''
                )
                item_discount = InvoiceItem(
                    description=format_lazy('{} {}', discount_product.name, frequency_extra),
                    price=discount_product.price * frequency,
                    product=discount_product,
                    copies=discount_copies,
                    type='D',
                    amount=discount_product.price * discount_copies,
                )
                invoice_items.append(item_discount)
            discount_product_list.remove(discount_product)
            affectable = True
            break
        if not affectable:
            # Not affected by discounts but the product price can be also "affectable" if has_implicit_discount
            product_delta = product.price * copies
            if product.billing_mode == Product.BillingModeChoices.PER_FREQUENCY:
                product_delta *= frequency
            if product.has_implicit_discount:
                total_affectable += product_delta
            else:
                total_non_affectable += product_delta
    if debug:
        print(
            debug_id
            + f"Before iteration over discounts affectable={total_affectable}, non-affectable={total_non_affectable}"
        )

    # 3. iterate over discounts left
    for product in discount_product_list:
        if debug:
            print(f"{debug_id}Discount Product: {product} {product.type}")
        if product.type == 'D':
            if create_items:
                item = InvoiceItem(
                    subscription=subscription,
                    invoice=None,
                    copies=int(products_with_copies[product.id]),
                    price=product.price * frequency,
                    product=product,
                    description=format_lazy('{} {}', product.name, frequency_extra),
                    type='D',
                    amount=product.price * int(products_with_copies[product.id]),
                )
                if debug:
                    print(f"{debug_id}Item: {item}")
                invoice_items.append(item)
            discount_amount = product.price * int(products_with_copies[product.id])
            if product.billing_mode == Product.BillingModeChoices.PER_FREQUENCY:
                discount_amount *= frequency
            total_non_affectable -= discount_amount
        elif product.type == 'P':
            percentage_discount = product  # only one percentage discount product (the last one found in the list).

    if debug:
        print(
            debug_id
            + f"After iteration over discounts affectable={total_affectable}, non-affectable={total_non_affectable}"
        )

    # Handle percentage discount
    if percentage_discount:
        discount_amount = (total_non_affectable * percentage_discount.price) / 100
        if debug:
            print(f"{debug_id}Percentage Discount: {percentage_discount} {discount_amount}")
        if create_items:
            item = InvoiceItem(
                subscription=subscription,
                invoice=None,
                copies=1,
                price=discount_amount,
                product=percentage_discount,
                description=format_lazy('{} {}', percentage_discount.name, frequency_extra),
                type='D',
                amount=discount_amount,
            )
            if debug:
                print(f"{debug_id}Item added: {item}")
            invoice_items.append(item)
        total_non_affectable -= discount_amount

    if debug:
        print(
            debug_id
            + f"After percentage discount affectable={total_affectable}, non-affectable={total_non_affectable}"
        )

    # Let's decide what ing mode we're using for the subscription and calculate the total price accordingly
    billing_modes = {product.billing_mode for product in subscription_product_list}

    # Calculate total price based on aggregated billing modes
    if Product.BillingModeChoices.PER_FREQUENCY in billing_modes:
        # Frequency-based logic
        if debug:
            print(f"Frequency operation: {total_affectable + total_non_affectable}. (frequency={frequency})")
        # The frequency is already applied in the invoice item calculations, so we don't multiply again
        total_price = float(total_affectable + total_non_affectable)
    elif Product.BillingModeChoices.FIXED in billing_modes:
        # Fixed-price logic
        if debug:
            print(f"Fixed price operation: {total_affectable + total_non_affectable}.")
        total_price = float(total_affectable + total_non_affectable)
    else:
        # Default to fixed price for now
        if debug:
            print(
                "Defaulting to fixed price because billing mode is not supported",
                f"total_affectable={total_affectable}, total_non_affectable={total_non_affectable}",
            )
        total_price = float(total_affectable + total_non_affectable)

    if debug:
        print(debug_id + f"Before frequency discount total_price={total_price}")

    # Handle frequency discount
    discount_pct = getattr(settings, f'DISCOUNT_{frequency}_MONTHS', 0)
    if discount_pct:
        discount_amount = (total_price * discount_pct) / 100
        total_price -= discount_amount

        if create_items:
            frequency_discount_item = InvoiceItem(
                subscription=subscription,
                invoice=None,
                copies=1,
                description=_(
                    '{frequency} months discount ({discount_pct}% discount)'.format(
                        frequency=frequency, discount_pct=discount_pct
                    )
                ),
                amount=discount_amount,
                type='D',  # This means the item is a discount
                type_dr=1,  # 1 means it's a plain value
            )
            invoice_items.append(frequency_discount_item)

        if debug:
            print(
                debug_id
                + f"After frequency discount total_price={total_price} (Discount: {discount_pct}% - {discount_amount})"
            )

    # Finally we add the price of the one-shot products. O stands for "Other". They can be affected by copies but
    # they are not billed per frequency.
    for product in other_product_list:
        copies = int(products_with_copies[product.id])
        product_price = float(product.price) * copies
        total_price += product_price

        if create_items:
            item = InvoiceItem(
                subscription=subscription,
                invoice=None,
                copies=copies,
                price=product.price,
                product=product,
                description=product.name,
                type='I',
                amount=product_price,
            )
            invoice_items.append(item)

    if debug:
        print(debug_id + f"Before rounding total_price={total_price}")

    # We need to add a rounding item if the total price is not an integer
    if total_price % 1 != 0:
        rounding_price = total_price % 1
        if create_items:
            rounding_item = InvoiceItem(
                subscription=subscription,
                invoice=None,
                copies=1,
                description=_("Rounding"),
                amount=rounding_price,
                price=rounding_price,
                type='R' if total_price > 0 else 'D',  # "R" for surcharge, "D" for discount
                type_dr=1,
            )
            invoice_items.append(rounding_item)
        if debug:
            print(f"{debug_id}Rounding: {rounding_price}")
        total_price = round(total_price)

    if debug:
        print(debug_id + f"Total {total_price}")

    if create_items:
        return total_price, invoice_items
    return total_price


def create_invoiceitem_for_corporate_subscription(subscription):
    """This function assumes the subscription has a single product and it creates an invoiceitem for it.

    Args:
        subscription (Subscription): The subscription that will be processed

    Returns:
        list[InvoiceItem]: The created invoice item. This is a list because the main function calc_price_from_products
        returns a list of invoice items, and this is mimicking that behavior.
    """
    from invoicing.models import InvoiceItem

    if not subscription.type == "C":
        raise ValidationError(_("The subscription needs to be corporate to use this function"))

    product = subscription.products.first()
    item = InvoiceItem(
        subscription=subscription,
        product=product,
        invoice=None,
        copies=1,
        description=product.name,
        amount=subscription.override_price,
        price=subscription.override_price,
        type="I",
        type_dr=1,
    )
    return [item]


def process_products(input_product_dict: dict) -> dict:
    """
    Takes products from a product list (for example from a subscription products list) and turns them into new products
    that are already bundled. These will be executed in order of priority, from smallest to greatest.

    Each of the products must be a tuple with product and copies.
    """
    from core.models import Product, PriceRule
    input_product_ids = list(input_product_dict.keys())
    input_products_list = list(Product.objects.filter(id__in=input_product_ids))
    input_products_count, output_dict, non_discount_added = len(input_products_list), {}, 0

    price_rules = (
        PriceRule.objects.filter(active=True)
        .order_by('priority')
        .prefetch_related('products_pool', 'products_not_pool', 'ignore_product_bundle')
    )

    for pricerule in price_rules:
        exit_loop = False
        products_in_list_and_pool = []
        pool = pricerule.products_pool.all()
        not_pool = pricerule.products_not_pool.all()
        ignore_product_bundle = pricerule.ignore_product_bundle.all()

        if not_pool:
            for product in not_pool:
                if product in input_products_list or product.id in list(output_dict.keys()):
                    # If any of the products is in the list of input products and on the not_pool, we skip the rule
                    exit_loop = True
                    break

        if exit_loop:
            continue

        for bundle in ignore_product_bundle:
            if collections.Counter(list(input_products_list)) == collections.Counter(list(bundle.products.all())):
                exit_loop = True
                break

        if exit_loop:
            continue

        # This list will be used to exclude products that are affected by a discount rule.
        temporary_exclude_list = []
        for input_product in input_products_list:
            if pricerule.wildcard_mode == "pool_or_any":
                # "Any product" counts the subscription's products for quantity discounts. An "Other" product (a book,
                # a donation) never counts, checked or not: it is charged apart, with no discounts
                # (it/utopia-crm-ladiaria#90). The other modes, which count the products in the rule's pool, are
                # unchanged.
                if not input_product.has_implicit_discount and input_product.type != Product.ProductTypeChoices.OTHER:
                    if input_product.type in "DP" and input_product.target_product:
                        temporary_exclude_list.append(input_product.target_product)
                    else:
                        products_in_list_and_pool.append(input_product)
            elif input_product in pool:
                products_in_list_and_pool.append(input_product)

        non_discount_added_ignore = 0
        for p in temporary_exclude_list:
            try:
                products_in_list_and_pool.remove(p)
            except ValueError:
                # if found in output (added by previous rule), inc the ammount to substract
                if p.id in output_dict:
                    non_discount_added_ignore += 1

        list_and_pool_len, pricerule_resulting_product = len(products_in_list_and_pool), pricerule.resulting_product
        if pricerule.wildcard_mode == "pool_and_any":
            # wildcard_mode "AND ANY": it means it has to be in the pool, and MUST NOT be the only product in the mix.
            if input_products_count > 1 and list_and_pool_len > 0:
                output_dict[pricerule_resulting_product.id] = input_product_dict[input_product_ids[0]]
        else:
            if pricerule.wildcard_mode == "pool_or_any":
                # consider also non discount products that have been added to the output_dict by previous rules
                list_and_pool_len += non_discount_added - non_discount_added_ignore
            if (pricerule.amount_to_pick_condition == "eq" and list_and_pool_len == pricerule.amount_to_pick) or (
                pricerule.amount_to_pick_condition == "gt" and list_and_pool_len > pricerule.amount_to_pick
            ):

                if pricerule.mode == 1:
                    # We use the copies for any of the products, the first one for instance, they should all be the
                    # same since they're on the 'choose all products' mode.
                    output_dict[pricerule_resulting_product.id] = input_product_dict[
                        str(products_in_list_and_pool[0].id)
                    ]
                    # We're going to exclude the products that were not used here so they can be used by other rules.
                    input_products_list = [product for product in input_products_list if product not in pool]
                    # Increment "non discount" counter if is the case
                    if (
                        pricerule_resulting_product.type not in "DP"
                        and not pricerule_resulting_product.has_implicit_discount
                    ):
                        non_discount_added += 1
                elif pricerule.mode == 3:
                    # We just add an extra product to the list. We're not going to remove them from input products.
                    # Again we take the copies from the first product on the list. This might be dangerous, and might
                    # need a different value. We might change it to 1.
                    output_dict[pricerule_resulting_product.id] = input_product_dict[input_product_ids[0]]

    # In the end we will also add the remainder of the products that were not used to the output dictionary.
    # Note that this is useful to place the untargetted percentage discounts that came on input AFTER the untargetted
    # percentage discounts added by the rules, because the price calculation function will use only the LAST one found,
    # and as expected, the rules ones will not be applied.
    for product in input_products_list:
        output_dict[product.id] = input_product_dict[str(product.id)]
    return output_dict


def no_op_decorator(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)

    return wrapper


# Endpoints must be decorated with no auth classes if the deployment is under http basic auth, when no basic auth is
# set, the decorator is no_op_decorator, which does nothing and let the endpoint acts as if it was not decorated.
api_base_uri = getattr(settings, "LDSOCIAL_API_URI", None)
api_view_auth_decorator = (
    authentication_classes([]) if getattr(settings, "ENV_HTTP_BASIC_AUTH", False) else no_op_decorator
)


def cms_rest_api_kwargs(api_key, data=None, send_as_json=False):
    http_basic_auth = settings.WEB_UPDATE_HTTP_BASIC_AUTH
    result = {
        "headers": {"X-Api-Key": api_key} if http_basic_auth else {'Authorization': 'Api-Key ' + api_key},
        "timeout": (5, 20),
    }
    if not getattr(settings, "WEB_UPDATE_USER_VERIFY_SSL", True):
        result["verify"] = False
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    if data:
        # TODO: Check out if this is needed or a better logic needs to be implemented. This had to be added because
        # some API endpoints expect the data to be sent as JSON, but others still expect it to be sent as form data.
        # I'll leave the previous logic commented for further analysis.
        # result["json" if isinstance(data, dict) else "data"] = data
        if send_as_json:
            result["json"] = data
        else:
            result["data"] = data
    if http_basic_auth:
        result["auth"] = HTTPBasicAuth(*http_basic_auth)
    return result


def cms_rest_api_request(api_name, api_uri, post_data, method="POST"):
    """
    Performs a request to the CMS REST API.
    @param api_name: Name of the function that is calling the API
    @param api_uri: URL of the endpoint.
    @param post_data: Request data to be sent.
    @param method: Http method to be used.
    """
    api_key = settings.LDSOCIAL_API_KEY
    if not (api_uri or api_key) or method not in ("POST", "PUT", "PATCH", "DELETE"):
        return "ERROR"
    try:
        if settings.DEBUG:
            print("DEBUG: %s to %s with method='%s', data='%s'" % (api_name, api_uri, method, post_data))

        if (
            settings.WEB_UPDATE_USER_ENABLED
            if method in ("PUT", "PATCH")
            else (settings.WEB_CREATE_USER_ENABLED or api_uri in settings.WEB_CREATE_USER_POST_WHITELIST)
        ):
            r = getattr(requests, method.lower())(api_uri, **cms_rest_api_kwargs(api_key, post_data))
            r.raise_for_status()
            if settings.DEBUG:
                html2text_content = html2text(r.content.decode()).strip()
                # TODO: can be improved splitting and stripping more unuseful info
                print("DEBUG: CMS api response content: " + html2text_content.split("## Traceback")[0].strip())
            r.raise_for_status()
            result = r.json() if r.text else r.text
            if settings.DEBUG:
                print(f"DEBUG: {api_name} {method} result: {result}")
            return result
        else:
            print(f"DEBUG: {api_name} {method} conditions to call CMS API not met")
    except ReadTimeout as rt:
        if settings.DEBUG:
            print(f"DEBUG: {api_name} {method} read timeout: {str(rt)}")
        return "TIMEOUT"
    except RequestException as req_ex:
        if settings.DEBUG:
            print(f"DEBUG: {api_name} {method} request error: {str(req_ex)}")
        # Without a response (connection refused, connect timeout) it is None; one with an error status is falsy
        response = req_ex.response
        not_found = response is not None and response.status_code == codes.NOT_FOUND
        return "NOT FOUND" if method == "PATCH" and not_found else "ERROR"
    else:
        return {"msg": "OK"}


def web_comment_body(body):
    """
    Body of a web comment, ready to show in a template: only its text, in paragraphs. It is HTML written by the site's
    readers and nothing guarantees that it was sanitized, so no tag of theirs gets to the CRM.
    """
    text = re.sub(r"(?i)<br\s*/?>|</(?:p|div|li|blockquote)\s*>", "\n", body or "")
    return mark_safe(linebreaks(html.unescape(strip_tags(text)).strip(), autoescape=True))


def http_url(url):
    """The url if it is http(s), or an empty string: a link to «javascript:…» would run in the CRM when clicked."""
    return url if re.match(r"https?://", url or "", re.IGNORECASE) else ""


def updatewebuser(cid, email, newemail, name="", last_name="", fields_values={}, method="PUT"):
    """
    Performs a PUT or a POST to the WEB CMS REST API to update or create the CMS models related to the contact.
    TODO: Document the usage of the fields_values parameter.
    """
    field_data = json.dumps(fields_values)
    if settings.DEBUG:
        print(f"DEBUG: updatewebuser field_data: {field_data}")
    data = {
        "contact_id": cid,
        "name": name,
        "last_name": last_name,
        "email": email,
        "newemail": newemail,
        "fields": field_data,
    }
    return cms_rest_api_request("updatewebuser", settings.WEB_UPDATE_USER_URI, data, method)


def validateEmailOnWeb(contact_id, email):
    return cms_rest_api_request(
        "validateEmailOnWeb", settings.WEB_EMAIL_CHECK_URI, {"contact_id": contact_id, "email": email}
    )


def emailTakeoverOnWeb(contact_id, email, confirm=False, keep_subscription=False):
    """
    Pide al CMS el takeover de email huerfano para el contacto (desduplicacion CRM<->CMS).
    confirm=False -> preview (el CMS solo evalua las guardas, no toca nada).
    confirm=True  -> ejecuta el takeover.
    keep_subscription=False -> politica MercadoPago: conserva la cuenta del email nuevo, le
                     transfiere el contact_id de la vieja, le mueve los datos y borra la vieja.
    keep_subscription=True  -> politica call center: conserva la cuenta CON SUSCRIPCION ACTIVA
                     (que suele ser la del contacto, no la del email nuevo), le pone el email
                     nuevo y absorbe la otra, que puede ser un duplicado del mismo humano con
                     contact_id propio. Ese contact_id queda sin cuenta web y vuelve en el
                     detalle como "released_contact_id".
    Devuelve el dict de respuesta del CMS o "TIMEOUT"/"ERROR".
    """
    return cms_rest_api_request(
        "emailTakeoverOnWeb",
        getattr(settings, "WEB_EMAIL_TAKEOVER_URI", None),
        {
            "contact_id": contact_id,
            "email": email,
            "confirm": "1" if confirm else "0",
            "keep_subscription": "1" if keep_subscription else "0",
        },
    )


def manage_mailtrain_subscription(email: str, list_id: str, action: Literal["subscribe", "unsubscribe"]) -> dict:
    """
    Service function to add or remove an email from a Mailtrain list.
    """
    try:
        validate_email(email)
    except ValidationError:
        raise ValueError(f"{email} is not a valid email address.")  # Using ValueError for invalid input

    if action not in ["subscribe", "unsubscribe"]:
        raise ValueError("Invalid action specified.")  # Same here for invalid action

    if action == "subscribe":
        result = subscribe_email_to_mailtrain_list(email, list_id)
    else:  # 'unsubscribe' action
        result = delete_email_from_mailtrain_list(email, list_id)

    return result


def significant_phone_digits(value):
    """The digits of a typed phone number, without its leading zeros."""
    return re.sub(r"\D", "", value).lstrip("0")


def phone_search_forms(value):
    """
    The forms to look for inside the stored numbers when a person types a phone number.

    Numbers are stored with their country code, so 099123456 is not part of +59899123456: besides the digits, the search
    needs them without the leading zeros. That form has a minimum, or 0123 would look for 123 in every number. The text
    as it was typed stays because some old numbers are stored with spaces. Without digits there is nothing to look for,
    and an empty form would match every contact.
    """
    typed = value.strip()
    digits = re.sub(r"\D", "", typed)
    if not digits:
        return []
    forms = [digits]
    without_zeros = digits.lstrip("0")
    if without_zeros != digits and len(without_zeros) >= MIN_PHONE_SEARCH_DIGITS:
        forms.append(without_zeros)
    if typed.lstrip("+") != digits:
        forms.append(typed)
    return forms


def phone_search_q(value, *fields):
    """A filter for a box that only searches phones: looks for the forms of value in any of the fields."""
    query = Q()
    for form in phone_search_forms(value):
        for field in fields:
            query |= Q(**{f"{field}__contains": form})
    return query or Q(pk__in=[])


def phone_or_text_search_q(value, *fields):
    """
    A filter for a box that also searches names, emails or documents: the same as phone_search_q if value looks like a
    number. Otherwise it stays literal, since taking the digits out of Ana2 would look for 2 in every number.
    """
    if PHONE_LIKE_RE.fullmatch(value.strip()):
        return phone_search_q(value, *fields)
    query = Q()
    for field in fields:
        query |= Q(**{f"{field}__contains": value})
    return query


def select_or_create_contact(email, name=None, phone=None, id_document=None):
    """
    Check if a contact exists in the CRM, if not, create it.

    Args:
        email (str): The email address of the contact.
        name (str): The name of the contact.
        phone (str): The phone number of the contact.
        id_document (str): The identification document of the contact.

    Returns the contact object.
    """
    from core.models import Contact

    contact_qs = Contact.objects.filter(email=email)
    if contact_qs.exists():
        contact_obj = contact_qs.first()
    else:
        contact_obj = Contact.objects.create(email=email, name=name, phone=phone, id_document=id_document)
    return contact_obj


def parse_copies(copies):
    """
    Validates the number of copies received from an API. Empty means 1. Raises ValueError unless it is a whole
    number of at least 1, so a malformed value can never produce an invoice for zero or a negative amount.
    """
    if copies in (None, ""):
        return 1
    copies_str = str(copies).strip()
    if not copies_str.isdecimal() or int(copies_str) < 1:
        raise ValueError(_("Invalid number of copies: %s") % copies)
    return int(copies_str)


def process_invoice_request(product_slugs, email, phone, name, id_document, payment_type, copies=1, add_tags=True):
    from core.models import Product

    """
    Handles the core logic for processing an invoice request by selecting or creating a contact, retrieving
    the specified products, and creating a one-time invoice.

    This function encapsulates the process of validating input data, handling contact selection or creation,
    and managing product retrieval before creating the invoice. It separates these steps from direct invoice
    creation to allow for better code reusability, error handling, and potential pre- or post-processing logic,
    such as logging, validation, or customization for different project requirements.

    Args:
        product_slugs (str): Comma-separated product slugs representing the items the user wants to purchase.
        email (str): The email address of the user making the purchase, typically received from the CMS.
        phone (str): The phone number of the user. If not provided, defaults to an empty string.
        name (str): The name of the user. If not provided, defaults to an empty string.
        payment_reference (str): A reference identifier for the payment transaction. This helps track payments.
        payment_type (str): The type of payment used (e.g., credit card, PayPal).
        copies (int or str): Copies of each product. Validated with `parse_copies`; defaults to 1.
        add_tags (bool): Whether to tag the contact with "{slug}-added". Pass False when the invoice still has to be
            paid and the caller tags the contact only after a successful payment.

    Returns:
        dict: A dictionary containing the invoice ID and contact ID, which can be used for further processing
        or response.

    Raises:
        ValueError: If no products are found corresponding to the provided slugs.

    Why This Function is Separate:
    - Modularity: By separating this function from `add_single_invoice_with_products`, the logic for contact
      and product handling is modular, making the code easier to maintain and extend. This separation allows the
      function to be reused in different contexts where pre-processing of the invoice is needed before calling
      the actual invoice creation method.
    - Error Handling: The function includes input validation and error handling before the invoice is created,
      ensuring that all necessary data is present and valid. This makes it easier to manage exceptions specific
      to contact and product handling before attempting to create an invoice.
    - CMS Integration: The function is designed to work with a CMS that may not know if the CRM already has a
      contact for the provided email. Therefore, it is responsible for creating a new contact if one doesn't exist,
      ensuring seamless integration between the CMS and CRM.
    - Customization: This function can be customized or overridden in different contexts (e.g., different
      projects or environments) without affecting the core invoice creation logic. For example, additional steps
      can be added before or after the invoice creation based on specific business requirements.
    """
    copies = parse_copies(copies)
    product_objs = Product.objects.filter(slug__in=product_slugs.split(","))

    if not product_objs:
        raise ValueError("No se encontraron productos")

    contact_obj = select_or_create_contact(email, name, phone, id_document)
    invoice = contact_obj.add_single_invoice_with_products(dict.fromkeys(product_objs, copies), payment_type)
    if add_tags:
        for product in product_objs:
            contact_obj.tags.add(product.slug + "-added")

    return {
        "invoice_id": invoice.id,
        "contact_id": contact_obj.id,
    }


def logistics_is_installed():
    return "logistics" not in getattr(settings, "DISABLED_APPS", [])


def detect_csv_delimiter(file_content):
    """
    Detect CSV delimiter by analyzing the first few lines of a file.

    This utility function automatically detects whether a CSV file uses comma (,) or
    semicolon (;) as its delimiter. This is particularly useful for handling regional
    differences in CSV formats:
    - Comma (,): Standard in Uruguay, US, and most English-speaking countries
    - Semicolon (;): Standard in Colombia and many European countries when using Excel

    Args:
        file_content (io.StringIO or file-like object): The CSV file content to analyze.
                                                       Must support seek() and read() operations.

    Returns:
        str: The detected delimiter character (',' or ';')

    Example:
        >>> import io
        >>> csv_content = io.StringIO("email,name\\ntest@example.com,John")
        >>> delimiter = detect_csv_delimiter(csv_content)
        >>> print(delimiter)  # Output: ','

        >>> csv_content = io.StringIO("email;name\\ntest@example.com;John")
        >>> delimiter = detect_csv_delimiter(csv_content)
        >>> print(delimiter)  # Output: ';'

    Technical Details:
        1. Uses Python's csv.Sniffer to intelligently detect the delimiter
        2. Falls back to character counting if Sniffer fails
        3. Automatically resets file pointer to beginning after analysis
        4. Analyzes first 1024 characters for performance

    Regional Usage:
        - Colombia: Excel exports typically use semicolon (;) due to comma being decimal separator
        - Uruguay/US: Standard comma (,) delimiter
        - This function handles both automatically without user configuration
    """
    # Reset file pointer to beginning
    file_content.seek(0)
    sample = file_content.read(1024)
    file_content.seek(0)

    # Use csv.Sniffer to detect delimiter
    sniffer = csv.Sniffer()
    try:
        dialect = sniffer.sniff(sample, delimiters=',;')
        return dialect.delimiter
    except csv.Error:
        # Fallback: count occurrences of common delimiters
        comma_count = sample.count(',')
        semicolon_count = sample.count(';')

        if semicolon_count > comma_count:
            return ';'
        else:
            return ','


def uploaded_csv_content(uploaded_file):
    """
    Decode a CSV file uploaded by a person, however their spreadsheet saved it.

    Excel's "CSV UTF-8" starts with a BOM, which would stick to the first value, and its plain "CSV" is cp1252. latin-1
    is the last resort because it never fails. With a Spanish locale, Excel separates with semicolons.

    Returns the content, ready for a csv reader, and the detected delimiter.
    """
    raw = uploaded_file.read()
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("latin-1")
    content = io.StringIO(text, newline="")
    return content, detect_csv_delimiter(content)


def read_uploaded_csv(uploaded_file):
    """
    Read by column name a CSV file uploaded by a person (see uploaded_csv_content).

    A row with fewer columns than the header gets empty strings instead of None, and what a longer row has left over
    goes to "extra_columns" instead of a None key. Spaces around the column names are removed.

    Returns the csv.DictReader and the detected delimiter.
    """
    content, delimiter = uploaded_csv_content(uploaded_file)
    reader = csv.DictReader(content, delimiter=delimiter, restval="", restkey="extra_columns")
    reader.fieldnames = [name.strip() for name in reader.fieldnames or []]
    return reader, delimiter


def read_uploaded_csv_rows(uploaded_file):
    """Read by position a CSV file uploaded by a person (see uploaded_csv_content). Returns a csv.reader."""
    content, delimiter = uploaded_csv_content(uploaded_file)
    return csv.reader(content, delimiter=delimiter)


def mail_managers_on_errors(process_name, error_msg, traceback_info=""):
    """
    Send error notification to the managers
    @param process_name: Name of the process or function with error.
    @param error_msg: Error message.
    """
    subject = f"System error happens in {process_name}"
    msg = f"System error occurs {process_name} runs with error: {error_msg}\n\n"
    if traceback_info:
        msg += traceback_info  # Add the stack trace
    mail_managers(subject=subject, message=msg)


def mercadopago_access_token():
    """
    Returns the MercadoPago access token from settings if defined, otherwise returns an empty string.
    """
    return getattr(settings, "MERCADOPAGO_ACCESS_TOKEN", "") or ""


def mercadopago_sdk(subscriptions_integration=True):
    mp_access_token, app_id = mercadopago_access_token(), None
    if mp_access_token:
        if subscriptions_integration:
            if mp_access_token.startswith("APP_USR-"):
                app_id = mp_access_token.split("-")[1]
                app_id = app_id if app_id.isdigit() else None
    sdk = mercadopago.SDK(mp_access_token) if mp_access_token else None
    return (sdk, app_id) if subscriptions_integration else (sdk, mp_access_token)


def api_log_entry(api_id, service_id, operation_id, request_data, response_data, caller_id=None, caller_detail=None):
    """
    Generic logger to register API transactions.
    We'll use a logger where each line will be a json object with the given information plus the timestamp.
    """
    # create the log entry as a JSON object
    log_entry = {
        'timestamp': now().isoformat(),
        'api_id': api_id,
        'service_id': service_id,
        'operation_id': operation_id,
        'request_data': request_data,
        'response_data': response_data,
        'caller_id': caller_id,
        'caller_detail': caller_detail,
    }
    logger = logging.getLogger('utopia_crm.api_log')

    # call the logger only if it has handlers
    if logger.handlers:

        # Log the JSON object as a single line
        logger.info(json.dumps(log_entry, ensure_ascii=False))

    return log_entry


def run_subscription_validated_hook(subscription, user=None):
    """
    Notify the outside world that a subscription was just validated by a manager.

    The base CRM has no opinion on what "validated" should trigger; installations do. la diaria uses
    it to give the person reading rights on the website at that very moment instead of waiting for
    the nightly batch, which is why the hook fires **on validation** and not when the subscription is
    created: a sale that a manager has not looked at yet may still be a duplicate, and handing out
    access before that is how the wrong web account gets the subscription.

    Configured with ``SUBSCRIPTION_VALIDATED_HOOK``, a dotted path to a callable taking
    ``(subscription, user)``. Never raises: the validation already happened and is the source of
    truth, so a failure to propagate it is reported and swallowed.
    """
    hook_path = getattr(settings, "SUBSCRIPTION_VALIDATED_HOOK", None)
    if not hook_path:
        return None
    try:
        from django.utils.module_loading import import_string

        return import_string(hook_path)(subscription, user)
    except Exception:
        logger.exception("SUBSCRIPTION_VALIDATED_HOOK failed for subscription %s", getattr(subscription, "id", None))
        return None
