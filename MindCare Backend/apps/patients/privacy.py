"""A patient's data export, and account deletion by anonymising
(docs/decisions.md, 2026-10-06 "anonymise, never delete" and 2026-12-27)."""

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import PasswordResetCode, SignupEmailCode
from apps.accounts.services import sign_out_everywhere
from apps.appointments.models import Session
from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.chat.models import ChatMessage, ChatSettings
from apps.chat.models import Conversation as ChatConversation
from apps.clinical_notes.models import ProgressSummary
from apps.communities.models import (
    Comment,
    CreatorApplication,
    Membership,
    MembershipStatus,
    Post,
    RemovedBy,
)
from apps.emergency.models import EmergencyContact, SOSEvent
from apps.journals.models import JournalEntry, JournalShare, MoodCheckIn
from apps.messaging.models import Enquiry, EnquiryMessage, Message
from apps.notifications.models import Notification, ReminderPreference, SentReminder
from apps.patients.models import (
    AccountDeletionRequest,
    DeletionStatus,
    MentalHealthHistory,
    PatientProfile,
)
from apps.payments.models import Payment
from apps.recommendations.models import CarePlan, TaskCompletion, TrainingConsent
from apps.recommendations.services import set_training_consent
from apps.relationships.services import end_for_unavailable_account
from apps.wellness.models import WellnessFavourite
from core.exceptions import DomainValidationError
from integrations.storage_client.client import delete_file

ALREADY_ASKED = "You've already asked us to delete your account."
NOT_OPEN = "This request has already been dealt with."
DELETED_NAME = "Deleted user"


class NotFound(Exception):
    pass


def _audit(actor, action, resource, resource_id, patient_user_id, ip):
    record_access(
        actor=actor,
        action=action,
        resource_type=resource,
        resource_id=resource_id,
        patient_user_id=patient_user_id,
        ip=ip,
    )


# --- export -------------------------------------------------------------------


def _rows(queryset, *fields):
    return [{field: getattr(row, field) for field in fields} for row in queryset]


@transaction.atomic
def export_data(*, user, ip=None):
    """Everything the patient can already see about themselves. Never a
    psychologist's therapy notes or AI drafts."""
    profile = user.patient_profile
    history = MentalHealthHistory.objects.filter(profile=profile)
    data = {
        "exported_at": timezone.now(),
        "account": {
            "email": user.email,
            "full_name": user.full_name,
            "created_at": user.created_at,
        },
        "profile": {
            "pseudonym": profile.pseudonym,
            "is_profile_public": profile.is_profile_public,
            "date_of_birth": profile.date_of_birth,
            "gender": profile.gender,
            "phone_number": profile.phone_number,
            "country": profile.country and profile.country.name,
            "city": profile.city and profile.city.name,
            "timezone": profile.timezone,
        },
        "mental_health_history": _rows(
            history,
            "concerns",
            "previous_diagnosis",
            "current_medication",
            "previous_therapy",
            "notes",
        ),
        "emergency_contacts": _rows(
            EmergencyContact.objects.filter(patient=profile),
            "name",
            "relationship",
            "email",
            "phone",
        ),
        "sos_events": _rows(
            SOSEvent.objects.filter(patient=profile), "status", "created_at"
        ),
        "mood_check_ins": _rows(
            MoodCheckIn.objects.filter(patient=profile),
            "local_date",
            "mood",
            "tags",
            "note",
        ),
        "journal_entries": _rows(
            JournalEntry.objects.filter(patient=profile),
            "local_date",
            "title",
            "body",
            "tag_list",
            "mood_value",
        ),
        "journal_shares": _rows(
            JournalShare.objects.filter(entry__patient=profile),
            "entry_id",
            "shared_at",
            "revoked_at",
        ),
        "ai_chat": _rows(
            ChatMessage.objects.filter(conversation__patient=profile).order_by("id"),
            "conversation_id",
            "role",
            "text",
            "created_at",
        ),
        "messages": [
            {
                "conversation_id": m.conversation_id,
                "from_me": m.sender_id == user.pk,
                "text": None if m.deleted_at else m.body,
                "sent_at": m.created_at,
            }
            for m in Message.objects.filter(conversation__patient=profile).order_by(
                "id"
            )
        ],
        "enquiries": [
            {
                "enquiry_id": m.enquiry_id,
                "from_me": m.sender_id == user.pk,
                "text": m.body,
                "sent_at": m.created_at,
            }
            for m in EnquiryMessage.objects.filter(enquiry__patient=profile)
        ],
        "sessions": _rows(
            Session.objects.filter(patient=profile),
            "status",
            "starts_at",
            "duration_minutes",
            "fee_pkr",
            "cancel_note",
        ),
        "payments": _rows(
            Payment.objects.filter(patient=profile),
            "amount_pkr",
            "status",
            "method",
            "invoice_number",
            "created_at",
        ),
        "care_plans": [
            {
                "created_at": plan.created_at,
                "goals": [
                    {
                        "goal": goal.description,
                        "category": goal.category,
                        "status": goal.status,
                        "tasks": [
                            {
                                "task": task.instructions,
                                "done": _rows(
                                    task.completions.all(), "local_date", "note"
                                ),
                            }
                            for task in goal.tasks.all()
                        ],
                    }
                    for goal in plan.goals.all()
                ],
            }
            for plan in CarePlan.objects.filter(patient=profile).prefetch_related(
                "goals__tasks__completions"
            )
        ],
        "progress_summaries": _rows(
            ProgressSummary.objects.filter(patient=profile), "text", "updated_at"
        ),
        "community_creator_applications": _rows(
            CreatorApplication.objects.filter(patient=profile),
            "story",
            "motivation",
            "status",
            "created_at",
        ),
        "community_posts": _rows(
            Post.objects.filter(author__patient=profile, deleted_at__isnull=True),
            "body",
            "created_at",
        ),
        "community_comments": _rows(
            Comment.objects.filter(author__patient=profile, deleted_at__isnull=True),
            "body",
            "created_at",
        ),
    }
    _audit(user, AuditAction.DOWNLOAD, AuditResource.ACCOUNT_DATA, user.pk, user.pk, ip)
    return data


