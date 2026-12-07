"""Database models for engagement and rewards (6.13, docs/decisions.md 2026-12-07).

The point ledger is the record: one row per earned award, with a unique key so
the same event can never pay twice. Totals, levels and streaks are derived from
it. Nothing here holds health data: the ledger says "a check-in happened on this
day", never what was in it. Patient only; psychologists never see any of it.
"""

from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.rewards.catalogue import Badge, PointEvent
from core.fields import FreeTextField
from core.models import ValidatedModelMixin

REASON_MIN = 10
REASON_MAX = 200


class PatientProgress(models.Model):
    patient = models.OneToOneField(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="rewards_progress",
    )
    # False = the patient switched engagement off: nothing is shown or earned.
    enabled = models.BooleanField(default=True)
    total_xp = models.PositiveIntegerField(default=0)
    level = models.PositiveSmallIntegerField(default=1)
    longest_streak = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "patient progress"

    def __str__(self):
        return f"Progress of patient {self.patient_id}: level {self.level}"


class PointEntry(ValidatedModelMixin, models.Model):
    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="point_entries",
    )
    event = models.CharField(max_length=12, choices=PointEvent.choices)
    # What earned it: the task or practice id; 0 for once-a-day events.
    source_id = models.PositiveBigIntegerField(default=0)
    local_date = models.DateField()
    # Corrections may be negative; everything else is positive.
    points = models.SmallIntegerField()
    reason = FreeTextField(
        label="Reason",
        min_length=REASON_MIN,
        rule_max_length=REASON_MAX,
        blank=True,
        default="",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "event", "source_id", "local_date"],
                condition=~Q(event="correction"),
                name="rewards_one_award_per_event",
            )
        ]
        indexes = [models.Index(fields=["patient", "local_date"])]

    def __str__(self):
        return f"{self.event} {self.points:+d} ({self.local_date})"


class BadgeAward(models.Model):
    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="badge_awards",
    )
    code = models.CharField(max_length=20, choices=Badge.choices)
    awarded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["awarded_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "code"], name="rewards_one_badge_each"
            )
        ]

    def __str__(self):
        return f"{self.code} for patient {self.patient_id}"


class RewardVoucher(models.Model):
    """A single-use discount on one session payment, unlocked by a level. It is
    'in use' while a payment that carries it is open or paid, and free again when
    that payment expires or is refunded (see selectors.voucher_state)."""

    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="reward_vouchers",
    )
    level = models.PositiveSmallIntegerField()
    percent = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "level"], name="rewards_one_voucher_per_level"
            )
        ]

    def __str__(self):
        return f"{self.percent}% voucher for patient {self.patient_id}"
