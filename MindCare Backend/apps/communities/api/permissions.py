from django.conf import settings
from rest_framework.permissions import BasePermission

from core.permissions import IsApprovedPsychologist, IsPatient


class IsPatientOrCommunityPsychologist(BasePermission):
    """Patients; and approved, active psychologists while
    COMMUNITY_PSYCHOLOGISTS_ENABLED is on."""

    def has_permission(self, request, view):
        if IsPatient().has_permission(request, view):
            return True
        return (
            settings.COMMUNITY_PSYCHOLOGISTS_ENABLED
            and IsApprovedPsychologist().has_permission(request, view)
        )
