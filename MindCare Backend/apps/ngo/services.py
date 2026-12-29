"""Write-path business logic for ngo.

Views call into these functions instead of touching the ORM or enforcing
business rules themselves. Anything that mutates state belongs here.
"""

from django.core.validators import URLValidator, validate_email
from django.conf import settings
from django.db import IntegrityError, transaction

from apps.accounts.models import Role
from apps.ngo.models import CREDENTIAL_FIELDS, NGOProfile, NGOServiceArea
from apps.reference.models import City, Country, Province
from apps.reference.services import resolve_city, resolve_location_fields
from core.audit import log_admin_event
from core.exceptions import DomainValidationError
from core.validators import (
    E164_VALIDATOR,
    PK_PHONE_MESSAGE,
    PK_PHONE_VALIDATOR,
    normalize_display_text,
    normalize_email_address,
    normalize_identifier,
    normalize_pk_phone,
    run_validator,
    validate_iana_timezone,
)

EDITABLE_FIELDS = {
    "country",
    "city",
    "timezone",
    "official_phone",
    "contact_phone",
    "official_email",
    "website",
    "description",
    "service_areas",
    "coverage",
}

HOME_COUNTRY = "PK"
FIELD_REQUIRED = "This field is required."
COVERAGE_REQUIRED = "Choose nationwide, at least one province or at least one city."
COVERAGE_OR_AREAS = "Send either coverage or service_areas, not both."

# Model max_length values; validated here because save() doesn't run full_clean().
MAX_LENGTHS = {
    name: NGOProfile._meta.get_field(name).max_length
    for name in (
        "organization_name",
        "registering_authority",
        "registration_number",
        "official_email",
        "website",
    )
}
# TextField's max_length only affects forms, but the API contract caps it here.
MAX_LENGTHS["description"] = 2000


class NGONotFound(Exception):
    pass


class DuplicateNGORegistrationError(DomainValidationError):
    def __init__(self):
        # Deliberately generic: never confirm who holds the registration.
        super().__init__(
            {
                "registration_number": [
                    "This organisation registration is already on file."
                ]
            }
        )


class CredentialFieldLockedError(DomainValidationError):
    default_code = "credential_field_locked"

    def __init__(self, fields):
        super().__init__(
            {
                field: [
                    "This credential can't be changed after registration. "
                    "Contact support to correct it."
                ]
                for field in fields
            }
        )


def _normalize_credential(field, value):
    if field == "registration_number":
        return normalize_identifier(value)
    if field in ("organization_name", "registering_authority"):
        return normalize_display_text(value)
    return value  # registration_country: a Country instance


def _validate_max_length(field, value):
    limit = MAX_LENGTHS[field]
    if value is not None and len(value) > limit:
        raise DomainValidationError(
            {field: [f"Ensure this field has no more than {limit} characters."]}
        )


def _validate_email(value):
    if not value:
        raise DomainValidationError(
            {"official_email": ["This field may not be blank."]}
        )
    run_validator(validate_email, value, field="official_email")


def _clean_website(value):
    if not value:
        return ""
    run_validator(URLValidator(), value, field="website")
    return value


def _validate_service_area_shape(service_areas):
    """Cheap checks on the raw input; creates nothing."""
    if not service_areas:
        raise DomainValidationError(
            {"service_areas": ["Add at least one service area."]}
        )
    seen = set()
    for area in service_areas:
        country = area.get("country") if isinstance(area, dict) else None
        if country is None:
            raise DomainValidationError(
                {"service_areas": ["Each service area needs a country."]}
            )
        name = normalize_display_text(area.get("city") or "")
        key = (country.pk, name.lower() or None)
        if key in seen:
            raise DomainValidationError(
                {"service_areas": ["Each service area can only be listed once."]}
            )
        seen.add(key)


def _resolve_service_areas(service_areas):
    """Resolves cities (may create City rows): call inside the write transaction."""
    resolved, seen = [], set()
    for area in service_areas:
        country = area["country"]
        city = (
            resolve_city(country=country, name=area["city"])
            if area.get("city")
            else None
        )
        key = (country.pk, city.pk if city else None)
        if key in seen:
            raise DomainValidationError(
                {"service_areas": ["Each service area can only be listed once."]}
            )
        seen.add(key)
        resolved.append((country, city))
    return resolved