# --- deletion requests --------------------------------------------------------


def open_request(*, profile):
    return AccountDeletionRequest.objects.filter(
        patient=profile, status=DeletionStatus.OPEN
    ).first()


@transaction.atomic
def request_deletion(*, user, ip=None):
    profile = PatientProfile.objects.select_for_update().get(user=user)
    if open_request(profile=profile):
        raise DomainValidationError({"non_field_errors": [ALREADY_ASKED]})
    row = AccountDeletionRequest.objects.create(patient=profile)
    _audit(
        user, AuditAction.CREATE, AuditResource.ACCOUNT_DELETION, row.pk, user.pk, ip
    )
    return row


@transaction.atomic
def withdraw_request(*, user, ip=None):
    row = open_request(profile=user.patient_profile)
    if row is None:
        raise NotFound()
    row.status = DeletionStatus.WITHDRAWN
    row.save(update_fields=["status"])
    _audit(
        user, AuditAction.DELETE, AuditResource.ACCOUNT_DELETION, row.pk, user.pk, ip
    )


def requests_for_admin(*, status):
    return (
        AccountDeletionRequest.objects.filter(status=status)
        .select_related("patient__user")
        .order_by("created_at", "id")
    )


def _close(admin, request_id, status, ip):
    row = (
        AccountDeletionRequest.objects.select_for_update(of=("self",))
        .select_related("patient__user")
        .filter(pk=request_id)
        .first()
    )
    if row is None:
        raise NotFound()
    if row.status != DeletionStatus.OPEN:
        raise DomainValidationError({"non_field_errors": [NOT_OPEN]})
    row.status = status
    row.handled_by = admin
    row.handled_at = timezone.now()
    row.save(update_fields=["status", "handled_by", "handled_at"])
    _audit(
        admin,
        AuditAction.UPDATE,
        AuditResource.ACCOUNT_DELETION,
        row.pk,
        row.patient.user_id,
        ip,
    )
    return row


@transaction.atomic
def decline_request(*, admin, request_id, ip=None):
    return _close(admin, request_id, DeletionStatus.DECLINED, ip)


@transaction.atomic
def complete_request(*, admin, request_id, ip=None):
    """Anonymise the account. Cannot be undone."""
    row = _close(admin, request_id, DeletionStatus.COMPLETED, ip)
    _anonymise(row.patient)
    return row


def _anonymise(profile):
    """Identity and the patient's private content go; the care record (sessions,
    payments, therapy notes, care plans, the messages with psychologists, SOS
    events, reports) stays, tied to a pseudonym."""
    user = profile.user
    old_email, photo = user.email, profile.photo_key
    now = timezone.now()

    end_for_unavailable_account(user=user)  # cancels and refunds future sessions

    # Private to the patient: removed.
    MentalHealthHistory.objects.filter(profile=profile).delete()
    EmergencyContact.objects.filter(patient=profile).delete()
    JournalEntry.objects.filter(patient=profile).delete()
    ChatConversation.objects.filter(patient=profile).delete()
    Enquiry.objects.filter(patient=profile).delete()
    ChatSettings.objects.filter(patient=profile).delete()
    WellnessFavourite.objects.filter(patient=profile).delete()
    Notification.objects.filter(recipient=user).delete()
    ReminderPreference.objects.filter(user=user).delete()
    SentReminder.objects.filter(user=user).delete()
    PasswordResetCode.objects.filter(user=user).delete()
    SignupEmailCode.objects.filter(email=old_email).delete()

    # Kept rows: free text the patient typed, and location, blanked.
    MoodCheckIn.objects.filter(patient=profile).update(note="")
    TaskCompletion.objects.filter(task__goal__plan__patient=profile).update(note="")
    Session.objects.filter(patient=profile).update(cancel_note="")
    SOSEvent.objects.filter(patient=profile).update(coordinates=None)
    CreatorApplication.objects.filter(patient=profile).update(story="", motivation="")
    if TrainingConsent.objects.filter(patient=profile, granted=True).exists():
        set_training_consent(patient_profile=profile, granted=False)
    # Community posts and comments: deleted as if by the author, erased by the
    # maintenance job after its usual 30 days.
    for model in (Post, Comment):
        model.objects.filter(author__patient=profile, deleted_at__isnull=True).update(
            deleted_at=now, removed_by=RemovedBy.AUTHOR
        )
    for membership in Membership.objects.filter(patient=profile):
        membership.status = MembershipStatus.LEFT
        membership.nickname = f"Deleted{membership.pk}"
        membership.save(update_fields=["status", "nickname"])

    profile.is_profile_public = False
    profile.date_of_birth = None
    profile.gender = None
    profile.phone_number = None
    profile.country = profile.city = profile.preferred_language = None
    profile.photo_key = ""
    profile.save()

    user.full_name = DELETED_NAME
    user.email = f"deleted-{user.pk}@deleted.invalid"
    user.is_active = False
    user.deactivated_at = now
    user.set_unusable_password()
    user.save()
    sign_out_everywhere(user=user)
    if photo:
        transaction.on_commit(lambda: delete_file(photo))
