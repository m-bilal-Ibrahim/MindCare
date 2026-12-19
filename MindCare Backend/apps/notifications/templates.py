"""The fixed wording of every in-app notification (docs/decisions.md, 2026-11-18).

Never put sensitive data here: no names (patient or psychologist), note or
summary text, mood, feelings, SOS location, contact details or diagnosis. The
only value filled in is `{when}`, a session time in the recipient's timezone.
A test checks every template against a list of forbidden placeholders.
"""

from apps.notifications.models import NotificationType as T
from apps.notifications.models import TargetType

# type -> (title, body, target_type or "")
TEMPLATES = {
    T.SESSION_REQUESTED: (
        "New session request",
        "One of your patients asked for a session on {when}. Confirm it or "
        "propose another time.",
        TargetType.SESSION,
    ),
    T.SESSION_CONFIRMED: (
        "Session confirmed",
        "Your session on {when} was confirmed. The video link is on the session.",
        TargetType.SESSION,
    ),
    T.SESSION_PROPOSED: (
        "New time proposed",
        "Your psychologist proposed {when} for your session. Accept it or cancel.",
        TargetType.SESSION,
    ),
    T.SESSION_DECLINED: (
        "Session request declined",
        "Your session request for {when} wasn't accepted. You can pick another "
        "time.",
        TargetType.SESSION,
    ),
    T.SESSION_CANCELLED: (
        "Session cancelled",
        "The session on {when} was cancelled. The time is free again.",
        TargetType.SESSION,
    ),
    T.SESSION_PROPOSAL_ACCEPTED: (
        "Proposed time accepted",
        "Your patient accepted {when}. The session is confirmed.",
        TargetType.SESSION,
    ),
    T.SESSION_COMPLETED: (
        "Session completed",
        "Your session on {when} was marked as completed.",
        TargetType.SESSION,
    ),
    T.SESSION_NO_SHOW: (
        "Session missed",
        "Your session on {when} was marked as missed. You can book another time.",
        TargetType.SESSION,
    ),
    T.CARE_REQUESTED: (
        "New care request",
        "A patient asked you to be their psychologist. It expires after 3 days.",
        TargetType.CARE_RELATIONSHIP,
    ),
    T.CARE_ACCEPTED: (
        "Care request accepted",
        "Your psychologist accepted your request. You can book a session now.",
        TargetType.CARE_RELATIONSHIP,
    ),
    T.CARE_DECLINED: (
        "Care request declined",
        "Your care request wasn't accepted. You can choose another psychologist.",
        TargetType.CARE_RELATIONSHIP,
    ),
    T.CARE_ENDED: (
        "Care ended",
        "Your care relationship has ended. You can choose another psychologist.",
        TargetType.CARE_RELATIONSHIP,
    ),
    T.SOS_ALERT: (
        "SOS alert",
        "A patient pressed the SOS button. Open the alert to follow up.",
        TargetType.SOS_EVENT,
    ),
    T.SOS_CANCELLED: (
        "SOS cancelled",
        "A patient cancelled their SOS alert and says they're safe.",
        TargetType.SOS_EVENT,
    ),
    T.ACCOUNT_APPROVED: (
        "Account approved",
        "Your account has been approved. Welcome to MindCare.",
        "",
    ),
    T.ACCOUNT_REJECTED: (
        "Application not approved",
        "Your application wasn't approved. Check your email for details.",
        "",
    ),
    T.APPLICATION_SUBMITTED: (
        "New application",
        "A new account is waiting for approval.",
        TargetType.PENDING_APPLICATION,
    ),
    T.PASSWORD_CHANGED: (
        "Password changed",
        "Your password was changed and your other devices were signed out. If "
        "this wasn't you, reset your password now.",
        "",
    ),
    T.PROGRESS_SUMMARY_UPDATED: (
        "Progress summary updated",
        "Your psychologist updated your progress summary.",
        TargetType.PROGRESS_SUMMARY,
    ),
    # Never the message text or a preview, and never who sent it.
    T.NEW_MESSAGE: (
        "New message",
        "You have a new message.",
        TargetType.CONVERSATION,
    ),
    # Never what changed: no goal or task text.
    T.CARE_PLAN_UPDATED: (
        "Care plan updated",
        "Your psychologist updated your care plan.",
        TargetType.CARE_PLAN,
    ),
    # Scheduled reminders (2026-11-23). Never the other person's name, never a
    # task title, never anything about mood.
    T.SESSION_REMINDER: (
        "Upcoming session",
        "Reminder: you have a session on {when}. The video link is on the session.",
        TargetType.SESSION,
    ),
    T.CARE_REQUEST_EXPIRING: (
        "Care request expiring",
        "A care request expires on {when}. Accept or decline it before then.",
        TargetType.CARE_RELATIONSHIP,
    ),
    T.CARE_PLAN_REMINDER: (
        "Care plan for today",
        "You have care-plan tasks for today. Mark them done when you can.",
        TargetType.CARE_PLAN,
    ),
    # Sensor monitoring (6.5). Never a reading, a count or the goal.
    T.SENSOR_STEPS_REMINDER: (
        "Daily steps",
        "You haven't reached today's step goal yet. Some gentle activity might help.",
        TargetType.SENSORS,
    ),
    T.SENSOR_SLEEP_TIP: (
        "Sleep tips",
        "Here are some general sleep tips you might like.",
        TargetType.SENSORS,
    ),
    T.SENSOR_NOT_SYNCED: (
        "Your band hasn't synced",
        "Open MindCare with your band nearby to sync it.",
        TargetType.SENSORS,
    ),
    T.CHECK_IN_REMINDER: (
        "Daily check-in",
        "You haven't checked in today. How are you feeling?",
        TargetType.CHECK_IN,
    ),
    # Community support (6.8). Never a name, community name or anything written.
    # Payments (6.11). Never an amount or a name.
    T.PAYMENT_RECEIVED: (
        "Payment received",
        "A session payment was received.",
        TargetType.SESSION,
    ),
    T.PAYMENT_REFUNDED: (
        "Payment refunded",
        "A session payment was refunded.",
        TargetType.SESSION,
    ),
    T.PAYMENT_PROOF_RECEIVED: (
        "Payment proof to check",
        "A patient uploaded a payment screenshot for confirmation.",
        TargetType.PAYMENT,
    ),
    T.PAYMENT_REJECTED: (
        "Payment not confirmed",
        "Your payment couldn't be confirmed. Open it to see why and upload again.",
        TargetType.PAYMENT,
    ),
    T.LEVEL_UP: (
        "New level reached",
        "You reached a new level. Open your progress to see it.",
        "",
    ),
    T.BADGE_EARNED: (
        "Badge earned",
        "You earned a new badge. Open your progress to see it.",
        "",
    ),
    # AI chat (6.7). No message text, ever: the chat stays private to the patient.
    T.CHAT_CRISIS: (
        "Chat safety alert",
        "One of your patients may be in crisis, based on their chat with the "
        "assistant. Their messages stay private. Please check in with them.",
        TargetType.CARE_RELATIONSHIP,
    ),
    T.CHAT_CRISIS_ADMIN: (
        "Chat safety flag",
        "The chat assistant flagged a possible crisis. Open the flag to follow up.",
        TargetType.CHAT_SAFETY_FLAG,
    ),
    T.COMMUNITY_APPLICATION_SUBMITTED: (
        "New community creator application",
        "A member applied to create communities.",
        TargetType.COMMUNITY_APPLICATION,
    ),
    T.COMMUNITY_APPLICATION_APPROVED: (
        "You can create communities",
        "Your community creator application was approved.",
        TargetType.COMMUNITY_APPLICATION,
    ),
    T.COMMUNITY_APPLICATION_REJECTED: (
        "Creator application not approved",
        "Your community creator application wasn't approved. Open it for details.",
        TargetType.COMMUNITY_APPLICATION,
    ),
    T.COMMUNITY_APPROVAL_REVOKED: (
        "Creator approval removed",
        "You can no longer create communities. Open your application for details.",
        TargetType.COMMUNITY_APPLICATION,
    ),
    T.COMMUNITY_COMMENT: (
        "New comment",
        "Someone commented on your community post.",
        TargetType.COMMUNITY_POST,
    ),
    T.COMMUNITY_ACTIVITY_CANCELLED: (
        "Activity cancelled",
        "A community activity you signed up for was cancelled.",
        TargetType.COMMUNITY_ACTIVITY,
    ),
}

ALLOWED_PLACEHOLDERS = {"when"}


def render(type, *, when=""):
    """Return (title, body, target_type) for a type. `when` is required exactly
    when the body uses it."""
    title, body, target_type = TEMPLATES[type]
    needs_when = "{when}" in body
    if needs_when and not when:
        raise ValueError(f"Notification {type!r} needs `when`.")
    if not needs_when and when:
        raise ValueError(f"Notification {type!r} takes no `when`.")
    return title, body.format(when=when) if needs_when else body, target_type
