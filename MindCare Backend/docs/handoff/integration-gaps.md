# Handoff: integration gaps (backend done 2026-12-27)

All paths are under `/api/v1/`. Field rules and messages: `docs/validation-rules.md`.

## Web and App

| What | Endpoint |
|---|---|
| Sign-up code | `POST accounts/register/email-code/` `{email, role}` -> `{detail, resend_in}`; `POST .../verify/` `{email, code}`; then `accounts/register/` with `email_code`. **404 = switched off, skip the step** |
| Email refusals | 400 on `email`: show the message as is |

**The App has no code step yet, so App sign-up fails with `Verify your email again.` until it
adds one or the backend sets `REQUIRE_SIGNUP_EMAIL_CODE=false`.**

## App (patient)

| What | Endpoint |
|---|---|
| Reschedule | `POST appointments/sessions/{id}/reschedule/` `{starts_at}` -> the session, status `requested` |
| Cancel with a note | `POST appointments/sessions/{id}/cancel/` `{note}` (optional) |
| Journal mood | `journals/entries/` `mood` 1-5 |
| Exercises done | `GET rewards/me/` -> `exercises_completed` |
| Past care plans | `GET recommendations/care-plans/` (entries with `can_track: false`); already existed |
| Hospitals | `GET emergency/resources/` adds `opening_hours`, `latitude`, `longitude` (any may be empty; work out distance on the phone) |
| Download my data | `POST patients/me/export/` `{password}` -> JSON file |
| Delete my account | `GET/POST/DELETE patients/me/deletion-request/` (`POST {password}`) |

## Web (psychologist)

| What | Endpoint |
|---|---|
| Search patients | `GET relationships/patients/?search=name` |
| Open a conversation from a patient | `patient_id` on `relationships/patients/`; `relationship_id` on `messaging/conversations/` (null once care ended) |
| Why a patient cancelled | `cancel_note` on sessions (`appointments/psychologist/sessions/?view=past`) |

## Web (admin)

| What | Endpoint |
|---|---|
| Helplines | `GET/POST emergency/admin/helplines/`, `GET/PATCH/DELETE .../{id}/` (DELETE deactivates) |
| Hospitals | the same under `emergency/admin/hospitals/` |
| Payments | each row has `patient: {display_name, is_real_name}` |
| Psychologists | each row has `specializations` |
| Overview | `accounts/admin/overview/?days=30&weeks=12` adds `sessions_per_day`, `top_communities` |
| Deletion requests | `GET patients/admin/deletion-requests/`; `POST .../{id}/complete/` `{confirm: true}` (**cannot be undone**); `POST .../{id}/decline/` |
