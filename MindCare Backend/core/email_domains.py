"""Can this address's domain receive mail, and is it a throwaway one?
(docs/decisions.md, 2026-12-27.)

The MX / A lookup goes to a public DNS-over-HTTPS resolver and sends the domain
only, never the address. Our own failures (resolver down, slow or odd, cache
down) always allow the address: sign-up never depends on them.
"""

import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError

CANT_RECEIVE = "This email domain can't receive mail"
DISPOSABLE = "Temporary email addresses aren't allowed"

RESOLVER = "https://dns.google/resolve"
TIMEOUT_SECONDS = 2
CACHE_SECONDS = {True: 24 * 3600, False: 3600}
_NOERROR, _NXDOMAIN = 0, 3
_A, _MX = 1, 15
_BLOCKLIST = Path(__file__).resolve().parent / "data" / "disposable_email_domains.conf"


@lru_cache(maxsize=1)
def _disposable_domains():
    return frozenset(_BLOCKLIST.read_text(encoding="utf-8").split())


def _is_disposable(domain):
    labels = domain.split(".")
    return any(
        ".".join(labels[i:]) in _disposable_domains() for i in range(len(labels) - 1)
    )


def _lookup(domain, record_type):
    """(status, record data of that type). Raises when the lookup itself fails."""
    url = f"{RESOLVER}?{urlencode({'name': domain, 'type': record_type})}"
    wanted = {"MX": _MX, "A": _A}[record_type]
    with urlopen(url, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 (https)
        body = json.load(response)
    status = body["Status"]
    if status not in (_NOERROR, _NXDOMAIN):
        raise ValueError("resolver error")
    return status, [r["data"] for r in body.get("Answer", []) if r["type"] == wanted]


def _resolves(domain):
    status, mail_hosts = _lookup(domain, "MX")
    if status == _NXDOMAIN:
        return False
    if mail_hosts:
        # "0 ." is a null MX: the domain says it takes no mail (RFC 7505).
        return any(record.split()[-1] != "." for record in mail_hosts)
    return bool(_lookup(domain, "A")[1])


def _can_receive_mail(domain):
    key = f"email_domain:{domain}"
    try:
        cached = cache.get(key)
    except Exception:  # a cache outage must not stop a sign-up
        cached = None
    if cached is not None:
        return cached
    try:
        result = _resolves(domain)
    except Exception:  # our network, their resolver: allow, and don't cache
        return True
    try:
        cache.set(key, result, CACHE_SECONDS[result])
    except Exception:
        pass
    return result


def check_email_domain(email):
    """Raise ValidationError for a throwaway domain or one that takes no mail."""
    domain = email.rsplit("@", 1)[-1].strip().rstrip(".").lower()
    if _is_disposable(domain):
        raise ValidationError(DISPOSABLE)
    if settings.EMAIL_DOMAIN_CHECK and not _can_receive_mail(domain):
        raise ValidationError(CANT_RECEIVE)
