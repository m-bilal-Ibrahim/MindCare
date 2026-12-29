# Public psychologist profiles and enquiries

## Psychologist opts in (Web)
`PATCH /api/v1/psychologists/me/` `{"is_profile_public": true}` (default false).

## Public profile
`GET /api/v1/psychologists/public/{id}/` — **no sign-in**, 60/min per IP. Fields: `id`,
`full_name`, `photo_url` (5-minute signed URL or null), `bio`, `specializations`,
`languages`, `session_fee_pkr`. Private, unapproved or inactive → 404.

## Enquiries (under `/api/v1/messaging/enquiries/`)
| Call | Who | Notes |
|---|---|---|
| `GET /` | patient, psychologist | own, paginated, no message text |
| `POST /` `{"psychologist": 12, "body": "..."}` | patient | 201 with the detail |
| `GET {id}/` | both | `messages[]` (`body`, `is_mine`, `created_at`), `safety_notice` |
| `POST {id}/messages/` `{"body": "..."}` | both | 201 with the detail |
| `POST {id}/decline/`, `POST {id}/block/` | psychologist | empty body |
| `POST {id}/care-request/` | patient | `{relationship_id, status, expires_at}`; same rules as a normal request |

Card: `{id, status, other_party: {psychologist_id, name}, opened_at, last_message_at, can_send}`.
A psychologist sees the patient's pseudonym and `psychologist_id: null`. A blocked patient
sees `declined`. Poll to refresh; hide the composer when `can_send` is false.

Errors are field maps, e.g. `{"non_field_errors": ["Wait for a reply before sending more."]}`;
the messages are in `docs/validation-rules.md`. Sending is limited to 20/hour (429).

Notifications: `enquiry_message`, `enquiry_declined`, target type `enquiry`.

## Screens
- **App:** public profile page with "Send an enquiry" (show the safety notice before
  typing), enquiry list and thread, "Request care".
- **Web:** the "public profile" switch in settings; an Enquiries inbox with reply,
  decline and block (confirm before blocking: it can't be undone).
