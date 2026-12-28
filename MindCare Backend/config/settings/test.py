"""Settings used when running the test suite (pytest-django)."""

import tempfile
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

# Tests never inherit DATABASE_URL: it can point at production Supabase, and the
# test runner creates/drops a database on whatever server it's given. Tests get
# their own local, disposable Postgres (docker-compose's `db` by default) and
# refuse to start against anything else. Deliberately no override flag.
DATABASES = {
    "default": env.db(  # noqa: F405
        "TEST_DATABASE_URL",
        default="postgresql://mindcare:mindcare@localhost:5432/mindcare",
    )
}
_LOCAL_TEST_DB_HOSTS = {"localhost", "127.0.0.1", "::1"}
if (DATABASES["default"].get("HOST") or "localhost") not in _LOCAL_TEST_DB_HOSTS:
    raise ImproperlyConfigured(
        "Tests must run against a local, disposable Postgres "
        f"(host one of {sorted(_LOCAL_TEST_DB_HOSTS)}). "
        "Set TEST_DATABASE_URL to a localhost database, e.g. "
        "`docker compose up -d db` in MindCare Backend/."
    )

# Fixed test-only key and a throwaway media folder (test settings never touch
# real storage or real keys).
FIELD_ENCRYPTION_KEY = "dGVzdC1vbmx5LW5vdC1hLXNlY3JldC1rZXktMDAwMDA="
FIELD_ENCRYPTION_PREVIOUS_KEYS = []
MEDIA_ROOT = Path(tempfile.gettempdir()) / "mindcare-test-media"
# Tests always use local disk, even if a developer shell has SUPABASE_S3_* set.
STORAGES = {
    **STORAGES,  # noqa: F405
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# Use LocMemCache for tests to keep them fast and isolated from the real
# Redis instance used in dev/prod (see base.py's CACHES for the rationale).
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# Tests mock every AI call; this placeholder never resolves, so a missing mock
# fails instead of reaching the real service.
AI_SERVICE_URL = "http://ai.invalid"
AI_SERVICE_TOKEN = "test-service-token"

# Emails land in django.core.mail.outbox, sent synchronously on commit.
EMAIL_PROVIDER = "console"
EMAIL_PROVIDER_API_KEY = ""
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
EMAIL_SEND_IN_BACKGROUND = False
DEFAULT_FROM_EMAIL = "no-reply@mindcare.test"
SUPPORT_EMAIL = "support@mindcare.test"

# Payments: off by default; tests that need them override these and mock Stripe.
PAYMENTS_ENABLED = False
MANUAL_PAYMENTS_ENABLED = False
STRIPE_SECRET_KEY = ""
STRIPE_WEBHOOK_SECRET = ""

# Zoom is never called in tests unless a test sets these and mocks the client.
ZOOM_ACCOUNT_ID = ""
ZOOM_CLIENT_ID = ""
ZOOM_CLIENT_SECRET = ""
ZOOM_USER_ID = "me"

# No network in tests, and most sign-up tests aren't about the code. Both are
# switched on where they are tested.
EMAIL_DOMAIN_CHECK = False
REQUIRE_SIGNUP_EMAIL_CODE = False

# Keep the request log out of test output (assertLogs still captures it).
LOGGING["loggers"]["mindcare.request"]["level"] = "CRITICAL"  # noqa: F405
