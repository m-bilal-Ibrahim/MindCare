"""Read-path query logic for psychologists.

Views call into these functions to fetch data. Object-level ownership
filtering (e.g. scoping a psychologist's queries to their own patients)
belongs here, not just in permission classes.
"""

from django.db.models import Count, F

from apps.accounts.models import ApprovalStatus, Role
from apps.psychologists.models import PsychologistCnic, PsychologistProfile


def get_psychologist_profile_for_user(*, user):
    return (
        PsychologistProfile.objects.select_related(
            "user", "country", "city__country", "license_issuing_country"
        )
        .prefetch_related("specializations", "languages")
        .filter(user=user)
        .first()
    )


def ahpc_number_is_duplicate(profile):
    """Another account (any status) has the same AHPC number: shown to the
    reviewing admin."""
    number = profile.ahpc_registration_number
    return bool(number) and (
        PsychologistProfile.objects.filter(ahpc_registration_number=number)
        .exclude(pk=profile.pk)
        .exists()
    )


def duplicated_ahpc_numbers(numbers):
    """Which of these numbers more than one account has: the list form of
    ahpc_number_is_duplicate(), in one query."""
    numbers = [number for number in numbers if number]
    if not numbers:
        return set()
    return set(
        PsychologistProfile.objects.filter(ahpc_registration_number__in=numbers)
        .values("ahpc_registration_number")
        .annotate(total=Count("id"))
        .filter(total__gt=1)
        .order_by()
        .values_list("ahpc_registration_number", flat=True)
    )


def has_cnic(profile):
    """Without loading (and so decrypting) it. Lists prefetch the record with the
    number deferred."""
    if PsychologistProfile.cnic_record.is_cached(profile):
        return hasattr(profile, "cnic_record")
    return PsychologistCnic.objects.filter(profile=profile).exists()


def visible_psychologists():
    """Approved, active psychologists: the only ones patients can see or request."""
    return (
        PsychologistProfile.objects.filter(
            user__role=Role.PSYCHOLOGIST,
            user__is_active=True,
            user__approval_status=ApprovalStatus.APPROVED,
        )
        .select_related(
            "user",
            "country",
            "city__country",
            "license_issuing_country",
            "booking_settings",
        )
        .prefetch_related("specializations", "languages")
    )


def list_directory(
    *,
    specialization=None,
    language=None,
    gender=None,
    country=None,
    city=None,
    accepting=None,
    search=None,
):
    """Patient-facing directory. Filters combine with AND. Accepting first, then
    most recently active (never active last), then name."""
    qs = visible_psychologists()
    if specialization:
        qs = qs.filter(specializations__slug=specialization)
    if language:
        qs = qs.filter(languages__code=language)
    if gender:
        qs = qs.filter(gender=gender)
    if country:
        qs = qs.filter(country__code=country.upper())
    if city:
        qs = qs.filter(city_id=city)
    if accepting is not None:
        qs = qs.filter(is_accepting_patients=accepting)
    if search:
        qs = qs.filter(user__full_name__icontains=search.strip())
    return qs.order_by(
        F("is_accepting_patients").desc(),
        F("user__last_active_at").desc(nulls_last=True),
        "user__full_name",
        "pk",
    )


def get_public_profile(*, profile_id):
    """Approved, active and opted in; everything else is a 404."""
    return visible_psychologists().filter(pk=profile_id, is_profile_public=True).first()


def get_directory_entry(*, profile_id):
    return visible_psychologists().filter(pk=profile_id).first()
