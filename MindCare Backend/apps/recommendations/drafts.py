"""Pure helpers for AI drafts (6.6; docs/decisions.md, 2026-12-08): no database.

- turn the AI's three-text recommendation bundle into proposed care-plan items;
- compare the psychologist's final items with the proposal (counts only);
- the de-identified shape used by the training export.
"""

import json
import re

from apps.ai.api import serializers as ai_form
from apps.recommendations.models import (
    TITLE_MAX,
    TRAINING_CONSENT_VERSION,
    TaskFrequency,
)

# The age gate matches the AI's supported range (apps/ai/api/serializers.py).
AGE_MIN, AGE_MAX = ai_form.AGE_MIN, ai_form.AGE_MAX
CONSENT_VERSION = TRAINING_CONSENT_VERSION

# bundle key -> care-plan goal category
BUNDLE_CATEGORIES = {
    "exercises": "exercise",
    "sleep_schedule": "sleep",
    "nutrition": "diet",
}
CATEGORIES = tuple(BUNDLE_CATEGORIES.values())
GOAL_TITLES = {
    "exercise": "Exercise",
    "sleep": "Sleep schedule",
    "diet": "Nutrition",
}
MAX_ITEMS_PER_CATEGORY = 10
MAX_ITEMS = 30
INSTRUCTIONS_MAX = 1000

_HTML = re.compile(r"<[A-Za-z/!?][^>]*>?")
_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)


def _clean(segment):
    return " ".join(_HTML.sub("", segment).split())


def items_from_bundle(bundle):
    """The AI's `recommendation_bundle` (`;`-separated text blocks) as proposed
    items. Splitting on `;` is a presentation choice, not an AI contract: a block
    that doesn't split stays one item. The AI never says how often, so every item
    starts as daily and the psychologist adjusts it."""
    items = []
    for key, category in BUNDLE_CATEGORIES.items():
        text = (bundle or {}).get(key) or ""
        count = 0
        for raw in text.split(";"):
            segment = _clean(raw)
            if len(_LETTER.findall(segment)) < 3:
                continue
            title = segment
            instructions = ""
            if len(segment) > TITLE_MAX:
                title = segment[: TITLE_MAX - 1].rstrip() + "…"
                instructions = segment[:INSTRUCTIONS_MAX]
            items.append(
                {
                    "category": category,
                    "title": title,
                    "instructions": instructions,
                    "frequency": TaskFrequency.DAILY,
                    "times_per_week": None,
                }
            )
            count += 1
            if count >= MAX_ITEMS_PER_CATEGORY:
                break
    return items


def dump(value):
    return json.dumps(value, ensure_ascii=False)


def _key(item):
    return (item["category"], item["title"])


def change_summary(proposed, final):
    """Counts of how the final items differ from the proposal. Items are matched
    on (category, title): same and unchanged = accepted, same title with other
    changes = edited, in the proposal only = dropped, in the final only = added.
    Renaming an item therefore counts as one dropped and one added."""
    left = {_key(i): i for i in proposed}
    right = {_key(i): i for i in final}
    accepted = edited = 0
    for key, item in right.items():
        if key in left:
            if item == left[key]:
                accepted += 1
            else:
                edited += 1
    return {
        "accepted": accepted,
        "edited": edited,
        "dropped": len([k for k in left if k not in right]),
        "added": len([k for k in right if k not in left]),
    }


CONSENT_TEXT = (
    "Allow MindCare to use the AI recommendations written for you, and what your "
    "psychologist changed in them, to improve the AI in the future. This is "
    "separate from receiving recommendations: you get the same care whether you "
    "agree or not. Your name and contact details are never included. You can "
    "withdraw at any time, and your recommendations are then left out of any "
    "future use."
)
