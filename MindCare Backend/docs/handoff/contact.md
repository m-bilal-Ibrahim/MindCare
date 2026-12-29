# Public contact form (2026-12-29)

`POST /api/v1/contact/`, exactly as `MindCare Web/docs/contact-api-contract.md`:
public, `201 {"detail": "Thanks, we got your message."}`, 400 field errors, 429 after 5
an hour per IP.

- `name` 2-60 (person-name rule), `email`, `topic` (the five listed), `message` 10-1000.
- **Honeypot (optional for the Web):** add a hidden, empty input named `website`. A bot
  that fills it gets the same 201 and nothing is kept. Nothing breaks without it.
- Messages are stored (text encrypted; Django admin, super-admins, read only) and
  emailed to `SUPPORT_EMAIL` with reply-to set to the sender. No `SUPPORT_EMAIL` or no
  email provider: stored only.
- No retention job yet: old messages are deleted by hand.
