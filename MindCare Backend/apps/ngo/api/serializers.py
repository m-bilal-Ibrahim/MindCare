"""DRF serializers for the ngo API."""

from collections.abc import Mapping

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.ngo.models import NGOProfile, NGOServiceArea
from apps.ngo import selectors
from apps.reference.api.serializers import (
    CitySerializer,
    CountrySerializer,
    ProvinceSerializer,
)
from apps.reference.models import Country
from core.email_domains import check_email_domain
from core.serializers import (
    RejectUnknownFieldsMixin,
    RejectUnknownQueryKeysMixin,
    free_text_field,
    https_url_field,
    identifier_field,
    organisation_name_field,
    person_name_field,
    phone_field,
    pk_phone_field,
)
from core.validators import validate_iana_timezone


class ServiceAreaInputSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    country = serializers.SlugRelatedField(
        slug_field="code", queryset=Country.objects.all()
    )
    city = person_name_field("City", required=False, allow_blank=True, allow_null=True)

    def run_validation(self, data=serializers.empty):
        # Nested serializers inherit the root's partial flag, which would make
        # `country` optional on PATCH; a service area always needs one.
        if isinstance(data, dict) and "country" not in data:
            raise serializers.ValidationError({"country": ["This field is required."]})
        return super().run_validation(data)


class CoverageSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    """Exactly what the NGO covers in Pakistan: the whole country, or provinces
    and / or cities from the reference data."""

    nationwide = serializers.BooleanField(required=False, default=False)
    provinces = serializers.ListField(
        child=serializers.SlugField(max_length=30), required=False, max_length=20
    )
    cities = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, max_length=200
    )


class NGORegistrationProfileSerializer(
    RejectUnknownFieldsMixin, serializers.Serializer
):
    """The `profile` object in an NGO's register request; reused with
    partial=True for PATCH /me/."""

    organization_name = organisation_name_field("Organisation name")
    registration_number = identifier_field("Registration number")
    registration_country = serializers.SlugRelatedField(
        slug_field="code", queryset=Country.objects.all()
    )
    registering_authority = organisation_name_field("Registering authority")
    country = serializers.SlugRelatedField(
        slug_field="code", queryset=Country.objects.all()
    )
    city = person_name_field("City")
    timezone = serializers.CharField(max_length=64, validators=[validate_iana_timezone])
    contact_phone = pk_phone_field(required=False)
    official_phone = phone_field(required=False)
    official_email = serializers.EmailField()
    website = https_url_field("Website", required=False, allow_blank=True)
    description = free_text_field(
        "Description", 30, 2000, required=False, allow_blank=True
    )
    coverage = CoverageSerializer(required=False)
    service_areas = ServiceAreaInputSerializer(
        many=True, allow_empty=False, required=False
    )

    def to_internal_value(self, data):
        # REQUIRE_NGO_CONTACT off: sign-up still needs official_phone and
        # service_areas (or their new replacements), reported as before. On, the
        # service asks for contact_phone and coverage.
        errors = {}
        if (
            not self.partial
            and not settings.REQUIRE_NGO_CONTACT
            and isinstance(data, Mapping)
        ):
            for old, new in (
                ("official_phone", "contact_phone"),
                ("service_areas", "coverage"),
            ):
                if old not in data and new not in data:
                    errors[old] = ["This field is required."]
        try:
            value = super().to_internal_value(data)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({**errors, **exc.detail}) from exc
        if errors:
            raise serializers.ValidationError(errors)
        return value

    def validate_official_email(self, value):
        # PATCH passes the profile: an address resent unchanged isn't re-checked.
        if self.instance and value.lower() == self.instance.official_email.lower():
            return value
        try:
            check_email_domain(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return value


class ServiceAreaOutputSerializer(serializers.ModelSerializer):
    country = CountrySerializer(read_only=True)
    city = CitySerializer(read_only=True)
    province = ProvinceSerializer(read_only=True)

    class Meta:
        model = NGOServiceArea
        fields = ["country", "city", "province"]


class CoverageOutputSerializer(serializers.Serializer):
    nationwide = serializers.BooleanField()
    provinces = ProvinceSerializer(many=True)
    cities = CitySerializer(many=True)


class NGOProfileOwnerSerializer(serializers.ModelSerializer):
    representative_name = serializers.CharField(source="user.full_name", read_only=True)
    registration_country = CountrySerializer(read_only=True)
    country = CountrySerializer(read_only=True)
    city = CitySerializer(read_only=True)
    service_areas = ServiceAreaOutputSerializer(many=True, read_only=True)
    coverage = serializers.SerializerMethodField()
    missing = serializers.SerializerMethodField(
        help_text="Details still to be filled in: contact_phone, coverage."
    )

    class Meta:
        model = NGOProfile
        fields = [
            "representative_name",
            "organization_name",
            "registration_number",
            "registration_country",
            "registering_authority",
            "country",
            "city",
            "timezone",
            "contact_phone",
            "official_phone",
            "official_email",
            "website",
            "description",
            "service_areas",
            "coverage",
            "missing",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_coverage(self, obj) -> CoverageOutputSerializer:
        home = [
            a
            for a in obj.service_areas.all()
            if a.country.code == selectors.HOME_COUNTRY
        ]
        return CoverageOutputSerializer(
            {
                "nationwide": any(not a.city_id and not a.province_id for a in home),
                "provinces": [a.province for a in home if a.province_id],
                "cities": [a.city for a in home if a.city_id],
            }
        ).data

    def get_missing(self, obj) -> list[str]:
        return selectors.missing_details(obj)


class AdminNGOSerializer(NGOProfileOwnerSerializer):
    user_id = serializers.IntegerField(read_only=True)
    approval_status = serializers.CharField(
        source="user.approval_status", read_only=True
    )
    is_active = serializers.BooleanField(source="user.is_active", read_only=True)

    class Meta(NGOProfileOwnerSerializer.Meta):
        fields = [
            "user_id",
            "approval_status",
            "is_active",
            *NGOProfileOwnerSerializer.Meta.fields,
        ]
        read_only_fields = fields


class AdminNGOQuerySerializer(RejectUnknownQueryKeysMixin, serializers.Serializer):
    missing = serializers.BooleanField(required=False, allow_null=True, default=None)


class AdminNGOUpdateSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    contact_phone = pk_phone_field(required=False)
    coverage = CoverageSerializer(required=False)
