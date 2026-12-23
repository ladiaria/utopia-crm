# Django settings for utopia-crm project
import os

from django.utils.translation import gettext_lazy as _


LOGIN_URL = "/user/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

# debug for special parts, override to True to print debug data
DEBUG_CONTACT_CLEAN = False
DEBUG_INVOICING = False

ALLOWED_HOSTS = ["localhost"]

# Useful to build absolute paths inside the project, like this: os.path.join(BASE_DIR, ...)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Local time zone for this installation. All choices can be found here:
# http://www.postgresql.org/docs/current/static/datetime-keywords.html#DATETIME-TIMEZONE-SET-TABLE
TIME_ZONE = "America/Montevideo"
# Dates are stored and handled as local time. Explicit because the default is True since Django 5.0, and turning it on
# changes how every datetime is stored.
USE_TZ = False
DATE_FORMAT = "Y-m-d"

# Language code for this installation. All choices can be found here:
# http://www.w3.org/TR/REC-html40/struct/dirlang.html#langcodes
# http://blogs.law.harvard.edu/tech/stories/storyReader$15
LANGUAGE_CODE = "es"
LANGUAGES = [
    ("en", _("English")),
    ("es", _("Spanish")),
]

LOCALE_PATHS = (os.path.join(BASE_DIR, "locale"),)

SITE_ID = 1

FIXTURE_DIRS = (os.path.join(BASE_DIR, 'fixtures'), )
STATICFILES_DIRS = [os.path.join(BASE_DIR, "static")]
STATIC_URL = "/static/"
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.memcached.PyMemcacheCache',
        'LOCATION': '127.0.0.1:11211',
    },
}

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            os.path.join(BASE_DIR, "templates"),
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "middleware.hideapp_middleware.HideAppMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
]

ROOT_URLCONF = "urls"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.admindocs",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    # Extra Django apps
    "django_extensions",
    "taggit",
    "corsheaders",
    "rest_framework",
    "rest_framework.authtoken",
    "rest_framework_api_key",
    "django_filters",
    "widget_tweaks",
    "simple_history",
    "django_htmx",
    "leaflet",
    "djgeojson",
    'markdownify.apps.MarkdownifyConfig',
    'django_select2',
    "phonenumber_field",
    # crm apps enabled
    "core",
    "support",
    "logistics",
    "community",
    "invoicing",
    "advertisement",
]

# Password storage and validators
# The first hasher is the one new passwords get. The rest are only read, and each password moves to the first one when
# its owner logs in. SHA1 has to stay until no password is left in it: without it, whoever still has one can't log in.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.BCryptPasswordHasher",
    "django.contrib.auth.hashers.SHA1PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "validators.NumberValidator"},
    {"NAME": "validators.UppercaseValidator"},
    {"NAME": "validators.LowercaseValidator"},
]

# other settings
DEFAULT_AUTO_FIELD = 'django.db.models.AutoField'

CSS_URL = STATIC_URL + "css/"
IMG_URL = STATIC_URL + "img/"

# logo for the admin site and dashboard pages
LOGO = "static/img/logo-utopia.png"
# logo for the invoices.
INVOICE_LOGO = LOGO

TABBED_ADMIN_USE_JQUERY_UI = True

GRAPH_MODELS = {
    "all_applications": True,
    "group_models": True,
}

# Background tasks
MAX_ATTEMPTS = 1
MAX_RUN_TIME = 10800

# django-select2
SELECT2_CACHE_BACKEND = "default"  # it can use any other cache backend supported by Django like redis

# Predefined states in Address model. If you don't want to use a choice for the states, override this to False
USE_STATES_CHOICE = True
# The values to use if the previous setting is True
STATES = (("State 1", "State 1"), ("State 2", "State 2"))

# Reasons to categorize why a contact was unsubscribed. The index must be a positive number
UNSUBSCRIPTION_REASON_CHOICES = (
    (1, "Does not like content"),
    (2, "Economical reasons"),
    (3, "Other"),
)

# Same as the previous, but for where you received the unsubscription request
UNSUBSCRIPTION_CHANNEL_CHOICES = (
    (1, "E-Mail"),
    (2, "Phone"),
)

