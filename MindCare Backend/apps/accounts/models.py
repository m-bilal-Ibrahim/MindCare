"""Database models for the accounts app: the custom User model and roles."""

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models

from core.fields import PersonNameField
from core.models import ValidatedModelMixin


class Role(models.TextChoices):
    PATIENT = "patient", "Patient"
    PSYCHOLOGIST = "psychologist", "Psychologist"
    ADMIN = "admin", "Admin"
    NGO = "ngo", "NGO"


class ApprovalStatus(models.TextChoices):
    APPROVED = "approved", "Approved"
    PENDING = "pending", "Pending"
    REJECTED = "rejected", "Rejected"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, *, full_name, role, **extra_fields):
        return self._create_user(
            email, password, full_name=full_name, role=role, **extra_fields
        )

    def create_superuser(
        self, email, password=None, *, full_name="Super Admin", **extra_fields
    ):
        # Superusers are always admins, regardless of what a caller passes in —
        # this is the system's bootstrap mechanism for its first super-admin.
        extra_fields["role"] = Role.ADMIN
        extra_fields["approval_status"] = ApprovalStatus.APPROVED
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["is_super_admin"] = True
        return self._create_user(email, password, full_name=full_name, **extra_fields)


class User(ValidatedModelMixin, AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    # Column stays 255; the name rule caps new values at 100 (validation-rules.md).
    full_name = PersonNameField(max_length=255, label="Full name")
    role = models.CharField(max_length=20, choices=Role.choices)
    approval_status = models.CharField(
        max_length=20, choices=ApprovalStatus.choices, default=ApprovalStatus.APPROVED
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_super_admin = models.BooleanField(default=False)
    # Set when the user declared "I am 18 or older" at public registration
    # (docs/decisions.md, 2026-09-26). NULL for createsuperuser accounts.
    adult_confirmed_at = models.DateTimeField(null=True, blank=True)
    # Written only for psychologists (Phase 3 activity tracking, at most every
    # 15 minutes); shown to patients only as a band, never as a timestamp.
    last_active_at = models.DateTimeField(null=True, blank=True)
    # Set when a super-admin creates an admin with a one-time temporary password;
    # cleared by POST /accounts/password/change/. While set, admin endpoints
    # answer 403 password_change_required (docs/decisions.md, 2026-10-15).
    must_change_password = models.BooleanField(default=False)
    # When an admin approved/rejected the account, and when it was last
    # deactivated (NULL once reactivated). Shown on the admin Overview.
    reviewed_at = models.DateTimeField(null=True, blank=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name", "role"]

    def __str__(self):
        return self.email


class SignupEmailCode(models.Model):
    """A one-time 6-digit code proving someone owns an address they are signing up
    with (docs/decisions.md, 2026-12-27). Same rules as PasswordResetCode; there
    is no user yet, so it is keyed by the address. Deleted after a day."""

    email = models.EmailField(max_length=254)
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["email", "created_at"])]

    def __str__(self):
        return f"Sign-up code #{self.pk}"


class PasswordResetCode(models.Model):
    """A one-time 6-digit reset code (docs/decisions.md, 2026-10-19). Only its
    hash is stored. Valid for 15 minutes and 5 wrong tries; a new request
    supersedes older codes. Rows are kept for an hour so the per-email limit
    (3 an hour) can be counted, then deleted."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="password_reset_codes"
    )
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    # Set when the code is used, superseded, or dies after too many tries.
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "created_at"])]

    def __str__(self):
        return f"Reset code #{self.pk}"


class AdminInvite(models.Model):
    """An emailed link a new admin uses to set their own password
    (docs/decisions.md, 2026-12-29). Only the SHA-256 of the token is stored.
    One use, 48 hours; resending or revoking closes the older ones."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="admin_invites"
    )
    token_hash = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Admin invite #{self.pk}"
