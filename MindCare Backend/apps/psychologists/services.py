"""Write-path business logic for psychologists.

Views call into these functions instead of touching the ORM or enforcing
business rules themselves. Anything that mutates state belongs here.
"""

from django.db import IntegrityError, transaction

from apps.accounts.models import Role
from apps.psychologists.models import (
    CREDENTIAL_FIELDS,
    CredentialDocument,
    MAX_YEARS_OF_EXPERIENCE,
    MIN_YEARS_OF_EXPERIENCE,
    YEARS_OF_EXPERIENCE_MESSAGE,
    PsychologistCnic,
    PsychologistProfile,
)
from apps.psychologists import verification
from apps.reference.services import (
    ensure_active_choices,
    resolve_city,
    resolve_location_fields,
)
from core.choices import Gender
from core.files import JPEG, PDF, PNG
from core.exceptions import DomainValidationError
from integrations.storage_client import client as storage
from core.validators import (
    format_cnic,
    normalize_display_text,
    normalize_identifier,
    run_validator,
    validate_iana_timezone,
)

EDITABLE_FIELDS = {
    "specializations",
    "years_of_experience",
    "languages",
    "country",
    "city",
    "timezone",
    "gender",
    "bio",
    "is_profile_public",
}


class DuplicateLicenseError(DomainValidationError):
    def __init__(self):
        # Deliberately generic: never confirm who holds the license.
        super().__init__({"license_number": ["This license is already registered."]})


class CredentialFieldLockedError(DomainValidationError):
    default_code = "credential_field_locked"

    def __init__(self, fields):
        super().__init__(
            {
                field: [
                    "This credential can't be changed after registration. Contact support to correct it."
                ]
                for field in fields
            }
        )


def _normalize_credential(field, value):
    if field in ("license_number", "ahpc_registration_number"):
        return normalize_identifier(value)
    if field == "license_issuing_authority":
        return normalize_display_text(value)
    if field == "qualifications":
        return value.strip()
    return value  # license_issuing_country: a Country instance


def _validate_gender(gender):
    if gender is not None and gender not in Gender.values:
        raise DomainValidationError({"gender": ["Choose a valid option."]})


def _validate_years_of_experience(years_of_experience):
    if (
        isinstance(years_of_experience, bool)
        or not isinstance(years_of_experience, int)
        or not (
            MIN_YEARS_OF_EXPERIENCE <= years_of_experience <= MAX_YEARS_OF_EXPERIENCE
        )
    ):
        raise DomainValidationError(
            {"years_of_experience": [YEARS_OF_EXPERIENCE_MESSAGE]}
        )


def create_psychologist_profile(
    *,
    user,
    license_number,
    license_issuing_country,
    license_issuing_authority,
    qualifications,
    specializations,
    years_of_experience,
    languages,
    country,
    city,
    timezone,
    gender=None,
    bio="",
    ahpc_registration_number="",
    cnic="",
):
    if user.role != Role.PSYCHOLOGIST:
        raise ValueError(
            "Psychologist profiles can only be created for psychologist users."
        )
    ensure_active_choices(items=specializations, field="specializations")
    ensure_active_choices(items=languages, field="languages")
    run_validator(validate_iana_timezone, timezone, field="timezone")
    _validate_gender(gender)
    _validate_years_of_experience(years_of_experience)

    normalized_license = _normalize_credential("license_number", license_number)
    if PsychologistProfile.objects.filter(
        license_issuing_country=license_issuing_country,
        license_number=normalized_license,
    ).exists():
        raise DuplicateLicenseError()

    try:
        with transaction.atomic():
            profile = PsychologistProfile.objects.create(
                user=user,
                license_number=normalized_license,
                license_issuing_country=license_issuing_country,
                license_issuing_authority=_normalize_credential(
                    "license_issuing_authority", license_issuing_authority
                ),
                qualifications=_normalize_credential("qualifications", qualifications),
                years_of_experience=years_of_experience,
                country=country,
                city=resolve_city(country=country, name=city),
                timezone=timezone,
                gender=gender,
                bio=bio or "",
                # A number someone else already used is accepted here and flagged
                # to the reviewing admin; the applicant isn't told.
                ahpc_registration_number=normalize_identifier(ahpc_registration_number),
            )
            profile.specializations.set(specializations)
            profile.languages.set(languages)
            if cnic:
                PsychologistCnic.objects.create(profile=profile, number=cnic)
    except IntegrityError as exc:
        if PsychologistProfile.objects.filter(
            license_issuing_country=license_issuing_country,
            license_number=normalized_license,
        ).exists():
            raise DuplicateLicenseError() from exc
        raise
    return profile


