"""DRF serializers for the psychologists API."""

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.psychologists.models import (
    CredentialDocument,
    DocumentKind,
    NotAcceptingReason,
    PsychologistProfile,
)
from apps.psychologists.services import (
    CREDENTIAL_FILE_KINDS,
    CREDENTIAL_FILE_MAX_MB,
    MAX_OTHER_DOCUMENTS,
)
from apps.psychologists.selectors import ahpc_number_is_duplicate, has_cnic
from apps.psychologists.verification import AHPC_VERIFICATION_URL
from apps.reference.api.serializers import (
    CitySerializer,
    CountrySerializer,
    LanguageSerializer,
    SpecializationSerializer,
)
from apps.reference.models import Country, Language, Specialization
from apps.relationships.selectors import last_active_band
from core.choices import Gender
from core.files import check_upload
from integrations.storage_client.client import url_or_none
from apps.psychologists.models import MAX_YEARS_OF_EXPERIENCE, MIN_YEARS_OF_EXPERIENCE
from core.serializers import (
    RejectUnknownFieldsMixin,
    cnic_field,
    free_text_field,
    identifier_field,
    organisation_name_field,
    person_name_field,
    search_field,
    whole_number_field,
)
from core.validators import validate_iana_timezone


class PsychologistRegistrationProfileSerializer(
    RejectUnknownFieldsMixin, serializers.Serializer
):
    """The `profile` object in a psychologist's register request. Reused with
    partial=True for PATCH /me/ (credential fields accepted, checked by the
    service's lock)."""

    # Required at registration when REQUIRE_AHPC_VERIFICATION is on (validate()).
    ahpc_registration_number = identifier_field(
        "AHPC registration number", required=False
    )
    cnic = cnic_field(required=False, write_only=True)
    license_number = identifier_field("License number")
    license_issuing_country = serializers.SlugRelatedField(
        slug_field="code", queryset=Country.objects.all()
    )
    license_issuing_authority = organisation_name_field("Issuing authority")
    qualifications = free_text_field("Qualifications", 10, 1000)
    specializations = serializers.SlugRelatedField(
        slug_field="slug",
        many=True,
        allow_empty=False,
        queryset=Specialization.objects.filter(is_active=True),
    )
    years_of_experience = whole_number_field(
        "Years of experience", MIN_YEARS_OF_EXPERIENCE, MAX_YEARS_OF_EXPERIENCE
    )
    languages = serializers.SlugRelatedField(
        slug_field="code",
        many=True,
        allow_empty=False,
        queryset=Language.objects.filter(is_active=True),
    )
    country = serializers.SlugRelatedField(
        slug_field="code", queryset=Country.objects.all()
    )
    city = person_name_field("City")
    timezone = serializers.CharField(max_length=64, validators=[validate_iana_timezone])
    gender = serializers.ChoiceField(
        choices=Gender.choices, required=False, allow_null=True
    )
    bio = free_text_field("Bio", 30, 2000, required=False, allow_blank=True)

    AHPC_REQUIRED = {
        "ahpc_registration_number": "Enter your AHPC registration number.",
        "cnic": "Enter your CNIC or NICOP number.",
    }

    def validate(self, attrs):
        if settings.REQUIRE_AHPC_VERIFICATION and not self.partial:
            missing = {
                field: [message]
                for field, message in self.AHPC_REQUIRED.items()
                if not attrs.get(field)
            }
            if missing:
                raise serializers.ValidationError(missing)
        return attrs


class PsychologistProfileUpdateSerializer(PsychologistRegistrationProfileSerializer):
    """PATCH /psychologists/me/: what registration sends, plus the settings that
    can only be changed afterwards."""

    is_profile_public = serializers.BooleanField(
        required=False, help_text="Show your public profile and accept enquiries."
    )


class CredentialDocumentSerializer(serializers.ModelSerializer):
    """What the owner sees: never the storage key or a URL."""

    class Meta:
        model = CredentialDocument
        fields = ["id", "kind", "file_type", "size", "uploaded_at"]
        read_only_fields = fields


class PsychologistProfileOwnerSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    license_issuing_country = CountrySerializer(read_only=True)
    specializations = SpecializationSerializer(many=True, read_only=True)
    languages = LanguageSerializer(many=True, read_only=True)
    country = CountrySerializer(read_only=True)
    city = CitySerializer(read_only=True)
    documents = serializers.SerializerMethodField()
    photo_url = serializers.SerializerMethodField()
    ahpc_number_missing = serializers.SerializerMethodField()

    class Meta:
        model = PsychologistProfile
        fields = [
            "full_name",
            "ahpc_registration_number",
            "ahpc_number_missing",
            "verification_method",
            "verified_at",
            "registration_expiry_date",
            "verification_failure_reason",
            "license_number",
            "license_issuing_country",
            "license_issuing_authority",
            "qualifications",
            "specializations",
            "years_of_experience",
            "languages",
            "country",
            "city",
            "timezone",
            "gender",
            "bio",
            "photo_url",
            "is_profile_public",
            "documents",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_photo_url(self, obj) -> str | None:
        return url_or_none(obj.photo_key)

    def get_ahpc_number_missing(self, obj) -> bool:
        return not obj.ahpc_registration_number

    @extend_schema_field(CredentialDocumentSerializer(many=True))
    def get_documents(self, obj):
        return CredentialDocumentSerializer(obj.documents.all(), many=True).data


class PsychologistProfileReviewSerializer(PsychologistProfileOwnerSerializer):
    """What an admin sees when reviewing. Never the CNIC itself: that has its
    own audited endpoint."""

    verified_by = serializers.IntegerField(
        source="verified_by_id", read_only=True, allow_null=True
    )
    ahpc_number_duplicate = serializers.SerializerMethodField(
        help_text="Another psychologist account has the same AHPC number."
    )
    cnic_available = serializers.SerializerMethodField(
        help_text="True while the CNIC can be revealed (until the decision)."
    )
    ahpc_verification_url = serializers.SerializerMethodField()

    class Meta(PsychologistProfileOwnerSerializer.Meta):
        fields = [
            *PsychologistProfileOwnerSerializer.Meta.fields,
            "verified_by",
            "ahpc_number_duplicate",
            "cnic_available",
            "ahpc_verification_url",
        ]
        read_only_fields = fields

    def get_ahpc_number_duplicate(self, obj) -> bool:
        duplicates = self.context.get("ahpc_duplicates")
        if duplicates is not None:
            return obj.ahpc_registration_number in duplicates
        return ahpc_number_is_duplicate(obj)

    def get_cnic_available(self, obj) -> bool:
        return has_cnic(obj)

    def get_ahpc_verification_url(self, obj) -> str:
        return AHPC_VERIFICATION_URL


DIRECTORY_CARD_FIELDS = [
    "id",
    "full_name",
    "gender",
    "bio",
    "qualifications",
    "license_issuing_country",
    "license_issuing_authority",
    "specializations",
    "languages",
    "years_of_experience",
    "country",
    "city",
    "timezone",
    "is_accepting_patients",
    "last_active",
    "photo_url",
    "session_fee_pkr",
    "session_minutes",
]


class DirectoryCardSerializer(serializers.ModelSerializer):
    """What patients see. Never license_number, last_active_at,
    not_accepting_reason or other admin-only fields."""

    full_name = serializers.CharField(source="user.full_name", read_only=True)
    license_issuing_country = CountrySerializer(read_only=True)
    specializations = SpecializationSerializer(many=True, read_only=True)
    languages = LanguageSerializer(many=True, read_only=True)
    country = CountrySerializer(read_only=True)
    city = CitySerializer(read_only=True)
    last_active = serializers.SerializerMethodField()
    photo_url = serializers.SerializerMethodField(
        help_text="Signed link to the psychologist's photo (a few minutes); null if none."
    )
    session_fee_pkr = serializers.SerializerMethodField(
        help_text="Fee per session in PKR; null until the psychologist sets one."
    )
    session_minutes = serializers.SerializerMethodField(
        help_text="30, 50 or 60; null until the psychologist sets a fee."
    )

    class Meta:
        model = PsychologistProfile
        fields = DIRECTORY_CARD_FIELDS
        read_only_fields = DIRECTORY_CARD_FIELDS

    @extend_schema_field(OpenApiTypes.STR)
    def get_last_active(self, obj):
        return last_active_band(obj.user.last_active_at)

    def get_photo_url(self, obj) -> str | None:
        return url_or_none(obj.photo_key)

    def get_session_fee_pkr(self, obj) -> int | None:
        settings = getattr(obj, "booking_settings", None)
        return settings.fee_pkr if settings else None

    def get_session_minutes(self, obj) -> int | None:
        settings = getattr(obj, "booking_settings", None)
        return settings.session_minutes if settings and settings.fee_pkr else None


class PublicProfileSerializer(DirectoryCardSerializer):
    """What anyone may see of a psychologist whose profile is public."""

    class Meta:
        model = PsychologistProfile
        fields = [
            "id",
            "full_name",
            "photo_url",
            "bio",
            "specializations",
            "languages",
            "session_fee_pkr",
        ]
        read_only_fields = fields


class MinimalCardSerializer(serializers.ModelSerializer):
    """Shown when a psychologist is no longer approved and active."""

    full_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = PsychologistProfile
        fields = ["id", "full_name"]
        read_only_fields = fields


class DirectoryQuerySerializer(serializers.Serializer):
    """Query parameters of GET /psychologists/directory/. CharFields coerce to
    str, `city` to int; malformed values are a 400. A whitespace-only `search`
    is trimmed to "" and means no filter."""

    specialization = serializers.CharField(required=False, max_length=50)
    language = serializers.CharField(required=False, max_length=2)
    gender = serializers.ChoiceField(choices=Gender.choices, required=False)
    country = serializers.CharField(required=False, max_length=2)
    city = serializers.IntegerField(required=False, min_value=1)
    accepting = serializers.BooleanField(required=False, allow_null=True, default=None)
    search = search_field(required=False, allow_blank=True)


class BlankAsNoneChoiceField(serializers.ChoiceField):
    """A ChoiceField where "", "   " and null all mean "no reason given" (None),
    so the service answers its single "choose a reason" message instead of DRF's
    "not a valid choice". DRF doesn't trim whitespace on ChoiceField itself."""

    def __init__(self, **kwargs):
        kwargs.setdefault("allow_null", True)
        kwargs.setdefault("allow_blank", True)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        if isinstance(data, str) and not data.strip():
            return None
        return super().to_internal_value(data)


class AvailabilitySerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    """GET/PUT /psychologists/me/availability/. A reason is required (by the
    service) when accepting is false, and cleared when it is true."""

    accepting = serializers.BooleanField()
    reason = BlankAsNoneChoiceField(choices=NotAcceptingReason.choices, required=False)


def _document_field(label, required_message, *, required=True):
    return serializers.FileField(
        required=required,
        error_messages={
            "required": required_message,
            "null": required_message,
            "empty": f"{label} is empty.",
            "invalid": required_message,
        },
    )


class CredentialDocumentsSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    """The file parts of a psychologist's register request. Every file is checked
    by content (core.files.check_upload) before anything is stored; validated
    values are CheckedUpload objects grouped by DocumentKind.

    The license and degree are required only when settings.REQUIRE_CREDENTIAL_DOCS
    is on (off by default, so the live JSON signup keeps working; decisions.md
    2026-10-11). Files that are sent are always checked."""

    REQUIRED_MESSAGES = {
        "license_document": "Upload your license document.",
        "degree_document": "Upload your degree certificate.",
    }

    LABELS = {
        "license_document": "License document",
        "degree_document": "Degree certificate",
        "other_documents": "Other document",
    }

    license_document = _document_field(
        "License document", "Upload your license document.", required=False
    )
    degree_document = _document_field(
        "Degree certificate", "Upload your degree certificate.", required=False
    )
    other_documents = serializers.ListField(
        child=_document_field("Other document", "Upload a file."),
        required=False,
        max_length=MAX_OTHER_DOCUMENTS,
        error_messages={
            "max_length": f"Upload at most {MAX_OTHER_DOCUMENTS} other documents."
        },
    )

    def _check(self, upload, field):
        try:
            return check_upload(
                upload,
                label=self.LABELS[field],
                allowed=CREDENTIAL_FILE_KINDS,
                max_mb=CREDENTIAL_FILE_MAX_MB,
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc

    def validate_license_document(self, value):
        return self._check(value, "license_document")

    def validate_degree_document(self, value):
        return self._check(value, "degree_document")

    def validate_other_documents(self, value):
        return [self._check(f, "other_documents") for f in value]

    def validate(self, attrs):
        if settings.REQUIRE_CREDENTIAL_DOCS:
            missing = {
                field: [message]
                for field, message in self.REQUIRED_MESSAGES.items()
                if not attrs.get(field)
            }
            if missing:
                raise serializers.ValidationError(missing)
        return attrs

    def to_documents(self):
        """DocumentKind -> [CheckedUpload], or None when no file was sent."""
        data = self.validated_data
        documents = {
            DocumentKind.LICENSE: [data["license_document"]]
            if data.get("license_document")
            else [],
            DocumentKind.DEGREE: [data["degree_document"]]
            if data.get("degree_document")
            else [],
            DocumentKind.OTHER: data.get("other_documents", []),
        }
        documents = {kind: files for kind, files in documents.items() if files}
        return documents or None
