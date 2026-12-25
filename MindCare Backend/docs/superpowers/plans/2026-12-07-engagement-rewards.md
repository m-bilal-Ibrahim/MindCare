# 6.13 Engagement and rewards (backend): implementation plan

Status: **approved and built** (2026-12-07, all interview answers option A). Web and App
screens are the partner's. Decisions: `docs/decisions.md`, 2026-12-07.

## Flow
patient does something (check-in, task, practice, journal, session) -> the module calls
`rewards.earn()` after its own write -> a ledger row (unique per event) -> total XP, level,
badges and vouchers follow -> level-up and badge notifications -> the patient sees progress at
`/rewards/me/`; at payment time they pick a voucher and pay the discounted amount.

## Design
- `apps/rewards`: `PatientProgress` (XP, level, longest streak, on/off), `PointEntry` (the ledger),
  `BadgeAward`, `RewardVoucher`. Rules live in `catalogue.py`.
- Current streak and today's points are derived from the ledger, not stored.
- `apps/payments`: `Payment.discount_pkr` and `Payment.voucher`; voucher state is derived from the
  payments that hold it (no release code). Psychologist totals and rows use the full fee.
- Hooks: journals (check-in, entry), recommendations (task, today only), appointments (completed).
- Admin: Django admin read-only ledger, audited correction through the service.

## Checklist (module bullets)
- Points, badges, streaks for activities, sessions and check-ins: done.
- Levels and milestones: done (10 levels, level-up and badge notifications).
- Rewards: session discounts done; premium content and other session benefits **deferred**
  (premium model undecided); leaderboards **deferred** (privacy, see decisions.md).

## Tests
`apps/rewards/tests/`: services (ledger, caps, streak, levels, badges, hooks), vouchers on
payments (card and manual), API and permissions.
