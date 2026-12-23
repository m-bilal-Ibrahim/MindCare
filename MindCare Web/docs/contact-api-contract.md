# Contact form — API contract (proposed by the web, for the backend)

The About page form and the Help page dialog already call this. Until it exists (404) the
visitor is told the message was not sent.

`POST /api/v1/contact/` — public, no auth. Rate limit it (suggest 5 an hour per IP).

```json
{"name": "Sara Khan", "email": "sara@example.com", "topic": "General question", "message": "…"}
```

- `name` up to 60 characters; `message` 10 to 1000.
- `topic`: `General question`, `Therapy & sessions`, `Partnerships`, `Press` or `Feedback`.
- **201** `{"detail": "Thanks, we got your message."}` once it is stored or emailed to
  `SUPPORT_EMAIL` (set reply-to to the sender's address).
- **400** field errors as usual; **429** when rate limited. Both are shown to the visitor.
