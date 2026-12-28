"""Request log and JSON compression (docs/decisions.md, 2026-12-28)."""

import json
import logging
import time

from django.middleware.gzip import GZipMiddleware

request_logger = logging.getLogger("mindcare.request")


class RequestLogMiddleware:
    """One JSON line per request, so P95 latency can be computed from the host's
    logs. `route` is the URL pattern, never the path: no ids, query strings,
    users or bodies are logged."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.perf_counter()
        response = self.get_response(request)
        match = request.resolver_match
        request_logger.info(
            json.dumps(
                {
                    "event": "request",
                    "method": request.method,
                    "route": match.route if match else "unmatched",
                    "status": response.status_code,
                    "ms": round((time.perf_counter() - started) * 1000, 1),
                }
            )
        )
        return response


# Responses here carry tokens, one-time secrets or CSRF tokens: never compressed,
# so their size says nothing about the secret (BREACH).
UNCOMPRESSED_PREFIXES = ("/api/v1/accounts/", "/admin/")


class JSONGZipMiddleware(GZipMiddleware):
    """Gzip for JSON answers only."""

    def process_response(self, request, response):
        if request.path.startswith(UNCOMPRESSED_PREFIXES):
            return response
        content_type = response.get("Content-Type", "")
        if not content_type.startswith(("application/json", "application/vnd.oai")):
            return response
        return super().process_response(request, response)
