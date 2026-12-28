# Handoff: engineering standards (2026-12-28)

## MindCare Web (needs a change)
- `GET accounts/admin/overview/`: counts of 1 to 4 are now the string `"<5"` (totals,
  relationships, weekly signups, sessions per day, community members). Show it as is and
  don't add it up. `pending_approvals`, `pending`, `open_reports` and `open_sos_count` stay
  numbers.

## Optional for Web and App
- One call per page: `GET dashboard/patient-home/` (patient), `dashboard/psychologist-today/`
  (psychologist), `dashboard/admin-overview/` (admin). Fields: `/api/docs/`.
- Lists that returned an array also accept `page` / `page_size` and then return
  `{count, next, previous, results}`. Without them nothing changes.

## AI partner
- Training export is `schema_version` 3: `age_band` replaces `Age`; small groups are dropped.
