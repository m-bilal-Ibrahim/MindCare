# Payments (6.11): handoff for Web and App

Two ways to pay, each off until switched on: **manual** (the patient pays outside the app,
uploads a screenshot, an admin confirms; **demo details only for now**, no real money) and
Stripe's hosted page (**test mode only**). Base: `/api/v1/payments/`. Money is whole PKR. No
card form anywhere: card details are typed only on Stripe's page.

## Manual payments (use this one for the demo)

Switched on by `MANUAL_PAYMENTS_ENABLED=true` plus at least one active payment method
(`seed_demo` adds three fake ones flagged `is_demo`). Show "Demo, no real money" whenever a
method has `is_demo: true`.

A method's `kind` is `jazzcash`, `easypaisa`, `nayapay` (label "NayaPay"), `raast` or
`bank_transfer`. It is the key to pick an icon by (the API sends no icon field);
`kind_label` is the text to show.

**Patient (App)**

| Method | Path | Returns |
|---|---|---|
| GET | `instructions/` | `{"enabled", "methods": [{"id", "kind", "kind_label", "account_title", "account_number", "qr_url", "is_demo"}]}` (`qr_url` works 5 minutes, may be null) |
| POST | `sessions/{session_id}/manual/` (empty body, or `{"voucher_id"}` for a reward discount, see `docs/handoff/rewards.md`) | `{"payment_id", "reference_code", "amount_pkr", "discount_pkr", "status", "rejection_reason", "methods": [...]}`; asking again returns the same open payment |
| POST | `{payment_id}/proof/` (multipart, field `proof`) | the same object with `status: "awaiting_confirmation"`; JPG, PNG or WEBP, 5 MB; uploading again replaces the screenshot |
| GET | `{payment_id}/` | the open payment too (`method`, `status`, `rejection_reason`) |

Screens: "How to pay" (methods, QR, account details, the **reference code** to put on the
transfer, the amount), a screenshot picker, then a "Waiting for confirmation" state. If the
admin rejects, `status` returns to `pending` with `rejection_reason`
(`amount_not_received`, `wrong_amount`, `unreadable_proof`, `wrong_reference`, `other`):
show it and offer the upload again. Session `payment_status` gains `awaiting_confirmation`;
the video link stays hidden until `paid`. A rejected or cancelled payment never shows in the
history; the history lists money received.

**Admin (Web)**

| Method | Path | Does |
|---|---|---|
| GET | `admin/?status=awaiting_confirmation` | the list (waiting ones come first); each row has `method`, `has_proof`, `proof_uploaded_at`; `totals.awaiting_confirmation` counts them |
| GET | `admin/{payment_id}/proof/` | `{"url"}`: the screenshot, works 5 minutes, every call audited |
| POST | `admin/{payment_id}/confirm/` `{"received_amount_pkr"}` | paid; the amount must equal the session fee, else 400 on `received_amount_pkr`. Check the real statement first |
| POST | `admin/{payment_id}/reject/` `{"reason"}` | back to the patient, who is told |
| POST | `admin/{payment_id}/refund/` `{"reason"}` | for a manual payment: send the money back outside the app **first**, then call this to mark it refunded |

The screenshot is deleted as soon as the admin confirms or rejects it. A refund due after a
cancellation shows as `refund_pending` until an admin marks it refunded. Admins are
notified (`payment_proof_received`) and patients too when rejected (`payment_rejected`);
both use `target_type: payment` (`target_id` = the payment id).

Errors (400 `{"payment": [...]}`) also include `A card payment is already open for this
session.`, `You can't upload a screenshot for this payment now.`, `This payment isn't
waiting for confirmation.`, `There is no screenshot to open.`; and `{"received_amount_pkr":
["The amount received must match the session fee."]}`.

## Stripe (test mode only)

## Patient (App)

| Method | Path | Returns |
|---|---|---|
| POST | `sessions/{session_id}/checkout/` (empty body) | `{"payment_id", "checkout_url", "amount_pkr"}` |
| POST | `sessions/{session_id}/refresh/` (empty body) | `{"session_id", "payment_status"}` |
| GET | `summary/` | `{"sessions_completed", "total_paid_pkr", "total_refunded_pkr", "unpaid_sessions": [{"id", "starts_at", "fee_pkr"}]}` |
| GET | `` (history) | paginated payments |
| GET | `{payment_id}/` | one payment: the invoice / receipt |

A payment:

```json
{"id": 12, "invoice_number": "MC-2026-000012", "status": "paid", "amount_pkr": 3000,
 "currency": "PKR", "paid_at": "2026-12-03T10:00:00Z", "refunded_at": null,
 "refund_reason": "",
 "session": {"id": 40, "starts_at": "…", "duration_minutes": 50, "status": "confirmed"},
 "psychologist": {"id": 7, "full_name": "Dr. Sara Ahmed"}, "patient_name": "…"}
```

`status`: `paid`, `refund_pending`, `refunded`, `refund_failed` (show as "refund in
progress"). The history never contains unpaid attempts.

**Paying:** on a session with `payment_status: "unpaid"` and `status: "confirmed"`, show
"Pay PKR 3,000". Call checkout, open `checkout_url` in the browser, and when the user comes
back call refresh. Never mark it paid because the browser returned. The browser ends on a
plain "Return to MindCare" page.

## Changes to session responses (both apps)

- `payment_status`: `not_required`, `unpaid`, `awaiting_confirmation`, `paid`,
  `refund_pending`, `refunded`.
- Patient `video_link` is null while a payment is needed and not paid. Say "Pay to see the
  video link".

Cancel warning: a late cancellation of a paid session is **not refunded**. Everything else
is refunded in full, automatically.

## Psychologist (Web)

`GET psychologist/earnings/`: paginated payments (with `patient: {"display_name",
"is_real_name"}`) plus `totals: {"total_earned_pkr", "total_refunded_pkr",
"sessions_completed", "unpaid_sessions"}`. No payouts or commission.

## Admin (Web)

- `GET admin/?status=awaiting_confirmation|paid|refund_pending|refunded|refund_failed`:
  paginated payments (with `patient_user_id`) plus `totals: {"total_received_pkr",
  "total_refunded_pkr", "refunds_needing_attention", "awaiting_confirmation"}`.
- `POST admin/{payment_id}/refund/` `{"reason": "service_not_provided" | "payment_error" |
  "complaint_upheld" | "other"}`: full refund, or retry of a failed one.

## Errors

400 `{"payment": [...]}`: `Online payment isn't available right now.`, `This session doesn't
need a payment now.`, `This session has already been paid.`, `The payment page couldn't be
opened. Try again in a few minutes.`, `This amount can't be paid online.`, `This payment
can't be refunded.`. Someone else's session or payment is 404. 429 after 60 payment actions
an hour.

New notification types: `payment_received`, `payment_refunded` (`target_type: session`).

## Screens to build or remove

Build: pay button, payment history, invoice / receipt (print or share), totals, earnings,
admin payments list. **Remove** the mock wallet, balance, top-ups, saved cards, card entry
form, auto-renewal, premium checkout payments, and the Web's MRR / payout / churn figures.
The card page offers no JazzCash, Easypaisa or NayaPay (those are manual methods only).
