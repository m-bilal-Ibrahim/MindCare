# Google sign-in for psychologists — API contract (proposed by the web, for the backend)

The therapist sign-in page (`/therapist/sign-in`) already calls this. Google only proves who
owns the email. **The backend decides who may enter**, and it never creates an account.

`POST /api/v1/accounts/login/google/` — public, no auth, same rate limit as `login/`.

```json
{"credential": "<Google ID token>"}
```

**200** — the same body as `login/`: `{"access", "refresh", "must_change_password"}`.

## Checks, in this order

1. Verify the token with `google-auth` (`id_token.verify_oauth2_token`): signature, `iss`, `exp`,
   and `aud` equal to `GOOGLE_CLIENT_ID`.
2. `email_verified` is true, **and** Google is authoritative for the address: it ends in
   `@gmail.com`, or the token has an `hd` claim. Otherwise → 401 `google_email_not_trusted`.
3. Find the account: by the stored Google `sub` first, else by email (lower case).
4. The account must be active, a **psychologist**, and **approved by an admin**: the same
   checks as `authenticate_and_check_approval`. Admins keep using their password.
5. On the first success, store `sub` on the user. If a different `sub` is already stored, refuse.
6. Log it like a password sign-in (`login` / `login_failed`).

## Refusals (all 401; the page shows `detail` as it is)

| Case | `detail` |
|---|---|
| No psychologist account with this email (also for patients, NGOs, admins, inactive accounts) | `No approved psychologist account uses this Google email.` |
| Waiting for approval | `Your account is pending admin approval.` |
| Rejected | `Your account application was not approved.` |
| Email not trusted | `Please sign in with your email and password.` |
| Bad or expired token | `Google sign-in failed. Please try again.` |

Until the endpoint exists (404), the page says Google sign-in isn't ready.

## Setup, once

1. In Google Cloud Console, create an OAuth client of type **Web application**. Authorized
   JavaScript origins: `https://mind-care-web-seven.vercel.app`, `http://localhost`,
   `http://localhost:5173`. No redirect URI and no client secret are needed.
2. Render: `GOOGLE_CLIENT_ID=<client id>`.
3. Vercel: `VITE_GOOGLE_CLIENT_ID=<the same client id>`, then deploy the web again. Until it
   is set, the Google button stays switched off.
