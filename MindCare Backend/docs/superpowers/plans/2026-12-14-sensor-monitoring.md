# Plan: 6.5 Sensor Monitoring and Health Tracking

**Status: approved on 2026-12-14. All 16 questions answered with the recommended option (A). Built; see decisions.md.**

Base: `origin/main` df55d8a.

## What exists today
- `apps/wearables` is empty scaffolding (no models, no endpoints).
- No ESP32 or firmware code in the repository.
- App (mock): a `VitalReading {at, heartRate, breathingRate, steps?}` feed; Pulse shows heart rate,
  breathing, steps, a calm / activated dial with **hard-coded limits 100 bpm and 20 /min**
  (`checkin_provider.dart`), a calm-time ring, and a Wearables screen (name, model, battery, last
  synced, connected, disconnect). No Bluetooth package.
- Web (mock): heart rate, breathing, sweat (EDA) and sleep trends on the patient page, live values in
  the in-session screen, a "Resting HR up 14 bpm, 3 nights running" flag, 365-day retention.
- `reports` returns `sensors: {available: false}`.
- AI form already validates heart rate 30-220 and breathing 5-60. The AI service's vital-sign
  cut-offs are provisional and pending clinical sign-off: **not reused here**.

## Proposed design (assumes every recommended answer)
- **Models (`apps/wearables`):** `SensorConsent`; `Device` (one active band per patient);
  `SensorHour` (patient + hour, encrypted JSON of minute samples, unique together: duplicates and
  resends merge, first value per minute wins); `SensorDay` (patient + local date, encrypted summary:
  resting heart rate and breathing as averages over minutes with no steps, min / max, steps, worn
  minutes); `SleepLog` (patient + date, encrypted hours); `SensorGoal` (daily steps, sleep hours).
- **Endpoints (`/api/v1/wearables/`):** consent; device pair / status / unpair; `POST readings/`
  (up to 500 samples, plausibility ranges, per-sample accept / duplicate counts); patient latest,
  day and range series; delete my sensor data; sleep log; goals and suggestions; psychologist
  summary / latest / series for a current patient (from care start only).
- **Storage:** about 31 KB per patient per day worn all day, about 3 MB at 90 days.
- **Jobs:** purge in `run_maintenance` (needs a new grant for the `mindcare_scheduler` role: a SQL
  step for the user). No Celery, no new package, no new service.
- **Audit:** psychologist reads, consent, pair / unpair, delete; uploads once per patient per day.
- **Throttles:** uploads 60/hour, reads 120/min.
- **Other modules:** `reports` gains a filled `sensors` section and factual indicators (no
  thresholds); the psychologist's AI-draft screen can fetch sensor averages to prefill the form
  (editable); suggestions link published wellness items; notifications use content-free templates.
- **Simulator:** `manage.py simulate_sensor` (local API, fake band) and 30 days in `seed_demo`.
- **Docs:** decisions, module-reference, module-tracker, validation-rules, `handoff/sensors.md`,
  and prompts for the App/Web and hardware members.

## Partner work
- **App:** a Bluetooth package (`flutter_blue_plus` proposed; the frontend member's approval),
  pairing, buffering and upload, consent screen, Pulse on real data, sleep log, goals,
  suggestions, remove hard-coded limits and mock data.
- **Web:** patient Sensors tab (trends, latest value polled every 60 s), report sensor section,
  step / sleep goal editor, remove sweat / EDA and the mock sensor flag.
- **Hardware:** ESP32 firmware: GATT service with one sample per minute
  `{timestamp, heart_rate, breathing_rate, steps}`, time set by the App, at least 24 h buffer,
  resend until the App acknowledges, battery level.

## Questions (one batch)
1. **Third signal.** A (Recommended): motion (steps per minute), no sweating: project-vision §15,
   the App already shows steps, and motion tells exercise from stress. B: sweating (EDA) as
   modules.md says. C: both.
2. **Path to the backend.** A (Recommended): band → App over Bluetooth → backend with the patient's
   login: no Wi-Fi setup or device secrets on the band. B: band → backend over Wi-Fi with a device
   token. C: both.
3. **Pairing.** A (Recommended): one active band per patient, registered by the App with the band's
   identifier; a new one replaces it. B: several bands. C: no registration.
4. **Batching.** A (Recommended): one sample a minute, upload every 5 min while the App is open and
   on reopening, up to 7 days late, duplicates ignored. Note: uploads keep the free Render backend
   awake (shared 750 h). B: upload every 15+ min, data is staler. C: every few seconds, far more
   storage and load.
5. **Storage and retention.** A (Recommended): minute detail 90 days, daily summaries 365 days,
   patient can delete all: fits the free 500 MB database. B: everything 365 days. C: daily
   summaries only, no in-day graphs.
6. **Consent.** A (Recommended): explicit versioned consent, off by default, covering collection and
   viewing by the current psychologist; withdrawing stops uploads, deleting is a separate button.
   B: separate "collect" and "share" switches. C: pairing counts as consent.
7. **Who sees it.** A (Recommended): patient, and the current psychologist for data since care
   started, never admins: same rule as reports. B: psychologist also sees earlier history. C: also
   admin totals.
8. **Real time.** A (Recommended): the App shows live values straight from the band; the Web polls
   the latest uploaded value every 60 s (up to about 5 min old). B: poll every 10 s with 1-minute
   uploads. C: WebSockets (new infrastructure).
9. **Calm / activated label.** A (Recommended): remove it and show numbers and trends only, since
   100 bpm / 20 per min are invented limits. B: the psychologist sets per-patient limits and the
   App says "above your usual range". C: keep the App's limits.
10. **Vital-sign alerts and SOS.** A (Recommended): none; the psychologist sees trends and changes
    against the previous period, nothing triggers SOS (§27). B: in-app flag to the psychologist
    against limits they set. C: automatic emergency flow (needs confirmed thresholds).
11. **Sleep.** A (Recommended): the patient logs last night's hours in the App: the band cannot
    measure sleep reliably. B: no sleep in this module. C: estimate from motion.
12. **Reminders and suggestions.** A (Recommended): only against step and sleep goals set by the
    psychologist (or the patient if none), plus "band not synced"; at most one a day of each, with
    links to published wellness items. B: compared with the patient's own average. C: fixed general
    targets chosen by us.
13. **Sending reminders.** A (Recommended): the web server checks when data arrives (after 18:00
    for steps) or sleep is logged, so GitHub never gets the encryption key. Not-synced uses
    timestamps only, in the existing scheduler. B: give the scheduler the key. C: keep daily totals
    unencrypted.
14. **6.6 AI drafts.** A (Recommended): the psychologist sees 7-day averages and chooses to prefill
    the AI form; no AI-service change. B: filled automatically. C: send trends to the AI service
    (work for the AI member).
15. **No hardware yet.** A (Recommended): backend simulator command plus seeded data, and a
    debug-only fake band in the App. B: seeded data only. C: wait for the band.
16. **Who builds the band?** A (Recommended): I write the Bluetooth contract and a ready prompt for
    your hardware person. B: the App member does hardware too. C: no band will be built, the App's
    simulator is the demo.