# Payment methods for subscriptions.
SUBSCRIPTION_PAYMENT_METHODS = (
    ("O", "Other"),
    ("D", "Debit card"),
    ("S", "Cash payment"),
)

# Invoicing.Invoice model storage path relative to "MEDIA"
INVOICES_PATH = "invoices"
INVOICE_PAYMENT_METHODS = (("M", "Mastercard"), ("V", "Visa"), ("C", "Cash"))

# How many days into the future are we going to bill contacts
BILLING_EXTRA_DAYS = 2

# ISO 4217 code of the local currency: the one product prices are in, and the default currency of subscriptions and
# invoices. A subscription in another currency is not billed by bill_subscription (there are no prices in it).
DEFAULT_CURRENCY = "UYU"

# Where the price rule form links to, to explain how price rules work. Point it to your own manual (for instance, one
# with your real rules and products) in local_settings.py.
PRICE_RULES_HELP_URL = "https://github.com/ladiaria/utopia-crm/blob/main/docs/en/price_rules.md"

# Issue statuses
ISSUE_STATUS_NEW = "new"
ISSUE_STATUS_PENDING = "pending"
ISSUE_STATUS_ASSIGNED = "assigned"
ISSUE_STATUS_UNASSIGNED = "unassigned"

# The status an issue is moved to when it is closed as solved. It must be a terminal status.
ISSUE_STATUS_SOLVED = "solved"
# close_invoicing_issues closes as solved the issues of contacts that paid. Set a terminal status slug (e.g.
# "not-solved") to also close, with it, the ones of contacts whose overdue invoices were marked as uncollectible.
ISSUE_STATUS_AUTO_CLOSE_UNCOLLECTIBLE = None

# Subcategory slugs whose resolutions auto-close the issue (set status to ISSUE_STATUS_SOLVED).
# Override in local_settings to activate this behaviour for specific subcategories.
ISSUE_RESOLUTION_SOLVED_SUBCATEGORIES = []

# logistics
LOGISTICS_LABEL_INVOICE_PAYMENT_TYPES = []
ISSUE_SUBCATEGORY_NOT_DELIVERED = "not-delivered"
# Service issue created when an address change that has not run yet is routed in advance to a special route: the problem
# is in the future address. If it is still open when the change runs, it becomes ISSUE_SUBCATEGORY_NOT_DELIVERED
ISSUE_SUBCATEGORY_ADDRESS_CHANGE_ERROR = "address-change-error"
# Override to True to forbid new logistics issues while the contact has an open service issue of the
# ISSUE_SUBCATEGORY_NOT_DELIVERED subcategory (the delivery is on hold on purpose, e.g. a special route)
ISSUE_BLOCK_LOGISTICS_IF_NOT_DELIVERED_OPEN = False
# Dotted path of a callable that receives the queryset of those open "not delivered" issues and returns the ones that do
# block, for installations that also use the subcategory for something else. Without it, all of them block
ISSUE_NOT_DELIVERED_BLOCK_FILTER = None
# Service (category "S") subcategory slugs that also allow selecting a distributor and role
# (titular/substitute), alongside all Logistics (category "L") issues.
ISSUE_DISTRIBUTOR_SUBCATEGORIES = ["special-delivery", "envio-especial"]

# Override to True if route for billing is required
# Useful when you explicitly require to send the invoices via logistics
REQUIRE_ROUTE_FOR_BILLING = False

# Route numbers whose products are not billed (only with REQUIRE_ROUTE_FOR_BILLING): products that are not delivered.
# The rest of the subscription is billed; a subscription with all its products in these routes is not.
EXCLUDE_ROUTES_FROM_BILLING_LIST = []

# Route numbers to allow sellers to have contacts with products having these particular routes
# We usually use the same ones than we use at EXCLUDE_ROUTES_FROM_BILLING_LIST
SPECIAL_ROUTES_FOR_SELLERS_LIST = []

