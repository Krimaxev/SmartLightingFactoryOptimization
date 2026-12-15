"""Isolated demo settings. No access to PostgreSQL or normal login sessions."""
from .settings import *

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3",
                         "NAME": os.environ["CLASSROOM_DATABASE"]}}
SESSION_COOKIE_NAME = "svet_demo_session"
CSRF_COOKIE_NAME = "svet_demo_csrf"
