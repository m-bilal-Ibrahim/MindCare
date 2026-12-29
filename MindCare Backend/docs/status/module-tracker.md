# Module tracker

Status of every bullet in the official module list ([../modules.md](../modules.md)),
per component. Built from the 2026-10-08 audit ([2026-10-08-status.md](2026-10-08-status.md))
and checked against `main` at `a295f11`. **Update this file at the end of every module.**

Status values: **done** (works end to end on real data) · **partial** (some of the
bullet works; the note says what's missing) · **mock only** (screens exist with
hardcoded data, no backend calls) · **not started** · **—** (that component has no
role in the bullet).

The Web is the psychologist/admin client; the App is the patient client. "Branch"
means the work sits on an unmerged branch.

Last updated: 2026-12-29 (workflow pack, backend: NGO phone and coverage, SOS by location, admin invites, contact form, notification switches, journal sharing; branch `backend/ngo-sos-invites-contact-journal`). Before that, the same day: (psychologists in communities, public profiles and enquiries, backend). Before that: 2026-12-11 (6.7 AI chat assistance, backend, branch `claude/ai-chat-0c5710`). Before that: 2026-12-08 (6.6 AI recommendations, backend, branch `claude/ai-recommendations-f2b183`). Before that: 2026-12-07 (6.13 engagement and rewards, backend, branch `claude/cranky-joliot-2b8d58`). Before that: 2026-12-06 (6.11 manual payments, backend, branch `manual-payments`). Before that: 2026-12-03 (6.11 payments, backend, branch `payments`). Before that: 2026-12-01 (6.8 community support, backend, branch `community-support`).
Before that: 2026-11-23 (scheduler and reminders, backend; earlier the same day,
6.9 wellness library and 6.14 reports). Before that: 2026-11-19 (care
plan + private journal, backend; earlier the same day, secure messaging). Before
that: 2026-11-18
(in-app notifications, backend; earlier the same day, Phase 2 module 5: therapy
notes). Before that:
2026-10-28, module 4 (booking and fees), module 3 (mood check-ins) and module 2
(SOS), backend. Before that: 2026-10-19
(Phase 2 module 1: password reset + email, backend).
Before that: 2026-10-15 (Phase 2 module 0: super-admin workflow + admin-panel-2,
backend). Earlier: 2026-10-11 (6.10 backend). Re-checked against `origin` on
2026-10-11: the partner merged Web PRs #38 (city search), #40 (name validation), #44
(pricing) and App PRs #39, #41; her App backend wiring is not on GitHub yet.

## 6.1 User Onboarding and Profile

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| Register with name, age, gender, contact details; optional mental health history | done (PR 6.1) | — | partial (branch `mobile/patient-signup-api`) | Quick signup unchanged (Q13); `profile_completion.missing` drives a skippable 'complete your profile' step (DOB, gender, phone, history). Encrypted, audited history at `/patients/me/history/`. App screens wait for the partner's branches |
| Profile photo upload; view and edit profile any time | done (PR 6.1) | — | mock only | `PUT/DELETE /patients/me/photo/` (EXIF removed, 1024 px, signed URLs); psychologists too (directory) |
| Choose which information is public and which is private | done (PR 6.1) | — | mock only | One switch covering name and photo (Q14); `privacy` lists what it reveals and what is always private |

