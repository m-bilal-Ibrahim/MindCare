"""Database models for the psychologists app.

Credential fields are sent at registration and LOCKED afterwards: they are what
an admin reviews for approval (docs/decisions.md, 2026-09-26). Corrections go
through Django admin until Phase 2.5's re-review flow.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.choices import Gender
from core.encryption import EncryptedSingleLineField
from core.fields import FreeTextField, IdentifierField, OrganisationNameField
from core.models import ValidatedModelMixin
from core.validators import validate_iana_timezone, whole_number_message

CREDENTIAL_FIELDS = (
    "ahpc_registration_number",
    "license_number",
    "license_issuing_country",
    "license_issuing_authority",
    "qualifications",
)

MIN_YEARS_OF_EXPERIENCE = 0
MAX_YEARS_OF_EXPERIENCE = 60
YEARS_OF_EXPERIENCE_MESSAGE = whole_number_message(
    "Years of experience", MIN_YEARS_OF_EXPERIENCE, MAX_YEARS_OF_EXPERIENCE
)


class NotAcceptingReason(models.TextChoices):
    FULLY_BOOKED = "fully_booked", "Fully booked"
    AWAY = "away", "Away / on leave"
    OTHER = "other", "Other"


class VerificationMethod(models.TextChoices):
    MANUAL_ADMIN = "manual_admin", "Checked by an admin on the AHPC portal"
    API = "api", "Checked through an AHPC API"  # none exists yet


class PsychologistProfile(ValidatedModelMixin, models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="psychologist_profile",
    )
    # Admin-only; stored normalized (stripped, upper-cased).
    license_number = IdentifierField(max_length=64, label="License number")
    license_issuing_country = models.ForeignKey(
        "reference.Country", on_delete=models.PROTECT, related_name="+"
    )
    license_issuing_authority = OrganisationNameField(
        max_length=200, label="Issuing authority"
    )
    qualifications = FreeTextField(
        label="Qualifications", min_length=10, rule_max_length=1000
    )
    specializations = models.ManyToManyField(
        "reference.Specialization", related_name="+"
    )
    years_of_experience = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(
                MIN_YEARS_OF_EXPERIENCE, message=YEARS_OF_EXPERIENCE_MESSAGE
            ),
            MaxValueValidator(
                MAX_YEARS_OF_EXPERIENCE, message=YEARS_OF_EXPERIENCE_MESSAGE
            ),
        ]
    )
    languages = models.ManyToManyField("reference.Language", related_name="+")
    country = models.ForeignKey(
        "reference.Country", on_delete=models.PROTECT, related_name="+"
    )
    city = models.ForeignKey(
        "reference.City", on_delete=models.PROTECT, related_name="+"
    )
    timezone = models.CharField(max_length=64, validators=[validate_iana_timezone])
    gender = models.CharField(
        max_length=20, choices=Gender.choices, null=True, blank=True
    )
    bio = FreeTextField(
        label="Bio", min_length=30, rule_max_length=2000, blank=True, default=""
    )
    # Set by the psychologist (Phase 3); never changes on its own. Patients see
    # only on/off; the reason stays on the psychologist's availability endpoint.
    # Private storage key of the profile photo ("" = none); shown to patients in
    # the directory (6.1, docs/decisions.md 2026-10-11).
    photo_key = models.CharField(max_length=255, blank=True, default="")
    is_accepting_patients = models.BooleanField(default=True)
    not_accepting_reason = models.CharField(
        max_length=20, choices=NotAcceptingReason.choices, null=True, blank=True
    )
    # Opt-in: anyone with the link may see name, photo, bio, specialisations,
    # fee and languages, and patients may send an enquiry. Off by default.
    is_profile_public = models.BooleanField(default=False)
    # AHPC (Allied Health Professionals Council) registration. Admin and owner
    # only; "" on accounts from before 2026-12-28 ("AHPC number missing").
    ahpc_registration_number = IdentifierField(
        max_length=64, label="AHPC registration number", blank=True, default=""
    )
    # The verification record (apps/psychologists/verification.py). Blank until
    # someone has actually checked the registration.
    verification_method = models.CharField(
        max_length=20, choices=VerificationMethod.choices, blank=True, default=""
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    registration_expiry_date = models.DateField(null=True, blank=True)
    # The reason code of a rejection ("" otherwise).
    verification_failure_reason = models.CharField(
        max_length=40, blank=True, default=""
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["license_issuing_country", "license_number"],
                name="psychologists_unique_license_per_country",
            ),
            # Duplicates may be registered (an admin reviews them), but only one
            # profile can ever be verified with a given AHPC number.
            models.UniqueConstraint(
                fields=["ahpc_registration_number"],
                condition=models.Q(verified_at__isnull=False),
                name="psychologists_unique_verified_ahpc_number",
            ),
        ]

    def __str__(self):
        return f"Psychologist profile #{self.pk}"


class PsychologistCnic(ValidatedModelMixin, models.Model):
    """The CNIC / NICOP sent at registration, kept only until the approval
    decision, then deleted. In its own table so that loading a profile never
    decrypts it: the audited admin reveal is the only read."""

    profile = models.OneToOneField(
        PsychologistProfile, on_delete=models.CASCADE, related_name="cnic_record"
    )
    number = EncryptedSingleLineField(kind="cnic", label="CNIC / NICOP number")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"CNIC of psychologist profile #{self.profile_id}"


class DocumentKind(models.TextChoices):
    LICENSE = "license", "License"
    DEGREE = "degree", "Degree certificate"
    OTHER = "other", "Other credential"


class CredentialDocument(models.Model):
    """A credential file uploaded at registration for admin verification (6.2).

    The file lives in private storage (integrations/storage_client); only its key
    is stored. Never shown to patients. Admins open it through an audited,
    short-lived signed URL (6.3). The uploaded filename is not kept: it isn't
    needed, and it can contain personal details.
    """

    profile = models.ForeignKey(
        PsychologistProfile, on_delete=models.CASCADE, related_name="documents"
    )
    kind = models.CharField(max_length=20, choices=DocumentKind.choices)
    storage_key = models.CharField(max_length=255, unique=True)
    file_type = models.CharField(max_length=10)  # detected from content: pdf/jpg/png
    size = models.PositiveIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at", "id"]

    def __str__(self):
        return f"{self.get_kind_display()} #{self.pk}"
