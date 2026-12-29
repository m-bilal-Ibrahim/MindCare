"""Read-path query logic for emergency (6.12 SOS).

What a patient sees when they press SOS (docs/decisions.md, 2026-10-28):
helplines for their country (plus ones that work anywhere), hospitals near
them, their current psychologist, and approved NGOs whose coverage matches.
Every list may be empty; the fixed emergency message never is.

Where the patient is (2026-12-29): the SOS coordinates if sent, mapped to the
nearest known city in our own reference data (nothing is sent to a geocoder),
otherwise the profile city / province / country.
"""

from datetime import timedelta
from math import asin, cos, radians, sin, sqrt

from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import ApprovalStatus
from apps.emergency.models import EmergencyContact, Helpline, Hospital, SOSEvent
from apps.ngo.models import NGOServiceArea
from apps.reference.models import City, Country
from apps.relationships.models import CareRelationship, RelationshipStatus
from apps.relationships.selectors import get_active_relationship

EMERGENCY_MESSAGE = (
    "If you are in immediate danger, call your local emergency number now."
)
PSYCHOLOGIST_RECENT_DAYS = 30
HOME_COUNTRY = "PK"
# Further than this from every known city, the coordinates are not used.
NEAREST_CITY_KM = 200
NEARBY_HOSPITAL_KM = 100
MAX_NEARBY_HOSPITALS = 10


def _distance_km(latitude, longitude, other_latitude, other_longitude):
    """Haversine distance."""
    lat1, lat2 = radians(latitude), radians(other_latitude)
    half_lat = (lat2 - lat1) / 2
    half_lng = radians(other_longitude - longitude) / 2
    a = sin(half_lat) ** 2 + cos(lat1) * cos(lat2) * sin(half_lng) ** 2
    return 2 * 6371 * asin(min(1.0, sqrt(a)))


def nearest_city(*, latitude, longitude):
    """The closest city we have coordinates for, or None if none is near."""
    cities = City.objects.filter(
        latitude__isnull=False, longitude__isnull=False
    ).select_related("country", "province")
    best = min(
        (
            (_distance_km(latitude, longitude, c.latitude, c.longitude), c.pk, c)
            for c in cities
        ),
        default=None,
    )
    if best is None or best[0] > NEAREST_CITY_KM:
        return None
    return best[2]


def helplines_for(*, country):
    """The country's helplines plus those that work anywhere. With no country,
    or none listed for it, the home country's nationwide ones."""
    qs = Helpline.objects.filter(is_active=True).select_related("country")
    if country is None or not qs.filter(country=country).exists():
        return qs.filter(Q(country__code=HOME_COUNTRY) | Q(country__isnull=True))
    return qs.filter(Q(country=country) | Q(country__isnull=True))


def hospitals_for(*, city, province=None, latitude=None, longitude=None):
    """With coordinates, the nearest hospitals first (then any in the city that
    have no coordinates). Otherwise the city's, or failing that the province's."""
    qs = Hospital.objects.filter(is_active=True).select_related("city")
    if latitude is not None and longitude is not None:
        nearby = sorted(
            (
                (_distance_km(latitude, longitude, h.latitude, h.longitude), h.pk, h)
                for h in qs.filter(latitude__isnull=False, longitude__isnull=False)
            ),
        )
        nearby = [h for km, _, h in nearby if km <= NEARBY_HOSPITAL_KM]
        if nearby:
            unplaced = qs.filter(city=city, latitude__isnull=True) if city else []
            return [*nearby[:MAX_NEARBY_HOSPITALS], *unplaced]
    if city is not None:
        in_city = list(qs.filter(city=city))
        if in_city:
            return in_city
    if province is not None:
        return list(qs.filter(city__province=province))
    return []


def _match(area):
    if area.city_id:
        return "city"
    return "province" if area.province_id else "nationwide"


