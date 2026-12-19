# Handoff: sensor monitoring and health tracking (6.5)

**Not a breaking change.** New routes under `/api/v1/wearables/`; reports gain a
`sensors` section; notification preferences gain `sensor_reminders`; two new
notification target type: `sensors`. All endpoints need `Authorization: Bearer <access>`.
Errors use the usual DRF shape (`{"field": ["message"]}` for 400, `{"detail": "..."}` for
401/403/404). Field rules: `docs/validation-rules.md`.

## How it fits together

```
band (ESP32) --Bluetooth--> App --HTTPS, patient's own login--> backend <--poll 60 s-- Web
```

- The band never talks to the backend. The App reads it over Bluetooth and uploads.
- Heart rate, breathing rate and **steps** (motion). Sweating was replaced by motion.
- **No limits, no alerts, no SOS from sensors.** The backend does not judge a reading.
  The plausible ranges (heart 30-220, breathing 5-60, steps 0-300 a minute) only reject
  glitches. **App: delete the hard-coded 100 bpm / 20 breaths per minute and the
  calm/activated label** (`checkin_provider.dart`, the dial) and the mock data.
  **Web: remove sweat/EDA, "Resting HR up 14 bpm" and the mock sensor flag.**
- Off until the patient agrees: **consent first**, then pairing, then uploads.
- Who sees data: the patient and their **current** psychologist, from the day care started.
  Never admins (403 on every route).

## App (patients)

### 1. Consent screen
`GET /wearables/consent/` ->
```json
{"granted": false, "version": "", "granted_at": null,
 "current_version": "2026-12-14", "text": "…show this to the patient…"}
```
`PUT /wearables/consent/` `{"granted": true, "version": "<current_version>"}` -> same shape.
`{"granted": false}` withdraws: uploads stop and the psychologist stops seeing data.
Stored data stays until `DELETE /wearables/data/` (204). Show both as separate actions.
Wrong version: 400 `The consent text has changed. Read it and agree again.`

### 2. Pair the band
`POST /wearables/device/` `{"device_id": "AA:BB:CC:11:22:33", "name": "My band",
"firmware_version": "1.0.2"}` -> 201 (`name`, `firmware_version` optional). Pairing a new band
replaces the old one. `GET /wearables/device/` -> the band, or 404 when none.
`DELETE /wearables/device/` -> 204 (404 when none). Without consent: **409**
`{"detail": "…", "code": "consent_required"}`.

### 3. Upload (about every 5 minutes while the App is open, and when it reopens)
`POST /wearables/readings/`
```json
{"device_id": "AA:BB:CC:11:22:33", "battery_percent": 80, "firmware_version": "1.0.2",
 "samples": [
   {"at": "2026-12-14T09:01:00+05:00", "heart_rate": 72, "breathing_rate": 15, "steps": 0},
   {"at": "2026-12-14T09:02:00+05:00", "heart_rate": 74, "steps": 31}
 ]}
```
- One sample per minute, 1-500 per request, `at` with a time zone offset (the band's clock is
  set by the App). Each sample needs `at` and at least one of the three values.
- Samples older than 7 days or more than 5 minutes ahead are rejected.
- Safe to resend: **200** `{"accepted": 2, "duplicates": 0, "rejected": []}`. A minute that
  is already stored is a duplicate (first value wins). A bad sample is listed as
  `{"index": 3, "errors": {"heart_rate": ["…"]}}` and the others are stored. **Only drop
  samples from the band's buffer after a 200.**
- 409 `consent_required` or `band_not_paired` (not the active band; pair again).
- Throttle 60/hour; 429 beyond it.

### 4. Home and history
- `GET /wearables/latest/` -> `{"sample": {at, heart_rate, breathing_rate, steps} | null,
  "steps_today": 3200 | null, "device": {…} | null}`. While the band is connected, show the
  band's own live values instead; this is for when it is not.
- `GET /wearables/days/2026-12-14/` -> `{"date", "samples": [...]}` minute samples of one local day.
- `GET /wearables/summary/?days=7|30|90|365` ->
  `{"start", "end", "days": [{date, worn_minutes, steps, heart_rate: {average,min,max},
  breathing_rate: {…}, resting_heart_rate, resting_breathing_rate}], "sleep": [{date, hours}],
  "totals": {days_with_data, worn_minutes, steps_total, average_daily_steps,
  resting_heart_rate, resting_breathing_rate, nights_logged, average_sleep_hours}}`.
  "Resting" means the minutes with 0 steps. Null where there is no data. Chart these; the
  values are facts, show no good/bad colouring.