## 6.2 Psychologist Onboarding

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| Register with personal and professional info, certifications, background, specializations | done | done | — | Text credentials at registration (Phase 2). Web: searchable city field (PR #38) and the name rule (PR #40) merged 2026-10-11; the other signup fields don't follow validation-rules.md yet (see the partner message) |
| Upload credentials and licences for verification | done (PR 6.2) | not started | — | Multipart registration with license, degree and up to 3 more; private storage. Files **optional** until `REQUIRE_CREDENTIAL_DOCS=true`, so the live JSON signup keeps working. The Web upload step is the partner's |
| AHPC registration verification (added 2026-12-28) | done (manual check) | not started | — | AHPC number, encrypted CNIC wiped at the decision, audited reveal, portal link; off until `REQUIRE_AHPC_VERIFICATION=true`. No AHPC API exists: request in `docs/ahpc-api-request.md`. Web screens: `docs/handoff/ahpc-verification.md` |
| Set availability, manage session bookings, video conferencing (Zoom / Meet) | done (Phase 2 module 4) | partial | mock only | Weekly hours in the psychologist's timezone + days off, 30/50/60-minute sessions with a 10-minute gap, request → confirm / propose another time, cancel, completed / no-show, exclusion constraint against double booking. 2026-12-28: per-date hours, blocked slots, calendar; Zoom / Meet / Teams / Jitsi links on confirmed sessions, ~15-minute reminder (`docs/handoff/calendar-meetings.md`). 2026-12-29: slot statuses, N-week patterns, time off, 13-month range (`docs/handoff/calendar-v2.md`). Web and App screens are the partner's: `docs/handoff/booking-fees.md` |

## 6.3 Admin Panel

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| Verify psychologist credentials; approve or reject registrations | done (PR 6.3) | partial (branch `web/admin-psychologist-approvals`) | — | Endpoints exactly per the contract; audited document links; Django admin uses the same service. Web: merge the partner's branch, then add the document viewer |
| Monitor platform activities; ensure policies are followed | done (PR 6.3, admin-panel-2) | mock only | — | Overview (now with recent suspensions/rejections), Users (pseudonyms for private patients, audited reveal), deactivate/reactivate. admin-panel-2 adds the psychologist directory (counts only), city verification (verify/merge/reject), content CRUD for quotes/duas/surahs with audio, "waiting since" and oldest-first queues, and the super-admin workflow (create admins with a temporary password, promote, step down, deactivate) plus password change for everyone. Web screens: `docs/handoff/admin-panel-2.md` |
| Moderate community content; manage reports and complaints | done (PR 6.3; content moderation in 6.8, branch `community-support`) | mock only | not started | Reports and complaints done (both directions, encrypted descriptions, dismiss/uphold). Community content: one case per item, dismiss / remove / remove and ban (7, 15, 30 days) |

## 6.4 Patient Profiling

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| Psychologists keep therapy notes and observations after each session | done (Phase 2 module 5) | mock only | — | Observations / interventions / plan, optional session link, all encrypted, every read and write audited; editable 24 h, then addenda; every version kept; current psychologist only, never admins. Web screens: `docs/handoff/therapy-notes.md` |
| Psychologists track progress and changes over time | done (Phase 2 modules 3, 5; care plan) | mock only | — | Progress rating 1–10 and risk level per note, over time for a chart (`clinical-notes/patients/{id}/progress/`), the patient's mood history, and care-plan adherence (7/30/90 days) with the patient's completion notes. Web screens: `docs/handoff/care-plan-journal.md` |
| Users view summarised insights of their progress | done (Phase 2 modules 3, 5; care plan) | — | mock only | `clinical-notes/me/progress/`: completed / upcoming sessions, the summary the psychologist writes for them, mood insights. Never notes. Care plan: goals, tasks, done today, adherence. App screens: `docs/handoff/therapy-notes.md`, `mood-check-ins.md`, `care-plan-journal.md` |

## 6.5 Sensor Monitoring and Health Tracking

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| Track breathing rate, heart rate and sweating through sensors | not started | — | mock only | project-vision §15 dropped sweating for motion; resolve before this module starts |
| Use the data to monitor mental/physical state in real time and personalise exercise recommendations | not started | — | mock only | |
| Notifications and reminders based on sensor data | not started | — | mock only | Needs notifications (roadmap Phase 10) |

## 6.6 AI Recommendations with Therapy Sessions

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| AI analyses mental health and sensor data to recommend exercises, sleep schedule and diet | partial (6.6) | partial | — | Per-patient AI **drafts**: the psychologist fills the AI form for a current patient (`POST recommendations/psychologist/patients/{id}/ai-drafts/`); age comes from the date of birth and is gated 18-49 before the AI is called. The old stateless `/ai/anxiety-prediction/` is unchanged. **Sensor data deferred to 6.5.** Screens: `docs/handoff/ai-recommendations.md` |
| AI learns from psychologist feedback (approval or update) | partial (6.6) | not started | — | The triple (input, raw AI answer, final version) is stored encrypted with a counts-only change summary and a rejection reason; the patient's separate training consent (off by default) gates `manage.py export_ai_training_triples`. **Not built:** retraining, evaluation, model versioning (decisions.md 2026-09-27 left them open) |
| Psychologist approves or updates recommendations | done (6.6) | not started | — | Edit, drop or add items, then approve (lands as care-plan goals and tasks in one plan version) or reject with a reason; the patient never sees a draft. The Web screens and the App consent toggle are the partners' |

## 6.7 AI Chat Assistance

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| 24/7 chatbot answering common mental health questions | done (6.7, backend) | — | mock only | Patient assistant "Aida": versioned notice, conversations (encrypted, patient only, deleted after 30 days idle), tone, 20/10 min and 100/day. **Needs the AI partner's `POST /chat`** (Groq, zero retention) and `AI_SERVICE_TOKEN` on both Render services; until then the chat answers 503 "Aida is waking up". Psychologist assistant (§14) deferred to a later module. Screens: `docs/handoff/ai-chat.md` |
| Suggests therapy or wellness options | done (6.7, backend) | — | mock only | Fixed suggestion codes turned into links by the backend: published library items ("general resources, not a personal plan"), the patient's psychologist or the directory. No personal plans (6.6 approval untouched) |
| Initial triage, coping strategies, directs to resources or psychologists | done (6.7, backend) | partial (admin flags) | mock only | Safety label per reply; crisis → fixed message + SOS resources + one-tap SOS. Web: admin chat-flag list is the partner's |

## 6.8 Community Support

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| Join or create communities; share experiences | done (6.8; psychologists 2026-12-29) | done for psychologists (waits for the switch) | mock only | Approved psychologists take part under their real name once `COMMUNITY_PSYCHOLOGISTS_ENABLED=true`, after the App shows the notice (`docs/handoff/community-psychologists.md`). Patients: creator applications approved by admins; instant joining; posts and comments anonymous by default under a per-community nickname. Screens are the partner's: `docs/handoff/community.md` |
| Interact, advise, volunteer, organise real-world activities | done (6.8) | — | mock only | Comments, heart / hug reactions, hide, block; creator-organised walks, coffees, meals and hikes with sign-ups. **Not included:** volunteer companion matching, ratings, paid outings, voice "Peer Talk" |
| Emotional support and belonging | done (6.8) | — | mock only | Outcome of the two bullets above |

## 6.9 Lifestyle and Wellness

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| Content: diet plans, exercise routines, stress-reduction techniques | done (6.9 library) | not started | mock only | Admin-managed articles, practices (with an optional breathing pattern for the App's player) and routines; cover image, audio, YouTube / Vimeo link; favourites; psychologists link items to care-plan tasks. 14 seeded items are **hidden placeholders awaiting clinical review**. Screens are the partner's: `docs/handoff/wellness.md` |
| Personalised suggestions from mental health needs and sensor data | deferred to 6.6 / 6.5 | — | mock only | AI suggestions need the Phase 6 approval workflow; sensor-based ones need 6.5. Until then the psychologist personalises by linking library items to care-plan tasks |
| Resources: mindfulness, yoga, nutrition, relaxation | done (6.9 library) | not started | mock only | Same library: categories `mindfulness`, `yoga`, `nutrition`, `relaxation`, plus `exercise`, `stress_reduction`, `sleep` |

## 6.10 Motivation Corner

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| Duas (audio + text) | done (PR 6.10) | — | mock only | 10 Quranic duas seeded (Tanzil text + Pickthall); admin-uploaded audio; patients who opted in only. App screens are the partner's |
| Quotes | done | — | mock only | `GET /motivation/quotes/`, `/random/`. App wiring is the partner's (not on GitHub yet) |
| Surahs (audio + text) | done (PR 6.10) | — | mock only | 5 short surahs seeded, verse per line; admin-uploaded audio; opt-in deleted on opt-out. App screens are the partner's |

## 6.11 Payments

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| View session fees, total sessions and total paid | done (6.11, branch `payments`) | mock only | mock only | Patient summary and history, psychologist earnings, admin list. Screens: `docs/handoff/payments.md` |
| Multiple secure payment methods (card, mobile wallets) | partial (6.11) | mock only | mock only | **Manual payments** (branch `manual-payments`): the patient pays by JazzCash / Easypaisa / Raast / bank outside the app, uploads a screenshot, an admin confirms; demo details only, no real money. Stripe hosted page also built, **test mode only**, not run for real (no Stripe account in Pakistan). No online gateway yet |
| Invoicing, receipts and session booking | done (6.11) | mock only | mock only | Numbered invoice that is also the receipt, as data (no PDF files); booking from Phase 2 module 4 |

## 6.12 NGO Onboarding and Emergency SOS

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| SOS button on every screen starts an emergency flow | done (Phase 2 module 2) | — | mock only | `POST /emergency/sos/`: manual button only, never throttled or blocked, cancel within 5 min. App screens are the partner's: `docs/handoff/sos.md` |
| Helplines, nearby hospitals, emergency contacts, live psychologist connection | done (Phase 2 module 2) | not started | mock only | Admin-entered helplines (per country) and hospitals (per city), none seeded; up to 3 encrypted contacts emailed on SOS; the current psychologist is emailed (no on-call pool); approved NGOs serving the area. Device coordinates encrypted, cleared after 90 days |
| Chatbot detects distress and activates SOS; emergency activity logged for admins | done (Phase 2 module 2; 6.7) | not started | mock only | Admin SOS log done plus a psychologist alert list. 6.7: the AI's `crisis` label shows the SOS resources and a one-tap SOS (`chat/.../sos/`, linked to the flag); **the bot never presses SOS itself** (§27: no invented escalation); content-free `chat/admin/flags/` for admins and an in-app alert to the current psychologist |

## 6.13 Engagement and Rewards

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| Points, badges and streaks for activities, sessions and check-ins | done (6.13) | — | mock only | Ledger with one award per event: check-in 10, journal 5, task 5, wellness practice 5 (new `me/wellness/{id}/done/`), completed session 50; 40-point daily cap on tasks and practices; 12 badges; activity streak with a weekly rest day. Patient only. App screens: `docs/handoff/rewards.md`
| Levels and milestones | done (6.13) | — | mock only | 10 fixed levels, level-up and badge notifications (generic wording)
| Rewards (discounts, premium content, session benefits), optional leaderboards | partial (6.13) | — | mock only | Session discount vouchers done (5/10/15/20% at levels 3/5/8/10, applied through `voucher_id` when paying; psychologist credited the full fee). **Deferred:** premium content and other benefits (premium model undecided, §28); leaderboards (privacy: competition and pseudonym rules; see decisions.md 2026-12-07)

## 6.14 Automated Reports

| Bullet | Backend | Web | App | Notes |
|---|---|---|---|---|
| Weekly and monthly reports on activity, mood and therapy progress | done (reports, on demand) | mock only | — | `GET reports/psychologist/patients/{id}/report/` (`period` = week, month or custom): sessions, note ratings and risk levels, mood, care-plan adherence, SOS; never note, check-in or journal text. On demand only (no scheduler, so no automatic weekly email). Web screens: `docs/handoff/reports.md` |
| Visual insights: trends, behaviour changes, sensor indicators | partial (reports) | mock only | — | Chart-ready series (daily ≤ 31 days, else weekly), comparison with the previous period, factual indicators. **Sensor indicators wait for 6.5** (`sensors.available: false`) |
| Psychologists use reports to adjust treatment | done (reports) | mock only | — | Current psychologist only, audited; per-goal and per-task adherence feeds care-plan edits |

## Cross-cutting

| Item | Status | Notes |
|---|---|---|
| Public psychologist profiles and enquiries | backend done (2026-12-29) | Opt-in public profile; limited patient enquiries with reply / decline / block and a care request from them. Web and App screens: `docs/handoff/public-profiles.md` |
| Workflow pack (2026-12-29) | backend done | NGO contact phone + coverage with admin fill-in, optional until `REQUIRE_NGO_CONTACT=true` (`docs/handoff/ngo-signup.md`); SOS resources by location and one NGO phone (`sos.md`); admin invite links, **off** until `ADMIN_INVITES_ENABLED=true` (`admin-panel-2.md`; the Web needs `/activate-admin` first); `POST contact/` (`contact.md`); four notification switches (`reminders.md`); per-entry journal sharing with the current psychologist (`care-plan-journal.md`). Messaging online / typing / attachments: later. Web and App screens are the partners' |
| Integration gaps (2026-12-27) | backend done | Helpline and hospital admin API, sign-up email code and domain checks, reschedule, data export and deletion request, patient search, smaller fields; screens: `docs/handoff/integration-gaps.md` |
| Patient journal (project-vision §11) | backend done (2026-11-19) | Private entries (title, body, feeling tags, optional same-day check-in link), all encrypted; patient only, never the psychologist or admins; edit any time, hard delete, writes audited; 20 a day; fixed safety notice; no scanning. App screens are the partner's: `docs/handoff/care-plan-journal.md` |
| Secure messaging (patient ↔ psychologist) | backend done (2026-11-19) | One encrypted text conversation per pair; participants only (others 404, admins never); read-only for the patient after care ends, former psychologist loses access; delete within 5 min; 30 messages / 10 min; `new_message` notification without content; polling. Web and App screens are the partner's: `docs/handoff/messaging.md` |
| In-app notifications | backend done (2026-11-18) | Fixed-template notifications for booking, relationships, SOS, account review, password change and the progress summary; list / unread-count / read / read-all / delete; 90-day retention. No push. Web and App bell screens are the partner's: `docs/handoff/notifications.md` |
| Scheduler and reminders | backend done (2026-11-23) | GitHub Actions cron runs `run_maintenance` (daily purges + Supabase heartbeat) and `send_reminders` (every 15 min): session (~24 h, ~1 h), care request expiring, care-plan tasks due, check-in; in-app, email for the 24 h session and care-request ones; quiet hours, opt-out at `notifications/preferences/`. **Not live until the role and GitHub secrets are set up** (`docs/deployment.md`, "Scheduler"). Settings screens are the partner's: `docs/handoff/reminders.md` |
| Password reset and email | backend done (module 1) | 6-digit code by email; password-changed notice; approval/rejection emails; Brevo over HTTPS (Resend by settings). Web and App "Forgot password" screens are the partner's: `docs/handoff/password-reset-email.md`. Production sends nothing until the Render email variables are set |
| Super-admin workflow and password change | backend done (module 0) | Web screens (admin management, change password) and the App's change-password screen are the partner's; see `docs/handoff/admin-panel-2.md` |
| Patient ↔ psychologist relationships | Backend done, Web done, App mock only | Patient side in the App is Phase 1 item (f) |
| File storage (`integrations/storage_client`) | backend done (PR foundations) | Private Supabase bucket, signed URLs, magic-byte checks, EXIF removal. Used by 6.1, 6.2, 6.10 |
| DB-backed PHI access audit trail | backend done (PR foundations) | `apps/audit`, append-only, fail closed; field encryption for health data ready too |
| Web lint / typecheck / tests | missing | `package.json` has only `dev`, `build`, `preview` |
| Input validation (docs/validation-rules.md) | Backend done; Web partial (full name in therapist signup, PR #40); App not started | Frontend work is the partner's; open gaps listed in the 2026-10-11 partner message |
