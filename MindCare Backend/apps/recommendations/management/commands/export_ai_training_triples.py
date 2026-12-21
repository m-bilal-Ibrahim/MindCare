"""Export de-identified AI recommendation triples for future model training
(docs/decisions.md, 2026-09-27 and 2026-12-08), one JSON object per line:

    python manage.py export_ai_training_triples > triples.jsonl
    python manage.py export_ai_training_triples --output triples.jsonl

Only approved or rejected drafts of patients who agreed to training use (when
the draft was finalised and still today) are exported. Run it locally by hand;
the file holds health data, so keep it private and never commit it. Retraining
itself is not part of this module.
"""

import json

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.recommendations.selectors import training_export_rows


class Command(BaseCommand):
    help = "Export de-identified, consented AI recommendation triples as JSON lines."

    def add_arguments(self, parser):
        parser.add_argument("--output", help="Write to this file instead of stdout.")

    def handle(self, *args, **options):
        # The export decrypts health data, so it leaves an audit row first (no
        # row, no export). There is no user: the actor is recorded as "system".
        with transaction.atomic():
            record_access(
                actor=None,
                action=AuditAction.DOWNLOAD,
                resource_type=AuditResource.AI_DRAFT,
                resource_id="training_export",
            )
        lines = (
            json.dumps(row, ensure_ascii=False, default=str)
            for row in training_export_rows()
        )
        count = 0
        if options["output"]:
            with open(options["output"], "w", encoding="utf-8") as out:
                for line in lines:
                    out.write(line + "\n")
                    count += 1
            self.stderr.write(f"Exported {count} triple(s).")
        else:
            for line in lines:
                self.stdout.write(line)
                count += 1
            self.stderr.write(f"Exported {count} triple(s).")
