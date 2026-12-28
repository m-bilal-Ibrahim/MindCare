"""The emails MindCare sends. Each builder returns (subject, text, html).

Plain wording, no tracking, nothing about health. Values that came from users
(names) are HTML-escaped in the HTML part. Builders never log anything: the
bodies of reset emails hold one-time codes.
"""

from django.conf import settings
from django.utils.html import escape

PRODUCT = "MindCare"


def _html(paragraphs):
    body = "".join(f"<p>{p}</p>" for p in paragraphs)
    return (
        '<div style="font-family:Arial,Helvetica,sans-serif;font-size:15px;'
        f'line-height:1.5;color:#1f2933;max-width:560px">{body}</div>'
    )


def _support_line():
    support = getattr(settings, "SUPPORT_EMAIL", "")
    if not support:
        return None
    return f"Questions? Contact us at {support}."


def _finish(subject, lines, html_lines):
    support = _support_line()
    if support:
        lines = [*lines, support]
        html_lines = [*html_lines, escape(support)]
    lines = [*lines, f"— The {PRODUCT} team"]
    html_lines = [*html_lines, f"— The {PRODUCT} team"]
    return subject, "\n\n".join(lines), _html(html_lines)


def password_reset_code(*, full_name, code, minutes):
    greeting = f"Hi {full_name},"
    intro = f"Use this code to reset your {PRODUCT} password:"
    expiry = (
        f"It works for {minutes} minutes and only once. If you didn't ask for "
        "this, ignore this email: your password stays the same."
    )
    return _finish(
        f"Your {PRODUCT} password reset code",
        [greeting, intro, code, expiry],
        [
            escape(greeting),
            intro,
            f'<strong style="font-size:24px;letter-spacing:4px">{code}</strong>',
            expiry,
        ],
    )


def password_changed(*, full_name):
    greeting = f"Hi {full_name},"
    body = (
        f"Your {PRODUCT} password was just changed, and you've been signed out "
        "on your other devices."
    )
    warning = (
        "If this wasn't you, reset your password from the sign-in screen now "
        "and contact us."
    )
    return _finish(
        f"Your {PRODUCT} password was changed",
        [greeting, body, warning],
        [escape(greeting), body, warning],
    )


ROLE_LABELS = {"psychologist": "psychologist", "ngo": "NGO"}


def account_approved(*, full_name, role):
    greeting = f"Hi {full_name},"
    body = (
        f"Good news: your {PRODUCT} {ROLE_LABELS.get(role, '')} account has been "
        "approved. You can sign in now."
    )
    return _finish(
        f"Your {PRODUCT} account is approved",
        [greeting, body],
        [escape(greeting), body],
    )


def account_rejected(*, full_name, role, reason_label):
    greeting = f"Hi {full_name},"
    body = (
        f"We're sorry: your {PRODUCT} {ROLE_LABELS.get(role, '')} application "
        "wasn't approved."
    )
    lines = [greeting, body]
    html_lines = [escape(greeting), body]
    if reason_label:
        reason = f"Reason: {reason_label}."
        lines.append(reason)
        html_lines.append(escape(reason))
    return _finish(f"Your {PRODUCT} application", lines, html_lines)


# --- SOS (6.12). No health details, no location: only that SOS was pressed. ---

EMERGENCY_LINE = (
    "If you think they are in immediate danger, call your local emergency number."
)


def sos_contact_alert(*, contact_name, patient_name, when):
    greeting = f"Hi {contact_name},"
    body = (
        f"{patient_name} pressed the SOS button in {PRODUCT} at {when} and listed "
        "you as an emergency contact. Please try to reach them now."
    )
    return _finish(
        f"{patient_name} needs you: SOS alert from {PRODUCT}",
        [greeting, body, EMERGENCY_LINE],
        [escape(greeting), escape(body), EMERGENCY_LINE],
    )


def sos_contact_safe(*, contact_name, patient_name):
    greeting = f"Hi {contact_name},"
    body = (
        f"{patient_name} has cancelled their SOS alert and says they're safe. "
        "It may still help to check in with them."
    )
    return _finish(
        f"Update: {patient_name} cancelled their SOS alert",
        [greeting, body],
        [escape(greeting), escape(body)],
    )


def sos_psychologist_alert(*, psychologist_name, pseudonym, when):
    greeting = f"Hi {psychologist_name},"
    body = (
        f"Your patient {pseudonym} pressed the SOS button at {when}. Open "
        f"{PRODUCT} to see who it is and check on them."
    )
    return _finish(
        f"SOS alert from one of your patients ({PRODUCT})",
        [greeting, body, EMERGENCY_LINE],
        [escape(greeting), escape(body), EMERGENCY_LINE],
    )


