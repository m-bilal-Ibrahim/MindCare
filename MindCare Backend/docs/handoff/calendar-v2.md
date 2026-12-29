# Calendar v2 (2026-12-29)

Base: `/api/v1/appointments/psychologist/`. Approved psychologists only (others
403). Dates and `HH:MM` times are in the psychologist's profile timezone. Extends
`calendar-meetings.md`; everything there still works except the 62-day limit.

## Where the weekly hours live

There is **one** copy: `GET/PUT working-hours/`. "Profile & availability" (the
week grid), the Settings editor and the Schedule calendar must all use it and
must not keep their own. The calendar shows those hours on every date that has
no change of its own. After a `PUT`, refetch the calendar.

A date changed through `slots/`, `pattern/` or `overrides/` has its own hours and
no longer follows later weekly changes. `DELETE calendar/overrides/{date}/`
returns its hours to the weekly ones (404 if it has none). It doesn't remove
breaks or closed ranges; set them `open` for that.

## Reading: `GET calendar/?from=&to=`

`from` at most 13 months back, `to` at most 6 months ahead. A response has one
entry per day, so ask for the month or week on screen.

```json
{"timezone": "Asia/Karachi",
 "days": [{
   "date": "2027-01-04",
   "source": "weekly",
   "leave": null,
   "intervals": [
     {"start_time": "09:00", "end_time": "10:00", "status": "open", "session_id": null},
     {"start_time": "10:00", "end_time": "10:50", "status": "booked", "session_id": 12},
     {"start_time": "10:50", "end_time": "13:00", "status": "open", "session_id": null},
     {"start_time": "13:00", "end_time": "14:00", "status": "break", "session_id": null}
   ],
   "sessions": [{"id": 12, "status": "confirmed", "starts_at": "...", "ends_at": "...",
     "meeting_provider": "jitsi",
     "patient": {"display_name": "...", "is_real_name": true}}],
   "open": [{"start_time": "09:00", "end_time": "14:00"}],
   "blocked": [{"id": 3, "starts_at": "...", "ends_at": "...", "kind": "break"}]
 }]}
```

- **Draw from `intervals`.** Time not listed is closed. `end_time` can be `24:00`.
  Neighbouring ranges with the same status are merged, so cut them into slots
  yourself.
- `status`: `open`, `closed`, `break`, `booked`. `booked` is read-only; join it
  to `sessions` with `session_id` for the patient and session status. Cancelled
  and expired sessions are in `sessions` but don't show as booked.
- `leave`: `null` or `{"id", "start_date", "end_date", "label"}`. On leave days
  the hours show as `closed` and `open` is `[]`. Show the label.
- `source` (`weekly` / `override` / `day_off`), `open` and `blocked` are the
  older fields.
- A date set through `slots/` can have more than 3 open ranges; the older
  `overrides/` PUT accepts at most 3, so save those days through `slots/`.
- An `open` sliver shorter than a session offers no bookable time. Bookable
  times are still `GET slots/`.

## One slot or time range: `PUT calendar/slots/` → 204

```json
{"date": "2027-01-04", "start_time": "13:00", "end_time": "14:00", "status": "break"}
```

`status` is `open`, `closed` or `break`. Only that range changes. `open` also
works outside the working hours and on a day off. On a leave day, leave wins.

## Apply a pattern to N weeks: `POST calendar/pattern/` → 200

```json
{"start_date": "2027-01-04", "weeks": 4,
 "slots": [
   {"weekday": 0, "start_time": "09:00", "end_time": "13:00", "status": "open"},
   {"weekday": 0, "start_time": "13:00", "end_time": "14:00", "status": "break"},
   {"weekday": 0, "start_time": "14:00", "end_time": "17:00", "status": "open"}
 ]}
```

Response: `{"dates": ["2027-01-04", "2027-01-11", ...]}` (the dates written).

- `weekday` 0 = Monday. `weeks` 1-26; dates run from `start_date` for 7 × weeks days.
- Each listed weekday is **replaced**: time not listed becomes closed; all
  `closed` makes a day off. Weekdays not listed are untouched.
- Ranges on one weekday can't overlap. All or nothing: nothing changes if any
  date would close a session.
- To repeat the standard week, build `slots` from `GET working-hours/`.

## Time off: `calendar/leave/`

- `GET` → current and future: `[{"id", "start_date", "end_date", "label"}]`.
- `POST` `{"start_date", "end_date", "label": "leave" | "vacation" | "sick"}` → 201.
  Every slot in the range closes and new requests there are refused.
- `DELETE leave/{id}/` → 204 (404 if it isn't yours).

To change a range, delete it and add it again.

## Errors (400, `{field: [message]}`)

| Field | Message |
|---|---|
| `status` (slots) / `slots` (pattern) | `You have a session on 2027-01-04 at that time. Cancel or move it first.` |
| `end_time` / `slots` | `Times must be on the quarter hour (e.g. 09:00, 09:15).`, `End time must be after the start time.` |
| `slots` | `Working hours on the same day can't overlap.` |
| `weeks` | `The pattern must end within the next 365 days.` |
| `date`, `start_date` | `That date is in the past.` |
| `date`, `end_date` | `Choose a day within the next 365 days.` |
| `end_date` | `The last day can't be before the first day.` |
| `start_date` | `You already have time off on some of those days.`, `You have sessions on those days. Cancel or move them first.` |
| `from` / `to` | `You can look back 13 months.`, `You can look 6 months ahead.` |

Writes are limited to 300 an hour (429).

## Patient App

No new fields. Slots on leave, break or closed time aren't offered. Booking or
rescheduling onto a leave day answers
`{"starts_at": ["Your psychologist is away on that date. Pick another slot."]}`.

## Screens

- **Schedule:** colour by `intervals[].status`; click or drag → `slots/`;
  "Apply to N weeks" → `pattern/`; "Add time off" → `leave/`. `booked` is not
  clickable for status changes.
- **Profile & availability:** the standard week from `working-hours/`; "Apply for
  4 weeks" can call `pattern/` with it.
