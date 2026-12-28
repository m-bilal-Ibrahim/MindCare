"""Read-path query logic for patients.

Views call into these functions to fetch data. Object-level ownership
filtering (e.g. scoping a psychologist's queries to their own patients)
belongs here, not just in permission classes.
"""

from django.db import transaction

from apps.accounts.models import Role
from apps.patients.models import PatientProfile
from core.audit import log_identity_reveal


def get_patient_profile_for_user(*, user):
    return (
        PatientProfile.objects.select_related(
            "user", "country", "city__country", "preferred_language"
        )
        .filter(user=user)
        .first()
    )


def _is_assigned_psychologist(*, viewer, patient_profile):
    # Phase 3: accepted relationship to a currently approved, active psychologist.
    from apps.relationships.selectors import is_assigned_psychologist

    return is_assigned_psychologist(viewer=viewer, patient_profile=patient_profile)


def list_display_identity(*, patient_profile):
    """What any list shows for a patient (admin lists included): the real name only
    if the profile is public, otherwise the pseudonym. Never reveals, so nothing is
    audited; opening the patient goes through get_patient_display_identity()."""
    return get_patient_display_identity(patient_profile=patient_profile, viewer=None)


def get_patient_display_identity(*, patient_profile, viewer, assigned_ids=None):
    """The ONE place that decides whether a viewer sees a patient's real name or
    pseudonym. Phases 3 and 11 must call this, not reimplement it. Never add
    gender, age or city here: re-identification risk (docs/decisions.md).

    Lists pass `assigned_ids` (relationships.assigned_patient_ids for this
    viewer) so the assigned-psychologist check isn't one query per row."""
    real = {"display_name": patient_profile.user.full_name, "is_real_name": True}
    pseudonymous = {"display_name": patient_profile.pseudonym, "is_real_name": False}

    authenticated = viewer is not None and viewer.is_authenticated
    if authenticated and viewer.pk == patient_profile.user_id:
        return real
    if patient_profile.is_profile_public:
        return real
    if not authenticated:
        return pseudonymous
    if viewer.role == Role.PSYCHOLOGIST:
        if assigned_ids is not None:
            assigned = patient_profile.pk in assigned_ids
        else:
            assigned = _is_assigned_psychologist(
                viewer=viewer, patient_profile=patient_profile
            )
        if assigned:
            return real
    if viewer.role == Role.ADMIN:
        # Fail closed: no audit row, no real name (docs/decisions.md, 2026-10-11).
        from apps.audit.models import AuditAction, AuditResource
        from apps.audit.services import record_access

        with transaction.atomic():
            record_access(
                actor=viewer,
                action=AuditAction.IDENTITY_REVEAL,
                resource_type=AuditResource.PATIENT_IDENTITY,
                resource_id=patient_profile.pk,
                patient_user_id=patient_profile.user_id,
            )
        log_identity_reveal(viewer_id=viewer.pk, patient_id=patient_profile.user_id)
        return real
    return pseudonymous


def can_see_patient_photo(*, patient_profile, viewer):
    """A patient's photo identifies them, so it follows the display-identity rule
    (Q15, docs/decisions.md 2026-10-11): the patient, their current psychologist
    and admins always; anyone else only if the profile is public."""
    if patient_profile.is_profile_public:
        return True
    if viewer is None or not viewer.is_authenticated:
        return False
    if viewer.pk == patient_profile.user_id or viewer.role == Role.ADMIN:
        return True
    return viewer.role == Role.PSYCHOLOGIST and _is_assigned_psychologist(
        viewer=viewer, patient_profile=patient_profile
    )


def patient_photo_url(*, patient_profile, viewer):
    from integrations.storage_client.client import url_or_none

    if not patient_profile.photo_key:
        return None
    if not can_see_patient_photo(patient_profile=patient_profile, viewer=viewer):
        return None
    return url_or_none(patient_profile.photo_key)


def get_mental_health_history(*, patient_profile):
    """The patient's own history (owner reads aren't audited), or None."""
    from apps.patients.models import MentalHealthHistory

    return MentalHealthHistory.objects.filter(profile=patient_profile).first()
