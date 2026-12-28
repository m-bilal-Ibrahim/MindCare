"""Shared DRF serializer helpers."""

from collections.abc import Mapping

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.validators import (
    ServiceNumberValidator,
    CNIC_VALIDATOR,
    E164_VALIDATOR,
    FreeTextValidator,
    HttpsUrlValidator,
    IdentifierValidator,
    OrganisationNameValidator,
    PK_PHONE_VALIDATOR,
    PersonNameValidator,
    normalize_cnic,
    normalize_identifier,
    normalize_multiline_text,
    normalize_phone,
    normalize_pk_phone,
    normalize_single_line,
    number_message,
    whole_number_message,
)


@extend_schema_field(OpenApiTypes.BOOL)
class StrictTrueField(serializers.Field):
    """Accepts only the JSON boolean `true` — no coercion of "true", 1, "yes", etc.
    For legal declarations (e.g. the 18+ confirmation) that must be explicit."""

    default_error_messages = {
        "invalid": "Must be the JSON boolean true.",
    }

    def to_internal_value(self, data):
        if data is not True:
            self.fail("invalid")
        return True

    def to_representation(self, value):
        return bool(value)


class RejectUnknownFieldsMixin:
    """Reject request keys the serializer doesn't declare, instead of silently
    ignoring them. Used where a client sending e.g. `pseudonym` must get a 400,
    not a 200 that quietly did nothing."""

    # Keys that belong to the view, not the serializer (e.g. pagination).
    allowed_extra_keys = ()

    def to_internal_value(self, data):
        # Checked here, not in validate(): `initial_data` only exists on the root
        # serializer, so nested / many=True children would silently accept typos.
        if isinstance(data, Mapping):
            unknown = sorted(
                set(data) - set(self.fields) - set(self.allowed_extra_keys)
            )
            if unknown:
                raise serializers.ValidationError(
                    {key: ["This field can't be set."] for key in unknown}
                )
        return super().to_internal_value(data)


class RejectUnknownQueryKeysMixin(RejectUnknownFieldsMixin):
    """The same for list endpoints' query strings: a typo like `?staus=open` gets
    a 400 instead of the unfiltered list. Pagination keys are allowed."""

    allowed_extra_keys = ("page", "page_size")


# --- Validated input fields (docs/validation-rules.md) ------------------------
# Each helper normalises the value the same way the model field does, then runs
# the same validator, so the API answers with the field's own key and the exact
# message the frontends show.


class NormalizedCharField(serializers.CharField):
    def __init__(self, *, normaliser=normalize_single_line, **kwargs):
        self.normaliser = normaliser
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        return self.normaliser(super().to_internal_value(data))


def person_name_field(label, **kwargs):
    return NormalizedCharField(validators=[PersonNameValidator(label)], **kwargs)


def organisation_name_field(label, max_length=150, min_length=2, **kwargs):
    validator = OrganisationNameValidator(
        label, min_length=min_length, max_length=max_length
    )
    return NormalizedCharField(validators=[validator], **kwargs)


def free_text_field(label, min_length, max_length, **kwargs):
    return NormalizedCharField(
        normaliser=normalize_multiline_text,
        validators=[FreeTextValidator(label, min_length, max_length)],
        **kwargs,
    )


def identifier_field(label, **kwargs):
    return NormalizedCharField(
        normaliser=normalize_identifier,
        validators=[IdentifierValidator(label)],
        **kwargs,
    )


def cnic_field(**kwargs):
    return NormalizedCharField(
        normaliser=normalize_cnic, validators=[CNIC_VALIDATOR], **kwargs
    )


def phone_field(**kwargs):
    return NormalizedCharField(
        normaliser=normalize_phone, validators=[E164_VALIDATOR], **kwargs
    )


def pk_phone_field(**kwargs):
    return NormalizedCharField(
        normaliser=normalize_pk_phone, validators=[PK_PHONE_VALIDATOR], **kwargs
    )


def service_number_field(label, **kwargs):
    return NormalizedCharField(validators=[ServiceNumberValidator(label)], **kwargs)


def https_url_field(label, allowed_domains=None, url_max_length=200, **kwargs):
    return NormalizedCharField(
        validators=[HttpsUrlValidator(label, allowed_domains, url_max_length)],
        **kwargs,
    )


def search_field(**kwargs):
    return NormalizedCharField(max_length=120, **kwargs)


def whole_number_field(label, minimum, maximum, **kwargs):
    message = whole_number_message(label, minimum, maximum)
    return serializers.IntegerField(
        min_value=minimum,
        max_value=maximum,
        error_messages={"invalid": message, "min_value": message, "max_value": message},
        **kwargs,
    )


def number_field(label, minimum, maximum, **kwargs):
    message = number_message(label, minimum, maximum)
    return serializers.FloatField(
        min_value=minimum,
        max_value=maximum,
        error_messages={"invalid": message, "min_value": message, "max_value": message},
        **kwargs,
    )


class PhotoUploadSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    """multipart/form-data with one `photo` file (6.1). Validated by content;
    the validated value is a core.files.CheckedUpload, re-encoded and shrunk."""

    photo = serializers.FileField(
        error_messages={
            "required": "Choose a photo to upload.",
            "null": "Choose a photo to upload.",
            "invalid": "Choose a photo to upload.",
            "empty": "Photo is empty.",
        }
    )

    def validate_photo(self, value):
        from django.core.exceptions import ValidationError as DjangoValidationError

        from core.files import check_photo

        try:
            return check_photo(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
