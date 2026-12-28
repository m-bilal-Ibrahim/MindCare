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
- Calendar (Web, psychologist): `psychologist/calendar/` sessions carry no `video_link` or `joinable_from`, so the Join button on the calendar comes from the upcoming-sessions list (first 20 only).
- Circles (Web, psychologist): every communities endpoint is patients-only (403). The Circles screen is kept and says "Not available yet".
- Today / In-session / Patient detail (Web): no wearables/sensor API for psychologists and no live-session telemetry or transcript; those panels are kept and say "Not available yet".
- Console top search (Web, psychologist): only patients can be searched (by name); there is no search for sessions or notes.
- NGO partners (Web, admin): no API for SOS routing rules, adding or editing partners, or coverage maps; the routing panel says "Not available yet" and those buttons are disabled.
- Therapists (Web, admin): no rating or compliance data and no invite endpoint; those columns and cards show "Not available yet" and Invite is disabled.
- Profile (Web, psychologist): there is no ratings or reviews API, so the Reviews tab and rating card say "Not available yet"; `full_name` and licence fields can't be edited (shown read-only).
- Login / apply pages (Web): no API for testimonials, take-home split or earnings averages; neutral text is shown, and the "Google" sign-in button is disabled (no social sign-in endpoint).
- Settings (Web, admin): only the admin account list exists (`accounts/admin/admins/`). General, brand, integrations, pricing, privacy, notification, feature-flag and danger-zone settings have no API; the tabs say "Not available yet".
- Overview (Web, admin): no API for retention, weekly report export or an all-time range.
- Stories (Web, public): no API to submit, review or publish stories. A submitted story stays in that browser only; the page says none are published yet.
- For NGOs (Web, public): no API for partner listings or routing figures; the page says no partners are listed yet.
