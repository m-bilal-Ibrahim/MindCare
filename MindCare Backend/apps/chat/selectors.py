"""Read-path queries for the AI chat assistant (6.7).

Suggestion codes stored on a reply are turned into links here, when read: the
model never names a library item or a psychologist. Wellness links are only
admin-published library items ("general resources", not a personal plan: AI
personal recommendations still go through 6.6 approval).
"""

from apps.chat.models import ChatSafetyFlag, Conversation, Safety
from apps.relationships.selectors import get_active_relationship

WELLNESS_ITEMS_PER_LINK = 3
GENERAL_RESOURCES = (
    "General resources from the MindCare library, not a personal plan. Your "
    "psychologist can build one with you."
)


def conversations_for(*, patient_profile):
    return Conversation.objects.filter(patient=patient_profile)


def conversation_for(*, patient_profile, conversation_id):
    return (
        Conversation.objects.filter(pk=conversation_id, patient=patient_profile)
        .prefetch_related("messages")
        .first()
    )


def open_conversation(*, patient_profile):
    return Conversation.objects.filter(patient=patient_profile, status="open").first()


def _wellness_action(category):
    from apps.wellness.models import WellnessCategory
    from apps.wellness.selectors import published_items

    items = published_items(category=category).order_by("title")[
        :WELLNESS_ITEMS_PER_LINK
    ]
    return {
        "type": "wellness",
        "label": f"{WellnessCategory(category).label} resources",
        "category": category,
        "note": GENERAL_RESOURCES,
        "items": [
            {"id": item.pk, "title": item.title, "kind": item.kind} for item in items
        ],
    }


def resolve_actions(*, patient_profile, codes, relationship=None):
    """Suggestion codes -> the links the App shows. `relationship` may be
    passed in to save a query per message."""
    actions = []
    for code in codes or []:
        if code.startswith("wellness:"):
            actions.append(_wellness_action(code.split(":", 1)[1]))
        elif code == "psychologist":
            if relationship is not None:
                actions.append(
                    {
                        "type": "message_psychologist",
                        "label": "Message your psychologist",
                        "relationship_id": relationship.pk,
                    }
                )
            else:
                actions.append(
                    {"type": "find_psychologist", "label": "Find a psychologist"}
                )
        elif code == "check_in":
            actions.append({"type": "check_in", "label": "Do a mood check-in"})
        elif code == "journal":
            actions.append({"type": "journal", "label": "Write in your journal"})
        elif code == "sos":
            actions.append({"type": "sos", "label": "Get help now (SOS)"})
    return actions


def current_relationship(*, patient_profile):
    return get_active_relationship(patient=patient_profile)


def flags_for_admin(*, level=Safety.CRISIS, status=None):
    qs = ChatSafetyFlag.objects.select_related("patient__user")
    if level:
        qs = qs.filter(level=level)
    if status:
        qs = qs.filter(status=status)
        if status == "open":
            return qs.order_by("created_at", "id")  # oldest open first
    return qs
