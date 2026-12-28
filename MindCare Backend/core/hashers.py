"""Argon2id password hasher sized for the production server."""

from django.contrib.auth.hashers import Argon2PasswordHasher


class MindCareArgon2Hasher(Argon2PasswordHasher):
    """OWASP's minimum Argon2id profile (19 MiB, 2 passes, 1 lane). Django's
    default takes 100 MiB per login, which four concurrent logins would turn into
    most of a 512 MB instance."""

    time_cost = 2
    memory_cost = 19 * 1024  # KiB
    parallelism = 1
