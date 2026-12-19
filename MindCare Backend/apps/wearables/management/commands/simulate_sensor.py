"""A fake band for development: sends minute readings through the real API.

    DEMO_PASSWORD=... python manage.py simulate_sensor --email demo.patient.hina@example.com

Logs in as the patient, turns sharing on, pairs a fake band and uploads the last
`--minutes` minutes (default 60, at most 500) of made-up readings, so the whole
upload path (login, consent, pairing, validation, summaries, reminders) is
exercised exactly as the App would. Local servers only: it refuses any other
host. The password comes from DEMO_PASSWORD and is never printed; no readings
are printed either, only counts.
"""

import json
import os
import random
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

from django.core.management.base import BaseCommand, CommandError

from apps.wearables.models import MINUTE_RETENTION_DAYS  # noqa: F401
from apps.wearables.services import CONSENT_VERSION, MAX_SAMPLES

LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "::1"}
DEVICE_ID = "SIM-BAND-0001"


def _call(base, method, path, body=None, token=None):
    request = urllib.request.Request(
        base + path,
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read() or b"{}")
        except ValueError:
            return exc.code, {}
    except urllib.error.URLError as exc:
        raise CommandError(f"Could not reach {base}: {exc.reason}") from exc


class Command(BaseCommand):
    help = "Upload fake band readings for a patient to a LOCAL server."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="A patient's email.")
        parser.add_argument("--base-url", default="http://127.0.0.1:8000")
        parser.add_argument("--minutes", type=int, default=60)
        parser.add_argument(
            "--walking",
            action="store_true",
            help="Make the readings look like a walk (more steps).",
        )

    def handle(self, *args, email, base_url, minutes, walking, **options):
        host = urlparse(base_url).hostname or ""
        if host not in LOCAL_HOSTS:
            raise CommandError("This command only talks to a local server.")
        if not 1 <= minutes <= MAX_SAMPLES:
            raise CommandError(f"--minutes must be 1 to {MAX_SAMPLES}.")
        password = os.environ.get("DEMO_PASSWORD", "")
        if not password:
            raise CommandError("Set the DEMO_PASSWORD environment variable first.")
        base = base_url.rstrip("/") + "/api/v1/"

        code, body = _call(
            base, "POST", "accounts/login/", {"email": email, "password": password}
        )
        if code != 200 or "access" not in body:
            raise CommandError(f"Login failed ({code}).")
        token = body["access"]
        code, _ = _call(
            base,
            "PUT",
            "wearables/consent/",
            {"granted": True, "version": CONSENT_VERSION},
            token,
        )
        if code != 200:
            raise CommandError(f"Consent failed ({code}): is this a patient?")
        code, _ = _call(
            base,
            "POST",
            "wearables/device/",
            {"device_id": DEVICE_ID, "name": "Simulated band"},
            token,
        )
        if code not in (200, 201):
            raise CommandError(f"Pairing failed ({code}).")

        rng = random.Random()
        now = datetime.now(UTC).replace(second=0, microsecond=0)
        samples = []
        for back in range(minutes - 1, -1, -1):
            samples.append(
                {
                    "at": (now - timedelta(minutes=back)).isoformat(),
                    "heart_rate": rng.randint(90, 115)
                    if walking
                    else rng.randint(60, 78),
                    "breathing_rate": rng.randint(17, 22)
                    if walking
                    else rng.randint(12, 16),
                    "steps": rng.randint(60, 110) if walking else 0,
                }
            )
        code, result = _call(
            base,
            "POST",
            "wearables/readings/",
            {"device_id": DEVICE_ID, "battery_percent": 90, "samples": samples},
            token,
        )
        if code != 200:
            raise CommandError(f"Upload failed ({code}).")
        self.stdout.write(
            self.style.SUCCESS(
                f"Uploaded {minutes} samples: {result['accepted']} accepted, "
                f"{result['duplicates']} duplicates, {len(result['rejected'])} rejected."
            )
        )
