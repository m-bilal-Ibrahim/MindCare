# Sign-up email code — API contract (proposed by the web, for the backend)

Goal: nobody can register with an email address they don't own. The web psychologist
sign-up (`TherapistRegisterWizard.tsx`) already calls these endpoints. Until they exist
(404), sign-up works without a code, exactly as today.

Reuse the password-reset code rules: 6 digits, only the hash stored, valid 15 minutes,
5 wrong tries, a new code replaces the old one, email sent through the existing provider.

## 1. Send a code — `POST /api/v1/accounts/register/email-code/`

No auth. Body: `{"email": "saima@example.com", "role": "psychologist"}` (`role` may also be
`patient` or `ngo`, for the App and NGO sign-up later).

- **200** `{"detail": "We sent a code to your email.", "resend_in": 60}`: `resend_in` is the
  seconds before another code may be requested. Answer the same way whether or not the email
  is already registered (no account enumeration; register still refuses a used email).
- **400** `{"email": ["Enter a valid email address."]}`: field errors, shown under the email field.
- **429**: rate limit (suggest 3 codes per email per hour, plus a per-IP limit).

## 2. Check a code — `POST /api/v1/accounts/register/email-code/verify/`

No auth. Body: `{"email": "saima@example.com", "code": "123456"}`. Checks the code **without
using it up** (the web checks on step 1, the account is created on step 4).

- **200** `{"verified": true}`
- **400** `{"code": ["That code is wrong or has expired."]}`: one generic message for every bad
  case. A wrong try counts towards the 5.

## 3. Register — `POST /api/v1/accounts/register/` (existing)

Add `email_code` (string, 6 digits) next to `email` in the JSON (or in the `data` part of
the multipart body). The backend checks it again and uses it up.

- Wrong, expired or used → **400** `{"email_code": ["Verify your email again."]}`. The web
  sends the user back to step 1 to get a new code.
- Missing `email_code` → **400** the same way, once the feature is switched on.

## Web behaviour (already built)

- Identity step → "Send code · Continue" sends the code, then shows a 6-digit box with a
  resend countdown and "Use a different email". Typing 6 digits checks it automatically.
- Changing the email after verifying asks for a new code.
- Any 404 from endpoint 1 or 2 → the code step is skipped (backend not ready).
