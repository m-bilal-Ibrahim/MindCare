"""
Stripe over its HTTPS API with the standard library (no SDK), the way
email_client does it (docs/decisions.md, 6.11 payments).

**Test mode only** (decisions.md, 2026-10-06): a key that doesn't start with
`sk_test_` is refused before any request, and so is a webhook event marked live.

Callers get `StripeError`; its `reason` is safe to log (a status code, an error
code or an exception type). Nothing here logs the key or a response body, and no
name, email or health data is ever sent.
"""

import hashlib
import hmac
import json
import time
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from django.conf import settings

API_URL = "https://api.stripe.com/v1/"
CURRENCY = "pkr"
SIGNATURE_TOLERANCE_SECONDS = 300
TIMEOUT_SECONDS = 15
PRODUCT_NAME = "MindCare session"


class StripeError(Exception):
    def __init__(self, reason, *, code=None):
        super().__init__(reason)
        self.reason = reason
        self.code = code


def has_test_key():
    return settings.STRIPE_SECRET_KEY.startswith("sk_test_")


def minor_units(amount_pkr):
    return amount_pkr * 100


def _request(method, path, data=None, *, idempotency_key=None):
    if not has_test_key():
        raise StripeError("no_test_key")
    headers = {"Authorization": f"Bearer {settings.STRIPE_SECRET_KEY}"}
    body = None
    if data is not None:
        body = urlencode(data).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    request = Request(API_URL + path, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read())
    except HTTPError as exc:
        code = None
        try:
            code = json.loads(exc.read())["error"].get("code")
        except (ValueError, KeyError, AttributeError, OSError):
            pass
        raise StripeError(f"http_{exc.code}", code=code) from None
    except (URLError, OSError, ValueError) as exc:
        raise StripeError(type(exc).__name__) from None


def create_checkout_session(
    *, amount_pkr, payment_id, session_id, success_url, cancel_url
):
    """A hosted payment page. Payment methods are the ones switched on in the
    Stripe dashboard (card, and wallets where Stripe offers them)."""
    return _request(
        "POST",
        "checkout/sessions",
        {
            "mode": "payment",
            "success_url": success_url,
            "cancel_url": cancel_url,
            "client_reference_id": str(payment_id),
            "metadata[payment_id]": str(payment_id),
            "metadata[session_id]": str(session_id),
            "line_items[0][quantity]": "1",
            "line_items[0][price_data][currency]": CURRENCY,
            "line_items[0][price_data][unit_amount]": str(minor_units(amount_pkr)),
            "line_items[0][price_data][product_data][name]": PRODUCT_NAME,
        },
        # One page per payment: a retried request returns the same page.
        idempotency_key=f"checkout-payment-{payment_id}",
    )


def retrieve_checkout_session(checkout_id):
    return _request("GET", f"checkout/sessions/{quote(checkout_id, safe='')}")


def expire_checkout_session(checkout_id):
    return _request(
        "POST", f"checkout/sessions/{quote(checkout_id, safe='')}/expire", {}
    )


def create_refund(payment_intent_id):
    """A full refund. Stripe refuses a second one, so a retry can't pay twice."""
    return _request(
        "POST",
        "refunds",
        {"payment_intent": payment_intent_id},
        idempotency_key=str(uuid.uuid4()),
    )


def verify_webhook(payload, signature_header, *, now=None):
    """The event in `payload` (bytes) if Stripe signed it recently, else
    StripeError."""
    secret = settings.STRIPE_WEBHOOK_SECRET
    if not secret:
        raise StripeError("no_webhook_secret")
    parts = [p.split("=", 1) for p in (signature_header or "").split(",") if "=" in p]
    timestamp = next((v for k, v in parts if k == "t"), "")
    if not (timestamp.isascii() and timestamp.isdigit()):
        raise StripeError("bad_signature")
    expected = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    if not any(
        k == "v1" and hmac.compare_digest(v.encode(), expected.encode())
        for k, v in parts
    ):
        raise StripeError("bad_signature")
    if abs((now or time.time()) - int(timestamp)) > SIGNATURE_TOLERANCE_SECONDS:
        raise StripeError("stale_signature")
    try:
        event = json.loads(payload)
        event["id"], event["type"], event["data"]["object"]
    except (ValueError, KeyError, TypeError):
        raise StripeError("bad_payload") from None
    if event.get("livemode") is not False:
        raise StripeError("live_event")
    return event