# utopia-cms integration (override this in your local_settings.py). TODO: s/(WEB_|LDSOCIAL_)/UTOPIACMS_/
WEB_UPDATE_USER_ENABLED = False  # TODO: write analogous systemcheck made in CMS when this is True and "no url"
LDSOCIAL_URL = ""  # The SITE_URL setting of the "associated" utopia-cms deplyment (CMS)
LDSOCIAL_API_KEY = ""  # A key generated in the CMS using "rest_framework_api_key" app
WEB_UPDATE_HTTP_BASIC_AUTH = None  # Override to tuple (user, pass) if the CMS is restricted using basic auth
ENV_HTTP_BASIC_AUTH = False  # Override to True if this CRM deployment is restricted using basic auth
# If True, allows queuing subscriptions to start after the active one ends. This is useful for
# example to queue a subscription to start after the current one ends, in the case the customer
# wants to pay for a new subscription before the current one ends.
ALLOW_QUEUE_SUBSCRIPTIONS = False

# MercadoPago integration (override this to True in your local_settings.py to enable)
MERCADOPAGO_ENABLED = False

# Recipients for MercadoPago new-subscription error reports (t1156). Set in local_settings.py.
MERCADOPAGO_SUBSCRIPTION_ERRORS_RECIPIENTS = []

# phonenumbers default region
PHONENUMBER_DEFAULT_REGION = "UY"

# Variables which their default value will be assigned after local_settings import, if not overrided there
WEB_UPDATE_USER_URI = None
WEB_DELETE_USER_URI = None
WEB_EMAIL_CHECK_URI = None
# Takeover de email huerfano en el CMS (desduplicacion CRM<->CMS, tajada MercadoPago).
WEB_EMAIL_TAKEOVER_URI = None
# Kill switch del takeover automatico. Opt-in: apagado por defecto. Ponerlo en True en el
# local_settings de produccion para activarlo; volverlo a False lo apaga sin tocar codigo
# (el flujo cae al comportamiento de siempre: bloquea/dedupe, sin borrar ni mover nada).
WEB_EMAIL_TAKEOVER_ENABLED = False
# Destinatarios del aviso cuando el call center archiva un pedido de takeover. Vacio =
# mail_managers. Solo avisa: quien decide es alguien con el permiso core.can_takeover_email.
EMAIL_TAKEOVER_NOTIFY_RECIPIENTS = []
# Prefijo para armar el link a la cola en ese aviso (ej. "https://crm.example.com"). Sin esto el
# correo lleva la ruta relativa, que igual sirve para quien ya esta adentro del CRM.
EMAIL_TAKEOVER_NOTIFY_BASE_URL = ""
# Destinatarios del aviso cuando borrar una direccion deja sin direccion un cambio de direccion pendiente
# (support.ScheduledTask): no se ejecuta hasta que alguien le ponga otra. Vacio = mail_managers.
SCHEDULED_TASK_NOTIFY_RECIPIENTS = []
# Prefijo para los links de ese aviso (ej. "https://crm.example.com"). Sin esto van rutas relativas.
SCHEDULED_TASK_NOTIFY_BASE_URL = ""
# Newsletter read/delta endpoints on the CMS (CRM reads/edits newsletters on demand from the CMS).
WEB_NEWSLETTERS_READ_URI = None
WEB_NEWSLETTERS_UPDATE_URI = None
WEB_CREATE_USER_ENABLED = None
WEB_CREATE_USER_POST_WHITELIST = []

GEOREF_SERVICES = False
# Timeout (segundos) para las llamadas HTTP a los servicios de georreferenciación (Uruguay).
GEOREF_TIMEOUT = 5
# Fallos consecutivos de los servicios de georref a partir de los cuales el CRM los deja en pausa, y minutos que dura
# la pausa antes de volver a probarlos (ver util/location_utils.py). Al empezar y al terminar avisa a MANAGERS.
GEOREF_MAX_FALLOS_CONSECUTIVOS = 3
GEOREF_MINUTOS_PAUSA = 10

# Error reporting recipients. ADMINS receive uncaught-exception emails (Django default
# behaviour via the mail_admins logging handler). Populate these in local_settings.py.
ADMINS = []
MANAGERS = ADMINS
# Also hides the Authorization header (API keys, basic auth) in those emails
DEFAULT_EXCEPTION_REPORTER_FILTER = "util.error_reporting.SafeExceptionReporterFilter"