def update_psychologist_profile(*, profile, **fields):
    changed = [
        field
        for field in CREDENTIAL_FIELDS
        if field in fields
        and _normalize_credential(field, fields[field]) != getattr(profile, field)
    ]
    if changed:
        raise CredentialFieldLockedError(changed)
    for field in CREDENTIAL_FIELDS:
        fields.pop(field, None)

    unknown = sorted(set(fields) - EDITABLE_FIELDS)
    if unknown:
        raise DomainValidationError(
            {name: ["This field can't be updated."] for name in unknown}
        )

    if "gender" in fields:
        _validate_gender(fields["gender"])
    if "years_of_experience" in fields:
        _validate_years_of_experience(fields["years_of_experience"])

    specializations = fields.pop("specializations", None)
    languages = fields.pop("languages", None)
    if specializations is not None:
        ensure_active_choices(items=specializations, field="specializations")
    if languages is not None:
        ensure_active_choices(items=languages, field="languages")
    if fields.get("timezone") is not None:
        run_validator(validate_iana_timezone, fields["timezone"], field="timezone")
    if "bio" in fields and fields["bio"] is None:
        fields["bio"] = ""

    resolve_location_fields(
        current_country=profile.country,
        current_city=profile.city,
        fields=fields,
        city_required=True,
    )

    with transaction.atomic():
        for name, value in fields.items():
            setattr(profile, name, value)
        profile.save()
        if specializations is not None:
            profile.specializations.set(specializations)
        if languages is not None:
            profile.languages.set(languages)
    return profile


# --- Credential documents (6.2) ----------------------------------------------
# Allowed types and size for every credential file (docs/validation-rules.md).
CREDENTIAL_FILE_KINDS = (PDF, JPEG, PNG)
CREDENTIAL_FILE_MAX_MB = 5
MAX_OTHER_DOCUMENTS = 3


def store_credential_documents(*, profile, documents):
    """Store already-validated uploads (core.files.CheckedUpload) for a profile.

    `documents` maps a DocumentKind to a list of CheckedUpload. Runs inside the
    registration transaction; if anything fails, files stored so far are deleted
    before the error propagates, so a failed registration leaves no files behind.
    Returns the stored keys.
    """
    stored = []
    try:
        for kind, uploads in documents.items():
            for checked in uploads:
                key = storage.store_checked(checked, folder=f"credentials/{profile.pk}")
                stored.append(key)
                CredentialDocument.objects.create(
                    profile=profile,
                    kind=kind,
                    storage_key=key,
                    file_type=checked.kind.extension,
                    size=checked.size,
                )
    except Exception:
        for key in stored:
            storage.delete_file(key)
        raise
    return stored


class DocumentNotFound(Exception):
    pass


