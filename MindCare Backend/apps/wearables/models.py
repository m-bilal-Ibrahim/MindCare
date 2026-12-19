"""Database models for 6.5 sensor monitoring (docs/decisions.md, 2026-12-14).

A band measures heart rate, breathing rate and steps (motion). It reaches the
backend through the patient's App, so there are no device credentials here.

Every measurement is encrypted at rest: minute samples are grouped into one row
per patient per UTC hour, daily summaries into one row per local day. Encrypted
columns can't be filtered or summed, so only the patient and the time are plain.
Minute samples are kept 90 days, summaries and sleep logs 365.
"""

from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

from core.encryption import EncryptedTextField
from core.models import ValidatedModelMixin

MINUTE_RETENTION_DAYS = 90
SUMMARY_RETENTION_DAYS = 365

DEVICE_ID_MESSAGE = (
    "Device ID must be 6-64 characters: letters, numbers, colons, hyphens and "
    "underscores."
)
DEVICE_ID_VALIDATOR = RegexValidator(
    r"\A[A-Za-z0-9:_-]{6,64}\Z", message=DEVICE_ID_MESSAGE
)
FIRMWARE_MESSAGE = (
    "Firmware version must be 1-20 characters: letters, numbers, dots, hyphens "
    "and underscores."
)
FIRMWARE_VALIDATOR = RegexValidator(
    r"\A[A-Za-z0-9._-]{1,20}\Z", message=FIRMWARE_MESSAGE
)

# Goals are targets someone chooses, not medical thresholds.
STEPS_GOAL_MIN, STEPS_GOAL_MAX = 500, 100_000
SLEEP_GOAL_MIN, SLEEP_GOAL_MAX = 1, 16


class SensorConsent(models.Model):
    """One row per patient: may the backend keep sensor data, and may their
    current psychologist see it. Off until the patient turns it on."""

    patient = models.OneToOneField(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="sensor_consent",
    )
    granted = models.BooleanField(default=False)
    version = models.CharField(max_length=20)
    granted_at = models.DateTimeField(null=True)
    withdrawn_at = models.DateTimeField(null=True)

    def __str__(self):
        return f"Sensor consent of patient {self.patient_id}"


class SensorDevice(ValidatedModelMixin, models.Model):
    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="sensor_devices",
    )
    identifier = models.CharField(max_length=64, validators=[DEVICE_ID_VALIDATOR])
    name = models.CharField(max_length=40, blank=True, default="")
    firmware_version = models.CharField(
        max_length=20, blank=True, default="", validators=[FIRMWARE_VALIDATOR]
    )
    battery_percent = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    paired_at = models.DateTimeField()
    last_synced_at = models.DateTimeField(null=True, blank=True)
    # The last day an upload was written to the audit trail (once a day).
    last_audit_on = models.DateField(null=True, blank=True)
    unpaired_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-paired_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["patient"],
                condition=models.Q(unpaired_at__isnull=True),
                name="wearables_one_active_device",
            )
        ]

    def __str__(self):
        return f"Sensor device #{self.pk}"


class SensorHour(models.Model):
    """Minute samples of one UTC hour: encrypted JSON
    {"minute": [heart_rate, breathing_rate, steps]}, built by the server."""

    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="sensor_hours",
    )
    hour_start = models.DateTimeField(db_index=True)
    data = EncryptedTextField()

    class Meta:
        ordering = ["hour_start"]
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "hour_start"], name="wearables_one_row_per_hour"
            )
        ]

    def __str__(self):
        return f"Sensor hour #{self.pk}"


class SensorDay(models.Model):
    """The summary of one local day (the patient's timezone): encrypted JSON."""

    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="sensor_days",
    )
    local_date = models.DateField(db_index=True)
    data = EncryptedTextField()

    class Meta:
        ordering = ["local_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "local_date"], name="wearables_one_row_per_day"
            )
        ]

    def __str__(self):
        return f"Sensor day #{self.pk} ({self.local_date})"


class SleepLog(models.Model):
    """Hours the patient says they slept the night before `local_date` (the band
    can't measure sleep reliably). Encrypted."""

    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="sleep_logs",
    )
    local_date = models.DateField(db_index=True)
    hours = EncryptedTextField()

    class Meta:
        ordering = ["local_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "local_date"], name="wearables_one_sleep_per_day"
            )
        ]

    def __str__(self):
        return f"Sleep log #{self.pk} ({self.local_date})"


class GoalSource(models.TextChoices):
    PATIENT = "patient", "Patient"
    PSYCHOLOGIST = "psychologist", "Psychologist"


class SensorGoal(ValidatedModelMixin, models.Model):
    """A daily step and sleep target. The current psychologist's overrides the
    patient's own. `psychologist` says who set the psychologist row."""

    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="sensor_goals",
    )
    source = models.CharField(max_length=20, choices=GoalSource.choices)
    psychologist = models.ForeignKey(
        "psychologists.PsychologistProfile",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="+",
    )
    daily_steps = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(STEPS_GOAL_MIN),
            MaxValueValidator(STEPS_GOAL_MAX),
        ],
    )
    sleep_hours = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(SLEEP_GOAL_MIN),
            MaxValueValidator(SLEEP_GOAL_MAX),
        ],
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "source"], name="wearables_one_goal_per_source"
            )
        ]

    def __str__(self):
        return f"Sensor goal of patient {self.patient_id} ({self.source})"