def _replace_service_areas(profile, resolved):
    profile.service_areas.all().delete()
    NGOServiceArea.objects.bulk_create(
        NGOServiceArea(ngo=profile, country=country, city=city)
        for country, city in resolved
    )


def _resolve_coverage(coverage):
    """coverage = {nationwide, provinces: [codes], cities: [ids]} -> unsaved
    service areas. Only Pakistan's verified reference data."""
    nationwide = bool(coverage.get("nationwide"))
    codes = list(dict.fromkeys(coverage.get("provinces") or []))
    city_ids = list(dict.fromkeys(coverage.get("cities") or []))
    if nationwide and (codes or city_ids):
        raise DomainValidationError(
            {"coverage": ["Nationwide coverage can't list provinces or cities."]}
        )
    if not (nationwide or codes or city_ids):
        raise DomainValidationError({"coverage": [COVERAGE_REQUIRED]})
    country = Country.objects.get(code=HOME_COUNTRY)
    if nationwide:
        return [NGOServiceArea(country=country)]
    provinces = list(Province.objects.filter(country=country, code__in=codes))
    if len(provinces) != len(codes):
        raise DomainValidationError({"coverage": ["Choose provinces from the list."]})
    cities = list(
        City.objects.filter(country=country, is_verified=True, pk__in=city_ids)
    )
    if len(cities) != len(city_ids):
        raise DomainValidationError({"coverage": ["Choose cities from the list."]})
    return [
        *(NGOServiceArea(country=country, province=p) for p in provinces),
        *(NGOServiceArea(country=country, city=c) for c in cities),
    ]


def _replace_coverage(profile, areas):
    profile.service_areas.all().delete()
    for area in areas:
        area.ngo = profile
    NGOServiceArea.objects.bulk_create(areas)


def _clean_contact_phone(value):
    phone = normalize_pk_phone(value or "")
    run_validator(PK_PHONE_VALIDATOR, phone, field="contact_phone")
    return phone


def create_ngo_profile(
    *,
    user,
    organization_name,
    registration_number,
    registration_country,
    registering_authority,
    country,
    city,
    timezone,
    official_email,
    website="",
    description="",
    official_phone="",
    contact_phone="",
    service_areas=None,
    coverage=None,
):
    if user.role != Role.NGO:
        raise ValueError("NGO profiles can only be created for NGO users.")
    run_validator(validate_iana_timezone, timezone, field="timezone")
    run_validator(E164_VALIDATOR, official_phone, field="official_phone")
    official_email = normalize_email_address(official_email)
    _validate_email(official_email)
    website = _clean_website(website)
    description = description or ""

    organization_name = _normalize_credential("organization_name", organization_name)
    registering_authority = _normalize_credential(
        "registering_authority", registering_authority
    )
    normalized_number = _normalize_credential(
        "registration_number", registration_number
    )
    _validate_max_length("organization_name", organization_name)
    _validate_max_length("registering_authority", registering_authority)
    _validate_max_length("registration_number", normalized_number)
    _validate_max_length("official_email", official_email)
    _validate_max_length("website", website)
    _validate_max_length("description", description)
    official_phone = official_phone or ""
    required = settings.REQUIRE_NGO_CONTACT
    if not required and not (official_phone or contact_phone):
        raise DomainValidationError({"official_phone": [FIELD_REQUIRED]})
    if contact_phone:
        contact_phone = _clean_contact_phone(contact_phone)
    elif required:
        # Clients that only send official_phone: it is the contact phone when
        # it is a Pakistani number.
        contact_phone = normalize_pk_phone(official_phone)
        if not contact_phone:
            raise DomainValidationError({"contact_phone": [PK_PHONE_MESSAGE]})
        contact_phone = _clean_contact_phone(contact_phone)
    official_phone = official_phone or contact_phone

    if coverage is not None and service_areas:
        raise DomainValidationError({"coverage": [COVERAGE_OR_AREAS]})
    areas = None
    if coverage is not None:
        areas = _resolve_coverage(coverage)
    else:
        if not service_areas:
            raise DomainValidationError({"coverage": [COVERAGE_REQUIRED]})
        _validate_service_area_shape(service_areas)
        if required and not any(
            a["country"].code == HOME_COUNTRY for a in service_areas
        ):
            raise DomainValidationError({"coverage": [COVERAGE_REQUIRED]})

    duplicate = NGOProfile.objects.filter(
        registration_country=registration_country, registration_number=normalized_number
    )
    if duplicate.exists():
        raise DuplicateNGORegistrationError()

    try:
        # Savepoint, so an IntegrityError doesn't poison an outer transaction.
        # City resolution happens inside so a failure rolls new City rows back.
        with transaction.atomic():
            resolved_areas = (
                _resolve_service_areas(service_areas) if areas is None else None
            )
            profile = NGOProfile.objects.create(
                user=user,
                organization_name=organization_name,
                registration_number=normalized_number,
                registration_country=registration_country,
                registering_authority=registering_authority,
                country=country,
                city=resolve_city(country=country, name=city),
                timezone=timezone,
                official_phone=official_phone,
                contact_phone=contact_phone,
                official_email=official_email,
                website=website,
                description=description,
            )
            if areas is None:
                _replace_service_areas(profile, resolved_areas)
            else:
                _replace_coverage(profile, areas)
    except IntegrityError as exc:
        if duplicate.exists():
            raise DuplicateNGORegistrationError() from exc
        raise
    return profile


