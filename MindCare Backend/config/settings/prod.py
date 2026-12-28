"""Production settings (Render deployment)."""

from .base import *  # noqa: F401,F403

DEBUG = False

SECURE_SSL_REDIRECT = True
# Render ends TLS at its proxy, which sets this header on every request.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Cookies are only used by Django admin; the API uses JWT headers.
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True

# HSTS: one year, raised from one day after running without problems
# (docs/decisions.md, 2026-10-10 and 2026-12-28). No includeSubDomains: the host is a subdomain
# of onrender.com, which this app doesn't control.
SECURE_HSTS_SECONDS = 31536000

# Uploads must go to the private bucket (configured in base.py from the
# SUPABASE_S3_* variables). Without them the REQUIRE_OBJECT_STORAGE system check
# fails the deploy, so files can never land on Render's temporary disk.
REQUIRE_OBJECT_STORAGE = True

# The AI service gets chat text and a shared secret: https only (mindcare.E005).
REQUIRE_HTTPS_AI_SERVICE = True

# No email goes out until a provider is configured on Render. Never "console" in
# production: it would print one-time codes into the logs (mindcare.E003).
EMAIL_PROVIDER = env("EMAIL_PROVIDER", default="disabled")  # noqa: F405

MIDDLEWARE.insert(  # noqa: F405
    MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,  # noqa: F405
    "whitenoise.middleware.WhiteNoiseMiddleware",
)
# collectstatic writes .gz and .br (Brotli) copies, which WhiteNoise serves.
STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# Pinned explicitly so production only ever allows the real web origin, even if
# base.py's list changes later, plus whatever CORS_EXTRA_ALLOWED_ORIGINS adds on
# Render (unset by default).
CORS_ALLOWED_ORIGINS = [
    "https://mind-care-web-seven.vercel.app",
    *CORS_EXTRA_ALLOWED_ORIGINS,  # noqa: F405
]
