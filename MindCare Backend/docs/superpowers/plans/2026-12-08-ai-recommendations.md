# 6.6 AI recommendations with therapy sessions (backend): implementation plan

Status: **draft, awaiting approval** (2026-12-08). Interview answers: all recommended defaults.
Web and App screens are the partners'. Related decisions: `docs/decisions.md` 2026-09-27
(stored triple and separate training consent; age gate 18-50), 2026-11-19 (care plan).

## Flow
psychologist opens a CURRENT patient -> fills the AI form -> backend checks the age gate
(DOB on file, 18-50, whole years, calculated now) **before** any AI call -> calls
`apps.ai.services.predict_anxiety_risk` -> stores a draft (input snapshot + raw AI response) ->
backend splits the bundle on `;` into proposed items (exercise / sleep / diet) -> psychologist
edits, drops or adds items -> **approves** (items become care-plan goals/tasks through the existing
plan services, so versions and audit apply) or **rejects** (reason required, nothing lands) ->
the final version is stored as the third part of the triple.

## Design
- New models in `apps/recommendations` (migration, encrypted fields, no Django admin for content):
  - `AIDraft`: relationship pair (patient, psychologist), `status` (draft / approved / rejected),
    `ai_used` + `ai_skip_reason` (`no_date_of_birth` / `outside_validated_age_range`), encrypted
    `input_snapshot`, encrypted `ai_response` (raw, exactly as returned), encrypted
    `final_version` (items as approved), `change_summary` (readable counts: accepted / edited /
    dropped / added), `reject_reason` (fixed choices) + encrypted note, `training_consent`
    (snapshot of the patient's consent at finalisation), timestamps, `expires_at` (30 days).
  - Manual-only (ineligible) patients: no AI call; AI fields empty, not placeholders; the
    psychologist still uses the normal care-plan editor. The draft endpoint answers 400 with the reason.
  - One open draft per pair (partial unique constraint); an old one must be finalised or discarded.
  - Consent: new patient-owned `TrainingConsent` (patient, wording `version`, `granted`, timestamps),
    off by default, never needed for recommendations, withdrawable any time.
- Services: `create_draft`, `update_items`, `approve`, `reject`, `discard`, `get`/`list`
  (selectors), plus consent `get/set`. Approval reuses `create_goal` / `create_task` (one goal per
  category, one task per item), atomically. Every read and write audited. Health data never logged.
- Training export: management command `export_ai_training_triples`, only finalised triples whose
  consent was granted and not later withdrawn; de-identified JSONL (no ids, names, exact dates).
  Retraining pipeline stays out of scope (decisions.md: deliberately undecided).
- Old `/ai/anxiety-prediction/` unchanged.

## Endpoints (all under `/api/v1/recommendations/`)
- `POST psychologist/patients/<relationship_id>/ai-drafts/` create (form body = existing AI form)
- `GET  psychologist/patients/<relationship_id>/ai-drafts/` list; `GET .../<draft_id>/` detail
- `PATCH .../<draft_id>/` edit items; `POST .../<draft_id>/approve/`, `/reject/`; `DELETE` = discard
- `GET/PUT patient/ai-training-consent/` (patients only)
Same throttle class as the AI endpoint on create. Schema documented for drf-spectacular strict.

## Checklist (module bullets)
- AI recommends exercises, sleep, diet from form data: done on this module. **Sensor data deferred to 6.5.**
- AI learns from approval/update: triple stored with change summary and consent-filtered export; model retraining not built.
- Psychologist approves or updates: done, lands in the care plan.

## Tests
`apps/recommendations/tests/`: age gate (no DOB, 17, 18, 50, 51; AI never called when ineligible), triple
fields stay distinct, approve lands goals/tasks and a plan version, reject lands nothing, one-open-draft,
expiry, ownership (current patient only, other psychologist 403/404), consent default/withdraw, export
excludes non-consented, no health data in logs, AI unavailable (503), schema. Run serially with `-W error`.

## Docs and hand-off
`decisions.md` (final entry), `module-reference.md`, `module-tracker.md` 6.6, `docs/handoff/ai-recommendations.md`
(new section), validation-rules rows, Postman, and ready-to-send prompts for the AI member (confirm
`/patient-summary` contract unchanged, export format) and the Web/App members (draft review screen, consent toggle).

## Not included
Sensor inputs (6.5), retraining/evaluation, patient-visible AI output, premium content, AI chat (6.7).
