from rest_framework import serializers

from apps.contact.models import ContactTopic
from core.serializers import (
    RejectUnknownFieldsMixin,
    free_text_field,
    person_name_field,
)


class ContactMessageSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    name = person_name_field("Name", max_length=60)
    email = serializers.EmailField(max_length=254)
    topic = serializers.ChoiceField(choices=ContactTopic.choices)
    message = free_text_field("Message", 10, 1000)
    website = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=200,
        help_text="Honeypot: keep it hidden and empty. Anything in it is discarded.",
    )


class ContactReplySerializer(serializers.Serializer):
    detail = serializers.CharField()
