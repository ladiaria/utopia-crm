# coding=utf-8
from settings import *  # noqa


DEBUG = True
ALLOWED_HOSTS = ['testserver', ]
# PBKDF2 is slow on purpose and the suites create hundreds of users; tests/test_password_hashers.py uses the real list
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

DATABASES = {
    'default': {
        'HOST': '127.0.0.1',
        'NAME': 'utopiacrm',
        'PASSWORD': 'citest',
        'USER': 'utopiatest_django',
        'ENGINE': 'django.contrib.gis.db.backends.postgis',
    }
}

try:
    from local_ci_test_settings import *  # noqa
except ImportError:
    pass
