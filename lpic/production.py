"""Django settings for the public HTTPS site."""

import os

from django.core.exceptions import ImproperlyConfigured

from .settings import *  # noqa: F403
from .settings import SECRET_KEY as development_key


def required(name):
    value = os.environ.get(name)
    if not value:
        raise ImproperlyConfigured(f"Set {name} in the deployment environment.")
    return value


DEBUG = False
SECRET_KEY = required("DJANGO_SECRET_KEY")
if SECRET_KEY == development_key or len(SECRET_KEY) < 50 or SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured("Use a new production Django secret key.")

ALLOWED_HOSTS = ["lpic.shupopo.net"]
if origin_host := os.environ.get("DJANGO_ORIGIN_HOST"):
    ALLOWED_HOSTS.append(origin_host)
CSRF_TRUSTED_ORIGINS = ["https://lpic.shupopo.net"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 3600
if os.environ.get("DJANGO_TRUST_PROXY_PROTO") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": required("PGHOST"),
        "PORT": os.environ.get("PGPORT", "5432"),
        "NAME": required("PGDATABASE"),
        "USER": required("PGUSER"),
        "PASSWORD": required("PGPASSWORD"),
        "OPTIONS": {"sslmode": "verify-full", "connect_timeout": 5},
    }
}

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MIDDLEWARE = [MIDDLEWARE[0], "whitenoise.middleware.WhiteNoiseMiddleware", *MIDDLEWARE[1:]]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
