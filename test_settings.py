# coding=utf-8
from settings import *  # noqa
from local_settings import *  # noqa


ALLOWED_HOSTS = ['testserver', ]
LANGUAGE_CODE = 'en-us'
IGNORE_WEB_UPDATE_NEWSLETTERS = True  # TODO: explain this setting
# PBKDF2 is slow on purpose and the suites create hundreds of users; tests/test_password_hashers.py uses the real list
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


try:
    from local_test_settings import *  # noqa
except ImportError:
    pass
