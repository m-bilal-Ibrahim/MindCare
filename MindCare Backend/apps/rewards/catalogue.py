"""The fixed rules of the engagement system (6.13, docs/decisions.md 2026-12-07).

Points, levels, badges and reward vouchers live in code, not in the database, so
every rule is tested and the same on every server. Change a number here and
nothing else. No premium content is gated (the premium model is undecided).
"""

from django.db import models

# --- events ---------------------------------------------------------------


class PointEvent(models.TextChoices):
    CHECK_IN = "check_in", "Daily mood check-in"
    JOURNAL = "journal", "Journal entry"
    TASK = "task", "Care-plan task done"
    WELLNESS = "wellness", "Wellness practice done"
    SESSION = "session", "Therapy session completed"
    CORRECTION = "correction", "Correction by an admin"


POINTS = {
    PointEvent.CHECK_IN: 10,
    PointEvent.JOURNAL: 5,
    PointEvent.TASK: 5,
    PointEvent.WELLNESS: 5,
    PointEvent.SESSION: 50,
}

# Tasks and wellness practices together can earn this much on one local day, so a
# long list of trivial tasks can't be farmed.
DAILY_CAPPED_EVENTS = (PointEvent.TASK, PointEvent.WELLNESS)
DAILY_CAP = 40

# --- levels ---------------------------------------------------------------

# (level, total XP needed). Levels never go down.
LEVELS = [
    (1, 0),
    (2, 50),
    (3, 150),
    (4, 300),
    (5, 500),
    (6, 800),
    (7, 1200),
    (8, 1700),
    (9, 2400),
    (10, 3200),
]
MAX_LEVEL = LEVELS[-1][0]


def level_for(xp):
    level = 1
    for number, needed in LEVELS:
        if xp >= needed:
            level = number
    return level


def xp_for_level(level):
    return dict(LEVELS)[level]


# --- reward vouchers -------------------------------------------------------

# Reaching the level grants one single-use discount on a session payment.
VOUCHER_LEVELS = {3: 5, 5: 10, 8: 15, 10: 20}  # level -> percent
VOUCHER_DAYS = 90
MIN_PAYABLE_PKR = 100  # the platform's minimum session fee

# --- badges ----------------------------------------------------------------


class Badge(models.TextChoices):
    FIRST_CHECK_IN = "first_check_in", "First check-in"
    STREAK_3 = "streak_3", "3-day streak"
    STREAK_7 = "streak_7", "7-day streak"
    STREAK_30 = "streak_30", "30-day streak"
    FIRST_JOURNAL = "first_journal", "First journal entry"
    FIRST_WELLNESS = "first_wellness", "First wellness practice"
    TASKS_10 = "tasks_10", "10 care-plan tasks"
    FIRST_SESSION = "first_session", "First therapy session"
    SESSIONS_5 = "sessions_5", "5 therapy sessions"
    LEVEL_3 = "level_3", "Level 3"
    LEVEL_5 = "level_5", "Level 5"
    LEVEL_10 = "level_10", "Level 10"


# code -> (description, kind of rule, threshold)
BADGE_RULES = {
    Badge.FIRST_CHECK_IN: ("Complete your first daily check-in.", "count_check_in", 1),
    Badge.STREAK_3: ("Be active 3 days in a row.", "streak", 3),
    Badge.STREAK_7: ("Be active 7 days in a row.", "streak", 7),
    Badge.STREAK_30: ("Be active 30 days in a row.", "streak", 30),
    Badge.FIRST_JOURNAL: ("Write your first journal entry.", "count_journal", 1),
    Badge.FIRST_WELLNESS: (
        "Finish your first wellness practice.",
        "count_wellness",
        1,
    ),
    Badge.TASKS_10: ("Complete 10 care-plan tasks.", "count_task", 10),
    Badge.FIRST_SESSION: ("Attend your first therapy session.", "count_session", 1),
    Badge.SESSIONS_5: ("Attend 5 therapy sessions.", "count_session", 5),
    Badge.LEVEL_3: ("Reach level 3.", "level", 3),
    Badge.LEVEL_5: ("Reach level 5.", "level", 5),
    Badge.LEVEL_10: ("Reach level 10.", "level", 10),
}
