# Engagement and rewards (6.13): handoff for the App

Patient-only. Psychologists and admins get 403 on every route; the Web has nothing to build.
Base: `/api/v1/rewards/`. Everything below is under `me/`. JSON only. Writes are throttled
(60/hour; show the 429 message).

## What earns points

| Event | Points | Rule |
|---|---|---|
| Daily mood check-in | 10 | once a day |
| Journal entry | 5 | once a day |
| Care-plan task done | 5 | once per task per day, **only when logged for today** |
| Wellness practice or routine done | 5 | once per item per day (call the endpoint below) |
| Therapy session completed | 50 | when the psychologist marks it completed |

Tasks and practices share a **40-point daily cap** (`daily_cap_left` in the summary). Points are
awarded by the server; the App never sends a point value. Streak: any of the above on a local
day; one missed day in any seven is forgiven (don't show "you broke your streak" guilt).

## Endpoints

| Method | Path | Returns |
|---|---|---|
| GET | `me/` | `{"enabled", "level", "xp", "level_start_xp", "next_level", "next_level_xp", "xp_to_next", "current_streak", "longest_streak", "active_today", "points_today", "daily_cap", "daily_cap_left", "badges_earned", "badges_total", "vouchers_available"}`. When the patient switched it off: `{"enabled": false}` only, so show nothing |
| GET | `me/levels/` | `[{"level", "xp_needed"}]` (10 levels) for a progress ladder |
| GET | `me/history/` | paginated `[{"id", "event", "points", "local_date", "created_at"}]`, newest first. `event`: `check_in`, `journal`, `task`, `wellness`, `session`, `correction` |
| GET | `me/badges/` | all 12 badges `[{"code", "title", "description", "earned_at"}]`; `earned_at` is null while locked |
| GET | `me/vouchers/` | `{"payments_available", "vouchers": [{"id", "level", "percent", "created_at", "expires_at", "state"}]}`; `state`: `available`, `in_use` (on a payment still waiting), `used`, `expired` |
| PATCH | `me/settings/` `{"enabled": true/false}` | `{"enabled"}`. Off: nothing shown, earned or notified; earned points are kept |
| POST | `me/wellness/{item_id}/done/` (empty body) | `{"points_awarded"}` (0 when already done today, cap reached or switched off); 404 if the item is an article or not published |

Call the summary after a check-in, a task completion, a "practice done" tap or a payment so
the numbers refresh. Levels, badges and vouchers are never lost.

## Discount vouchers (payments)

A voucher unlocks at level 3 (5%), 5 (10%), 8 (15%) and 10 (20%); single use; valid 90 days.
When the patient taps Pay, send the chosen voucher:

- `POST payments/sessions/{session_id}/manual/` or `.../checkout/` with `{"voucher_id": 12}`
  (the body is optional; empty = no voucher).
- The response has `amount_pkr` (**what to pay, already discounted**) and `discount_pkr`; the
  session fee is `amount_pkr + discount_pkr`. The payable amount never goes below PKR 100.
- A voucher applies only when the payment is **created**; asking again for an open payment
  returns it unchanged. If the patient wants a different voucher, the open payment has to
  expire (or the session be cancelled) first.
- 400 `{"voucher_id": ["This reward can't be used."]}`: not theirs, already used, in use or
  expired. Payment lists and invoices also carry `discount_pkr`.
- It comes back if the session is cancelled before paying or the payment is fully refunded.
- While both payment methods are off, `payments_available` is false: show the vouchers but
  say they can be used once payments are on.

## Notifications

`level_up` and `badge_earned` (no target; open the progress screen). Wording is fixed and
generic.

## Screens

Progress (level, XP bar to `next_level_xp`, streak, today's points), badges grid (locked
ones greyed with the description), points history, rewards (vouchers with expiry and
"use it when you pay"), a "Show my progress" switch (settings), and a "Done" button on
practice and routine screens. Loaders, empty states, 401/403/429 as everywhere else. No
leaderboard: it was deliberately not built.
