"""How a psychologist's AHPC registration is verified.

AHPC publishes no API, so the only provider is an admin who checks the number on
the AHPC portal and says so (docs/decisions.md, 2026-12-28). An official API
would be a second VerificationProvider returned by get_provider(). A provider
either returns a result for a check that really happened or raises; there is no
stub that answers "verified".
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, timedelta

from django.utils import timezone

from apps.psychologists.models import PsychologistProfile, VerificationMethod
from core.exceptions import DomainValidationError

AHPC_VERIFICATION_URL = "https://accounts.ahpc.org.pk/verification"
MAX_EXPIRY_YEARS = 30

TICK_REQUIRED = "Tick 'Checked on AHPC portal' before approving a psychologist."
NUMBER_MISSING = "This application has no AHPC registration number."
NUMBER_TAKEN = "Another verified psychologist already has this AHPC number."
EXPIRED = (
    f"Choose an expiry date from today up to {MAX_EXPIRY_YEARS} years ahead. "
    "An expired registration can't be approved."
)


@dataclass(frozen=True)
class Attestation:
    """What the approving admin states they did."""

    checked_on_portal: bool = False
    expiry_date: date | None = None


@dataclass(frozen=True)
class VerificationResult:
    method: str
    expiry_date: date | None = None


class VerificationProvider(ABC):
    @abstractmethod
    def verify(self, *, profile, attestation) -> VerificationResult:
        """Return the result of a real check, or raise DomainValidationError."""


class ManualAdminProvider(VerificationProvider):
    def verify(self, *, profile, attestation):
        if not attestation.checked_on_portal:
            raise DomainValidationError({"checked_on_ahpc_portal": [TICK_REQUIRED]})
        number = profile.ahpc_registration_number
        if not number:
            raise DomainValidationError({"ahpc_registration_number": [NUMBER_MISSING]})
        if verified_elsewhere(profile):
            raise DomainValidationError({"ahpc_registration_number": [NUMBER_TAKEN]})
        expiry = attestation.expiry_date
        if expiry is not None:
            today = timezone.localdate()
            latest = today + timedelta(days=365 * MAX_EXPIRY_YEARS)
            if not today <= expiry <= latest:
                raise DomainValidationError({"registration_expiry_date": [EXPIRED]})
        return VerificationResult(
            method=VerificationMethod.MANUAL_ADMIN, expiry_date=expiry
        )


def verified_elsewhere(profile):
    return (
        PsychologistProfile.objects.filter(
            ahpc_registration_number=profile.ahpc_registration_number,
            verified_at__isnull=False,
        )
        .exclude(pk=profile.pk)
        .exists()
    )


def get_provider() -> VerificationProvider:
    return ManualAdminProvider()