def update_ngo_profile(*, profile, **fields):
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

    service_areas = fields.pop("service_areas", None)
    coverage = fields.pop("coverage", None)
    if coverage is not None and service_areas is not None:
        raise DomainValidationError({"coverage": [COVERAGE_OR_AREAS]})
    if "contact_phone" in fields:
        fields["contact_phone"] = _clean_contact_phone(fields["contact_phone"])
    if service_areas is not None:
        _validate_service_area_shape(service_areas)
    if fields.get("timezone") is not None:
        run_validator(validate_iana_timezone, fields["timezone"], field="timezone")
    if "official_phone" in fields:
        run_validator(
            E164_VALIDATOR, fields["official_phone"] or "", field="official_phone"
        )
    if "official_email" in fields:
        fields["official_email"] = normalize_email_address(fields["official_email"])
        _validate_email(fields["official_email"])
        _validate_max_length("official_email", fields["official_email"])
    if "website" in fields:
        fields["website"] = _clean_website(fields["website"])
        _validate_max_length("website", fields["website"])
    if "description" in fields:
        fields["description"] = fields["description"] or ""
        _validate_max_length("description", fields["description"])

    with transaction.atomic():
        resolved_areas = (
            _resolve_service_areas(service_areas) if service_areas is not None else None
        )
        resolve_location_fields(
            current_country=profile.country,
            current_city=profile.city,
            fields=fields,
            city_required=True,
        )
        for name, value in fields.items():
            setattr(profile, name, value)
        profile.save()
        if resolved_areas is not None:
            _replace_service_areas(profile, resolved_areas)
        if coverage is not None:
            _replace_coverage(profile, _resolve_coverage(coverage))
    return profile


@transaction.atomic
def admin_fill_ngo_details(*, admin, user_id, contact_phone=None, coverage=None):
    """An admin fills in (or corrects) the contact phone and coverage of an NGO,
    mostly ones that registered before those were asked for."""
    profile = (
        NGOProfile.objects.select_for_update()
        .filter(user_id=user_id, user__role=Role.NGO)
        .first()
    )
    if profile is None:
        raise NGONotFound()
    changed = []
    if contact_phone is not None:
        profile.contact_phone = _clean_contact_phone(contact_phone)
        profile.save(update_fields=["contact_phone", "updated_at"])
        changed.append("contact_phone")
    if coverage is not None:
        _replace_coverage(profile, _resolve_coverage(coverage))
        changed.append("coverage")
    if changed:
        transaction.on_commit(
            lambda: log_admin_event(
                event="ngo_details_updated",
                actor_id=admin.pk,
                target_user_id=user_id,
            )
        )
    return profile
