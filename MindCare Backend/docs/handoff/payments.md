# Payments (6.11): handoff for Web and App

Stripe **test mode only**. Base: `/api/v1/payments/`. Money is whole PKR. No card form
anywhere: card details are typed only on Stripe's page.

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

- `payment_status`: `not_required`, `unpaid`, `paid`, `refund_pending`, `refunded`.
- Patient `video_link` is null while a payment is needed and not paid. Say "Pay to see the
  video link".

Cancel warning: a late cancellation of a paid session is **not refunded**. Everything else
is refunded in full, automatically.

## Psychologist (Web)

`GET psychologist/earnings/`: paginated payments (with `patient: {"display_name",
"is_real_name"}`) plus `totals: {"total_earned_pkr", "total_refunded_pkr",
"sessions_completed", "unpaid_sessions"}`. No payouts or commission.

## Admin (Web)

- `GET admin/?status=paid|refund_pending|refunded|refund_failed`: paginated payments (with
  `patient_user_id`) plus `totals: {"total_received_pkr", "total_refunded_pkr",
  "refunds_needing_attention"}`.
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
JazzCash and Easypaisa are not offered.
