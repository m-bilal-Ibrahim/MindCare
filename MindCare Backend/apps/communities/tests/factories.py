"""Shared set-up for the community tests. Not used by runtime code."""

import uuid

from apps.communities import services
from core.testing import make_admin, make_patient

STORY = (
    "I lived with anxiety for four years and stopped seeing my friends. Slow walks, "
    "therapy and one patient listener helped me find my way back."
)
MOTIVATION = "I want others to have a quiet place where somebody listens."
DESCRIPTION = "A calm place to talk about anxious days and small wins."


def member(*, public=False, **extra):
    profile = make_patient(**extra)
    if public:
        profile.is_profile_public = True
        profile.save(update_fields=["is_profile_public", "updated_at"])
    return profile


def creator(**extra):
    """A public patient with an approved creator application."""
    profile = member(public=True, **extra)
    application = services.apply_to_create(
        patient_profile=profile, story=STORY, motivation=MOTIVATION
    )
    services.approve_application(admin=make_admin(), application_id=application.pk)
    return profile


def community(*, owner=None, name=None):
    owner = owner or creator()
    tag = uuid.uuid4().hex[:6]
    return services.create_community(
        patient_profile=owner,
        name=name or f"Quiet Circle {tag}",
        description=DESCRIPTION,
        topic="anxiety",
    )


def joined(group, **extra):
    profile = member(**extra)
    services.join_community(patient_profile=profile, community_id=group.pk)
    return profile
