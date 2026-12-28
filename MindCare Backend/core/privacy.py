"""k-anonymity (docs/decisions.md, 2026-12-28): a number or a combination of
traits that fits fewer than K people can point at one of them."""

from collections import defaultdict

from django.conf import settings

K = 5
SUPPRESSED = f"<{K}"

AGE_BANDS = ((18, 24), (25, 34), (35, 44), (45, 49))


def small_count(value):
    """1 to 4 is shown as "<5". Zero says nobody, so it stays 0."""
    if settings.ADMIN_SUPPRESS_SMALL_COUNTS and 0 < value < K:
        return SUPPRESSED
    return value


def age_band(age):
    for low, high in AGE_BANDS:
        if low <= age <= high:
            return f"{low}-{high}"
    return None


def k_anonymous(rows, *, key, person):
    """The rows whose `key` combination is shared by at least K different
    people; the others are dropped."""
    people = defaultdict(set)
    for row in rows:
        people[key(row)].add(person(row))
    return [row for row in rows if len(people[key(row)]) >= K]
