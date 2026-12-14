"""Pure helpers for AI drafts (6.6; docs/decisions.md, 2026-12-08): no database.

- turn the AI's three-text recommendation bundle into proposed care-plan items, and
  keep its status lines (not tasks) apart as read-only notes;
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
EXPORT_SCHEMA_VERSION = 2
MAX_ITEMS_PER_CATEGORY = 10
MAX_ITEMS = 30
INSTRUCTIONS_MAX = 1000

_HTML = re.compile(r"<[A-Za-z/!?][^>]*>?")
_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)


def _clean(segment):
    return " ".join(_HTML.sub("", segment).split())


# Fixed phrases the AI's templates use for lines that describe the patient's
# situation instead of asking for anything (MindCare AI `template_advice.py`).
# They are shown to the psychologist as notes, never turned into tasks.
_STATUS_LINE = re.compile(
    r"^(?:Current: [\d.]+ hrs"
    r"|Increase by [\d.]+ hrs"
    r"|On target"
    r"|Caffeine OK:.*"
    r"|No alcohol: good"
    r"|.+: not provided \(needs .+\))$",
    re.IGNORECASE,
)


def parse_bundle(bundle):
    """The AI's `recommendation_bundle` (`;`-separated text blocks) as
    `(items, notes)`. Splitting on `;` is a presentation choice, not an AI
    contract: a block that doesn't split stays one item. Status lines become
    `notes` (`{"category", "text"}`); everything else becomes a proposed item. The
    AI never says how often, so every item starts as daily and the psychologist
    adjusts it. Each item's `source_index` is its position in this list, so a
    later edit can still be traced to the AI's wording."""
    items, notes = [], []
    for key, category in BUNDLE_CATEGORIES.items():
        text = (bundle or {}).get(key) or ""
        count = 0
        for raw in text.split(";"):
            segment = _clean(raw)
            if len(_LETTER.findall(segment)) < 3:
                continue
            if _STATUS_LINE.match(segment):
                notes.append({"category": category, "text": segment[:TITLE_MAX]})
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
                    "source_index": len(items),
                }
            )
            count += 1
            if count >= MAX_ITEMS_PER_CATEGORY:
                break
    return items, notes


def items_from_bundle(bundle):
    return parse_bundle(bundle)[0]


def notes_from_bundle(bundle):
    return parse_bundle(bundle)[1]


def dump(value):
    return json.dumps(value, ensure_ascii=False)


FIELDS = ("category", "title", "instructions", "frequency", "times_per_week")


def _same(a, b):
    return all(a[f] == b[f] for f in FIELDS)


def link_sources(proposed, final):
    """The final items with `source_index` filled in. An item the psychologist
    (or an older client) sent without one is matched to the AI item with the
    same category and title, if that one isn't already taken; otherwise it is
    the psychologist's own (`None`). An index that points nowhere is dropped."""
    taken = {
        i["source_index"]
        for i in final
        if isinstance(i.get("source_index"), int)
        and 0 <= i["source_index"] < len(proposed)
    }
    result = []
    for item in final:
        index = item.get("source_index")
        if not (isinstance(index, int) and 0 <= index < len(proposed)):
            index = None
            for position, candidate in enumerate(proposed):
                if (
                    position not in taken
                    and candidate["category"] == item["category"]
                    and candidate["title"] == item["title"]
                ):
                    index = position
                    taken.add(index)
                    break
        result.append({**item, "source_index": index})
    return result


def change_summary(proposed, final):
    """Counts of how the final items differ from the proposal, matched through
    `source_index` (see `link_sources`): unchanged = accepted, traced to an AI
    item but changed = edited, an AI item with nothing left = dropped, an item
    with no AI source = added. Renaming an item is therefore one edit."""
    linked = link_sources(proposed, final)
    accepted = edited = added = 0
    used = set()
    for item in linked:
        index = item["source_index"]
        if index is None:
            added += 1
            continue
        used.add(index)
        if _same(item, proposed[index]):
            accepted += 1
        else:
            edited += 1
    return {
        "accepted": accepted,
        "edited": edited,
        "dropped": len(proposed) - len(used),
        "added": added,
    }


def export_final_items(proposed, final):
    """The psychologist's final items for the training export, de-identified by
    construction. Text appears only for an item kept exactly as the AI wrote it
    (template wording). For an edited or added item only the structure is
    exported (category, frequency, times per week, which AI item it came from,
    which fields changed): what the psychologist typed could hold a name."""
    rows = []
    for item in link_sources(proposed, final):
        index = item["source_index"]
        row = {
            "source_index": index,
            "category": item["category"],
            "frequency": item["frequency"],
            "times_per_week": item["times_per_week"],
        }
        if index is None:
            row["status"] = "added"
        elif _same(item, proposed[index]):
            row["status"] = "kept"
            row["title"] = item["title"]
            row["instructions"] = item["instructions"]
        else:
            row["status"] = "edited"
            row["changed"] = [f for f in FIELDS if item[f] != proposed[index][f]]
        rows.append(row)
    return rows


CONSENT_TEXT = (
    "Allow MindCare to use the AI recommendations written for you, and what your "
    "psychologist changed in them, to improve the AI in the future. This is "
    "separate from receiving recommendations: you get the same care whether you "
    "agree or not. Your name and contact details are never included. You can "
    "withdraw at any time, and your recommendations are then left out of any "
    "future use."
)
