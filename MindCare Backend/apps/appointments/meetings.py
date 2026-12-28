"""Meeting links: which provider a session uses and how its link is made
(docs/decisions.md, 2026-12-28). The saved links are the psychologist's own;
a Jitsi room is random; Zoom is created through the API when configured."""

import logging
import secrets

from apps.appointments.models import MeetingProvider
from integrations.zoom_client import client as zoom

logger = logging.getLogger(__name__)

JITSI_BASE = "https://meet.jit.si/"

SAVED_LINK_FIELDS = {
    MeetingProvider.ZOOM: "zoom_link",
    MeetingProvider.GOOGLE_MEET: "google_meet_link",
    MeetingProvider.TEAMS: "teams_link",
}


class MeetingUnavailable(Exception):
    """This provider can't produce a link for this psychologist."""


def saved_link(settings_row, provider):
    field = SAVED_LINK_FIELDS.get(provider)
    return getattr(settings_row, field) if field else ""


def can_provide(settings_row, provider):
    if provider == MeetingProvider.JITSI:
        return True
    if provider == MeetingProvider.ZOOM and zoom.is_configured():
        return True
    return bool(saved_link(settings_row, provider))


def jitsi_link():
    return f"{JITSI_BASE}MindCare-{secrets.token_urlsafe(24)}"


def create_link(settings_row, provider, *, starts_at, duration_minutes):
    if provider == MeetingProvider.JITSI:
        return jitsi_link()
    if provider == MeetingProvider.ZOOM and zoom.is_configured():
        try:
            return zoom.create_meeting(
                starts_at=starts_at, duration_minutes=duration_minutes
            )
        except zoom.ZoomError:
            logger.warning("zoom unavailable, trying the saved link")
    link = saved_link(settings_row, provider)
    if not link:
        raise MeetingUnavailable()
    return link
