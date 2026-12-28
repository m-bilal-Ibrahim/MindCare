# Calendar, meeting links and joining (2026-12-28)

Base: `/api/v1/appointments/`. Times are ISO 8601. `date`, `from`, `to`,
`start_time` and `end_time` are in the psychologist's profile timezone.

## Psychologist settings: `GET/PATCH psychologist/settings/`

| Field | Write | Notes |
|---|---|---|
| `session_minutes`, `fee_pkr` | yes | unchanged |
| `default_provider` | yes | `zoom`, `google_meet`, `teams`, `jitsi` (default) |
| `zoom_link` | yes | https on `zoom.us`; `""` clears |
| `google_meet_link` | yes | https on `meet.google.com`; `""` clears |
| `teams_link` | yes | https on `teams.microsoft.com` or `teams.live.com`, up to 500 characters |
| `video_link` | yes (old) | a Zoom or Meet link: saved under that provider, which becomes the default. Reads the default provider's saved link (`""` for Jitsi) |
| `zoom_automatic` | read | true when the server creates Zoom meetings itself |
| `is_bookable`, `not_bookable_reason` | read | `no_video_link` now means the default provider has no link. Jitsi needs none |

## Calendar (psychologist only)

`GET psychologist/calendar/?from=2026-12-28&to=2027-01-03` (at most 62 days)

```json
{"timezone": "Asia/Karachi",
 "days": [{"date": "2026-12-28",
   "source": "weekly",
   "open": [{"start_time": "10:00", "end_time": "17:00"}],
   "blocked": [{"id": 3, "starts_at": "...", "ends_at": "..."}],
   "sessions": [{"id": 12, "status": "confirmed", "starts_at": "...",
     "ends_at": "...", "meeting_provider": "jitsi",
     "patient": {"display_name": "...", "is_real_name": true}}]}]}
```

- `source`: `weekly`, `override` (hours set for that date) or `day_off` (closed, `open` is `[]`).
- `open` is the working hours. Blocked slots and sessions are listed separately,
  not subtracted. For bookable times use `GET psychologist/slots/`.
- `sessions` includes every status (cancelled and expired too).
- `patient`: the current patient's real name; after care ends, the pseudonym
  unless their profile is public.

One date (replaces the weekly hours for it):

- `PUT psychologist/calendar/overrides/{YYYY-MM-DD}/` → 204. Body `{"closed": true}`
  or `{"intervals": [{"start_time": "14:00", "end_time": "18:00"}]}` (1-3, quarter
  hours, each at least one session long, no overlaps).
- `DELETE` on the same URL → 204, back to the weekly hours (404 if nothing was set).
- Closing a date with sessions is refused (`date`). The older `days-off/`
  endpoints still work: a day off is a closed date.

Blocked slots:

- `POST psychologist/calendar/blocks/` `{"starts_at": "...", "ends_at": "..."}`
  (`ends_at` optional: one session length) → 201 `{"id", "starts_at", "ends_at"}`.
- `DELETE psychologist/calendar/blocks/{id}/` → 204.
- Errors: `You can only block a future time.`, `Choose a time within the next
  365 days.`, `A blocked slot must be between 15 minutes and 12 hours.`,
  `You have a session at that time. Cancel or move it first.`,
  `That time is already blocked.`

## Choosing the provider per session

- `POST psychologist/sessions/{id}/confirm/` body `{"provider": "jitsi"}` (optional).
- `POST psychologist/sessions/{id}/propose/` body `{"starts_at": "...", "provider": "teams"}`
  (`provider` optional); the link is made when the patient accepts.
- Error: `{"provider": ["Add your Microsoft Teams link before confirming sessions, or choose Jitsi."]}`
  (this used to be under the `video_link` key).

How each link is made: `jitsi` = a random `https://meet.jit.si/MindCare-…` room;
`zoom` = created through Zoom when the server is set up, else the saved
`zoom_link`; `google_meet` / `teams` = the saved link. When a patient accepts a
proposed time and no link can be made, the session gets a Jitsi room.

## Session responses (both sides)

| Field | Notes |
|---|---|
| `video_link` | the meeting link; only on `confirmed` sessions (patients: also paid, when payment is required). Else `null` |
| `meeting_provider` | `zoom` / `google_meet` / `teams` / `jitsi`, `null` until chosen |
| `joinable_from` | `starts_at` − 10 minutes on confirmed sessions, else `null` |

Apps should enable **Join** from `joinable_from` and open `video_link`. The
server doesn't withhold the link before then.

## Reminder

`send_reminders` sends an in-app `session_reminder` to both about 15 minutes
before (window: under 25 minutes, for a scheduler that runs every 15). Deep link:
`target_type: "session"`, `target_id`: the session id. The 24-hour and ~1-hour
reminders are unchanged. The scheduler must be set up (`docs/deployment.md`,
"Scheduler"); a late GitHub cron run can miss the 15-minute one.

## Zoom setup (optional, manual)

Without it, Zoom sessions use the psychologist's saved `zoom_link`.

1. Sign in at <https://marketplace.zoom.us> with the Zoom account that will host →
   **Develop → Build App → Server-to-Server OAuth**.
2. Fill the app name, company and developer contact.
3. **Scopes:** add `meeting:write:meeting:admin` (create a meeting for a user). If
   Zoom answers that the token lacks a scope, add the one it names.
4. **Activate** the app.
5. In Render (backend web service) set `ZOOM_ACCOUNT_ID`, `ZOOM_CLIENT_ID`,
   `ZOOM_CLIENT_SECRET`. Set `ZOOM_USER_ID` to the host's Zoom email if creating
   for `me` is refused.

Limits: every API-made meeting is hosted by that one Zoom account, so
participants join without a host (join before host on, waiting room off; account
settings that force a waiting room override this). A free account ends meetings
after 40 minutes, and one host can't run two meetings at once.

## Jitsi

No setup. On the public `meet.jit.si`, the first person into a room must sign in
(Google, GitHub or Facebook) to start it. For a demo, have the psychologist join
first and sign in.

## Demo data

`seed_demo` gives demo psychologists weekday hours 10:00-17:00, `jitsi` as the
default provider, and Jitsi rooms on upcoming confirmed demo sessions.
