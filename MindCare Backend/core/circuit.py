"""A small circuit breaker for calls to a service that may be down.

After `threshold` failures in a row the circuit opens: callers fail at once
instead of each waiting out the timeout. After `retry_after` seconds one more
try is allowed; if it fails the circuit opens again. The state is in the
shared cache, so every worker sees it. A cache problem never blocks a call.
"""

import logging

from django.core.cache import cache

logger = logging.getLogger("mindcare.circuit")

# Failures older than this no longer count towards opening.
FAILURE_MEMORY_SECONDS = 300


class CircuitBreaker:
    def __init__(self, name, *, threshold=5, retry_after=60):
        self.name = name
        self.threshold = threshold
        self.retry_after = retry_after
        self._failures = f"circuit:{name}:failures"
        self._open = f"circuit:{name}:open"

    def is_open(self):
        try:
            return bool(cache.get(self._open))
        except Exception:
            return False

    def success(self):
        try:
            cache.delete_many([self._failures, self._open])
        except Exception:
            pass

    def failure(self):
        try:
            cache.add(self._failures, 0, FAILURE_MEMORY_SECONDS)
            if cache.incr(self._failures) >= self.threshold:
                cache.set(self._open, 1, self.retry_after)
                # One failed retry is enough to open it again.
                cache.set(self._failures, self.threshold - 1, FAILURE_MEMORY_SECONDS)
                logger.warning("circuit opened: %s", self.name)
        except Exception:
            pass
