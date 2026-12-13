import hashlib

from django.conf import settings
from django.core.cache import cache


def _failure_key(email):
    digest = hashlib.sha256(email.strip().lower().encode()).hexdigest()
    return "login-failures:" + digest


def login_is_throttled(email):
    return cache.get(_failure_key(email), 0) >= settings.LOGIN_FAILURE_LIMIT


def record_login_failure(email):
    key = _failure_key(email)
    cache.add(key, 0, settings.LOGIN_FAILURE_WINDOW_SECONDS)
    return cache.incr(key)


def clear_login_failures(email):
    cache.delete(_failure_key(email))