# Logging: keep Django's default behaviour (mail uncaught exceptions to ADMINS when not in
# DEBUG) and additionally send everything to stderr/console so uWSGI captures it in its log.
# No file handlers on purpose.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "require_debug_false": {"()": "django.utils.log.RequireDebugFalse"},
    },
    "formatters": {
        "verbose": {"format": "[%(asctime)s] %(levelname)s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
        "mail_admins": {
            "level": "ERROR",
            "filters": ["require_debug_false"],
            "class": "django.utils.log.AdminEmailHandler",
            "include_html": True,
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django": {
            "handlers": ["console", "mail_admins"],
            "level": "INFO",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console", "mail_admins"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}

# Import local settings if they exist
# TODO: - improve hardcoded load of community settings (which are this community settings?)
#         (maybe is the app "community", which defines variables that can be better migrated to this settings file)
#       - investigate usage of django-environ to manage settings more easily
try:
    from local_settings import *  # noqa
except ImportError:
    pass

if locals().get("DEBUG_TOOLBAR_ENABLE"):
    # NOTE when enabled, you need to: pip install django-debug-toolbar && ./manage.py collectstatic
    INTERNAL_IPS = ('127.0.0.1', )  # '0.0.0.0' or '*' also can be used here
    INSTALLED_APPS.append('debug_toolbar')
    MIDDLEWARE.append('debug_toolbar.middleware.DebugToolbarMiddleware')

# utopia-cms interoperability default urls. TODO: s/(WEB_|LDSOCIAL_)/UTOPIACMS_/
if LDSOCIAL_URL:
    WEB_UPDATE_USER_URI = WEB_UPDATE_USER_URI or (LDSOCIAL_URL + 'usuarios/fromcrm')
    WEB_DELETE_USER_URI = WEB_DELETE_USER_URI or (LDSOCIAL_URL + 'usuarios/deletefromcrm')
    WEB_EMAIL_CHECK_URI = WEB_EMAIL_CHECK_URI or (LDSOCIAL_URL + 'usuarios/api/email_check/')
    # Nota: la URI del takeover apunta al modulo ladiaria del CMS, no a usuarios/api/ como email_check.
    WEB_EMAIL_TAKEOVER_URI = WEB_EMAIL_TAKEOVER_URI or (LDSOCIAL_URL + 'utopia_cms_ladiaria/api/email_takeover/')
    WEB_NEWSLETTERS_READ_URI = WEB_NEWSLETTERS_READ_URI or (LDSOCIAL_URL + 'usuarios/api/newsletters/')
    WEB_NEWSLETTERS_UPDATE_URI = WEB_NEWSLETTERS_UPDATE_URI or (LDSOCIAL_URL + 'usuarios/api/newsletter_update/')
    LDSOCIAL_API_URI = f"{LDSOCIAL_URL}api/"

if WEB_CREATE_USER_ENABLED is None:
    WEB_CREATE_USER_ENABLED = WEB_UPDATE_USER_ENABLED

if not WEB_CREATE_USER_ENABLED and WEB_EMAIL_CHECK_URI not in WEB_CREATE_USER_POST_WHITELIST:
    WEB_CREATE_USER_POST_WHITELIST.append(WEB_EMAIL_CHECK_URI)

if (
    not WEB_CREATE_USER_ENABLED
    and WEB_EMAIL_TAKEOVER_URI
    and WEB_EMAIL_TAKEOVER_URI not in WEB_CREATE_USER_POST_WHITELIST
):
    WEB_CREATE_USER_POST_WHITELIST.append(WEB_EMAIL_TAKEOVER_URI)

# Newsletter read/delta are POSTs that must work regardless of WEB_CREATE_USER_ENABLED (they don't create
# web users); whitelist them so cms_rest_api_request lets them through.
if not WEB_CREATE_USER_ENABLED:
    for _nl_uri in (WEB_NEWSLETTERS_READ_URI, WEB_NEWSLETTERS_UPDATE_URI):
        if _nl_uri and _nl_uri not in WEB_CREATE_USER_POST_WHITELIST:
            WEB_CREATE_USER_POST_WHITELIST.append(_nl_uri)

if ENV_HTTP_BASIC_AUTH and not locals().get("API_KEY_CUSTOM_HEADER"):
    # by default, this variable is not defined, thats why we use locals() instead of set a "neutral" value
    API_KEY_CUSTOM_HEADER = "HTTP_X_API_KEY"