def open_credential_document(*, admin, document_id, ip=None):
    """A short-lived signed URL for an admin reviewing a credential file (6.3).

    The audit row is written in the same transaction before the URL is made: no
    row, no URL (fail closed; docs/decisions.md, 2026-10-11). Returns
    (document, url, expires_in_seconds).
    """
    from django.conf import settings

    from apps.audit.models import AuditAction, AuditResource
    from apps.audit.services import record_access

    with transaction.atomic():
        document = (
            CredentialDocument.objects.select_related("profile")
            .filter(pk=document_id)
            .first()
        )
        if document is None:
            raise DocumentNotFound()
        record_access(
            actor=admin,
            action=AuditAction.DOWNLOAD,
            resource_type=AuditResource.CREDENTIAL_DOCUMENT,
            resource_id=document.pk,
            ip=ip,
        )
        expires = settings.SIGNED_URL_EXPIRY_SECONDS
        url = storage.signed_url(document.storage_key, expires=expires)
    return document, url, expires


# --- AHPC verification and CNIC (docs/decisions.md, 2026-12-28) --------------


class CnicNotFound(Exception):
    """No psychologist with that id, or their CNIC was never sent or is wiped."""


def record_approval_decision(*, admin, profile, approved, attestation, reason=None):
    """Record what was verified and wipe the CNIC. Call inside the transaction of
    the approval decision, so a refusal undoes the decision too."""
    from django.conf import settings
    from django.utils.timezone import now

    from apps.audit.models import AuditAction, AuditResource
    from apps.audit.services import record_access

    profile.verification_method = ""
    profile.verified_by = None
    profile.verified_at = None
    profile.registration_expiry_date = None
    profile.verification_failure_reason = "" if approved else (reason or "")
    asked = attestation.checked_on_portal or attestation.expiry_date is not None
    if approved and (asked or settings.REQUIRE_AHPC_VERIFICATION):
        result = verification.get_provider().verify(
            profile=profile, attestation=attestation
        )
        profile.verification_method = result.method
        profile.verified_by = admin
        profile.verified_at = now()
        profile.registration_expiry_date = result.expiry_date
    try:
        with transaction.atomic():
            profile.save(
                update_fields=[
                    "verification_method",
                    "verified_by",
                    "verified_at",
                    "registration_expiry_date",
                    "verification_failure_reason",
                    "updated_at",
                ]
            )
    except IntegrityError as exc:  # two approvals of one number at once
        raise DomainValidationError(
            {"ahpc_registration_number": [verification.NUMBER_TAKEN]}
        ) from exc
    PsychologistCnic.objects.filter(profile=profile).delete()
    record_access(
        actor=admin,
        action=AuditAction.UPDATE,
        resource_type=AuditResource.PSYCHOLOGIST_VERIFICATION,
        resource_id=profile.pk,
    )


def reveal_cnic(*, admin, user_id, ip=None):
    """The CNIC of an applicant under review. Audit row first, in the same
    transaction (fail closed)."""
    from apps.audit.models import AuditAction, AuditResource
    from apps.audit.services import record_access

    with transaction.atomic():
        record = PsychologistCnic.objects.filter(profile__user_id=user_id).first()
        if record is None:
            raise CnicNotFound()
        record_access(
            actor=admin,
            action=AuditAction.VIEW,
            resource_type=AuditResource.PSYCHOLOGIST_CNIC,
            resource_id=record.profile_id,
            ip=ip,
        )
        return format_cnic(record.number)


# --- Profile photo (6.1, Q16) -------------------------------------------------


def set_psychologist_photo(*, profile, checked):
    """Replace the photo shown to patients in the directory with an upload
    already checked by core.files.check_photo."""
    with transaction.atomic():
        key = storage.replace_file(
            old_key=profile.photo_key,
            checked=checked,
            folder=f"photos/psychologists/{profile.pk}",
        )
        try:
            profile.photo_key = key
            profile.save(update_fields=["photo_key", "updated_at"])
        except Exception:
            storage.delete_file(key)
            raise
    return profile


def remove_psychologist_photo(*, profile):
    old_key = profile.photo_key
    with transaction.atomic():
        profile.photo_key = ""
        profile.save(update_fields=["photo_key", "updated_at"])
        if old_key:
            transaction.on_commit(lambda: storage.delete_file(old_key))
    return profile
