# Handoff: AHPC verification (MindCare Web)

Nothing breaks on merge. The new rules are enforced once
`REQUIRE_AHPC_VERIFICATION=true` is set on Render, so ship the Web changes first.

## 1. Psychologist sign-up

`POST /api/v1/accounts/register/` takes two new keys inside `profile`:

```json
{
  "role": "psychologist",
  "profile": {
    "ahpc_registration_number": "AHPC-CP-001",
    "cnic": "35202-1234567-1"
  }
}
```

(The other profile keys are unchanged. Multipart sign-up puts the same body in
`data`.)

| Field | Label | Rule and message |
|---|---|---|
| `ahpc_registration_number` | AHPC registration number | letters, numbers, spaces `. / -`, 3–64, at least one digit; uppercased. Missing: `Enter your AHPC registration number.` |
| `cnic` | CNIC / NICOP number | `12345-1234567-1` or 13 digits. `Enter a 13-digit CNIC or NICOP number (e.g. 12345-1234567-1).` Missing: `Enter your CNIC or NICOP number.` |

- Numeric keyboard for the CNIC; don't store it in local storage or send it to
  analytics. Say on the form: "Used only to verify your registration, then deleted."
- The API never returns the CNIC to the applicant.
- A number already used by someone else is **accepted**; an admin reviews it. Don't
  add a "number taken" check.
- Use "AHPC" (Allied Health Professionals Council) wording for psychologists.

## 2. Psychologist's own profile (`GET /psychologists/me/`)

New read-only keys: `ahpc_registration_number`, `ahpc_number_missing`,
`verification_method` (`""`, `manual_admin`, later `api`), `verified_at`,
`registration_expiry_date`, `verification_failure_reason`.

Show "Verified" **only** when `verified_at` is set. Existing accounts have
`ahpc_number_missing: true`. The number can't be changed through the API.

## 3. Admin approvals

Both `GET /accounts/admin/pending/?role=psychologist` and
`GET /accounts/admin/users/{id}/` add to `psychologist_profile`: the keys above,
plus `verified_by` (admin user id), `ahpc_number_duplicate`, `cnic_available` and
`ahpc_verification_url`.

Screen:
1. Show the AHPC number with a link to `ahpc_verification_url` (new tab,
   `rel="noopener noreferrer"`). If `ahpc_number_missing`, show "AHPC number
   missing". If `ahpc_number_duplicate`, show a warning.
2. "Show CNIC" button, only if `cnic_available`:
   `GET /accounts/admin/{id}/cnic/` → `{"cnic": "35202-1234567-1"}` (404 once
   wiped). Every click is audited, so fetch only on click and don't cache it.
3. A checkbox **Checked on AHPC portal** and an optional **Registration expiry
   date** (if the portal shows one).
4. `POST /accounts/admin/{id}/approve/` with
   `{"checked_on_ahpc_portal": true, "registration_expiry_date": "2028-01-31"}`
   (the date may be left out). NGOs: send no body, as today.

400 keys to show: `checked_on_ahpc_portal`, `ahpc_registration_number`,
`registration_expiry_date`, `approval_status`.

Reject is unchanged (`{"reason": ...}`). Both decisions delete the CNIC.

The admin psychologist directory (`/accounts/admin/psychologists/`) adds
`ahpc_number_missing`, `verified_at` and `registration_expiry_date`.

## Not covered

- Approval from Django admin can't record the tick; with the switch on, approve
  psychologists from the Web admin console.
- There is no screen yet for verifying a psychologist who was approved before this.