### 5. Sleep and goals
- `POST /wearables/sleep/` `{"hours": 7.5, "date": "2026-12-14"}` (date optional: the morning you
  woke up; default today, up to 7 days back). Same date again replaces it.
- `GET/PUT /wearables/goals/` -> `{"daily_steps": {"value": 6000, "set_by": "psychologist"} | null,
  "sleep_hours": {…} | null}`. PUT `{"daily_steps": 6000, "sleep_hours": 7.5}` sets the
  patient's own; `null` clears. When the psychologist has set a goal it counts (`set_by`
  says who). Show the psychologist's goal read-only.
- `GET /wearables/suggestions/` -> `{"note": "These are general resources, not a personal plan.",
  "suggestions": [{"kind": "activity"|"sleep", "items": [library items]}]}`. Only for a goal not
  yet met. Show the note with it.

### 6. Reminders
Notification types `sensor_steps_reminder`, `sensor_sleep_tip`, `sensor_not_synced`
(target type `sensors`: open the Wearables screen). They never contain a number. At most one
of each a day. Turn off with `PUT /notifications/preferences/` `{"sensor_reminders": false}`.

### 7. Debug-only fake band
Add a debug-build fake band that produces made-up samples, so the screens can be built without
hardware. Never in release builds.

## Web (psychologists)
`{rel}` is the care relationship id from the patient list. 404 unless that patient is currently
yours; every call is written to the audit trail.

| Call | Use |
|---|---|
| `GET /wearables/psychologist/patients/{rel}/latest/` | Poll every **60 s**: `{"shared", "sample", "steps_today", "last_synced_at"}`. `shared: false` means the patient has not turned sharing on (show "Not shared"). |
| `GET .../days/{date}/` | Minute samples of one local day (nothing before care started) |
| `GET .../summary/?days=30` | Same shape as the patient's summary, starting no earlier than care started |
| `GET/PUT .../goals/` | Set the patient's step and sleep goals; `null` clears |
| `GET .../ai-prefill/` | `{"shared", "days_with_data", "nights_logged", "Heart Rate (bpm)", "Breathing Rate (breaths/min)", "Sleep Hours"}`: 7-day resting averages to prefill the AI-draft form. Editable; null where no data. |

The report (`GET reports/psychologist/patients/{id}/report/`) has
`sensors: {"available": false}` without consent or data, else `available: true` plus the totals above
and `series` (`resting_heart_rate`, `resting_breathing_rate`, `steps`, `sleep_hours`). The
comparison table has four new rows.

## Hardware (band) contract: Bluetooth Low Energy, ESP32

The App is the only client. Proposed GATT service, one custom service **MindCare Band** (the
hardware member picks the UUIDs and sends them to the App member):

| Characteristic | Properties | Content |
|---|---|---|
| Time | write | UTC seconds (uint32), set by the App on every connection |
| Samples | notify, read | one record per minute, see below |
| Ack | write | the App writes the timestamp of the newest record it has uploaded; the band may then drop everything up to it |
| Battery | notify, read | percent, uint8 |
| Info | read | firmware version string (up to 20 characters: letters, numbers, `.` `_` `-`) |

**Record (little-endian, 10 bytes):** `uint32 utc_seconds` (start of the minute), `uint8 heart_rate`
(bpm, 0 = no reading), `uint8 breathing_rate` (per minute, 0 = no reading), `uint16 steps` in that
minute, `uint16 flags` (reserved, 0).

Rules: one record a minute while worn, none when not worn. Keep **at least 24 hours** (1,440
records) in a ring buffer and **resend until the App acks**. The App sends a record only when
its value is in range; send 0 when the sensor has no reading. The band needs a stable device ID
(its Bluetooth address works: 6-64 characters of letters, numbers, `:` `-` `_`).

## Testing without hardware
```powershell
$env:DEMO_PASSWORD = "<the demo password>"
python manage.py simulate_sensor --email demo.patient.hina@example.com --minutes 60 --walking
```
Local servers only (it refuses any other address). `manage.py seed_demo` also adds 30 days of
fictional readings, sleep and goals for demo patient 1 (Hina Raza) with Dr. Sara Ahmed.

## Dependencies for the App member
A Bluetooth package (`flutter_blue_plus` proposed) is a new package: approve it first.
Bluetooth does not work in `flutter run -d chrome`; use a real phone.
