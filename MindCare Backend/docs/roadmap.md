# Roadmap

Backend build order, in dependency order. Each phase builds on the ones before it.
Update the status column as phases land. Since 2026-10-08, work is planned and
reported by the official module list (@modules.md, status in @status/module-tracker.md);
this table stays as the backend's dependency order. See @architecture.md for the module layout
and @decisions.md for the reasoning behind scope and ordering choices.

| Phase | Scope | Status |
|-------|-------|--------|
| 0 | Project scaffolding | Done |
| 1 | Auth/RBAC: custom `User` model, JWT auth with rotation + blacklisting, RBAC permission classes, auth audit logging, Django admin panel for approving pending accounts | Done |
| 2 | Patient, Psychologist & NGO profiles; patient privacy (pseudonym, `is_profile_public`, display-identity selector); `GET /stats/public/` | Done (PR #20) |
| 2.5 | Admin Management (see below) | Not started |
| 3 | Psychologist ↔ Patient relationship (request / accept / decline / cancel / expire / end), directory, recent psychologists, accepting switch, last-active bands; spec `docs/superpowers/specs/2026-10-05-phase3-relationships-design.md` | In progress |
| 4 | Appointments & sessions (Zoom metadata) | Not started |
| 5 | Journals & psychologist notes — first PHI-sensitive module. **The DB-backed PHI access audit trail must ship before or with this phase** (see @decisions.md) | Not started |
| 6 | AI recommendation workflow (backend side): psychologist approval gate, stub endpoint calling the separate AI service | Not started |
| 7 | Wearable data ingestion (6.5). Built without Celery: the App uploads over HTTPS every few minutes | Backend done (6.5, 2026-12-14); band firmware, App and Web screens pending |
| 8 | Automated reports | On-demand reports done (6.14, 2026-11-23); scheduled weekly reports need a scheduler; sensor indicators done (6.5) |
| 9 | Payments (Stripe) | Backend done (6.11, 2026-12-03), test mode; Web and App screens pending |
| 10 | Notifications (Firebase Cloud Messaging); also adds email verification, deliberately deferred from Phase 1 | Not started |
| 11 | Communities (creator approval + moderation) | Backend done (6.8, 2026-12-01); Web and App screens pending |
| 12 | NGO onboarding | Not started |
| 13 | Emergency assistance — detection thresholds and escalation rules need real design discussion; do not invent them | Not started |
| 14 | Rewards / XP / badges | Not started |
| 15 | Daily challenges — only if time remains | Not started |

## Phase 2.5: Admin Management

Replaces the Phase 1 stopgap (approving pending accounts through the Django admin
panel) with real API endpoints, and delivers the super-admin workflow deferred from
Phase 1 (see @decisions.md, 2026-09-15).

- **Approval-workflow endpoints** for pending psychologist and NGO accounts:
  list pending accounts, approve, reject.
- **Credential change → re-review:** approved psychologists and NGOs can't edit
  their credential fields (locked in Phase 2; see @decisions.md). This phase adds a
  flow where they request a change, an admin reviews it, and on approval the new
  values replace the old ones, alongside the approval endpoints above.
- **Super-admin workflow:** a super-admin creates sub-admin accounts, promotes a
  sub-admin to super-admin, and may demote themselves.
- **Invariant:** at least one super-admin must always exist. The check is done
  atomically (inside the same transaction as the demotion, with row locking) so
  two concurrent demotions cannot leave the system with zero super-admins.
- **Credential document upload** (*psychologists: shipped 2026-10-11 with module 6.2,
  storage and audit in the Phase 1 foundations PR; NGO documents still open*) (deferred from Phase 2, which ships text
  credentials only): psychologists upload license / degree certificates and NGOs
  their registration certificate, for admin review. Includes the
  `integrations/storage_client/` integration (private object storage; Render's disk
  is temporary), short-lived signed URLs for admin-only access, and file type and
  size validation. Any new dependency this needs (e.g. a storage SDK) is proposed
  for approval in this phase.

## Unscheduled

Features from @project-vision.md that are part of the product but **not yet
assigned to a phase**. Listed here so they aren't lost. Assign each one a phase
when its turn comes.

- **Motivation Corner** (@project-vision.md §20): **text quotes shipped 2026-10-08**
  (`apps/motivation`, admin-managed, `GET /motivation/quotes/` and `/random/`).
  Still to do: periodic reminders (needs Phase 10 notifications) and opt-in
  religious content (Quran / Hadith, with audio) in its own model. The religious
  preference is GDPR Art. 9 special-category data; see @decisions.md.
- **AI Chat Assistant** (@project-vision.md §14): patient-side supportive chat
  (explicitly not a replacement for a psychologist) and a more advanced
  psychologist-side assistant. Backend side is integration with the separate AI
  service.
- **Phone-number login**: logging in with a phone number instead of email, for all
  roles. Needs its own unique, verified field on `User`. It is **not**
  `PatientProfile.phone_number`, which is contact-only (see @decisions.md). Pairs
  naturally with Phase 10's verification work.
- **Misconduct reports** (both directions; scheduled after Phase 3): the moderation
  app owns report records and submission; Phase 2.5 admin tools own review, dismiss
  and ban (see @decisions.md, 2026-10-06).