# --- Sessions (Phase 2 module 4). Times only: the psychologist's emails never
# name the patient, and no email carries the video link (it's in the app). ---


def _simple(subject, greeting, body):
    return _finish(subject, [greeting, body], [escape(greeting), escape(body)])


def session_requested(*, psychologist_name, when):
    return _simple(
        f"New session request ({PRODUCT})",
        f"Hi {psychologist_name},",
        f"One of your patients asked for a session on {when}. Open {PRODUCT} to "
        "confirm it or propose another time. It expires if it isn't confirmed "
        "before it starts.",
    )


def session_proposal_accepted(*, psychologist_name, when):
    return _simple(
        f"Session confirmed ({PRODUCT})",
        f"Hi {psychologist_name},",
        f"Your patient accepted the time you proposed: {when}. The session is "
        "confirmed.",
    )


def session_cancelled_by_patient(*, psychologist_name, when):
    return _simple(
        f"Session cancelled ({PRODUCT})",
        f"Hi {psychologist_name},",
        f"One of your patients cancelled the session on {when}. The time is free "
        "again.",
    )


def session_confirmed(*, patient_name, psychologist_name, when):
    return _simple(
        f"Your session is confirmed ({PRODUCT})",
        f"Hi {patient_name},",
        f"{psychologist_name} confirmed your session on {when}. The video link is "
        f"in {PRODUCT}. You can cancel for free up to 24 hours before.",
    )


def session_proposed(*, patient_name, psychologist_name, when):
    return _simple(
        f"A new time for your session ({PRODUCT})",
        f"Hi {patient_name},",
        f"{psychologist_name} proposed {when} for your session. Open {PRODUCT} to "
        "accept it or cancel. It expires if it isn't accepted before it starts.",
    )


def session_reminder_psychologist(*, psychologist_name, when):
    return _simple(
        f"Upcoming session ({PRODUCT})",
        f"Hi {psychologist_name},",
        f"A reminder: you have a session with one of your patients on {when}. "
        f"The details are in {PRODUCT}.",
    )


def session_reminder_patient(*, patient_name, psychologist_name, when):
    return _simple(
        f"Your session is coming up ({PRODUCT})",
        f"Hi {patient_name},",
        f"A reminder: your session with {psychologist_name} is on {when}. The "
        f"video link is in {PRODUCT}. You can turn these emails off in your "
        "settings.",
    )


def care_request_expiring(*, psychologist_name, when):
    return _simple(
        f"A care request expires soon ({PRODUCT})",
        f"Hi {psychologist_name},",
        f"A patient's care request expires on {when}. Open {PRODUCT} to accept "
        "or decline it before then.",
    )


def session_cancelled_by_psychologist(*, patient_name, psychologist_name, when):
    return _simple(
        f"Session cancelled ({PRODUCT})",
        f"Hi {patient_name},",
        f"{psychologist_name} cancelled your session on {when}. You can book "
        f"another time in {PRODUCT}.",
    )


def signup_code(*, code, minutes):
    intro = f"Use this code to finish creating your {PRODUCT} account:"
    expiry = (
        f"It works for {minutes} minutes and only once. If you didn't ask for "
        "this, ignore this email."
    )
    return _finish(
        f"Your {PRODUCT} sign-up code",
        [intro, code, expiry],
        [
            intro,
            f'<strong style="font-size:24px;letter-spacing:4px">{code}</strong>',
            expiry,
        ],
    )


def admin_invite(*, full_name, link, hours):
    greeting = f"Hi {full_name},"
    intro = f"You've been invited to help run {PRODUCT} as an admin."
    action = f"Set your password with this link within {hours} hours:"
    note = "The link works once. If you weren't expecting this, ignore this email."
    safe_link = escape(link)
    return _finish(
        f"Set up your {PRODUCT} admin account",
        [greeting, intro, action, link, note],
        [
            escape(greeting),
            intro,
            action,
            f'<a href="{safe_link}">Set your password</a>',
            note,
        ],
    )


def contact_message(*, name, email, topic, text):
    """To SUPPORT_EMAIL; reply-to is the sender, so no sign-off is added."""
    lines = [f"Topic: {topic}", f"From: {name} <{email}>", text]
    html_lines = [escape(line).replace("\n", "<br>") for line in lines]
    return f"Contact form: {topic}", "\n\n".join(lines), _html(html_lines)
