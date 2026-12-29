"""Database models for the ngo app.

NGOProfile is pulled forward into Phase 2 because it's created at registration;
the rest of NGO onboarding stays in Phase 12. Credential fields are locked after
registration (docs/decisions.md, 2026-09-26). Service areas are what Phase 13
will match on; they are deliberately separate from the headquarters location.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from core.fields import (
    FreeTextField,
    HttpsUrlField,
    IdentifierField,
    OrganisationNameField,
    PakistaniPhoneField,
    PhoneField,
)
from core.models import ValidatedModelMixin
from core.validators import validate_iana_timezone

CREDENTIAL_FIELDS = (
    "organization_name",
    "registration_number",
    "registration_country",
    "registering_authority",
)


class NGOProfile(ValidatedModelMixin, models.Model):
    # The account holder is the NGO's representative, not the organisation.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ngo_profile"
    )
    organization_name = OrganisationNameField(max_length=200, label="Organisation name")
    # Admin-only; stored normalized (stripped, upper-cased).
    registration_number = IdentifierField(max_length=64, label="Registration number")
    registration_country = models.ForeignKey(
        "reference.Country", on_delete=models.PROTECT, related_name="+"
    )
    registering_authority = OrganisationNameField(
        max_length=200, label="Registering authority"
    )
    country = models.ForeignKey(
        "reference.Country", on_delete=models.PROTECT, related_name="+"
    )
    city = models.ForeignKey(
        "reference.City", on_delete=models.PROTECT, related_name="+"
    )
    timezone = models.CharField(max_length=64, validators=[validate_iana_timezone])
    # Admin-only for now; Phase 13 decides who else sees them.
    official_phone = PhoneField(max_length=20)
    # The one number patients see (the SOS call badge). Blank only for NGOs that
    # registered before it existed; an admin fills those in.
    contact_phone = PakistaniPhoneField(
        max_length=20,
        blank=True,
        default="",
        db_default="",
        verbose_name="Contact phone",
    )
    official_email = models.EmailField()
    website = HttpsUrlField(max_length=200, label="Website", blank=True, default="")
    description = FreeTextField(
        label="Description",
        min_length=30,
        rule_max_length=2000,
        blank=True,
        default="",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "NGO profile"
        constraints = [
            models.UniqueConstraint(
                fields=["registration_country", "registration_number"],
                name="ngo_unique_registration_per_country",
            )
        ]

    def __str__(self):
        return self.organization_name


class NGOServiceArea(models.Model):
    """One part of an NGO's coverage: a city, a province, or (both NULL) the
    whole country."""

    ngo = models.ForeignKey(
        NGOProfile, on_delete=models.CASCADE, related_name="service_areas"
    )
    country = models.ForeignKey(
        "reference.Country", on_delete=models.PROTECT, related_name="+"
    )
    city = models.ForeignKey(
        "reference.City",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    province = models.ForeignKey(
        "reference.Province",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(city__isnull=True) | Q(province__isnull=True),
                name="ngo_service_area_city_or_province",
            ),
            models.UniqueConstraint(
                fields=["ngo", "country"],
                condition=Q(city__isnull=True, province__isnull=True),
                name="ngo_service_area_unique_nationwide",
            ),
            models.UniqueConstraint(
                fields=["ngo", "province"],
                condition=Q(province__isnull=False),
                name="ngo_service_area_unique_province",
            ),
            models.UniqueConstraint(
                fields=["ngo", "country", "city"],
                condition=Q(city__isnull=False),
                name="ngo_service_area_unique_city",
            ),
        ]

    def __str__(self):
        return f"{self.city or self.province or 'All of'} {self.country}"
