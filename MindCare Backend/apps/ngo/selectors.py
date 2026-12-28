"""Read-path query logic for ngo.

Views call into these functions to fetch data. Object-level ownership
filtering (e.g. scoping a psychologist's queries to their own patients)
belongs here, not just in permission classes.
"""

from django.db.models import Exists, OuterRef, Q

from apps.ngo.models import NGOProfile, NGOServiceArea

HOME_COUNTRY = "PK"


def _home_coverage():
    return NGOServiceArea.objects.filter(ngo=OuterRef("pk"), country__code=HOME_COUNTRY)


def missing_details(profile):
    """What an admin still has to fill in: "contact_phone" and / or "coverage"."""
    missing = [] if profile.contact_phone else ["contact_phone"]
    if not any(a.country.code == HOME_COUNTRY for a in profile.service_areas.all()):
        missing.append("coverage")
    return missing


def admin_ngo_profiles(*, missing=None):
    qs = (
        NGOProfile.objects.select_related(
            "user", "country", "city__country", "registration_country"
        )
        .prefetch_related(
            "service_areas__country",
            "service_areas__city",
            "service_areas__province",
        )
        .order_by("organization_name", "pk")
    )
    if missing is None:
        return qs
    incomplete = Q(contact_phone="") | ~Exists(_home_coverage())
    return qs.filter(incomplete) if missing else qs.exclude(incomplete)


def admin_ngo_profile(*, user_id):
    return admin_ngo_profiles().filter(user_id=user_id).first()


def get_ngo_profile_for_user(*, user):
    return (
        NGOProfile.objects.select_related(
            "user", "country", "city__country", "registration_country"
        )
        .prefetch_related(
            "service_areas__country",
            "service_areas__city",
            "service_areas__province",
        )
        .filter(user=user)
        .first()
    )
