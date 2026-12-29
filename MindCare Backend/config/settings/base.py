"""
Base settings shared by all environments.

dev.py, prod.py and test.py each `from .base import *` and override
whatever they need. Every secret/config value is read from the
environment (via django-environ, backed by a .env file) — nothing
sensitive is hardcoded here.
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

AUTH_USER_MODEL = "accounts.User"

LOCAL_APPS = [
    "apps.accounts",
    "apps.reference",
    "apps.stats",
    "apps.ai",
    "apps.motivation",
    "apps.contact",
    "apps.wellness",
    "apps.patients",
    "apps.psychologists",
    "apps.relationships",
    "apps.appointments",
    "apps.clinical_notes",
    "apps.journals",
    "apps.chat",
    "apps.dashboard",
    "apps.recommendations",
    "apps.wearables",
    "apps.reports",
    "apps.payments",
    "apps.notifications",
    "apps.communities",
    "apps.moderation",
    "apps.ngo",
    "apps.rewards",
    "apps.emergency",
    "apps.messaging",
    "apps.audit",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "corsheaders",
]

DJANGO_APPS = [
    "config.apps.MindCareAdminConfig",  # django.contrib.admin with MindCare's site
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    # First, so the logged time covers every other middleware.
    "core.middleware.RequestLogMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # JSON only; see core/middleware.py for what is never compressed.
    "core.middleware.JSONGZipMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    # Must sit above CommonMiddleware so CORS headers are added to every response,
    # including CommonMiddleware's own redirects.
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases
DATABASES = {
    "default": env.db("DATABASE_URL"),
}
# Keep a connection per worker thread for up to a minute instead of opening one
# per request (TLS + auth to the pooler every time), and check it is alive before
# reusing it. For Supabase's SESSION pooler (port 5432), where each connection
# holds a pooler slot: threads x instances must stay under its pool size (4
# threads on Render today, pool 15). Set DB_CONN_MAX_AGE=0 to turn it off.
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
# An unreachable database fails in seconds instead of hanging the worker.
DATABASES["default"].setdefault("OPTIONS", {}).setdefault("connect_timeout", 10)

# Argon2id for new passwords; PBKDF2 stays so older hashes still verify, and
# Django re-hashes them with Argon2id at the next successful login.
# Admin overview counts of 1-4 are shown as "<5" (core/privacy.py).
ADMIN_SUPPRESS_SMALL_COUNTS = env.bool("ADMIN_SUPPRESS_SMALL_COUNTS", default=True)

PASSWORD_HASHERS = [
    "core.hashers.MindCareArgon2Hasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# Static files
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Uploaded files (credential documents, photos, audio). Local disk by default;
# the SUPABASE_S3_* variables switch to a private Supabase Storage bucket. The
# database stores only keys; files are served through short-lived signed URLs
# from integrations/storage_client (docs/decisions.md, 2026-10-11).
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"
SIGNED_URL_EXPIRY_SECONDS = 300
# Psychologist registration: are the license and degree files required? Off by
# default so the live therapist signup (JSON, no files) keeps working; turn on
# with REQUIRE_CREDENTIAL_DOCS=true once the Web sends the files
# (docs/decisions.md, 2026-10-11).
# Lets approved psychologists into the community (docs/decisions.md,
# "Psychologists in the community"). Keep off until the app shows patients
# `psychologists_notice`.
COMMUNITY_PSYCHOLOGISTS_ENABLED = env.bool(
    "COMMUNITY_PSYCHOLOGISTS_ENABLED", default=False
)
REQUIRE_CREDENTIAL_DOCS = env.bool("REQUIRE_CREDENTIAL_DOCS", default=False)
# Psychologists: require the AHPC number and CNIC at registration, and the
# "checked on the AHPC portal" tick at approval. Off until the Web sends them
# (docs/decisions.md, 2026-12-28).
REQUIRE_AHPC_VERIFICATION = env.bool("REQUIRE_AHPC_VERIFICATION", default=False)

# Sign-up email checks (docs/decisions.md, 2026-12-27). The code is on by
# default; set REQUIRE_SIGNUP_EMAIL_CODE=false if email sending fails.
REQUIRE_SIGNUP_EMAIL_CODE = env.bool("REQUIRE_SIGNUP_EMAIL_CODE", default=True)
EMAIL_DOMAIN_CHECK = env.bool("EMAIL_DOMAIN_CHECK", default=True)

# Uploads: a private Supabase Storage bucket over its S3-compatible API
# (django-storages). Keys are storage-only S3 access keys, not the service_role
# key (docs/decisions.md, 2026-10-11). Files are reachable only via signed URLs.
# Turned on by the SUPABASE_S3_* variables, in any environment (so `seed_demo` run
# locally against production writes demo files to the real bucket).
if env("SUPABASE_S3_BUCKET", default=""):
    from botocore.config import Config as BotoConfig

    STORAGES = {
        **STORAGES,
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": env("SUPABASE_S3_BUCKET"),
                "endpoint_url": env("SUPABASE_S3_ENDPOINT"),
                "region_name": env("SUPABASE_S3_REGION"),
                "access_key": env("SUPABASE_S3_ACCESS_KEY_ID"),
                "secret_key": env("SUPABASE_S3_SECRET_ACCESS_KEY"),
                "default_acl": None,
                "querystring_auth": True,
                "querystring_expire": SIGNED_URL_EXPIRY_SECONDS,
                "file_overwrite": False,
                "client_config": BotoConfig(
                    signature_version="s3v4",
                    s3={"addressing_style": "path"},
                    connect_timeout=5,
                    read_timeout=20,
                    retries={"max_attempts": 2},
                ),
            },
        },
    }

# prod.py sets this: a deploy fails its system check if uploads would land on
# Render's temporary disk.
REQUIRE_OBJECT_STORAGE = False
# prod.py sets this: AI_SERVICE_URL must be https (check mindcare.E005).
REQUIRE_HTTPS_AI_SERVICE = False

# Field-level encryption for health data at rest (core/encryption.py). A Fernet
# key; never committed. Previous keys (comma-separated) still decrypt during a
# rotation. Production refuses to start without a valid key.
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY", default="")
FIELD_ENCRYPTION_PREVIOUS_KEYS = env.list("FIELD_ENCRYPTION_PREVIOUS_KEYS", default=[])

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "apps.accounts.authentication.ActivityTrackingJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_RATES": {
        "login": "5/min",
        "admin_activate": "10/hour",
        "contact": "5/hour",
        "register": "10/hour",
        "email_code": "20/hour",
        "data_export": "5/hour",
        "email_code_verify": "60/hour",
        "reference": "120/min",
        "public_stats": "60/min",
        "directory": "60/min",
        "public_profile": "60/min",
        "enquiry_send": "20/hour",
        "relationship_requests": "10/hour",
        "ai_prediction": "20/min",
        "motivation": "60/min",
        "admin": "120/min",
        "dashboard": "60/min",
        "reports": "10/day",
        "uploads": "20/hour",
        "password_change": "10/hour",
        "emergency_contacts": "30/hour",
        "check_ins": "30/hour",
        "bookings": "60/hour",
        "calendar_edits": "300/hour",
        "clinical_notes": "120/hour",
        "password_reset": "5/hour",
        "password_reset_confirm": "20/hour",
        "notifications": "120/min",
        # "N/<k><unit>": apps.messaging.api.views.MessageSendThrottle reads the k.
        "messages": "30/10m",
        "messaging": "240/min",
        "care_plan": "120/hour",
        "care_plan_tracking": "60/hour",
        "journal": "60/hour",
        "patient_reports": "30/hour",
        "wellness": "120/min",
        "wellness_favourites": "60/hour",
        "wellness_uploads": "20/hour",
        # Community support (6.8)
        "communities": "240/min",
        "community_applications": "5/day",
        "community_manage": "30/hour",
        "community_membership": "60/hour",
        "community_posts": "30/hour",
        "community_comments": "60/hour",
        "community_actions": "240/hour",
        "activity_signups": "60/hour",
        "content_reports": "20/day",
        "payments": "60/hour",  # 6.11
        "payments_read": "240/min",
        # AI chat (6.7). "N/<k><unit>": apps.chat.api.views reads the k.
        "chat": "120/min",
        "chat_messages": "20/10m",
        "chat_daily": "100/day",
        "rewards": "60/hour",  # 6.13
        "rewards_read": "240/min",
    },
    "NUM_PROXIES": env.int("NUM_PROXIES", default=0),
}

# MindCare AI inference service (FastAPI on Render). Base URL only; the client
# appends /predict. Empty means "not configured": the AI endpoint answers 503.
AI_SERVICE_URL = env("AI_SERVICE_URL", default="")
# Shared secret sent as X-Service-Token to the AI service's /chat (6.7). Set the
# same value on both Render services; empty sends no header (the AI refuses).
AI_SERVICE_TOKEN = env("AI_SERVICE_TOKEN", default="")

# Email (integrations/email_client; docs/decisions.md, 2026-10-19). Sent over the
# provider's HTTPS API, because Render's free plan blocks outbound SMTP. Switching
# provider is a settings change: EMAIL_PROVIDER plus its API key.
#   brevo | resend : the provider's API (needs EMAIL_PROVIDER_API_KEY)
#   console        : Django's default mailer (MAILERS; console here, in-memory in tests)
#   disabled       : send nothing (prod.py's default until a provider is set)
EMAIL_PROVIDER = env("EMAIL_PROVIDER", default="console")
EMAIL_PROVIDER_API_KEY = env("EMAIL_PROVIDER_API_KEY", default="")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="no-reply@mindcare.local")
DEFAULT_FROM_NAME = env("DEFAULT_FROM_NAME", default="MindCare")
# Shown in emails as the address to contact (e.g. after a rejection).
SUPPORT_EMAIL = env("SUPPORT_EMAIL", default="")
# Off: NGO sign-up asks for what it always did (official_phone, service_areas);
# contact_phone and coverage are optional. On: a Pakistani contact number and
# Pakistani coverage are required. Turn on once the sign-up forms send them.
REQUIRE_NGO_CONTACT = env.bool("REQUIRE_NGO_CONTACT", default=False)
# Off: a new admin gets a one-time temporary password, as before. On: they get an
# emailed link instead. Turn on only once the Web has the page below.
ADMIN_INVITES_ENABLED = env.bool("ADMIN_INVITES_ENABLED", default=False)
# The Web page a new admin's invite link opens; the token is in the #fragment.
ADMIN_ACTIVATION_URL = env(
    "ADMIN_ACTIVATION_URL",
    default="https://mind-care-web-seven.vercel.app/activate-admin",
)
EMAIL_TIMEOUT_SECONDS = 10
# Emails are sent after the transaction commits, on a background thread, so a
# slow provider never delays (or reveals anything through) the response.
EMAIL_SEND_IN_BACKGROUND = True
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}

# django-cors-headers: lets MindCare Web call this API from a browser.
# Only the deployed web origin here; dev.py adds the local Vite dev server.
# Extra origins (e.g. a local Flutter web build during a demo) come only from the
# CORS_EXTRA_ALLOWED_ORIGINS env var, comma-separated; never hardcoded here.
CORS_EXTRA_ALLOWED_ORIGINS = env.list("CORS_EXTRA_ALLOWED_ORIGINS", default=[])
CORS_ALLOWED_ORIGINS = [
    "https://mind-care-web-seven.vercel.app",
    *CORS_EXTRA_ALLOWED_ORIGINS,
]
# Auth is JWT bearer tokens in the Authorization header, not cookies, so
# cross-origin requests never need credentials.
CORS_ALLOW_CREDENTIALS = False

# djangorestframework-simplejwt
from datetime import timedelta  # noqa: E402

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=env.int("JWT_ACCESS_TOKEN_LIFETIME_MINUTES", default=15)
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=env.int("JWT_REFRESH_TOKEN_LIFETIME_DAYS", default=7)
    ),
    "SIGNING_KEY": env("JWT_SIGNING_KEY", default=SECRET_KEY),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}

# drf-spectacular
SPECTACULAR_SETTINGS = {
    "TITLE": "MindCare API",
    "DESCRIPTION": "Unified backend serving MindCare Web and MindCare App.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Several request bodies have a `reason` field with different choice sets;
    # name each enum explicitly so the schema has no naming collisions.
    "ENUM_NAME_OVERRIDES": {
        "MeetingProviderEnum": "apps.appointments.models.MeetingProvider",
        "SlotStatusEnum": "apps.appointments.selectors.SlotStatus.CHOICES",
        "SettableSlotStatusEnum": "apps.appointments.selectors.SlotStatus.SETTABLE",
        "DeletionStatusEnum": "apps.patients.models.DeletionStatus",
        "DeclineReasonEnum": "apps.relationships.models.DeclineReason",
        "NotAcceptingReasonEnum": "apps.psychologists.models.NotAcceptingReason",
        "PsychologistEndReasonEnum": [
            "other",
            "referred_elsewhere",
            "treatment_completed",
        ],
        "ReportReasonEnum": "apps.moderation.models.ReportReason",
        "ReportStatusEnum": "apps.moderation.models.ReportStatus",
        "RejectReasonEnum": "apps.accounts.services.RejectReason.CHOICES",
        "DeactivateReasonEnum": "apps.accounts.services.DeactivateReason.CHOICES",
        "RelationshipStatusEnum": "apps.relationships.models.RelationshipStatus",
        "YesNoUnsureEnum": "apps.patients.models.YesNoUnsure",
        "YesNoEnum": "apps.patients.models.YesNo",
        "SOSStatusEnum": "apps.emergency.models.SOSStatus",
        "SOSOutcomeEnum": "apps.emergency.models.SOSOutcome",
        "LocationSourceEnum": "apps.emergency.models.LocationSource",
        "ContactRelationshipEnum": "apps.emergency.models.ContactRelationship",
        "MoodEnum": "apps.journals.models.Mood",
        "EmotionTagEnum": "apps.journals.models.EmotionTag",
        "SessionStatusEnum": "apps.appointments.models.SessionStatus",
        "SessionLengthEnum": "apps.appointments.models.SessionLength",
        "GoalCategoryEnum": "apps.recommendations.models.GoalCategory",
        "DraftStatusEnum": "apps.recommendations.models.DraftStatus",
        "DraftRejectReasonEnum": "apps.recommendations.models.RejectReason",
        "DraftItemCategoryEnum": ["diet", "exercise", "sleep"],
        "GoalStatusEnum": "apps.recommendations.models.GoalStatus",
        "TaskFrequencyEnum": "apps.recommendations.models.TaskFrequency",
        "TaskStatusEnum": "apps.recommendations.models.TaskStatus",
        "RiskLevelEnum": "apps.clinical_notes.models.RiskLevel",
        "ReportPeriodEnum": "apps.reports.selectors.ReportPeriod",
        "ReportGranularityEnum": "apps.reports.selectors.Granularity",
        "ChatConversationStatusEnum": "apps.chat.models.ConversationStatus",
        "ChatFlagStatusEnum": "apps.chat.models.FlagStatus",
        "ChatRoleEnum": "apps.chat.models.Role",
        # Keeps the account role enum named RoleEnum next to ChatRoleEnum.
        "RoleEnum": "apps.accounts.models.Role",
        "ChatSafetyEnum": "apps.chat.models.Safety",
        "ChatFlagLevelEnum": ["concern", "crisis"],
        "ChatToneEnum": "apps.chat.models.Tone",
        "WellnessKindEnum": "apps.wellness.models.WellnessKind",
        "WellnessCategoryEnum": "apps.wellness.models.WellnessCategory",
        "WellnessDifficultyEnum": "apps.wellness.models.Difficulty",
        "EnquiryStatusEnum": "apps.messaging.models.EnquiryStatus",
        "CommunityTopicEnum": "apps.communities.models.Topic",
        "CommunityStatusEnum": "apps.communities.models.CommunityStatus",
        "CreatorApplicationStatusEnum": "apps.communities.models.ApplicationStatus",
        "ActivityTypeEnum": "apps.communities.models.ActivityType",
        "ActivityStatusEnum": "apps.communities.models.ActivityStatus",
        "ContentReasonEnum": "apps.moderation.models.ContentReason",
        "ContentKindEnum": "apps.moderation.models.ContentKind",
        "CaseStatusEnum": "apps.moderation.models.CaseStatus",
        "PaymentStatusEnum": "apps.payments.models.PaymentStatus",
        "PaymentMethodEnum": "apps.payments.models.PaymentMethod",
        "PaymentRejectionReasonEnum": "apps.payments.models.RejectionReason",
        "PaymentMethodKindEnum": "apps.payments.models.PaymentMethodDetail.Kind",
        "SessionPaymentStatusEnum": (
            "apps.payments.selectors.SessionPaymentStatus.CHOICES"
        ),
    },
}

# Cache (also backs DRF throttling — must be shared across worker processes)
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("REDIS_URL"),
        # A stuck Redis must not hang requests.
        "OPTIONS": {"socket_connect_timeout": 2, "socket_timeout": 2},
    }
}

# Celery
CELERY_BROKER_URL = env("REDIS_URL")
CELERY_RESULT_BACKEND = env("REDIS_URL")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

# Third-party service credentials (used by integrations/)
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", default="")
STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET", default="")
# Online session payments (6.11). Off until switched on; needs a test-mode key.
PAYMENTS_ENABLED = env.bool("PAYMENTS_ENABLED", default=False)
# Manual payments (docs/decisions.md, 2026-12-06): the patient pays outside the app,
# uploads a screenshot and an admin confirms. Off until switched on; also needs at
# least one active payment method (Django admin). Demo details only for now.
MANUAL_PAYMENTS_ENABLED = env.bool("MANUAL_PAYMENTS_ENABLED", default=False)
# Server-to-Server OAuth app. Unset: Zoom sessions use the psychologist's own
# saved link (apps/appointments/meetings.py).
ZOOM_ACCOUNT_ID = env("ZOOM_ACCOUNT_ID", default="")
ZOOM_CLIENT_ID = env("ZOOM_CLIENT_ID", default="")
ZOOM_CLIENT_SECRET = env("ZOOM_CLIENT_SECRET", default="")
# Who hosts the meetings: a Zoom user's email, or "me" (the account owner).
ZOOM_USER_ID = env("ZOOM_USER_ID", default="me")
FCM_SERVER_KEY = env("FCM_SERVER_KEY", default="")
FCM_CREDENTIALS_FILE = env("FCM_CREDENTIALS_FILE", default="")

# Logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
    },
    "loggers": {
        "mindcare.audit": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        # Template name and failure kind only: never addresses or bodies.
        # One JSON line per request: method, route, status, ms.
        "mindcare.request": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "mindcare.email": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
