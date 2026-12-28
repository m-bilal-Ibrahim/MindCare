"""Short-lived Redis caching for shared, non-personal read lists.

Only the namespaces below are cached: the psychologist directory, reference
data, motivation content, the wellness library and the public counts. Never
anything about one patient's care (docs/decisions.md, 2026-12-28).

A write to a model that feeds a namespace gives it a new version, so old
entries are no longer read and simply expire. `QuerySet.update()` sends no
signal: code that uses it on these models calls invalidate() itself.

A Redis problem never breaks a read: the value is computed instead.
"""

import hashlib
import logging
import uuid

from django.apps import apps
from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import m2m_changed, post_delete, post_save

DIRECTORY = "directory"
REFERENCE = "reference"
MOTIVATION = "motivation"
WELLNESS = "wellness"
STATS = "stats"

TTL_SECONDS = 60

logger = logging.getLogger("mindcare.cache")

# model label -> namespaces its rows appear in
_SOURCES = {
    "reference.Country": (REFERENCE, DIRECTORY),
    "reference.City": (REFERENCE, DIRECTORY, STATS),
    "reference.Language": (REFERENCE, DIRECTORY),
    "reference.Specialization": (REFERENCE, DIRECTORY),
    "psychologists.PsychologistProfile": (DIRECTORY, STATS),
    "appointments.BookingSettings": (DIRECTORY,),
    "accounts.User": (DIRECTORY, STATS),
    "patients.PatientProfile": (STATS,),
    "ngo.NGOProfile": (STATS,),
    "relationships.CareRelationship": (STATS,),
    "motivation.Quote": (MOTIVATION,),
    "motivation.Dua": (MOTIVATION,),
    "motivation.Surah": (MOTIVATION,),
    "wellness.WellnessItem": (WELLNESS,),
}


def _version_key(namespace):
    return f"cache-version:{namespace}"


def cached(namespace, key, compute, timeout=TTL_SECONDS):
    """compute()'s result, kept for `timeout` seconds or until a write."""
    full_key = None
    try:
        version = cache.get_or_set(
            _version_key(namespace), lambda: uuid.uuid4().hex, None
        )
        digest = hashlib.sha256(key.encode()).hexdigest()
        full_key = f"cache:{namespace}:{version}:{digest}"
        hit = cache.get(full_key)
        if hit is not None:
            return hit
    except Exception as exc:  # any cache failure: just compute
        logger.warning("cache read failed: %s", type(exc).__name__)
    value = compute()
    if full_key:
        try:
            cache.set(full_key, value, timeout)
        except Exception as exc:
            logger.warning("cache write failed: %s", type(exc).__name__)
    return value


def _bump(namespaces):
    try:
        for namespace in namespaces:
            cache.set(_version_key(namespace), uuid.uuid4().hex, None)
    except Exception as exc:
        logger.warning("cache invalidation failed: %s", type(exc).__name__)


def invalidate(*namespaces):
    """Now, and again after commit: a read between the write and the commit
    would otherwise cache the old rows under the new version."""
    _bump(namespaces)
    transaction.on_commit(lambda: _bump(namespaces))


def _on_write(sender, instance, **kwargs):
    namespaces = _SOURCES[sender._meta.label]
    if sender._meta.label == "accounts.User":
        # Only psychologists appear in cached data as users; patients sign
        # up and sign in far more often than the counts need to move.
        if instance.role != "psychologist":
            return
    invalidate(*namespaces)


def _on_m2m(sender, action, **kwargs):
    if action in ("post_add", "post_remove", "post_clear"):
        invalidate(DIRECTORY)


def connect_invalidation():
    """Called once from AppConfig.ready (apps.audit, like core's checks)."""
    for label in _SOURCES:
        model = apps.get_model(label)
        post_save.connect(_on_write, sender=model, dispatch_uid=f"cache:{label}")
        post_delete.connect(_on_write, sender=model, dispatch_uid=f"cache:{label}")
    profile = apps.get_model("psychologists.PsychologistProfile")
    for field in ("specializations", "languages"):
        m2m_changed.connect(
            _on_m2m,
            sender=getattr(profile, field).through,
            dispatch_uid=f"cache:{field}",
        )
