"""Turns community service errors into API responses, so views stay thin."""

from django.http import Http404
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.communities.exceptions import Forbidden, NotFound
from core.exceptions import DomainValidationError


class CommunityErrorsMixin:
    def handle_exception(self, exc):
        if isinstance(exc, NotFound):
            exc = Http404()
        elif isinstance(exc, Forbidden):
            exc = PermissionDenied(exc.message, code=exc.code)
        elif isinstance(exc, DomainValidationError):
            exc = ValidationError(exc.errors, code=exc.code)
        return super().handle_exception(exc)
