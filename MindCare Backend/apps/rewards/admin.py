"""Django admin for rewards (6.13): read-only, plus an audited points correction.

Admins can't edit or delete the ledger. A fix is a new, visible correction entry
with a reason, written through the service so it is audited and the level and
badges follow.
"""

from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from apps.patients.models import PatientProfile
from apps.rewards import services
from apps.rewards.catalogue import PointEvent
from apps.rewards.models import PatientProgress, PointEntry
from core.exceptions import DomainValidationError


class CorrectionForm(forms.ModelForm):
    class Meta:
        model = PointEntry
        fields = ["patient", "points", "reason"]


@admin.register(PointEntry)
class PointEntryAdmin(admin.ModelAdmin):
    list_display = ["id", "patient", "event", "points", "local_date"]
    list_filter = ["event"]
    readonly_fields = ["event", "source_id", "local_date", "created_at"]

    def get_form(self, request, obj=None, **kwargs):
        if obj is None:
            kwargs["form"] = CorrectionForm
        return super().get_form(request, obj, **kwargs)

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        try:
            entry = services.add_correction(
                admin=request.user,
                patient_profile=PatientProfile.objects.get(pk=obj.patient_id),
                points=obj.points,
                reason=obj.reason,
                ip=request.META.get("REMOTE_ADDR"),
            )
        except DomainValidationError as exc:
            raise ValidationError(exc.errors) from exc
        obj.pk = entry.pk
        obj.event = PointEvent.CORRECTION


@admin.register(PatientProgress)
class PatientProgressAdmin(admin.ModelAdmin):
    list_display = ["patient", "level", "total_xp", "enabled"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