def ngos_for(*, country, city, province=None):
    """Approved, active NGOs whose coverage matches: the city first, then the
    province, then nationwide. One row per NGO: its most specific area, with
    `match` saying which kind it is."""
    covers = Q(city__isnull=True, province__isnull=True)
    if city is not None:
        covers |= Q(city=city)
    if province is not None:
        covers |= Q(province=province)
    areas = (
        NGOServiceArea.objects.filter(covers, country=country)
        .filter(
            ngo__user__is_active=True,
            ngo__user__approval_status=ApprovalStatus.APPROVED,
        )
        .select_related("ngo", "country", "city", "province")
        .order_by("ngo__organization_name", "ngo_id")
    )
    order = {"city": 0, "province": 1, "nationwide": 2}
    best = {}
    for area in areas:
        area.match = _match(area)
        current = best.get(area.ngo_id)
        if current is None or order[area.match] < order[current.match]:
            best[area.ngo_id] = area
    return sorted(best.values(), key=lambda a: order[a.match])


def _location(patient_profile, latitude, longitude):
    """(country, province, city) the patient is in, as far as we know it."""
    city = None
    if latitude is not None and longitude is not None:
        city = nearest_city(latitude=latitude, longitude=longitude)
    city = city or patient_profile.city
    if city is not None:
        return city.country, city.province, city
    country = patient_profile.country
    return country or Country.objects.get(code=HOME_COUNTRY), None, None


def emergency_resources(*, patient_profile, latitude=None, longitude=None):
    """Everything the SOS screen shows. Never raises for missing data."""
    if latitude is not None and longitude is not None:
        latitude, longitude = float(latitude), float(longitude)
    country, province, city = _location(patient_profile, latitude, longitude)
    relationship = get_active_relationship(patient=patient_profile)
    return {
        "message": EMERGENCY_MESSAGE,
        "helplines": list(helplines_for(country=country)),
        "hospitals": hospitals_for(
            city=city, province=province, latitude=latitude, longitude=longitude
        ),
        "ngos": ngos_for(country=country, city=city, province=province),
        "psychologist": relationship.psychologist if relationship else None,
    }


def contacts_for(*, patient_profile):
    return EmergencyContact.objects.filter(patient=patient_profile)


def events_for_patient(*, patient_profile):
    return SOSEvent.objects.filter(patient=patient_profile)


def events_for_admin(*, status=None):
    """Open alerts oldest first (the longest-waiting is handled first);
    otherwise newest first."""
    qs = SOSEvent.objects.select_related(
        "patient__user", "patient__city", "patient__country", "city", "country"
    )
    if status:
        qs = qs.filter(status=status)
    if status == "open":
        return qs.order_by("created_at", "id")
    return qs.order_by("-created_at", "-id")


def open_sos_count():
    """How many alerts are still open: the same rule as the admin queue's
    `status=open` filter, so the Overview bell and the queue always agree."""
    return events_for_admin(status="open").count()


def events_for_psychologist(*, psychologist_user, now=None):
    """SOS alerts from the psychologist's CURRENT patients in the last 30 days.
    Object-level: only patients with an accepted relationship with this
    psychologist; access ends when care ends."""
    now = now or timezone.now()
    current = CareRelationship.objects.filter(
        psychologist__user=psychologist_user,
        psychologist__user__is_active=True,
        psychologist__user__approval_status=ApprovalStatus.APPROVED,
        status=RelationshipStatus.ACCEPTED,
    )
    relationship_by_patient = dict(current.values_list("patient_id", "id"))
    events = (
        SOSEvent.objects.filter(
            patient_id__in=relationship_by_patient,
            created_at__gte=now - timedelta(days=PSYCHOLOGIST_RECENT_DAYS),
        )
        .select_related("patient__user")
        .order_by("-created_at", "-id")
    )
    return events, relationship_by_patient


def admin_helplines(*, is_active=None, country=None, search=""):
    qs = Helpline.objects.select_related("country")
    if is_active is not None:
        qs = qs.filter(is_active=is_active)
    if country:
        qs = qs.filter(country__code=country)
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(number__icontains=search))
    return qs


def admin_hospitals(*, is_active=None, country=None, city=None, search=""):
    qs = Hospital.objects.select_related("city__country")
    if is_active is not None:
        qs = qs.filter(is_active=is_active)
    if country:
        qs = qs.filter(city__country__code=country)
    if city:
        qs = qs.filter(city_id=city)
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(city__name__icontains=search))
    return qs
