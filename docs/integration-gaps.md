# Integration gaps (MindCare App ↔ Backend)

Found while wiring the patient App to the real API. Nothing here is worked around in
the App: the feature is hidden, says it isn't available, or shows an empty state.

The backend has since added reschedule, cancel note, journal mood, exercise count, past
care plans, hospital hours and location, data export and account deletion (see
`MindCare Backend/docs/handoff/integration-gaps.md`). The App does not use them yet.

## Missing in the backend

| Screen | Endpoint | What's needed |
|---|---|---|
| Peer talk | none | Listener requests. The screen says it isn't available. |
| Outings, Premium, wearables | none | Endpoints, or remove the screens. |
| My sessions (reschedule) | no patient reschedule route | The patient cancels and books again. |
| Privacy and data | none | Sharing switches, data export and account deletion for patients. |
| Join call | none | In-call chat, captions and issue reports. The App only opens the video link. |
| Therapist list and profile | none | Ratings, reviews, free trial, monthly and yearly plans. |
| Cancel session | `/appointments/sessions/{id}/cancel/` | No field for a note to the psychologist. |
| Past sessions | none | Session notes shared with the patient. |
| Past programs | none | Earlier care plans and programs. |
| Audio player, bookmarks | none | Audio tracks and saved tracks. |
| Notify your circle | none | Notifying chosen contacts without raising SOS. |
| Journal | `/journals/entries/` | A mood on an entry, and sharing an entry with the psychologist. |
| Notifications | `/notifications/preferences/` | Settings for Aida check-ins, streaks, circles and product updates. |
| Rewards, profile | `/rewards/me/` | A count of completed exercises. |
| Nearby hospitals | `/emergency/resources/` | Distance and opening hours. |

## Needs setup before the demo (production data or settings)

| Screen | Endpoint | What's needed |
|---|---|---|
| Wellness | `GET /wellness/items/` | Seeded items are hidden. An admin must publish reviewed items, or the library is empty. |
| SOS | `GET /emergency/resources/` | Helplines and hospitals are not seeded. Add verified ones in Django admin. Until then the App shows its built-in numbers. |
| Pay for a session | `/payments/sessions/{id}/manual/` | `MANUAL_PAYMENTS_ENABLED=true` and at least one payment method in Django admin. |
| Aida | `POST /chat/conversations/{id}/messages/` | Needs the AI service's `/chat` and `AI_SERVICE_TOKEN`; otherwise 503 "Aida is waking up". |
| Duas and surahs | `/motivation/duas/`, `/surahs/` | No audio is seeded; upload recitations if wanted. |
| Booking | `/appointments/slots/` | Each demo psychologist needs a fee, video link and working hours. |

## Behaviour to know about

- `seed_demo` leaves existing demo accounts' passwords unchanged.
- The journal is private: no share-with-psychologist option, by design.

## Web
- Patient detail (Web): needs the patient profile id in `GET relationships/patients/{id}/` to open that patient's conversation (`/therapist/messages?patient=<profile id>`; messaging only gives `other_party.id`). The "Message" button opens the Messages page without preselecting.
- Circles (Web, psychologist): every communities endpoint is patients-only (403). The Circles screen is kept and says "Not available yet".
- Today / In-session / Patient detail (Web): no wearables/sensor API for psychologists and no live-session telemetry or transcript; those panels are kept and say "Not available yet".
- Messages (Web, psychologist): conversations give only the patient profile id (`other_party.id`), not the `relationship_id` the patient page is keyed by; needs `relationship_id` in the conversation. The header's "Notes" button is disabled; "Start session" opens the next confirmed session, which may be another patient.
- Console top search (Web, psychologist): there is no search endpoint for patients, sessions or notes; the search box is kept but disabled.
- Content (Web, admin): helplines and hospitals have no admin API (Django admin only). The "Helplines & hospitals" tab links to Django admin instead; CRUD endpoints are needed to manage them in the console.
- Verifications / Payments (Web, admin), local setup only: without the Supabase storage variables, document and screenshot links are relative `/media/...` URLs that `runserver` doesn't serve (404), so files can't be opened against a local backend. Signed storage URLs (production) aren't affected. No web change.
- NGO partners (Web, admin): no API for SOS routing rules, adding or editing partners, or coverage maps; the routing panel says "Not available yet" and those buttons are disabled.
- Therapists (Web, admin): the directory has no specialty, rating or compliance data and there is no invite endpoint; those columns and cards show "Not available yet" and Invite is disabled.
- Payments (Web, admin): `payments/admin/` gives only `patient_user_id`, no patient display name; rows show "User #id" linking to the account.
- Sign-up (Web, psychologist): `accounts/register/email-code/` and `/verify/` don't exist (404). The wizard skips the email code and registers without it.
- Profile (Web, psychologist): there is no ratings or reviews API, so the Reviews tab and rating card say "Not available yet"; `full_name` and licence fields can't be edited (shown read-only).
- Login / apply pages (Web): no API for testimonials, take-home split or earnings averages; the invented ones were replaced by neutral text, and the "Google" sign-in button is disabled (no social sign-in endpoint).
- Settings (Web, admin): only the admin account list exists (`accounts/admin/admins/`). General, brand, integrations, pricing, privacy, notification, feature-flag and danger-zone settings have no API; the tabs say "Not available yet".
- Overview (Web, admin): no API for sessions per day, retention, community top circles, weekly report export or ranges other than the last weeks of sign-ups.