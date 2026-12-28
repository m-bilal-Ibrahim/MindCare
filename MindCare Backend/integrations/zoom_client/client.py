"""Zoom meetings through a Server-to-Server OAuth app (stdlib only).

Configured by ZOOM_ACCOUNT_ID, ZOOM_CLIENT_ID and ZOOM_CLIENT_SECRET. Failures
raise ZoomError; only the step and the HTTP status or exception type are logged,
never credentials, tokens or response bodies.
"""

import base64
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC

from django.conf import settings

logger = logging.getLogger(__name__)

TOKEN_URL = "https://zoom.us/oauth/token"
API_URL = "https://api.zoom.us/v2"
TIMEOUT_SECONDS = 8


class ZoomError(Exception):
    pass


def is_configured():
    return bool(
        settings.ZOOM_ACCOUNT_ID
        and settings.ZOOM_CLIENT_ID
        and settings.ZOOM_CLIENT_SECRET
    )


def _post(step, url, *, data, headers):
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        logger.warning("zoom %s failed: HTTP %s", step, exc.code)
        raise ZoomError(step) from None
    except (OSError, ValueError) as exc:
        logger.warning("zoom %s failed: %s", step, type(exc).__name__)
        raise ZoomError(step) from None


def _access_token():
    pair = f"{settings.ZOOM_CLIENT_ID}:{settings.ZOOM_CLIENT_SECRET}"
    body = urllib.parse.urlencode(
        {
            "grant_type": "account_credentials",
            "account_id": settings.ZOOM_ACCOUNT_ID,
        }
    ).encode()
    data = _post(
        "token",
        TOKEN_URL,
        data=body,
        headers={
            "Authorization": "Basic " + base64.b64encode(pair.encode()).decode(),
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    token = data.get("access_token")
    if not token:
        logger.warning("zoom token failed: no access_token")
        raise ZoomError("token")
    return token


def create_meeting(*, starts_at, duration_minutes):
    """Schedule a meeting and return its join URL. The topic is fixed: no
    names go to Zoom. Both people may join before the host, because the host
    is the app's Zoom user, not the psychologist."""
    body = {
        "topic": "MindCare session",
        "type": 2,
        "start_time": starts_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration": duration_minutes,
        "settings": {"join_before_host": True, "waiting_room": False},
    }
    user = urllib.parse.quote(settings.ZOOM_USER_ID or "me", safe="@")
    data = _post(
        "meeting",
        f"{API_URL}/users/{user}/meetings",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {_access_token()}",
            "Content-Type": "application/json",
        },
    )
    join_url = data.get("join_url", "")
    if not join_url.startswith("https://"):
        logger.warning("zoom meeting failed: no join_url")
        raise ZoomError("meeting")
    return join_url
