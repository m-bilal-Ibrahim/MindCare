"""Errors raised by community services; the API layer maps them to 404 / 403
(core.exceptions.DomainValidationError is the 400)."""


class NotFound(Exception):
    """Doesn't exist, or this person may not know that it exists."""


class Forbidden(Exception):
    def __init__(self, message, *, code="forbidden"):
        super().__init__(message)
        self.message = message
        self.code = code
