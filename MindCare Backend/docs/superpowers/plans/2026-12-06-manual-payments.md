# 6.11 Manual payments (backend): implementation plan

Status: **approved and built** (2026-12-06). Branch `manual-payments`, from `main` at `2f76ff0`
(6.11 Stripe merged). Web and App screens are the partner's.

## Agreed requirements (2026-12-06, "recommended defaults")

1. **Demo only (Q1 A).** The payment details are fake, shown with a "Demo, no real money"
   flag. Real payments need a new decision (decisions.md says test money only).
2. **Reference code (Q2 A):** generated when the patient taps Pay, same format as the
   invoice number (`MC-2026-000123`), and it becomes the invoice number.
3. **Rejected proof (Q3 A):** the payment goes back to "waiting for payment" with the reason,
   and the patient uploads again on the same payment.
4. **Confirmation (Q4 A):** the admin enters the amount received; it must equal the fee.
5. **Screenshot retention (Q5 A, adjusted):** see "Deviation" below.
6. **Stripe (Q6 A):** code stays, switched off.

## Flow

patient taps Pay -> sees the instructions + reference code -> pays outside the app ->
uploads a screenshot -> "waiting for confirmation" -> admin opens the screenshot, checks
the statement, enters the amount, confirms or rejects (fixed reason) -> paid -> patient
sees the video link and a receipt.

## Design

### Data (`apps/payments`)
- `Payment` gains `method` (`stripe` / `manual`, default `stripe`), `proof_key` (private
  storage key, blank), `proof_uploaded_at`, `received_amount_pkr`, `decided_at`,
  `rejection_reason` (fixed list, no free text), and status `awaiting_confirmation`.
- For `manual`, `invoice_number` is set at creation (it is the reference code).
- The "one open payment per session" constraint also covers `awaiting_confirmation`.
- `PaymentMethodDetail` (new, edited in Django admin only): label (JazzCash / Raast / Bank),
  account title, account number, optional QR image (private storage), `is_demo`,
  `is_active`, sort order. Nothing seeded in migrations; `seed_demo` adds clearly fake rows.

### Rules
- Setting `MANUAL_PAYMENTS_ENABLED` (default off). `payments_enabled()` is true when
  Stripe test mode is on **or** manual is on, so a confirmed session becomes
  `payment_required`. Manual needs at least one active method, else "not available".
- Payable: the same rules as Stripe (own, confirmed, not ended, not paid).
- Proof: JPG / PNG / WEBP, 5 MB, checked by content, EXIF removed, stored privately
  (`payment-proofs/<payment id>/`). While the payment waits for payment or confirmation
  (a second upload replaces the first).
- Confirm needs `received_amount_pkr` equal to the payment amount, else 400. Paid at
  once: invoice stays the reference, `paid_at` set, patient and psychologist notified.
- Reject needs a reason: `amount_not_received`, `wrong_amount`, `unreadable_proof`,
  `wrong_reference`, `other`. The payment returns to waiting; the patient is notified.
- Cancelled session: an unpaid manual payment expires. If the admin confirms money for
  a session that was cancelled meanwhile, it becomes `refund_pending` (as with Stripe).
- Refunds are **manual**: cancel rules are unchanged (full refund except a patient's
  late cancellation), but the payment waits as `refund_pending` until the admin sends the
  money back outside the app and taps Refund (existing admin refund endpoint, which
  for manual payments marks it refunded without calling Stripe). The Stripe refund path
  is untouched.
- **Deviation from Q5 A:** the scheduler role has no storage keys (decisions.md,
  2026-11-23), so a 30-day delete job would need new credentials. Instead the file is
  **deleted when the admin confirms or rejects**, when it is replaced, and when the
  payment expires. Nothing is kept after a decision, which is more private. Say if you
  want 30 days kept and I'll plan the extra access.

### Endpoints (`/api/v1/payments/`, added)
| Who | Endpoint | Does |
|---|---|---|
| Patient | `GET instructions/` | active methods (label, title, number, QR link, `is_demo`) |
| Patient | `POST sessions/{id}/manual/` | creates or returns the open manual payment + reference |
| Patient | `POST {id}/proof/` | multipart `proof`; sets "waiting for confirmation" |
| Admin | `GET admin/?status=awaiting_confirmation` | existing list, new filter value |
| Admin | `GET admin/{id}/proof/` | 5-minute signed URL, audited (fail closed) |
| Admin | `POST admin/{id}/confirm/` | `{received_amount_pkr}` |
| Admin | `POST admin/{id}/reject/` | `{reason}` |

Payment responses gain `method`, `reference_code`, `rejection_reason`. Existing
`payment_status` on sessions gains `awaiting_confirmation`. Admins get a notification
when a proof arrives (no names or amounts, like other templates).

### Shared files
Audit (writes and admin proof views), notification types (`payment_proof_received`,
`payment_rejected`) and templates, a payments throttle for uploads, schema enum names,
settings + `.env.example` (placeholder), `seed_demo` (fake methods and one waiting
payment), `docs/deployment.md`, `validation-rules.md`, `module-reference.md`,
`decisions.md`, `handoff/payments.md` (new App / Web sections), `module-tracker.md`.
No new package. One migration.

## Steps (tests first)
1. Models, migration, constraint, `payments_enabled()`.
2. Manual start, proof upload, confirm / reject / expire, refund path (services + tests).
3. Selectors, serializers, views, URLs, OpenAPI.
4. Notifications, audit, demo data.
5. Docs.
6. Checks: full suite with warnings as errors, `makemigrations --check`, strict schema,
   ruff. Then ask before commit, push and PR.

## Acceptance
- A demo patient pays a confirmed session by uploading a screenshot; the admin confirms;
  the patient sees the video link and a receipt.
- Wrong amount, reject and re-upload, and cancel-then-confirm behave as above.
- Nobody sees another person's proof; admins reach it only through the audited link.
- With both switches off, booking behaves as today.

## Not included
Real money handling, automatic matching of bank statements, a payment gateway, payouts,
Web and App screens (partner), PDF files.
