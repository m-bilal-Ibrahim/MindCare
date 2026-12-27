# Handoff: sign-up email verification (backend)

Base path `/api/v1/accounts/`. No auth on any of these. All errors are 400 with
`{"field": ["message"]}` unless a status is given.

## Flow

1. `POST register/email-code/` with the address. A 6-digit code is emailed.
2. Optional: `POST register/email-code/verify/` to check it before the last step.
3. `POST register/` with `email_code`. Required for **every role** (patient,
   psychologist, NGO), in JSON or in the `data` part of a multipart body.

## 1. Send a code: `POST register/email-code/`

| Field | Type | Required | Notes |
|---|---|---|---|
| `email` | string, max 254 | yes | |
| `role` | `patient`, `psychologist`, `ngo` | no | ignored; the Web and App send it |

200: `{"detail": "We sent a code to your email.", "resend_in": 60}`

The answer is the same when the address already has an account; no email is sent
then, and `register/` refuses it.

## 2. Check a code: `POST register/email-code/verify/`

| Field | Type | Required |
|---|---|---|
| `email` | string, max 254 | yes |
| `code` | string, the 6 digits | yes |

200: `{"verified": true}`. Does not use the code up.

## 3. Register: `POST register/`

The usual body plus `email_code` (string, the 6 digits). A multipart psychologist
sign-up puts it inside the JSON `data` part, not as its own form field.

A registration refused for another reason keeps the code. A successful one uses it up.
Other field errors are reported first: a wrong code shows up once the rest is valid.

## Code rules, cooldowns and limits

| Rule | Value |
|---|---|
| Lifetime | 15 minutes |
| Wrong tries | 5 (on `verify/` and `register/` together), then the code is dead |
| New code | replaces the old one |
| `resend_in` | 60 seconds. For the resend button; the server does not enforce it |
| Codes per address | 3 an hour (429) |
| `register/email-code/` per IP | 20 an hour (429) |
| `register/email-code/verify/` per IP | 60 an hour (429) |
| `register/` per IP | 10 an hour (429) |

A 429 is `{"detail": "Request was throttled. Expected available in N seconds."}` with a
`Retry-After` header.

## Every error

| Endpoint | Field | Message | When |
|---|---|---|---|
| all three | `email` | `This field is required.` | missing |
| all three | `email` | `This field may not be blank.` | empty |
| all three | `email` | `Enter a valid email address.` | not an address |
| send, verify | `email` | `Ensure this field has no more than 254 characters.` | too long |
| send, register | `email` | `This email domain can't receive mail` | no mail server |
| send, register | `email` | `Temporary email addresses aren't allowed` | disposable domain |
| register | `email` | `A user with this email already exists.` | taken |
| send | `role` | `"x" is not a valid choice.` | an unknown role |
| send, verify | the unknown key | `This field can't be set.` | extra field |
| send, verify | `non_field_errors` | `Invalid data. Expected a dictionary, but got list.` | body is not an object |
| verify | `code` | `This field is required.` / `This field may not be blank.` | missing / empty |
| verify, register | `code` / `email_code` | `Ensure this field has no more than 20 characters.` | far too long |
| verify | `code` | `That code is wrong or has expired.` | wrong, expired, used, replaced |
| register | `email_code` | `Verify your email again.` | missing, wrong, expired or used |
| send, verify | (404) `detail` | `Not found.` | the code is switched off |
| any | (429) `detail` | see above | a limit was reached |

On `Verify your email again.` send the user back to step 1 for a new code.

## Switches (backend environment)

| Variable | Default | `false` means |
|---|---|---|
| `REQUIRE_SIGNUP_EMAIL_CODE` | `true` | `send` and `verify` answer 404 (skip the step), `register/` needs no code |
| `EMAIL_DOMAIN_CHECK` | `true` | no domain checks |

Codes only arrive with `EMAIL_PROVIDER` (`brevo`), `EMAIL_PROVIDER_API_KEY` and
`DEFAULT_FROM_EMAIL` set.

The domain check looks up MX then A records and allows the address if the lookup itself
fails. It runs when an address is new or changed, never at login.
