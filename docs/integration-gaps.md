# Integration gaps (MindCare App ↔ Backend)

Found while wiring the patient App to the real API. Nothing here is worked around in
the App: the feature is hidden, says it isn't available, or shows an empty state.

## Missing in the backend

| Screen | Endpoint | What's needed |
|---|---|---|
| Sign up | `POST /accounts/register/email-code/` (+ `/verify/`) | Returns 404. The App then registers without a code. Build it (contract: `MindCare Web/docs/signup-email-code-api-contract.md`) or drop it. |
| Peer talk | none | Listener requests. The screen says it isn't available. |
| Outings, Premium, wearables | none | Endpoints, or remove the screens. |
| My sessions (reschedule) | no patient reschedule route | The patient cancels and books again. |
| Privacy and data | none | Data export and account deletion for patients. |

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
