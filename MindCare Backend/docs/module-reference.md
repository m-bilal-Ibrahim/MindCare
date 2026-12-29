# Module Reference

This is a running technical reference of the backend codebase, built up incrementally
as features are implemented. For every file that carries logic (services, selectors,
API views, tasks, etc.) it records:

- the file and the function/class in it
- what that function/class does
- the API endpoint it powers, if any
- which frontend (MindCare Web, MindCare App, or neither) consumes it

This file is not architecture documentation — see @architecture.md for that. Its
purpose is to give whoever writes the final FYP project documentation a complete,
accurate inventory of the codebase to work from, without having to re-derive it from
the source at the end of the project. It is kept up to date as we go rather than
reconstructed later, per the rule in @../CLAUDE.md.

## How to add an entry

Append a row to the relevant app's table below (add a new `### apps/<app_name>`
section, in alphabetical order, if one doesn't exist yet) whenever you implement a
new service, selector, or API endpoint. Keep entries one row per function/class.

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| _example:_ `apps/accounts/services.py` | `register_patient()` | Creates a `User` + `PatientProfile` in one transaction, sends verification email | `POST /api/v1/accounts/register/` | MindCare Web, MindCare App |

---

### apps/accounts

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/accounts/models.py` | `User` | Custom auth user model: email login, `role`, `approval_status`, `is_super_admin`, `adult_confirmed_at` (18+ declaration timestamp) | — | MindCare Web, MindCare App |
| `apps/accounts/models.py` | `User.last_active_at` | Last activity, psychologists only (shown as a band) | — | MindCare App |
| `apps/accounts/services.py` | `register_user()` | Requires the 18+ declaration (stamps `adult_confirmed_at`), creates `User` + role profile in one transaction via `PROFILE_CREATORS` (no signals), logs a `register` audit event only on success | `POST /api/v1/accounts/register/` | MindCare Web, MindCare App |
| `apps/accounts/services.py` | `authenticate_and_check_approval()` | Authenticates credentials and enforces the `approval_status` gate for psychologist/NGO accounts | `POST /api/v1/accounts/login/` | MindCare Web, MindCare App |
| `apps/accounts/services.py` | `record_token_refresh()` | Logs a `token_refresh` audit event | `POST /api/v1/accounts/refresh/` | MindCare Web, MindCare App |
| `apps/accounts/services.py` | `record_logout()` | Logs a `logout` audit event | `POST /api/v1/accounts/logout/` | MindCare Web, MindCare App |
| `apps/accounts/selectors.py` | `get_user_from_refresh_token()` | Decodes a refresh token and looks up its owning user | — | MindCare Web, MindCare App |
| `apps/accounts/api/views.py` | `RegisterView` | Public registration for patient/psychologist/NGO (never admin); nested role-specific `profile`; `is_adult_confirmed` must be the JSON boolean `true` (strict, no coercion); returns the user and their profile | `POST /api/v1/accounts/register/` | MindCare Web, MindCare App |
| `apps/accounts/api/views.py` | `LoginView` | JWT login; embeds `role` claim; blocks pending/rejected accounts; throttled | `POST /api/v1/accounts/login/` | MindCare Web, MindCare App |
| `apps/accounts/api/views.py` | `RefreshView` | Rotates JWT refresh tokens, blacklists the token just used | `POST /api/v1/accounts/refresh/` | MindCare Web, MindCare App |
| `apps/accounts/api/views.py` | `LogoutView` | Blacklists the presented refresh token | `POST /api/v1/accounts/logout/` | MindCare Web, MindCare App |
| `apps/accounts/authentication.py` | `ActivityTrackingJWTAuthentication` | DRF default auth: simplejwt + `record_activity()`, except on refresh/logout | all authenticated endpoints | MindCare Web, MindCare App |
| `apps/accounts/schema.py` | `ActivityTrackingJWTScheme` | drf-spectacular extension (registered in `AccountsConfig.ready()`): documents `ActivityTrackingJWTAuthentication` as the `jwtAuth` bearer-JWT security scheme | `/api/docs/`, `/api/schema/` (security on authenticated endpoints) | MindCare Web, MindCare App (API docs) |
| `apps/accounts/admin.py` | `UserAdmin` | Interim Django-admin approval of pending psychologist/NGO accounts; add disabled (users created only via `register_user()`); password, role, and super-admin flags not editable; deactivating/rejecting ends care relationships (moving back to pending only pauses them) | `/admin/accounts/user/` | neither (Django admin) |
| `apps/accounts/demo.py` | `seed_demo_accounts()`, `remove_demo_accounts()`, `DEMO_EMAILS` | Idempotent demo data through the real services: 6 approved psychologists (plain names, bios starting "Demo account, not a real psychologist.", `@example.com`, `DEMO-` licenses; re-running renames accounts seeded with the old "(Demo)" suffix; mixed specializations, languages, cities, genders, accepting on/off) and 2 patients with timezone and date of birth; patient 1 accepted with Dr. Sara Ahmed and patient 2 pending to her (via `request_psychologist()` / `accept_request()`; an expired request is renewed on re-run); removal deletes only those emails, relationship rows first (PROTECT) | — | neither (tooling) |
| `apps/accounts/management/commands/seed_demo.py` | `Command` | `python manage.py seed_demo` (password from the `DEMO_PASSWORD` env var, never printed) and `seed_demo --remove` | — | neither (tooling) |

---

### apps/ai

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `integrations/ai_service/client.py` | `chat()` | 6.7: `POST /chat` with the `X-Service-Token` header (`AI_SERVICE_TOKEN`); same error mapping as `predict()`; never logs the conversation | — | neither (internal) |
| `integrations/ai_service/client.py` | `predict()`, `AIServiceUnavailable`, `AIServiceRejected` | Stdlib HTTP call to the AI service's `POST /patient-summary` (a superset of `/predict`) (base URL from `AI_SERVICE_URL`); 400/422 → rejected with the AI's flattened `detail`; timeout, connection error, 5xx, other 4xx, non-JSON or no URL → unavailable; never logs the body | — | neither (internal) |
| `apps/ai/services.py` | `predict_anxiety_risk()` | Forwards the features to the AI's `/patient-summary` with a 60 s timeout; returns the self-rated social anxiety prediction (Low / Medium / High) plus caveat, estimated severity tier and recommendation bundle; nothing stored or logged | `POST /api/v1/ai/anxiety-prediction/` | MindCare Web |
| `apps/ai/api/serializers.py` | `AnxietyPredictionRequestSerializer`, `AnxietyPredictionResponseSerializer`, `OCCUPATIONS`, `GENDERS`, `SEVERITY_TIERS` | Request keys exactly as the AI expects (17 required fields with explicit bounds, plus optional `Gender` and `Alcohol Consumption (drinks/week)`; unknown keys rejected); response documents the `/patient-summary` shape (`caveat`, `estimated_severity_tier`, `severity_tier_basis`, `recommendation_bundle`) | — | MindCare Web |
| `apps/ai/api/views.py` | `AnxietyPredictionView`, `AIPredictionRateThrottle` | Social anxiety assessment. Approved, active psychologists only (patients 403); invalid input → 400 `{field: [message]}`; AI rejection → 400 `{detail}`; AI unavailable → 503 "waking up"; throttled (`ai_prediction`, 20/min per user) | `POST /api/v1/ai/anxiety-prediction/` | MindCare Web |

---

### apps/motivation

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/motivation/models.py` | `MotivationalContent`, `Quote`, `QuoteCategory` | Abstract base (`is_active`, `created_at`) for Motivation Corner content; `Quote` = text, optional author, optional category (`hope`, `resilience`, `calm`, `self_care`). Religious content (Dua/Surah/Hadith with audio) will be a separate model, served only on opt-in. Migration 0002 seeds 30 non-religious quotes | — | MindCare App |
| `apps/motivation/selectors.py` | `active_quotes()`, `random_active_quote()` | Active quotes only, newest first, optional category; random pick by count + random offset (no `ORDER BY RANDOM()`), `None` when there are none | see views | MindCare App |
| `apps/motivation/admin.py` | `QuoteAdmin` | List, search (text, author), filter, inline `is_active` toggle and show/hide actions; changes appear in the API on the next request | `/admin/motivation/quote/` | neither (Django admin) |
| `apps/motivation/api/serializers.py` | `QuoteSerializer`, `QuoteQuerySerializer` | `{id, text, author, category}`, blank author/category as `null`; `category` query param validated (unknown → 400) | — | MindCare App |
| `apps/motivation/api/views.py` | `QuoteListView`, `RandomQuoteView`, `MotivationRateThrottle` | Any logged-in user; paginated active quotes with `?category=`, and one random active quote (404 `No quotes available.`); throttled (`motivation`, 60/min per user, shared by both) | `GET /api/v1/motivation/quotes/`, `GET /api/v1/motivation/quotes/random/` | MindCare App |

---

### apps/ngo

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/ngo/models.py` | `NGOProfile`, `NGOServiceArea` | NGO organisation details (credentials locked; registration number and official contacts admin-only) and service areas (country + optional city; no city = nationwide) | — | MindCare Web |
| `apps/ngo/services.py` | `create_ngo_profile()` | Creates the profile + service areas at registration; validates email, website, phone, timezone and field lengths at the service layer; `official_email` stored normalized (lower-cased); generic duplicate-registration error | via `POST /api/v1/accounts/register/` | MindCare Web |
| `apps/ngo/services.py` | `update_ngo_profile()` | Owner edits; credential lock; service-layer email/website/phone/timezone/length validation; `official_email` stored normalized (lower-cased); a provided `service_areas` list replaces the set | `PATCH /api/v1/ngo/me/` | MindCare Web |
| `apps/ngo/selectors.py` | `get_ngo_profile_for_user()` | Loads the requesting NGO's own profile | `GET /api/v1/ngo/me/` | MindCare Web |
| `apps/ngo/admin.py` | `NGOProfileAdmin` | Django-admin corrections; add disabled and `user` read-only (profiles created only by `register_user()`); credential/email edits normalized like the service layer | `/admin/ngo/ngoprofile/` | neither (Django admin) |
| `apps/ngo/api/views.py` | `MyNGOProfileView` | Owner-only read/update of the NGO profile | `GET`/`PATCH /api/v1/ngo/me/` | MindCare Web |

---

### apps/patients

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/patients/models.py` | `PatientProfile` | Patient demographics/preferences, immutable pseudonym, `is_profile_public` (default False); no health data | — | MindCare App |
| `apps/patients/services.py` | `create_patient_profile()` | Creates the profile at registration with a unique pseudonym (retries collisions) | via `POST /api/v1/accounts/register/` | MindCare App |
| `apps/patients/services.py` | `update_patient_profile()` | Owner edits; rejects pseudonym changes, under-18 DOB, bad timezone/phone; resolves city; date of birth can be corrected but never cleared once set (Phase 3) | `PATCH /api/v1/patients/me/` | MindCare App |
| `apps/patients/selectors.py` | `get_patient_profile_for_user()` | Loads the requesting patient's own profile | `GET /api/v1/patients/me/` | MindCare App |
| `apps/patients/selectors.py` | `get_patient_display_identity()` | Single rule for real name vs pseudonym; an admin reveal of a private profile logs `identity_reveal`; the assigned-psychologist exception is now live (accepted relationship to an approved, active psychologist, not logged); Phase 11 must use it | — (no endpoint in Phase 2) | MindCare Web, MindCare App (Phase 3+) |
| `apps/patients/admin.py` | `PatientProfileAdmin` | Django-admin view/edit; add disabled and `user` read-only | `/admin/patients/patientprofile/` | neither (Django admin) |
| `apps/patients/api/views.py` | `MyPatientProfileView` | Owner-only read/update of the patient profile | `GET`/`PATCH /api/v1/patients/me/` | MindCare App |

---

### apps/psychologists

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/psychologists/models.py` | `PsychologistProfile` | Credentials (locked after registration; license number admin-only, unique per issuing country) + editable professional details | — | MindCare Web |
| `apps/psychologists/models.py` | `PsychologistProfile.is_accepting_patients`, `not_accepting_reason` | Psychologist-set "accepting new patients" switch with a reason (`fully_booked`, `away`, `other`) | — | MindCare Web |
| `apps/psychologists/services.py` | `create_psychologist_profile()` | Creates the profile at registration; normalizes license; generic duplicate-license error | via `POST /api/v1/accounts/register/` | MindCare Web |
| `apps/psychologists/services.py` | `update_psychologist_profile()` | Owner edits; rejects changed credential fields (`credential_field_locked`), accepts unchanged ones; validates `gender` at the service layer (invalid value raises `DomainValidationError`, `None` clears it) | `PATCH /api/v1/psychologists/me/` | MindCare Web |
| `apps/psychologists/selectors.py` | `get_psychologist_profile_for_user()` | Loads the requesting psychologist's own profile | `GET /api/v1/psychologists/me/` | MindCare Web |
| `apps/psychologists/selectors.py` | `visible_psychologists()`, `list_directory()`, `get_directory_entry()` | Approved, active psychologists only; filters (specialization, language, gender, country, city, accepting, name search) combined with AND; accepting first, then most recently active (never active last), then name | `GET /api/v1/psychologists/directory/` | MindCare App |
| `apps/psychologists/admin.py` | `PsychologistProfileAdmin` | Django-admin corrections; add disabled and `user` read-only; license/authority/qualifications edits normalized like the service layer | `/admin/psychologists/psychologistprofile/` | neither (Django admin) |
| `apps/psychologists/api/views.py` | `MyPsychologistProfileView` | Owner-only read/update of the psychologist profile | `GET`/`PATCH /api/v1/psychologists/me/` | MindCare Web |
| `apps/psychologists/api/serializers.py` | `DIRECTORY_CARD_FIELDS`, `DirectoryCardSerializer`, `MinimalCardSerializer`, `DirectoryQuerySerializer` | Patient-facing psychologist card with an explicit field list (never `license_number`, `last_active_at`, `not_accepting_reason`); `last_active` as a band; minimal `{id, full_name}` card when the psychologist is no longer approved and active; directory query params validated (bad `city`/`accepting`/`gender` give 400; whitespace-only `search` means no filter) | `GET /api/v1/psychologists/directory/` | MindCare App |
| `apps/psychologists/api/views.py` | `DirectoryListView`, `DirectoryDetailView`, `DirectoryRateThrottle` | Logged-in patients only; paginated directory (20 per page, max 50) and single card (404 if not approved and active); throttled (`directory`, 60/min) | `GET /api/v1/psychologists/directory/`, `GET /api/v1/psychologists/directory/<id>/` | MindCare App |
| `apps/psychologists/api/serializers.py` | `BlankAsNoneChoiceField` | `ChoiceField` where `""`, whitespace-only and `null` all mean "no reason given" (`None`), so the service returns its single "Choose a reason…" message instead of DRF's "not a valid choice"; used for the availability `reason` and the psychologist end `reason` | `PUT /api/v1/psychologists/me/availability/`, `POST /api/v1/relationships/patients/<id>/end/` | MindCare Web |
| `apps/psychologists/api/serializers.py` | `AvailabilitySerializer` | Availability body `{accepting, reason}`; `reason` from `NotAcceptingReason`, unknown keys rejected | `PUT /api/v1/psychologists/me/availability/` | MindCare Web |
| `apps/psychologists/api/views.py` | `AvailabilityView` | The psychologist's own "accepting new patients" switch; approved, active psychologists only (403 when pending/rejected/inactive); reason required when off (400), cleared when on; the reason is never shown to patients | `GET`/`PUT /api/v1/psychologists/me/availability/` | MindCare Web |

---

### apps/reference

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/reference/models.py` | `Country`, `City`, `Language`, `Specialization` | Shared reference data; seeded by migration 0002 (ISO 3166-1, ISO 639-1, major Pakistani cities, PLACEHOLDER specializations), maintained in Django admin. `City.is_verified`: seeded cities verified by migration 0003 (which also renames Turkey to Türkiye); cities typed at registration stay unverified until an admin verifies them | — | MindCare Web, MindCare App |
| `apps/reference/services.py` | `resolve_city()` | Case/whitespace-insensitive city match per country, creating it if new (race-safe) | — (used by profile writes) | MindCare Web, MindCare App |
| `apps/reference/services.py` | `resolve_location_fields()` | Shared country/city rules for profile writes | — | neither (internal) |
| `apps/reference/services.py` | `ensure_active_choices()` | Rejects empty or retired language/specialization choices | — | neither (internal) |
| `apps/reference/selectors.py` | `list_countries()`, `search_cities()`, `list_languages()`, `list_specializations()` | Public dropdown data; `search_cities()` returns verified cities only | see views | MindCare Web, MindCare App |
| `apps/reference/admin.py` | `CityAdmin` | Shows/filters/edits `is_verified` inline and offers a "Mark selected cities as verified" action | `/admin/reference/city/` | neither (Django admin) |
| `apps/reference/api/views.py` | `CountryListView` | List countries | `GET /api/v1/reference/countries/` | MindCare Web, MindCare App |
| `apps/reference/api/views.py` | `CityListView` | Prefix city search within a country (max 20, verified cities only); query validated by `CityQuerySerializer` (`country` required, 2 letters; `search` max 120; null bytes rejected with 400) | `GET /api/v1/reference/cities/?country=PK&search=lah` | MindCare Web, MindCare App |
| `apps/reference/api/views.py` | `LanguageListView` | List active languages | `GET /api/v1/reference/languages/` | MindCare Web, MindCare App |
| `apps/reference/api/views.py` | `SpecializationListView` | List active specializations | `GET /api/v1/reference/specializations/` | MindCare Web |

---

### apps/relationships

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/relationships/models.py` | `CareRelationship` | One row per request; becomes the relationship when accepted; one open (pending/accepted) row per patient via `relationships_one_open_per_patient`; profiles referenced with PROTECT | — | MindCare Web, MindCare App |
| `apps/relationships/models.py` | `CareRelationship.effective_status` | Read-only status with expiry evaluated on read (a pending row past `expires_at` reads as `expired`); never writes, services persist the expiry on their next write; the `status` shown in the patient view | — | MindCare Web, MindCare App |
| `apps/relationships/admin.py` | `CareRelationshipAdmin` | Read-only support view; patients by pseudonym | `/admin/relationships/carerelationship/` | neither (Django admin) |
| `apps/relationships/selectors.py` | `get_active_relationship()` | The single "is this patient in active care?" check (accepted row, psychologist approved and active); Phase 9 hook | — | neither (internal) |
| `apps/relationships/selectors.py` | `is_assigned_psychologist()` | True only for an accepted row to a currently approved, active psychologist; used by `get_patient_display_identity()` | — | neither (internal) |
| `apps/relationships/selectors.py` | `requester_summary()` | Pre-acceptance view of a requester: pseudonym, language, timezone, country, gender, age (never name/city/phone/date of birth) | `GET /api/v1/relationships/inbox/` | MindCare Web |
| `apps/relationships/selectors.py` | `psychologist_inbox()`, `psychologist_patients()`, `psychologist_patient()`, `psychologist_history()`, `patient_current()`, `patient_requests()`, `recent_psychologists()`, `last_active_band()` | Ownership-scoped reads for both sides; psychologist reads cover only the caller's own rows | `GET /api/v1/relationships/{inbox,patients,patients/<id>,history,current,requests,recent}/` | MindCare Web, MindCare App |
| `apps/relationships/selectors.py` | `psychologist_is_visible()` | Shared "approved and active" check for a psychologist profile (used by the selectors above and the patient-view serializer's full vs minimal card) | — | neither (internal) |
| `apps/relationships/services.py` | `request_psychologist()` | Date of birth required; generic "isn't available" for unapproved/inactive/unknown psychologists; accepting check; stale pending expired in the same transaction; one open row; 30-day decline cooldown | `POST /api/v1/relationships/requests/` | MindCare App |
| `apps/relationships/services.py` | `cancel_request()`, `accept_request()`, `decline_request()` | Row-locked, ownership-checked (404), expiry-aware state changes; decline sets the 30-day cooldown | `POST /api/v1/relationships/requests/<id>/{cancel,accept,decline}/` | MindCare App, MindCare Web |
| `apps/relationships/services.py` | `end_relationship()` | The only way an accepted relationship ends; reason validated per `ended_by` (`subscription_lapsed` system-only, reserved for Phase 9); row-locked; "ended" audit line written only after commit | — (called by the views below and by Phase 9) | neither (internal) |
| `apps/relationships/services.py` | `patient_end_relationship()` | Patient ends their psychologist; `confirm` must be JSON `true` | `POST /api/v1/relationships/current/end/` | MindCare App |
| `apps/relationships/services.py` | `psychologist_end_relationship()` | Psychologist ends with a required reason (`treatment_completed`, `referred_elsewhere`, `other`) | `POST /api/v1/relationships/patients/<id>/end/` | MindCare Web |
| `apps/relationships/services.py` | `end_for_unavailable_account()` | On deactivation or rejection: accepted rows end (system/account_unavailable), pending rows expire; not on pending (pause) | — (called from `UserAdmin.save_model`) | neither (internal) |
| `apps/relationships/services.py` | `set_accepting_status()` | Accepting switch; reason required when off, cleared when on | `PUT /api/v1/psychologists/me/availability/` | MindCare Web |
| `apps/relationships/services.py` | `record_activity()` | Psychologist `last_active_at`, at most every 15 min via cache key; cache errors skip silently; a failed DB write clears the key and logs one warning with the exception type only (no user id, message or traceback) | — | neither (internal) |
| `apps/relationships/api/serializers.py` | `RequestCreateSerializer`, `PatientEndSerializer`, `RelationshipPatientViewSerializer` | Request body (`psychologist` id, unknown keys rejected); end confirmation via `StrictTrueField`; the patient's view of a relationship with the full card or the minimal card | — | MindCare App |
| `apps/relationships/api/views.py` | `RequestListCreateView`, `RelationshipRequestRateThrottle` | GET: the patient's paginated request history (the App's history screen); POST: send a request (only POST throttled, `relationship_requests`, 10/hour) | `GET`/`POST /api/v1/relationships/requests/` | MindCare App |
| `apps/relationships/api/views.py` | `CancelRequestView` | Patient cancels their own pending request (another patient's gives 404) | `POST /api/v1/relationships/requests/<id>/cancel/` | MindCare App |
| `apps/relationships/api/views.py` | `CurrentRelationshipView` | The patient's pending (unexpired) or accepted relationship, or `{"relationship": null}` | `GET /api/v1/relationships/current/` | MindCare App |
| `apps/relationships/api/views.py` | `EndCurrentRelationshipView` | Patient ends their psychologist; body `{"confirm": true}` (JSON true only) | `POST /api/v1/relationships/current/end/` | MindCare App |
| `apps/relationships/api/views.py` | `RecentPsychologistsView` | Up to 10 past psychologists (approved, active, no open row) as directory cards | `GET /api/v1/relationships/recent/` | MindCare App |
| `apps/relationships/api/serializers.py` | `InboxItemSerializer`, `AssignedPatientSerializer`, `ASSIGNED_PATIENT_FIELDS`, `HistoryItemSerializer`, `DeclineSerializer`, `PsychologistEndSerializer` | Psychologist-facing shapes: inbox item with `requester_summary()` (pseudonym, language, timezone, country, gender, age; no name); assigned patient (real name, age, never `date_of_birth`); history item (pseudonym only); decline body (optional `reason`) and end body (`reason` from `treatment_completed`/`referred_elsewhere`/`other`), unknown keys rejected | — | MindCare Web |
| `apps/relationships/api/views.py` | `InboxView` | The psychologist's own pending, unexpired requests, oldest first; logged-in, approved and active psychologists only (`IsPsychologist` + `IsApprovedPsychologist`) | `GET /api/v1/relationships/inbox/` | MindCare Web |
| `apps/relationships/api/views.py` | `AcceptRequestView` | Accept an own pending request → `{id, status}`; another psychologist's request gives 404, a stale one 400; logged-in, approved and active psychologists only (`IsPsychologist` + `IsApprovedPsychologist`) | `POST /api/v1/relationships/requests/<id>/accept/` | MindCare Web |
| `apps/relationships/api/views.py` | `DeclineRequestView` | Decline an own pending request with an optional reason (starts the 30-day cooldown) → `{id, status}`; another psychologist's gives 404; logged-in, approved and active psychologists only (`IsPsychologist` + `IsApprovedPsychologist`) | `POST /api/v1/relationships/requests/<id>/decline/` | MindCare Web |
| `apps/relationships/api/views.py` | `PatientListView` | The psychologist's current (accepted) patients with real name and age, never date of birth; logged-in, approved and active psychologists only (`IsPsychologist` + `IsApprovedPsychologist`) | `GET /api/v1/relationships/patients/` | MindCare Web |
| `apps/relationships/api/views.py` | `PatientDetailView` | One current patient; 404 unless it is the caller's own accepted row (access ends the moment care ends); logged-in, approved and active psychologists only (`IsPsychologist` + `IsApprovedPsychologist`) | `GET /api/v1/relationships/patients/<id>/` | MindCare Web |
| `apps/relationships/api/views.py` | `PatientEndView` | Psychologist ends an own relationship; `reason` required (`Choose a reason.`), `patient_unresponsive` rejected; returns the history item; another psychologist's row gives 404; logged-in, approved and active psychologists only (`IsPsychologist` + `IsApprovedPsychologist`) | `POST /api/v1/relationships/patients/<id>/end/` | MindCare Web |
| `apps/relationships/api/views.py` | `HistoryView` | The psychologist's own ended relationships, pseudonym only (not the patient's request history, which is `GET /requests/`); logged-in, approved and active psychologists only (`IsPsychologist` + `IsApprovedPsychologist`) | `GET /api/v1/relationships/history/` | MindCare Web |

---

### apps/stats

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/stats/selectors.py` | `get_public_platform_stats()` | Cached (5 min) aggregate counts: `people_in_care` = patients with an accepted relationship to an approved, active psychologist (Phase 3; no longer temporary), approved psychologists, distinct cities of vetted profiles only (active patients; active AND approved psychologists and NGOs; not NGO service areas) | `GET /api/v1/stats/public/` | MindCare Web |
| `apps/stats/api/views.py` | `PublicStatsView` | Unauthenticated, rate-limited (`public_stats`, 60/min) public counts; exact contract `{people_in_care, verified_therapists, cities}` | `GET /api/v1/stats/public/` | MindCare Web |

---

### core/ (shared, non-app modules)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `core/permissions.py` | `IsPatient`, `IsPsychologist`, `IsAdmin`, `IsNGO` | Role-level DRF permission classes | — | MindCare Web, MindCare App |
| `core/permissions.py` | `IsApprovedPsychologist` | Psychologist whose account is active and approved (pending/paused, rejected and deactivated are refused); used with `IsPsychologist` on every Phase 3 psychologist endpoint, not on the Phase 2 `/me/` profile endpoints | all psychologist-facing `/api/v1/relationships/` endpoints, `/api/v1/psychologists/me/availability/` | MindCare Web |
| `core/permissions.py` | `IsOwnerOfObject` | Reusable object-level ownership permission base class, for future apps to subclass | — | (foundation for future apps) |
| `core/audit.py` | `log_auth_event()` | Emits structured, PHI-free JSON audit log lines for auth events | — | neither (internal) |
| `core/exceptions.py` | `DomainValidationError` | Raised by services when a business rule rejects input; views turn it into a 400 | — | neither (internal) |
| `core/validators.py` | `validate_iana_timezone`, `E164_VALIDATOR`, `validate_adult_date_of_birth`, `normalize_display_text`, `normalize_identifier`, `normalize_email_address`, `run_validator` | Shared validators/normalizers for profile fields (timezone, phone, 18+ DOB, city names, license/registration numbers, email addresses) | — | neither (internal) |
| `core/choices.py` | `Gender` | Shared gender choices for patient/psychologist profiles | — | MindCare Web, MindCare App |
| `core/serializers.py` | `RejectUnknownFieldsMixin` | Makes serializers reject undeclared keys (e.g. `pseudonym`) with a 400; checked in `to_internal_value`, so nested and `many=True` children (e.g. each NGO `service_areas` item) are covered too | — | neither (internal) |
| `core/serializers.py` | `StrictTrueField` | Custom DRF field that accepts **only** the JSON boolean `true`, rejecting coerced truthy values like `"true"`, `1`, `"yes"` (used for legal declarations like the 18+ confirmation); documented as a boolean in the OpenAPI schema | — | neither (internal) |
| `core/pagination.py` | `StandardPagination` | Shared page-number pagination: 20 per page by default, `page_size` query param capped at 50 | all paginated list endpoints | MindCare Web, MindCare App |
| `core/audit.py` | `log_identity_reveal()` | Logs `identity_reveal` (viewer id, patient id only) when an admin resolves a private patient's real name | — | neither (internal) |
| `core/audit.py` | `log_relationship_event()` | Relationship state changes (requested/cancelled/accepted/declined/expired/ended) with relationship id, actor id/role and reason only | — | neither (internal) |

---

### config/ (project settings)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `config/settings/base.py`, `dev.py`, `prod.py` | `CORS_ALLOWED_ORIGINS`, `CORS_ALLOW_CREDENTIALS`, `corsheaders.middleware.CorsMiddleware` | CORS configured via `django-cors-headers` (`requirements/base.txt`, 4.9.0). `base.py`/`prod.py` allow the deployed MindCare Web origin (`https://mind-care-web-seven.vercel.app`; pinned explicitly in `prod.py`) plus any origins in the `CORS_EXTRA_ALLOWED_ORIGINS` env var (comma-separated, unset by default); `dev.py` adds the Vite dev server (`http://localhost:5173`) and the Flutter web dev server (`http://localhost:5000`). `CORS_ALLOW_CREDENTIALS=False` because auth is JWT bearer tokens in the `Authorization` header, not cookies. Middleware sits above `CommonMiddleware` | all `/api/v1/` endpoints | MindCare Web |
| `config/settings/prod.py` | `SECURE_HSTS_SECONDS` | HSTS at 86400 s (one day) to start, no `includeSubDomains`; to be raised to one year after a quiet week | all responses | MindCare Web, MindCare App |
| `manage.py` | `main()` | `manage.py test` forces `config.settings.test` (guarded, local-only DB) so the Django test runner can never run against the `.env` production `DATABASE_URL` | — | neither (tooling) |
| `apps/*/api/views.py` | `extend_schema` annotations | OpenAPI request/response schema for every Phase 2 and Phase 3 endpoint (register documents the per-role `profile` shape) | `/api/schema/`, `/api/docs/` | MindCare Web, MindCare App |

### core (input validation)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `core/validators.py` | `PersonNameValidator`, `OrganisationNameValidator`, `FreeTextValidator`, `IdentifierValidator`, `HttpsUrlValidator`, `validate_phone`, `validate_adult_date_of_birth`, `normalize_single_line()`, `normalize_multiline_text()`, `normalize_phone()`, `normalize_identifier()`, `normalize_email_address()` | The input rules and exact messages of docs/validation-rules.md; class validators are `@deconstructible` so they sit on model fields | all write endpoints | MindCare Web, MindCare App (they mirror the rules) |
| `core/fields.py` | `PersonNameField`, `OrganisationNameField`, `FreeTextField`, `IdentifierField`, `PhoneField`, `HttpsUrlField` | Model fields that normalise in `to_python()` and carry the matching validator, so Django admin forms and `full_clean()` apply the rules | all write endpoints, Django admin | neither (internal) |
| `core/models.py` | `ValidatedModelMixin` | `save()` runs the field rules (relations, uniqueness and constraints left to the database); `save(update_fields=…)` validates only those fields; failures raise `DomainValidationError` (400). Used by `User`, the three profiles, reference tables and `Quote` | all write endpoints, management commands | neither (internal) |
| `core/serializers.py` | `NormalizedCharField`, `person_name_field()`, `organisation_name_field()`, `free_text_field()`, `identifier_field()`, `phone_field()`, `https_url_field()`, `search_field()`, `whole_number_field()`, `number_field()` | DRF fields that normalise and validate exactly like the model fields, so errors come back under the request's own key | register, `/me/` profiles, directory search, AI form | MindCare Web, MindCare App |

### Foundations (storage, audit, encryption)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `core/files.py` | `check_upload()`, `detect_kind()`, `FileKind` (`PDF`, `JPEG`, `PNG`, `WEBP`, `MP3`, `M4A`, `OGG`) | Upload checks: type from magic bytes, size limit, random stored name; images re-encoded with Pillow (EXIF/GPS removed, pixel limit) | upload endpoints (6.1 photo, 6.2 credentials, 6.10 audio) | neither (internal) |
| `integrations/storage_client/client.py` | `save_private_file()`, `signed_url()`, `delete_file()`, `exists()` | The only entry point to file storage: validates and stores under `<folder>/<uuid>.<ext>`, returns 5-minute signed URLs; local disk in dev/tests, private Supabase bucket (S3 API) in prod | upload / download endpoints | neither (internal) |
| `core/encryption.py` | `EncryptedTextField`, `encrypt_text()`, `decrypt_text()` | Fernet field encryption for health data at rest; key rotation via previous keys; only `isnull` lookups | fields holding health data (6.1 history) | neither (internal) |
| `core/checks.py` | `check_field_encryption_key()`, `check_object_storage()` | System checks `mindcare.E001` / `E002`: a production build without a valid encryption key or without object storage fails | `migrate` / `check` | neither (deployment) |
| `apps/audit/models.py` | `AccessLog`, `AuditAction`, `AuditResource` | Append-only access audit rows (ids and codes only); update/delete refused | — | neither |
| `apps/audit/services.py` | `record_access()` | Writes an audit row; must run inside the caller's transaction (fail closed) | health-data and document access paths; admin identity reveals | neither |
| `apps/audit/selectors.py` | `access_log_for_patient()` | Audit rows for one patient (admins) | — (Django admin today) | neither |
| `apps/audit/admin.py` | `AccessLogAdmin` | Read-only list with filters; no add, change or delete, even for superusers | `/admin/audit/accesslog/` | neither (Django admin) |
| `apps/patients/selectors.py` | `get_patient_display_identity()` | Admin reveals of a private patient's real name now also write an `identity_reveal` audit row, fail closed | patient-identity reads | MindCare Web |

### 6.2 Psychologist onboarding (credential documents)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/psychologists/models.py` | `CredentialDocument`, `DocumentKind` | A credential file (license, degree, other) stored privately for admin verification; key, detected type, size, upload time; no filename | — | neither |
| `apps/psychologists/services.py` | `store_credential_documents()`, `CREDENTIAL_FILE_KINDS`, `CREDENTIAL_FILE_MAX_MB`, `MAX_OTHER_DOCUMENTS` | Stores validated uploads under `credentials/<profile id>/` and creates the rows; deletes stored files if anything fails | `POST /api/v1/accounts/register/` | MindCare Web |
| `apps/psychologists/api/serializers.py` | `CredentialDocumentsSerializer`, `CredentialDocumentSerializer` | Validates the multipart file parts by content (license and degree required, up to 3 others, PDF/JPG/PNG, 5 MB); lists the owner's documents without keys or URLs (`documents` on the owner profile) | `POST /api/v1/accounts/register/`, `GET /api/v1/psychologists/me/` | MindCare Web |
| `apps/accounts/api/views.py` | `RegisterView`, `_split_register_request()`, `_validated_documents()` | Register accepts JSON (patients, NGOs) or multipart with a JSON `data` part plus credential files (psychologists); files are refused for other roles | `POST /api/v1/accounts/register/` | MindCare Web, MindCare App |
| `apps/accounts/services.py` | `register_user(credential_documents=...)` | Stores a psychologist's documents in the registration transaction; removes stored files if registration fails | `POST /api/v1/accounts/register/` | MindCare Web |
| `apps/psychologists/admin.py` | `CredentialDocumentInline` | Read-only list of a profile's documents in Django admin (no file link; opening files is the audited 6.3 review) | `/admin/psychologists/psychologistprofile/` | neither (Django admin) |

### 6.3 Admin panel

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/accounts/services.py` | `review_pending_account()`, `deactivate_account()`, `reactivate_account()`, `RejectReason`, `DeactivateReason`, `AccountNotFound` | One shared approve/reject service for pending psychologist/NGO accounts (row lock; non-pending or deactivated → 400; rejection ends relationships; audit line), used by the API and Django admin; deactivate (ends relationships) and reactivate for non-admin accounts | `POST /api/v1/accounts/admin/{id}/approve/`, `/reject/`, `/admin/users/{id}/deactivate/`, `/reactivate/` | MindCare Web (admin console) |
| `apps/accounts/selectors.py` | `pending_accounts()`, `admin_users()`, `admin_user()`, `platform_overview()` | Pending applications with profiles and documents; the Users list (patients searchable by pseudonym only); counts for the Overview (incl. `open_sos_count`) | `GET /api/v1/accounts/admin/pending/`, `/admin/users/`, `/admin/users/{id}/`, `/admin/overview/` | MindCare Web (admin console) |
| `apps/accounts/api/admin_views.py`, `admin_serializers.py` | `PendingAccountsView`, `ApproveAccountView`, `RejectAccountView`, `CredentialDocumentLinkView`, `OverviewView`, `AdminUsersView`, `AdminUserDetailView`, `DeactivateUserView`, `ReactivateUserView`, `party_summary()` | Admin console API: IsAuthenticated + IsAdmin, throttle `admin` (120/min); private patients show pseudonyms in lists; opening one reveals (audited) | `/api/v1/accounts/admin/...` | MindCare Web (admin console) |
| `apps/accounts/admin.py` | `UserAdmin.save_model()` | Approving/rejecting a pending account in Django admin goes through `review_pending_account()` | `/admin/accounts/user/` | neither (Django admin) |
| `apps/psychologists/services.py` | `open_credential_document()` | Audited (fail closed) 5-minute signed URL to a credential file for an admin | `GET /api/v1/accounts/admin/documents/{id}/` | MindCare Web (admin console) |
| `apps/moderation/models.py` | `Report`, `ReportReason`, `ReportStatus` | A report between people in care together; encrypted optional description; one open report per reporter per relationship | — | — |
| `apps/moderation/services.py` | `submit_report()`, `read_report_for_admin()`, `dismiss_report()`, `uphold_report()` | Standing check (accepted/ended relationship), encrypted description with audited write/read, dismiss, uphold = deactivate + close all open reports about that person | `POST /api/v1/moderation/reports/`, `/admin/reports/{id}/`, `/dismiss/`, `/uphold/` | MindCare App (patients), MindCare Web (psychologists, admins) |
| `apps/moderation/selectors.py` | `reports_by()`, `reports_for_admin()` | A reporter's own reports; the admin list with status filter | `GET /api/v1/moderation/reports/`, `/admin/reports/` | MindCare App, MindCare Web |
| `apps/moderation/api/views.py` | `ReportCreateView`, `AdminReportsView`, `AdminReportDetailView`, `DismissReportView`, `UpholdReportView` | Patients and approved psychologists submit (throttle `reports`, 10/day) and see their own; admins review | `/api/v1/moderation/...` | MindCare App, MindCare Web |
| `apps/patients/selectors.py` | `list_display_identity()` | A patient's identity for any list (real name only if public), with no reveal and no audit | admin lists | MindCare Web |
| `core/audit.py` | `log_admin_event()` | Structured audit line for admin decisions and report submissions (ids and reason codes only) | — | neither |
| `core/encryption.py` | `EncryptedFreeTextField` | Free text validated in plain form, stored encrypted | — | neither |
| `core/permissions.py` | `IsPatientOrApprovedPsychologist` | Patients, or approved and active psychologists | `POST /api/v1/moderation/reports/` | — |
| `apps/accounts/demo.py` | `DEMO_APPLICANT`, `_ensure_demo_report()` | Demo data for 6.3: a pending applicant with two fictional PDF documents and one open report; removal deletes reports and document files | — | neither (tooling) |

### 6.1 User onboarding and profile

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/patients/models.py` | `MentalHealthHistory`, `YesNoUnsure`, `YesNo`, `PatientProfile.photo_key` | The optional history, every field encrypted (concerns as encrypted slugs); the patient's private photo key | — | — |
| `apps/patients/services.py` | `set_patient_photo()`, `remove_patient_photo()`, `save_mental_health_history()`, `delete_mental_health_history()`, `read_history_for_psychologist()` | Photo replace/remove (old file deleted after commit); history save (PUT semantics) and delete, audited; the current psychologist's read, audited and fail closed | `/api/v1/patients/me/photo/`, `/me/history/`, `/api/v1/relationships/patients/{id}/history/` | MindCare App, MindCare Web |
| `apps/patients/selectors.py` | `can_see_patient_photo()`, `patient_photo_url()`, `get_mental_health_history()` | Photo visibility (self, current psychologist, admins, or public); the owner's history | — | MindCare App, MindCare Web |
| `apps/patients/api/views.py`, `serializers.py` | `MyPatientPhotoView`, `MyMentalHealthHistoryView`, `MentalHealthHistoryInputSerializer`, `MentalHealthHistorySerializer`; `photo_url`, `privacy`, `profile_completion` on the owner profile | Patient photo and history endpoints; privacy info and completion hint | `/api/v1/patients/me/`, `/me/photo/`, `/me/history/` | MindCare App |
| `apps/psychologists/services.py`, `api/views.py` | `set_psychologist_photo()`, `remove_psychologist_photo()`, `MyPsychologistPhotoView`; `photo_url` on owner profile and directory card | Psychologist photo shown to patients | `/api/v1/psychologists/me/photo/`, `/directory/` | MindCare Web, MindCare App |
| `apps/relationships/api/views.py`, `serializers.py` | `PatientHistoryView`; `photo_url` on `AssignedPatientSerializer` | The current psychologist's audited read of the patient's history; the patient's photo in patient detail | `/api/v1/relationships/patients/{id}/history/`, `/patients/{id}/` | MindCare Web |
| `core/files.py` | `check_photo()`, `PHOTO_KINDS`, `PHOTO_MAX_MB`, `PHOTO_MAX_SIDE`; `max_image_side` on `check_upload()` | Photo rules: JPG/PNG/WEBP, 5 MB, re-encoded and shrunk to 1024 px | photo endpoints | — |
| `core/serializers.py` | `PhotoUploadSerializer` | Multipart `photo` field checked by content | photo endpoints | MindCare App, MindCare Web |
| `integrations/storage_client/client.py` | `replace_file()`, `url_or_none()` | Store a new file in place of an old one (old deleted after commit); signed URL or None | photo endpoints | — |
| `apps/accounts/demo.py` | `_ensure_demo_photos_and_history()`, `DEMO_HISTORY` | Demo initials avatars for the demo psychologists and patient 1, and a fictional history for patient 1 | — | neither (tooling) |

### 6.10 Motivation Corner (religious content)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/motivation/models.py` | `Dua`, `Surah`, `ReligiousContent`, `ReligiousContentPreference`, `SOURCE_REFERENCE_VALIDATOR` | Religious content tables (text, optional private audio) and the minimal opt-in (row only while opted in) | — | — |
| `apps/motivation/migrations/0006_seed_religious_content.py`, `data/religious_content.json` | `forwards()` | Seeds 10 Quranic duas and 5 short surahs: Tanzil Simple Arabic (CC BY 3.0, verbatim) + Pickthall 1930 (public domain) | — | — |
| `apps/motivation/services.py` | `set_religious_opt_in()`, `set_content_audio()`, `remove_content_audio()` | Opt in (create) / out (delete); replace or remove a recitation (old file deleted after commit) | `PUT /api/v1/motivation/religious/preference/`, Django admin | MindCare App |
| `apps/motivation/selectors.py` | `has_opted_in_to_religious_content()`, `active_duas()`, `active_surahs()` | Opt-in check and active content | `/api/v1/motivation/duas/`, `/surahs/` | MindCare App |
| `apps/motivation/permissions.py` | `HasReligiousOptIn` | 403 with a "turn it on" message unless the patient opted in | duas/surahs endpoints | MindCare App |
| `apps/motivation/api/views.py`, `serializers.py` | `ReligiousPreferenceView`, `DuaListView`, `DuaDetailView`, `SurahListView`, `SurahDetailView`; `DuaSerializer`, `SurahListSerializer`, `SurahSerializer` | Patients only (IsPatient + opt-in), throttle `motivation`; `audio_url` signed or null | `/api/v1/motivation/religious/preference/`, `/duas/`, `/duas/{id}/`, `/surahs/`, `/surahs/{number}/` | MindCare App |
| `apps/motivation/admin.py` | `DuaAdmin`, `SurahAdmin`, `ReligiousContentForm` | Edit, order, show/hide; recitation upload checked by content; the opt-in is deliberately not registered | `/admin/motivation/` | neither (Django admin) |
| `core/files.py` | `check_audio()`, `AUDIO_KINDS`, `AUDIO_MAX_MB` | Recitation rules: MP3, M4A, OGG, 15 MB | Django admin | — |

### Phase 2 module 0: super-admin workflow and admin-panel-2

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/accounts/models.py` | `User.must_change_password`, `reviewed_at`, `deactivated_at` | Temporary-password flag for new admins; when an account was approved/rejected and last deactivated (for the Overview) | — | — |
| `apps/accounts/services.py` | `create_admin_account()`, `promote_admin()`, `demote_self()`, `deactivate_admin()`, `reactivate_admin()`, `ensure_admin_group()`, `NotSuperAdmin`, `ADMIN_GROUP_NAME` | Super-admins only: create an ordinary admin (staff, "MindCare admins" group, one-time temporary password), promote, step down (refused for the last active super-admin, under a row lock on every super-admin), deactivate/reactivate ordinary admins (never yourself, never a super-admin); audit lines `admin_*` | `/api/v1/accounts/admin/admins/...` | MindCare Web (admin console) |
| `apps/accounts/services.py` | `change_password()`, `WrongCurrentPassword`, `sign_out_everywhere()` | Any user changes their own password: checks the current one, clears `must_change_password`, revokes every refresh token; `deactivate_account()` now revokes them too | `POST /api/v1/accounts/password/change/` | MindCare Web, MindCare App |
| `apps/accounts/selectors.py` | `admin_accounts()`, `admin_psychologists()`, `recent_account_actions()` | Admin list (oldest first); psychologist directory with current-patient and open-request counts only; accounts deactivated or rejected in the last 30 days (max 10) for the Overview | `GET /api/v1/accounts/admin/admins/`, `/admin/psychologists/`, `/admin/overview/` | MindCare Web (admin console) |
| `apps/accounts/api/admin_views.py`, `admin_serializers.py` | `SuperAdminAPIView`, `AdminAccountsView`, `PromoteAdminView`, `DemoteSelfView`, `DeactivateAdminView`, `ReactivateAdminView`, `AdminPsychologistsView`; `PendingAccountSerializer.submitted_at`; `OverviewSerializer.recent_account_actions` | Admin management API (super-admins), psychologist directory, "waiting since" on pending approvals, recent actions on the Overview (private patients by pseudonym) | `/api/v1/accounts/admin/...` | MindCare Web (admin console) |
| `apps/accounts/api/views.py`, `serializers.py` | `PasswordChangeView`, `PasswordChangeSerializer`, `token_pair()`, `TokenPairSerializer` | Password change (throttle `password_change`, 10/hour per user) returning a fresh token pair; login now also returns `must_change_password` | `POST /api/v1/accounts/password/change/`, `POST /api/v1/accounts/login/` | MindCare Web, MindCare App |
| `core/permissions.py` | `PasswordChangeNotRequired`, `IsSuperAdmin` | Every admin endpoint answers 403 `password_change_required` while the account is on its temporary password; admin management needs a super-admin | admin endpoints | — |
| `apps/moderation/selectors.py` | `reports_for_admin()` | `status=open` now lists the longest-waiting report first; other views stay newest first | `GET /api/v1/moderation/admin/reports/` | MindCare Web (admin console) |
| `apps/reference/services.py` | `verify_city()`, `merge_city()`, `reject_city()`, `city_references()`, `city_usage_count()`, `CityNotFound` | Verify a typed city; merge an unverified city into another in the same country (moves every profile and NGO service area, removes duplicate areas, deletes it); reject (delete) an unused unverified city; audit lines `city_*` | `POST /api/v1/reference/admin/cities/{id}/verify/`, `/merge/`, `/reject/` | MindCare Web (admin console) |
| `apps/reference/selectors.py` | `admin_cities()` | Cities for verification with `usage_count`; unverified oldest first by default | `GET /api/v1/reference/admin/cities/` | MindCare Web (admin console) |
| `apps/reference/api/admin_views.py` | `AdminCitiesView`, `VerifyCityView`, `MergeCityView`, `RejectCityView` | Admin city verification API (any admin, throttle `admin`) | `/api/v1/reference/admin/cities/...` | MindCare Web (admin console) |
| `apps/motivation/services.py` | `create_content()`, `update_content()`, `delete_content()`, `set_content_audio_by_admin()`, `remove_content_audio_by_admin()` | Admin CRUD for quotes, duas and surahs (model rules apply; duplicate surah number → 400); recitation upload with the same content check as Django admin; audit lines `content_*` with `<kind>:<id>` only | `/api/v1/motivation/admin/...` | MindCare Web (admin console) |
| `apps/motivation/selectors.py` | `admin_content()` | Every item, active or hidden, optional `is_active` filter | `GET /api/v1/motivation/admin/quotes/`, `/duas/`, `/surahs/` | MindCare Web (admin console) |
| `apps/motivation/api/admin_views.py`, `admin_serializers.py` | `AdminQuote*View`, `AdminDua*View`, `AdminSurah*View`, `AudioUploadSerializer` | List/create, read/edit/delete, and `PUT`/`DELETE .../audio/` (multipart `audio`: MP3, M4A, OGG, 15 MB) | `/api/v1/motivation/admin/...` | MindCare Web (admin console) |
| `core/audit.py` | `ADMIN_EVENTS`, `AUTH_EVENT_TYPES` | New events: `admin_created/promoted/demoted/deactivated/reactivated`, `city_verified/merged/rejected`, `content_created/updated/deleted`; auth `password_changed` | — | neither |
| `core/testing.py` | `make_super_admin()` | Test factory | — | neither (tests) |
| `apps/accounts/demo.py` | `DEMO_CITY`, `_ensure_demo_city()` | One fictional unverified city ("Demoville") for the verification screen; removed with `--remove` if unused. No demo admin accounts | — | neither (tooling) |

### Phase 2 module 1: password reset and email

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `integrations/email_client/client.py` | `send_email()`, `EmailNotSent`, `PROVIDERS` | Sends one email through Brevo or Resend's HTTPS API (urllib), Django's mailer (`console`), or not at all (`disabled`); failure reasons are status codes or exception types only | — | neither |
| `apps/notifications/services.py` | `send_email_after_commit()` | The only way the backend sends mail: after commit, on a background thread, failures logged (template + reason, no PII) and never raised | — | neither |
| `apps/notifications/emails.py` | `password_reset_code()`, `password_changed()`, `account_approved()`, `account_rejected()` | Subject, text and HTML for each email; names HTML-escaped | — | neither |
| `apps/accounts/models.py` | `PasswordResetCode` | Hashed one-time code, 15-minute expiry, failed-try count, closed when used/superseded/dead | — | — |
| `apps/accounts/services.py` | `request_password_reset()`, `confirm_password_reset()`, `InvalidResetCode`, `INVALID_RESET_CODE` | Reset by 6-digit code: same answer for every email, 3 codes an hour per account, 5 tries per code; success revokes every refresh token, clears `must_change_password` and emails a notice | `POST /api/v1/accounts/password/reset/`, `/password/reset/confirm/` | MindCare Web, MindCare App |
| `apps/accounts/services.py` | `_send_password_changed_notice()`, `_send_review_email()` | Password-changed notice after reset or change; approval / rejection email from `review_pending_account()` | — | neither |
| `apps/accounts/api/views.py`, `serializers.py` | `PasswordResetRequestView`, `PasswordResetConfirmView`, `PasswordResetRequestSerializer`, `PasswordResetConfirmSerializer` | Public reset endpoints; throttles `password_reset` (5/hour per IP) and `password_reset_confirm` (20/hour per IP) | `POST /api/v1/accounts/password/reset/`, `/password/reset/confirm/` | MindCare Web, MindCare App |
| `config/admin_site.py`, `config/apps.py` | `MindCareAdminSite`, `MindCareAdminAuthenticationForm`, `MindCareAdminConfig` | Django admin refuses a login or session while `must_change_password` is set | `/admin/` | neither (Django admin) |
| `core/checks.py` | `check_email_provider()` | `mindcare.E003` (console in production), `E004` (unknown provider or missing key), `W001` (email disabled) | — | neither |
| `core/audit.py` | `AUTH_EVENT_TYPES` | New events `password_reset_requested`, `password_reset` | — | neither |

### Phase 2 module 2: SOS (6.12)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/emergency/models.py` | `Helpline`, `Hospital`, `EmergencyContact`, `SOSEvent` | Admin-curated helplines (per country, or any country) and hospitals (per city); up to 3 encrypted emergency contacts per patient; SOS alerts with encrypted, rounded device coordinates | — | — |
| `apps/emergency/selectors.py` | `emergency_resources()`, `helplines_for()`, `hospitals_for()`, `ngos_for()` | What the SOS screen shows: fixed emergency message, helplines, hospitals in the profile city, current psychologist, approved NGOs serving the area (no official email) | `GET /api/v1/emergency/resources/` | MindCare App |
| `apps/emergency/selectors.py` | `events_for_patient()`, `contacts_for()`, `events_for_admin()`, `open_sos_count()`, `events_for_psychologist()` | Own alerts and contacts; admin list (open oldest first); count of open alerts (same rule, feeds the Overview `open_sos_count`); a psychologist's CURRENT patients' alerts, last 30 days | see below | App, Web |
| `apps/emergency/services.py` | `press_sos()`, `trigger_sos()` | The SOS button: never raises, never throttled; records the alert, emails contacts and the current psychologist at most once per 30 minutes; purges coordinates older than 90 days | `POST /api/v1/emergency/sos/`, `GET /api/v1/emergency/sos/` | MindCare App |
| `apps/emergency/services.py` | `cancel_sos()` | "I'm safe" within 5 minutes; notified contacts get a follow-up email | `POST /api/v1/emergency/sos/{id}/cancel/` | MindCare App |
| `apps/emergency/services.py` | `add_contact()`, `update_contact()`, `delete_contact()` | Up to 3 contacts, consent required, every write audited | `GET/POST /api/v1/emergency/contacts/`, `PATCH/DELETE /api/v1/emergency/contacts/{id}/` | MindCare App |
| `apps/emergency/services.py` | `read_events_for_psychologist()` | Every alert shown to a psychologist is audited | `GET /api/v1/emergency/psychologist/alerts/` | MindCare Web |
| `apps/emergency/services.py` | `read_event_for_admin()`, `follow_up_event()`, `close_event()` | Audited detail (identity reveal, coordinates, contact details); open → followed up → closed with a fixed outcome | `GET /api/v1/emergency/admin/sos/`, `GET .../admin/sos/{id}/`, `POST .../follow-up/`, `POST .../close/` | MindCare Web |
| `apps/emergency/services.py` | `purge_old_locations()` | Clears coordinates older than 90 days | `manage.py purge_sos_locations` | neither |
| `apps/emergency/admin.py` | `HelplineAdmin`, `HospitalAdmin` | Admins enter verified numbers; SOS events and contacts are not in Django admin | `/admin/` | neither (Django admin) |
| `apps/notifications/emails.py` | `sos_contact_alert()`, `sos_contact_safe()`, `sos_psychologist_alert()` | SOS emails; the psychologist's names the patient by pseudonym only | — | neither |
| `core/validators.py`, `core/fields.py` | `ServiceNumberValidator`, `ServiceNumberField` | Helpline/hospital numbers, short codes allowed | — | neither |
| `core/encryption.py` | `EncryptedSingleLineField` | Name / phone / email validated in plain form, stored encrypted | — | neither |

### Phase 2 module 3: mood check-ins

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/journals/models.py` | `MoodCheckIn`, `Mood`, `EmotionTag` | One check-in per patient per local day: mood 1-5, up to 5 feelings, optional encrypted note | — | — |
| `apps/journals/selectors.py` | `patient_today()`, `today_check_in()`, `check_ins_for()` | Local day from the patient's timezone (Asia/Karachi fallback); own check-ins newest first | `GET /api/v1/journals/check-ins/`, `GET .../check-ins/today/` | MindCare App |
| `apps/journals/selectors.py` | `insights()`, `streak()` | 7/30/90-day average, distribution and top feelings, plus the streak; calculated, not AI | `GET /api/v1/journals/check-ins/insights/` | MindCare App |
| `apps/journals/services.py` | `create_check_in()`, `update_check_in()`, `delete_check_in()` | One per local day, editable only that day, deletable any time; every write audited | `POST .../check-ins/`, `PATCH/DELETE .../check-ins/{id}/` | MindCare App |
| `apps/journals/services.py` | `read_moods_for_psychologist()` | A current patient's moods and feelings (never notes) with insights; audited, fail closed | `GET /api/v1/journals/psychologist/patients/{relationship_id}/moods/` | MindCare Web |

### Phase 2 module 4: booking and fees

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/appointments/models.py` | `BookingSettings`, `WorkingWindow`, `DayOff`, `Session` | Fee (PKR), length (30/50/60) and video link; weekly windows in the psychologist's timezone; days off; sessions with an exclusion constraint against double booking | — | — |
| `apps/appointments/selectors.py` | `booking_settings_for()`, `not_bookable_reason()`, `windows_for()`, `days_off_for()` | A psychologist's set-up and whether patients can book | `GET /api/v1/appointments/psychologist/settings/`, `.../working-hours/`, `.../days-off/` | MindCare Web |
| `apps/appointments/selectors.py` | `free_slots()`, `slots_for_patient()` | Free slots 12 h to 30 days ahead on the length + 10-minute grid, minus days off and booked ranges | `GET /api/v1/appointments/slots/`, `GET .../psychologist/slots/` | MindCare App, MindCare Web |
| `apps/appointments/selectors.py` | `patient_sessions()`, `psychologist_sessions()`, `patient_upcoming_count()` | Own sessions only; psychologist views `requests` / `upcoming` / `past` | `GET .../sessions/`, `GET .../psychologist/sessions/` | MindCare App, MindCare Web |
| `apps/appointments/services.py` | `update_booking_settings()`, `replace_working_windows()`, `add_day_off()`, `remove_day_off()` | Psychologist set-up with the window and day-off rules | `PATCH .../psychologist/settings/`, `PUT .../working-hours/`, `POST/DELETE .../days-off/` | MindCare Web |
| `apps/appointments/services.py` | `book_session()` | Request a free slot: accepted relationship, notice, horizon, 2-upcoming limit, fee snapshot; locks the psychologist row so racing bookings queue; audited; emails the psychologist | `POST /api/v1/appointments/sessions/` | MindCare App |
| `apps/appointments/services.py` | `accept_proposal()`, `patient_cancel_session()` | Accept the psychologist's new time; cancel (late if under 24 h before a confirmed session) | `POST .../sessions/{id}/accept/`, `.../cancel/` | MindCare App |
| `apps/appointments/services.py` | `confirm_session()`, `propose_time()`, `psychologist_cancel_session()`, `mark_outcome()` | Confirm, move to another free slot (locks the psychologist row like booking), cancel, mark completed / no-show; audited; emails the patient | `POST .../psychologist/sessions/{id}/confirm/`, `/propose/`, `/cancel/`, `/outcome/` | MindCare Web |
| `apps/appointments/services.py` | `cancel_for_ended_relationship()` | Called by `end_relationship()`: cancels future sessions, expires stale requests | — | neither |
| `apps/psychologists/api/serializers.py` | `DirectoryCardSerializer.session_fee_pkr`, `.session_minutes` | Fee and length on directory cards | `GET /api/v1/psychologists/directory/` | MindCare App |
| `apps/notifications/emails.py` | `session_requested()`, `session_confirmed()`, `session_proposed()`, `session_proposal_accepted()`, `session_cancelled_by_patient()`, `session_cancelled_by_psychologist()` | Session emails; the psychologist's never name the patient, none carries the video link | — | neither |

### Phase 2 module 5: therapy notes

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/clinical_notes/models.py` | `TherapyNote`, `NoteVersion`, `NoteAddendum`, `ProgressSummary`, `RiskLevel` | Encrypted notes per patient-psychologist pair, optional session link, progress 1-10 and risk level; a version per save; immutable addenda; one summary written for the patient | — | — |
| `apps/clinical_notes/services.py` | `list_notes()`, `get_note()`, `note_versions()` | A CURRENT patient's notes (all relationships of the pair), one note, its versions; audited, fail closed | `GET /api/v1/clinical-notes/patients/{relationship_id}/notes/`, `.../notes/{id}/`, `.../notes/{id}/versions/` | MindCare Web |
| `apps/clinical_notes/services.py` | `create_note()`, `update_note()`, `add_addendum()` | Write a note (at least one section or rating; one per session), edit within 24 h (new version), addenda any time; audited | `POST .../notes/`, `PATCH .../notes/{id}/`, `POST .../notes/{id}/addenda/` | MindCare Web |
| `apps/clinical_notes/services.py` | `progress()`, `get_summary()`, `set_summary()` | Ratings over time for a chart; the summary the patient sees; audited | `GET .../progress/`, `GET/PUT .../summary/` | MindCare Web |
| `apps/clinical_notes/selectors.py` | `notes_for_pair()`, `progress_series()`, `summary_for_pair()` | Querysets behind the audited services | — | — |
| `apps/clinical_notes/selectors.py` | `patient_progress()` | The patient's view: completed / upcoming session counts, latest summary, mood insights; never notes | `GET /api/v1/clinical-notes/me/progress/` | MindCare App |

### In-app notifications

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/notifications/models.py` | `Notification`, `NotificationType`, `TargetType` | One notification per recipient: fixed type, server-built title and body, target type + id for deep links, read state; kept 90 days | — | — |
| `apps/notifications/templates.py` | `TEMPLATES`, `render()` | The fixed wording per type; the only value filled in is a session time (`{when}`); never names or health data | — | — |
| `apps/notifications/services.py` | `notify()`, `notify_admins()` | Create notifications after the caller's transaction commits (robust: a failure never breaks the action); purges old rows on create. Called from booking, relationships, SOS, account review / registration, password change and the progress summary | — | — |
| `apps/notifications/services.py` | `mark_read()`, `mark_all_read()`, `delete_notification()` | Own notifications only; delete is audited (fail closed) | `POST /api/v1/notifications/{id}/read/`, `POST .../read-all/`, `DELETE .../{id}/` | MindCare Web, MindCare App |
| `apps/notifications/services.py` | `purge_old_notifications()` | Delete notifications older than 90 days (also `manage.py purge_notifications`) | — | — |
| `apps/notifications/selectors.py` | `notifications_for()`, `unread_count()` | The user's own list (newest first, `?unread=`, `?type=`) and unread count | `GET /api/v1/notifications/`, `GET .../unread-count/` | MindCare Web, MindCare App |

### Secure messaging

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/messaging/models.py` | `Conversation`, `Message` | One conversation per patient-psychologist pair; text messages encrypted at rest, read time, soft delete (text wiped) | — | — |
| `apps/messaging/selectors.py` | `visible_conversations()`, `conversation_summary()` | The patient's conversations (read-only once care ended) or the psychologist's CURRENT patients' ones, with unread counts; never message text; detail adds the fixed `safety_notice` | `GET /api/v1/messaging/conversations/`, `GET .../conversations/{id}/` | MindCare Web, MindCare App |
| `apps/messaging/selectors.py` | `get_conversation()`, `can_send()`, `messages_page()`, `total_unread()` | Participant check (else 404), write check, newest-first cursor page (`?before=`), total unread | `GET .../conversations/{id}/messages/`, `GET /api/v1/messaging/unread-count/` | MindCare Web, MindCare App |
| `apps/messaging/services.py` | `send_message()` | Validate, store encrypted, audit, notify the other side (`new_message`, no content); 403 when read-only; 30 per 10 min | `POST .../conversations/{id}/messages/` | MindCare Web, MindCare App |
| `apps/messaging/services.py` | `mark_read()`, `delete_message()` | Mark the other side's messages read; delete your own within 5 minutes (audited) | `POST .../conversations/{id}/read/`, `DELETE .../messages/{id}/` | MindCare Web, MindCare App |
| `apps/messaging/services.py` | `ensure_conversation()` | Create the pair's conversation (called from `accept_request()`) | — | — |
| `core/validators.py` | `MessageTextValidator` | Message rule: 1-2000 characters, no HTML, at least one letter or digit | — | — |
| `core/encryption.py` | `EncryptedMessageTextField` | Encrypted model field with the message rule | — | — |

### Care plan (apps/recommendations)

Paths below are under `/api/v1/recommendations/`; `PLAN` = `psychologist/patients/{relationship_id}/care-plan/`.

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/recommendations/models.py` | `CarePlan`, `CarePlanGoal`, `CarePlanTask`, `TaskCompletion`, `CarePlanVersion` | One plan per pair → goals → tasks; completions per local day; an encrypted snapshot per version. Text and notes encrypted; status, category, frequency and dates plain | — | — |
| `apps/recommendations/selectors.py` | `plan_detail()`, `empty_plan()`, `task_range()` | The plan with goals, tasks, done today, last completion, one-off `is_done` and adherence % (7/30/90 days) per task, goal and plan | `GET PLAN`, `GET care-plans/{id}/` | MindCare Web, MindCare App |
| `apps/recommendations/selectors.py` | `patient_plans()`, `patient_plan()`, `plan_summary()`, `can_track()` | The patient's own plans (one per psychologist); tracking only while that psychologist is current | `GET care-plans/` | MindCare App |
| `apps/recommendations/selectors.py` | `completions_for_plan()`, `versions_for_plan()` | Completions in the last N days (notes included); stored versions | `GET care-plans/{id}/completions/` | MindCare App |
| `apps/recommendations/services.py` | `get_plan()`, `list_completions()`, `list_versions()` | The CURRENT psychologist's audited reads | `GET PLAN`, `GET PLAN completions/`, `GET PLAN versions/` | MindCare Web |
| `apps/recommendations/services.py` | `create_goal()`, `update_goal()` | Add a goal (creates the plan), edit or change status; limits, target-date range; new version, audit, `care_plan_updated` notification | `POST PLAN goals/`, `PATCH PLAN goals/{id}/` | MindCare Web |
| `apps/recommendations/services.py` | `create_task()`, `update_task()` | Add a task to an active goal, edit or archive; frequency and date rules, limits; new version, audit, notification | `POST PLAN goals/{id}/tasks/`, `PATCH PLAN tasks/{id}/` | MindCare Web |
| `apps/recommendations/services.py` | `log_completion()`, `undo_completion()` | The patient marks a task done for today or yesterday (note, difficulty), or undoes it the same day; 403 when read-only; audited | `POST care-plans/{id}/tasks/{task}/completions/`, `DELETE .../completions/{id}/` | MindCare App |

### Journal (apps/journals)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/journals/models.py` | `JournalEntry` | The patient's private entry: local date, title, body, tags (all encrypted), optional same-day check-in link | — | — |
| `apps/journals/selectors.py` | `journal_entries_for()`, `journal_entry()` | The patient's own entries, newest first, by date range and tag (tag filtered after decryption) | `GET /api/v1/journals/entries/`, `GET .../entries/{id}/` | MindCare App |
| `apps/journals/services.py` | `create_entry()`, `update_entry()`, `delete_entry()` | Write (20 a day), edit any time, hard delete; audited, ids only. No psychologist or admin path | `POST /api/v1/journals/entries/`, `PATCH/DELETE .../entries/{id}/` | MindCare App |

### 6.14 Automated reports (apps/reports)

`REPORT` = `/api/v1/reports/psychologist/patients/{relationship_id}/report/`. No models: calculated on every request, never stored.

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/reports/services.py` | `generate_report()` | The CURRENT psychologist's report on a patient (404 otherwise); resolves the period, builds the report and writes one `patient_report` audit row in the same transaction | `GET REPORT` | MindCare Web |
| `apps/reports/services.py` | `resolve_period()` | `week` (Monday–Sunday), `month` or `custom` (≤ 183 days) in the patient's local days; clipped to the pair's care start and today; the previous period of the same kind | `GET REPORT` | MindCare Web |
| `apps/reports/selectors.py` | `build_report()`, `sections()` | Assembles the report: period, sessions, therapy notes, mood, care plan, SOS, sensors (unavailable), comparison, indicators | `GET REPORT` | MindCare Web |
| `apps/reports/selectors.py` | `sessions_section()` | Completed / no-show / cancellations (patient on time or late, psychologist, system) / expired, attendance, minutes, next confirmed session, daily or weekly series | `GET REPORT` | MindCare Web |
| `apps/reports/selectors.py` | `notes_section()` | Note count, progress ratings (first, last, average, change) and risk levels (counts, first, latest) with series; never note text | `GET REPORT` | MindCare Web |
| `apps/reports/selectors.py` | `mood_section()` | Check-ins, % of days, average, distribution, top 3 feelings, longest streak, series; never the check-in note | `GET REPORT` | MindCare Web |
| `apps/reports/selectors.py` | `care_plan_section()` | Adherence per plan, goal and task over the period (shared calculation; today counts once done), completions, difficulty, note count, goals achieved / dropped, series | `GET REPORT` | MindCare Web |
| `apps/reports/selectors.py` | `sos_section()`, `comparison()`, `indicators()` | SOS count and dates; headline numbers vs the previous period; factual statements with no clinical thresholds | `GET REPORT` | MindCare Web |
| `apps/reports/selectors.py` | `care_started_on()`, `buckets()` | The pair's first accepted day; daily buckets up to 31 days, else weeks starting Monday | — | — |
| `apps/recommendations/selectors.py` | `expected_and_done()`, `history_range()`, `percent()` | The one adherence calculation (now takes a window end), and a task's schedule in past periods: archived tasks and closed goals count until `archived_at` / `closed_at` | — | — |
| `apps/recommendations/services.py` | `update_goal()`, `update_task()` | Now also set `closed_at` (achieved / dropped) and `archived_at` (archived), cleared when made active again | `PATCH PLAN goals/{id}/`, `PATCH PLAN tasks/{id}/` | MindCare Web |
| `apps/accounts/demo.py` | `_ensure_demo_report_history()` | About 90 days of fictional history for the demo pair (care backdated 95 days, check-ins, rated notes, past sessions, an older goal with an archived task, one closed SOS), each part added once | — | — |

### 6.9 Wellness library (apps/wellness)

`W` = `/api/v1/wellness/`. Admin-managed general content; not personal or health data, so nothing is encrypted or audited (except the care-plan link, audited by the care plan).

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/wellness/models.py` | `WellnessItem` | Article, practice or routine in one of 7 categories: title, summary, body, steps, duration, difficulty, safety note, source, video link (YouTube / Vimeo), optional breathing pattern, cover image and audio keys, `is_published` (default hidden), `ever_linked` | — | — |
| `apps/wellness/models.py` | `WellnessFavourite` | A patient's saved item (private, one per item, at most 200) | — | — |
| `apps/wellness/selectors.py` | `published_items()`, `published_item()` | Published items filtered by category, kind, difficulty, maximum duration and title / summary search | `GET W items/`, `GET W items/{id}/` | MindCare App, MindCare Web |
| `apps/wellness/selectors.py` | `favourite_item_ids()`, `patient_favourites()` | Which listed items the patient saved; their saved items that are still published | `GET W items/`, `GET W favourites/` | MindCare App |
| `apps/wellness/selectors.py` | `admin_items()` | Every item, published or hidden, for the admin console | `GET W admin/items/` | MindCare Web |
| `apps/wellness/selectors.py` | `content_summary()` | What a care-plan task shows about its linked item; a hidden item shows "This resource is no longer available." | (care plan responses) | MindCare App, MindCare Web |
| `apps/wellness/services.py` | `create_item()`, `update_item()`, `delete_item()` | Admin CRUD with full model validation (kind rules); delete refused once an item was ever linked to a care-plan task; structured log lines with ids only | `POST W admin/items/`, `PATCH/DELETE W admin/items/{id}/` | MindCare Web |
| `apps/wellness/services.py` | `set_media()`, `remove_media()` | Replace or remove the cover image (re-encoded, 1600 px) or audio in private storage; old file deleted after commit | `PUT/DELETE W admin/items/{id}/image/`, `.../audio/` | MindCare Web |
| `apps/wellness/services.py` | `add_favourite()`, `remove_favourite()` | Save a published item (idempotent, 200 limit with a row lock) or unsave it | `PUT/DELETE W items/{id}/favourite/` | MindCare App |
| `apps/wellness/services.py` | `item_for_link()`, `mark_linked()` | A published item a psychologist may link (else 400 on `content`), locked; remember it was linked | (care-plan task create / edit) | MindCare Web |
| `apps/wellness/admin.py` | `WellnessItemAdmin` | Django admin with image / audio upload, publish / hide actions; no delete for linked items, no bulk delete; favourites not registered | `/admin/` | Django admin |
| `apps/wellness/migrations/0002_seed_placeholder_items.py` | `seed()` | 14 hidden PLACEHOLDER items (2 per category) for clinical review before publishing | — | — |
| `apps/recommendations/services.py` | `create_task()`, `update_task()`, `_resolve_content()` | Tasks take an optional `content` (published library item id, null clears); a change adds a plan version (snapshot keeps the id), audit row and notification | `POST/PATCH PLAN goals/{id}/tasks/`, `PATCH PLAN tasks/{id}/` | MindCare Web |
| `apps/recommendations/selectors.py` | `plan_detail()` | Each task now carries `content` (the linked item's summary or null) | `GET PLAN`, `GET /api/v1/recommendations/care-plans/{id}/` | MindCare Web, MindCare App |

### Scheduler and reminders (apps/notifications)

Run by GitHub Actions cron (`.github/workflows/backend-scheduler-*.yml`), not Celery. Setup: `docs/deployment.md`, "Scheduler".

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/notifications/models.py` | `ReminderPreference` | A user's reminder switches (check-in, care plan, session-reminder email); no row = all on | — | — |
| `apps/notifications/models.py` | `SentReminder`, `ReminderKind` | One row per reminder, written before sending; unique (user, kind, target, slot) so nothing is sent twice; kept 30 days | — | — |
| `apps/notifications/selectors.py` | `reminder_preferences_for()`, `reminder_preferences_by_user()` | The user's switches, or the defaults | `GET /api/v1/notifications/preferences/` | MindCare App, MindCare Web |
| `apps/notifications/selectors.py` | `sessions_to_remind()`, `care_requests_to_remind()`, `patients_for_daily_reminders()` | Reminder candidates (confirmed sessions, pending requests about to expire, active patients), loading only the columns the scheduler role may read | — | — |
| `apps/notifications/services.py` | `update_reminder_preferences()` | Change any of the three switches | `PATCH /api/v1/notifications/preferences/` | MindCare App, MindCare Web |
| `apps/notifications/services.py` | `send_session_reminders()`, `send_care_request_reminders()`, `send_care_plan_reminders()`, `send_check_in_reminders()`, `send_reminders()` | The reminder jobs: time windows in the recipient's timezone, quiet hours for daily reminders, opt-out, claim-before-send; in-app plus email for the 24 h session and care-request reminders | — (`manage.py send_reminders`) | — |
| `apps/notifications/services.py` | `run_maintenance()`, `purge_old_sent_reminders()` | Daily clean-up (notifications, SOS coordinates, reset codes, sent-reminder records) and database heartbeat | — (`manage.py run_maintenance`) | — |
| `apps/notifications/services.py` | `advisory_lock()`, `in_quiet_hours()` | One run of each command at a time (Postgres advisory lock); 22:00-08:00 local | — | — |
| `apps/notifications/management/commands/_scheduler.py` | `SchedulerCommand` | Shared runner: `--dry-run` (roll back, send nothing), `--only`, lock, synchronous email, counts-only JSON output | — | — |
| `apps/notifications/management/commands/send_reminders.py`, `run_maintenance.py` | `Command` | The two scheduled commands | — | — |
| `apps/notifications/emails.py` | `session_reminder_patient()`, `session_reminder_psychologist()`, `care_request_expiring()` | Reminder emails; the psychologist's never name the patient | — | — |
| `apps/accounts/services.py` | `purge_old_reset_codes()` | Delete reset codes older than a day (on every reset request and daily) | — | — |
| `apps/relationships/selectors.py` | `visible_psychologist_q()`, `current_psychologist_ids()` | The approved-and-active filter; each patient's current psychologist in one query | — | — |
| `apps/recommendations/selectors.py` | `plans_with_tasks_due()` | Which patients' current care plan has a task due today and not done (ids and dates only) | — | — |
| `apps/journals/selectors.py` | `patients_checked_in()` | Which patients already checked in on their local day | — | — |
| `config/settings/scheduler.py` | — | Settings for the GitHub runner: no encryption or storage keys, in-memory cache, synchronous email, TLS to the database | — | — |

<!-- Add new `### apps/<app_name>` sections below as modules are implemented. -->

### 6.8 Community Support (apps/communities, apps/moderation)

Paths are under `/api/v1/`.

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/communities/models.py` | `CreatorApplication`, `Community`, `Membership`, `Post`, `Comment`, `Reaction`, `HiddenPost`, `Block`, `Activity`, `ActivitySignup` | Community data; user text encrypted, per-community anonymous nickname, soft delete | — | — |
| `apps/communities/services.py` | `apply_to_create()` | Public-profile patient applies; one pending; 30-day wait after a refusal; audited, admins notified | `POST communities/applications/` | MindCare App |
| `apps/communities/services.py` | `read_application_for_admin()`, `approve_application()`, `reject_application()`, `revoke_approval()` | Audited read; admin decision with notification | `communities/admin/applications/{id}/...` | MindCare Web |
| `apps/communities/services.py` | `create_community()`, `close_community()`, `remove_community()` | Approved creators, 3 open at most; permanent close; admin removal | `POST communities/`, `{id}/close/`, `admin/communities/{id}/remove/` | MindCare App, MindCare Web |
| `apps/communities/services.py` | `join_community()`, `leave_community()` | Instant join; removed members stay out; the creator can't leave | `communities/{id}/join/`, `/leave/` | MindCare App |
| `apps/communities/services.py` | `create_post()`, `create_comment()`, `delete_post()`, `delete_comment()` | Anonymous by default; author or creator delete; audited | `communities/{id}/posts/`, `posts/{id}/`, `posts/{id}/comments/`, `comments/{id}/` | MindCare App |
| `apps/communities/services.py` | `react()`, `unreact()`, `hide_post()`, `unhide_post()`, `block_author()`, `unblock()`, `remove_author()` | Reactions, personal hiding and blocking, creator removes a member through their item | `posts/{id}/reactions/{kind}/`, `/hide/`, `/block-author/`, `/remove-author/`, `blocks/{id}/` | MindCare App |
| `apps/communities/services.py` | `create_activity()`, `cancel_activity()`, `sign_up()`, `withdraw()` | Creator-organised activities; row lock for the last spot | `communities/{id}/activities/`, `activities/{id}/...` | MindCare App |
| `apps/communities/services.py` | `cancel()`, `cancel_upcoming_activities()`, `withdraw_from_activities()` | Cancel and notify; used on close, removal, ban and account deactivation | — | — |
| `apps/communities/services.py` | `require_not_banned()`, `require_creator_rights()`, `is_approved_creator()` | Write and creator checks | — | — |
| `apps/communities/services.py` | `purge_deleted_content()` | Erase items deleted 30+ days ago unless a case is open, without decrypting | — (`manage.py run_maintenance`) | — |
| `apps/communities/selectors.py` | `communities()`, `community_for()`, `require_member()`, `member_community_ids()` | Discovery, visibility and membership | `GET communities/`, `communities/{id}/` | MindCare App |
| `apps/communities/selectors.py` | `feed()`, `community_posts()`, `post_for()`, `post_comments()`, `visible_posts()` | What one member may see, with counts and no per-post queries | `communities/feed/`, `{id}/posts/`, `posts/{id}/` | MindCare App |
| `apps/communities/selectors.py` | `public_name()`, `author_card()`, `blocks()`, `block_name()` | Identity as members see it | — | — |
| `apps/communities/selectors.py` | `community_activities()`, `activity_for()`, `activity_card()` | Activities; meeting place and attendees only for those allowed | `communities/{id}/activities/`, `activities/{id}/` | MindCare App |
| `apps/communities/selectors.py` | `my_status()`, `applications_of()`, `reapply_date()`, `applications_for_admin()`, `communities_for_admin()` | Own status; admin queues without text | `communities/me/`, `applications/`, `admin/...` | MindCare App, MindCare Web |
| `apps/communities/api/views.py` | member and admin views | Patients only (JSON, throttled); admin views | `communities/...` | MindCare App, MindCare Web |
| `apps/communities/api/errors.py` | `CommunityErrorsMixin` | Service errors to 400 / 403 / 404 | — | — |
| `apps/moderation/models.py` | `ContentCase`, `ContentReport`, `CommunityBan`, `ContentReason` | One open case per item; encrypted report text; time-limited bans | — | — |
| `apps/moderation/services.py` | `submit_content_report()` | Report something you can see, once; severe reasons raise priority | `POST communities/reports/` | MindCare App |
| `apps/moderation/services.py` | `read_case_for_admin()`, `dismiss_case()`, `remove_case_content()`, `remove_and_ban()`, `lift_ban()` | Audited review; dismiss, remove, ban 7/15/30 days, lift | `moderation/admin/content-cases/...`, `community-bans/{id}/lift/` | MindCare Web |
| `apps/moderation/selectors.py` | `content_cases()`, `active_bans()`, `active_community_ban()`, `ban_message()` | Admin queue and bans | `moderation/admin/content-cases/`, `community-bans/` | MindCare Web |
| `apps/moderation/api/views.py` | `ContentCasesView`, `ContentCaseDetailView`, `DismissCaseView`, `RemoveCaseContentView`, `RemoveAndBanView`, `CommunityBansView`, `LiftBanView` | Admins only | `moderation/admin/...` | MindCare Web |
| `apps/accounts/demo.py` | `_ensure_demo_community()`, `_remove_demo_community_data()` | Fictional demo community; removal | — (`manage.py seed_demo`) | — |
| `core/fields.py`, `core/serializers.py` | `rule_min_length` / `min_length` | Optional minimum length for organisation-style names (default 2) | — | — |

### apps/payments (6.11)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|------|-------------------|---------|--------------|--------------------|
| `apps/payments/models.py` | `Payment`, `StripeEvent` | One payment per attempt; handled webhook ids | — | — |
| `apps/payments/services.py` | `start_checkout()`, `refresh_payment()` | Open (or reuse) the Stripe page; ask Stripe for the result | `POST payments/sessions/{id}/checkout/`, `/refresh/` | MindCare App |
| `apps/payments/services.py` | `handle_webhook()` | Signed Stripe events: paid and expired, once each | `POST payments/stripe/webhook/` | — (Stripe) |
| `apps/payments/services.py` | `on_session_cancelled()`, `send_refund()` | Refund rules on cancellation, sent after commit | — | — |
| `apps/payments/services.py` | `admin_refund()` | Full refund or retry, audited | `POST payments/admin/{id}/refund/` | MindCare Web |
| `apps/payments/services.py` | `payments_enabled()`, `stripe_enabled()`, `manual_enabled()` | Switches (Stripe: test-key guard; manual: switch plus an active method) | — | — |
| `apps/payments/services.py` | `start_manual()` | Open (or reuse) a manual payment; the invoice number is the reference code | `POST payments/sessions/{id}/manual/` | MindCare App |
| `apps/payments/services.py` | `upload_proof()` | Store the checked screenshot, wait for an admin, notify admins | `POST payments/{id}/proof/` | MindCare App |
| `apps/payments/services.py` | `admin_proof_url()` | 5-minute screenshot link, audited | `GET payments/admin/{id}/proof/` | MindCare Web |
| `apps/payments/services.py` | `admin_confirm()`, `admin_reject()` | Confirm with the amount received, or reject with a fixed reason; the screenshot is deleted | `POST payments/admin/{id}/confirm/`, `/reject/` | MindCare Web |
| `apps/payments/selectors.py` | `payment_methods()` | Active payment details (demo-flagged) | `GET payments/instructions/` | MindCare App |
| `apps/payments/admin.py` | `PaymentMethodDetailAdmin` | Admins enter payment details and a QR image | — (Django admin) | — |
| `apps/payments/selectors.py` | `patient_payments()`, `patient_payment()`, `patient_summary()` | Own history, invoice and totals | `GET payments/`, `{id}/`, `summary/` | MindCare App |
| `apps/payments/selectors.py` | `psychologist_payments()`, `psychologist_totals()` | Own sessions' earnings | `GET payments/psychologist/earnings/` | MindCare Web |
| `apps/payments/selectors.py` | `admin_payments()`, `admin_totals()` | All payments with totals | `GET payments/admin/` | MindCare Web |
| `apps/payments/selectors.py` | `session_payment_status()` | `payment_status` on session responses | appointment session endpoints | MindCare App, MindCare Web |
| `apps/payments/api/views.py` | patient, earnings, admin, webhook and return views | Thin views, throttled writes | `payments/...` | MindCare App, MindCare Web |
| `integrations/stripe_client/client.py` | checkout, refund and `verify_webhook()` | Test-mode Stripe over HTTPS | — | — |
| `apps/accounts/demo.py` | `_ensure_demo_payments()`, `_ensure_demo_payment_methods()` | Fictional demo payments and fake payment details | — (`manage.py seed_demo`) | — |
| `apps/rewards/catalogue.py` | `POINTS`, `LEVELS`, `BADGE_RULES`, `VOUCHER_LEVELS` | The fixed rules: points per event, 10 levels, 12 badges, vouchers at levels 3/5/8/10 | — | — |
| `apps/rewards/services.py` | `earn()` | Award points after another module's write; runs in a savepoint and never raises | — (called by journals, recommendations, appointments) | — |
| `apps/rewards/services.py` | `award()` | One ledger row per event (unique key), daily cap on tasks and practices, level-ups, vouchers, badges, notifications | — | — |
| `apps/rewards/services.py` | `wellness_done()` | Points for finishing a published practice or routine, once per item per day | `POST rewards/me/wellness/{item_id}/done/` | MindCare App |
| `apps/rewards/services.py` | `set_enabled()` | Switch engagement off or on for a patient | `PATCH rewards/me/settings/` | MindCare App |
| `apps/rewards/services.py` | `rebuild_progress()` | Recompute total, level, vouchers and badges from the ledger, quietly | — (`seed_demo`) | — |
| `apps/rewards/services.py` | `add_correction()` | Audited admin points correction with a reason | — (Django admin) | — |
| `apps/rewards/services.py` | `apply_voucher()` | Check a voucher and work out the discount (never below PKR 100 payable) | — (called by `apps/payments`) | — |
| `apps/rewards/selectors.py` | `summary()`, `levels()`, `history()`, `badges()`, `vouchers()` | Patient-only progress reads; streak and today's points derived from the ledger | `GET rewards/me/`, `levels/`, `history/`, `badges/`, `vouchers/` | MindCare App |
| `apps/rewards/selectors.py` | `streak()`, `longest_streak()` | Consecutive active days with one forgiven rest day per 7 | — | — |
| `apps/rewards/selectors.py` | `voucher_state()` | available / in_use / used / expired, from the payments holding the voucher | `rewards/me/vouchers/` | MindCare App |
| `apps/rewards/admin.py` | `PointEntryAdmin`, `PatientProgressAdmin` | Read-only ledger and progress; corrections go through the service | — (Django admin) | — |
| `apps/rewards/api/views.py` | summary, levels, history, badges, vouchers, settings, wellness-done views | Thin patient-only views, throttled writes | `rewards/me/...` | MindCare App |
| `apps/payments/services.py` | `_new_payment()` | Create a payment for the fee less a reward voucher (`discount_pkr`, `voucher`) | `POST payments/sessions/{id}/checkout/`, `/manual/` (optional `voucher_id`) | MindCare App |
| `apps/accounts/demo.py` | `_ensure_demo_rewards()` | 12-day streak, points, badges and an unused voucher for demo patient 1 | — (`manage.py seed_demo`) | — |
| `apps/recommendations/models.py` | `AIDraft`, `TrainingConsent` | One AI draft per request (encrypted input snapshot, raw AI response, items, final version; counts-only change summary; reject reason) with one open draft per pair; the patient's separate, versioned training-use consent | — | — |
| `apps/recommendations/drafts.py` | `parse_bundle()`, `items_from_bundle()`, `notes_from_bundle()`, `link_sources()`, `change_summary()`, `export_final_items()` | Pure helpers: the AI's `;`-separated bundle as proposed items (each with a `source_index`) and read-only notes for status lines; link a final item to its AI suggestion; counts of accepted / edited / dropped / added; the export's final items without any psychologist-typed text | — | — |
| `apps/recommendations/services.py` | `create_draft()` | Age gate (18-49 from the date of birth) before the AI call, then store the triple; audited | `POST psychologist/patients/{id}/ai-drafts/` | MindCare Web |
| `apps/recommendations/services.py` | `update_draft_items()`, `discard_draft()` | Replace the proposed items (limits, weekly rule); discard an open draft | `PATCH` / `DELETE .../ai-drafts/{draft}/` | MindCare Web |
| `apps/recommendations/services.py` | `approve_draft()` | Land goals and tasks in the care plan in one version, keep the final version and change summary, snapshot the patient's consent | `POST .../ai-drafts/{draft}/approve/` | MindCare Web |
| `apps/recommendations/services.py` | `reject_draft()` | Reject with a fixed reason (and optional encrypted note); nothing lands | `POST .../ai-drafts/{draft}/reject/` | MindCare Web |
| `apps/recommendations/services.py` | `get_draft()`, `list_drafts()` | The CURRENT psychologist's audited reads | `GET .../ai-drafts/`, `.../ai-drafts/{draft}/` | MindCare Web |
| `apps/recommendations/services.py` | `set_training_consent()` | Grant or withdraw training use; withdrawal marks existing drafts unusable; audited | `PUT recommendations/patient/ai-training-consent/` | MindCare App |
| `apps/recommendations/selectors.py` | `draft_summary()`, `draft_detail()`, `training_consent()` | Draft list rows and detail (never the consent flag); the patient's consent with its wording | `GET .../ai-drafts/...`, `GET patient/ai-training-consent/` | MindCare Web, MindCare App |
| `apps/recommendations/selectors.py` | `training_export_rows()` | De-identified triples, consented drafts only (`schema_version` 2, random per-run `patient_key`, no psychologist-typed text) | — (`manage.py export_ai_training_triples`) | — |
| `apps/recommendations/api/draft_views.py` | drafts, detail, approve, reject, consent views | Thin views; creation throttled with the AI endpoint | `recommendations/...ai-drafts/`, `patient/ai-training-consent/` | MindCare Web, MindCare App |
| `apps/accounts/demo.py` | `_ensure_demo_ai_draft()` | One open, fictional AI draft for demo patient 1's psychologist (no AI call, consent off); removed with the demo accounts | — (`manage.py seed_demo`) | — |

### 6.7 AI chat assistance (apps/chat)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/chat/models.py` | `ChatSettings`, `Conversation`, `ChatMessage`, `ChatSafetyFlag` | Accepted notice version and tone per patient; conversations (one open at a time, closed at 50 messages); encrypted messages with the reply's safety label and suggestion codes; content-free safety flags (one per conversation and level) | — | — |
| `apps/chat/services.py` | `accept_notice()`, `set_tone()`, `chat_settings_for()` | The one-time, versioned notice (409 until accepted); Aida's tone | `GET/POST chat/notice/`, `GET/PUT chat/preferences/` | MindCare App |
| `apps/chat/services.py` | `start_conversation()`, `close_conversation()`, `delete_conversation()` | New conversation (closes the open one; 5 a day), "End chat", hard delete (flags stay); audited | `POST chat/conversations/`, `POST .../{id}/close/`, `DELETE .../{id}/` | MindCare App |
| `apps/chat/services.py` | `send_message()`, `retry_message()` | Store the patient's message, send the last 10 messages + tone + two non-identifying flags to the AI, store the reply; crisis → fixed reply, flag, content-free notifications (admins; current psychologist at most once per 30 min); AI down → 503, message kept for `retry/` | `POST .../{id}/messages/`, `POST .../{id}/retry/` | MindCare App |
| `apps/chat/services.py` | `press_sos_from_chat()` | The normal SOS (never blocked), linked to the chat's safety flag | `POST chat/conversations/{id}/sos/` | MindCare App |
| `apps/chat/services.py` | `read_flag_for_admin()`, `review_flag()` | Audited flag detail (reveals the patient) and "followed up" | `GET chat/admin/flags/{id}/`, `POST .../review/` | MindCare Web |
| `apps/chat/services.py` | `purge_old_conversations()` | Delete conversations idle for 30 days | — (`run_maintenance`, job `chat_conversations`) | — |
| `apps/chat/selectors.py` | `conversations_for()`, `conversation_for()` | The patient's own conversations (others 404) | `GET chat/conversations/`, `GET .../{id}/` | MindCare App |
| `apps/chat/selectors.py` | `resolve_actions()` | Suggestion codes → links: up to 3 published library items per category ("general resources, not a personal plan"), message your psychologist / find one, check-in, journal, SOS | — (in every reply) | MindCare App |
| `apps/chat/selectors.py` | `flags_for_admin()` | Crisis flags by default; `status=open` oldest first | `GET chat/admin/flags/` | MindCare Web |
| `apps/chat/api/views.py` | notice, preferences, conversations, messages, retry, close, SOS, admin flag views | Thin views; patients only (admins for flags); throttles `chat` 120/min, `chat_messages` 20/10 min, `chat_daily` 100/day; the SOS view is never throttled | `chat/...` | MindCare App, MindCare Web |
| `apps/accounts/demo.py` | `_ensure_demo_chat()` | One fictional, closed conversation for demo patient 1 (no AI call, no flag) | — (`manage.py seed_demo`) | — |

### Integration gaps (2026-12-27)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/emergency/services.py` | `save_directory_entry()`, `deactivate_directory_entry()` | Audited create, edit and deactivate of helplines and hospitals | `emergency/admin/helplines/`, `emergency/admin/hospitals/` | MindCare Web |
| `apps/emergency/selectors.py` | `admin_helplines()`, `admin_hospitals()` | Admin lists with filters and search | `GET emergency/admin/...` | MindCare Web |
| `core/email_domains.py` | `check_email_domain()` | Refuse disposable domains and domains that can't receive mail | — | — |
| `apps/accounts/services.py` | `request_signup_code()`, `check_signup_code()` | The sign-up email code | `POST accounts/register/email-code/`, `.../verify/` | MindCare Web, MindCare App |
| `apps/appointments/services.py` | `reschedule_session()` | Patient asks for another time; the session is a request again | `POST appointments/sessions/{id}/reschedule/` | MindCare App |
| `apps/patients/privacy.py` | `export_data()` | The patient's own data as JSON, audited | `POST patients/me/export/` | MindCare App |
| `apps/patients/privacy.py` | `request_deletion()`, `withdraw_request()`, `open_request()` | The patient's deletion request | `GET/POST/DELETE patients/me/deletion-request/` | MindCare App |
| `apps/patients/privacy.py` | `requests_for_admin()`, `complete_request()`, `decline_request()` | Admin decision; completing anonymises | `patients/admin/deletion-requests/` | MindCare Web |
| `apps/relationships/selectors.py` | `psychologist_patients(search=)` | Search own patients by name | `GET relationships/patients/?search=` | MindCare Web |
| `apps/messaging/selectors.py` | `relationship_id_for()` | Link a conversation to the patient page | `GET messaging/conversations/` | MindCare Web |

## AHPC verification (2026-12-28)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/psychologists/verification.py` | `VerificationProvider`, `ManualAdminProvider`, `get_provider()` | How a registration is verified; manual admin check now, an AHPC API later | — | — |
| `apps/psychologists/models.py` | `PsychologistCnic` | Encrypted CNIC / NICOP, deleted at the decision | — | — |
| `apps/psychologists/services.py` | `record_approval_decision()` | Verification record, CNIC wipe, audit row | `POST accounts/admin/{id}/approve/`, `/reject/` | MindCare Web |
| `apps/psychologists/services.py` | `reveal_cnic()` | Audited CNIC reveal | `GET accounts/admin/{id}/cnic/` | MindCare Web |
| `apps/psychologists/selectors.py` | `ahpc_number_is_duplicate()`, `duplicated_ahpc_numbers()`, `has_cnic()` | Review-screen flags | `GET accounts/admin/pending/`, `admin/users/{id}/` | MindCare Web |

### Calendar and meeting links (2026-12-28)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/appointments/services.py` | `set_date_override()`, `clear_date_override()` | Open or close one date | `PUT/DELETE appointments/psychologist/calendar/overrides/{date}/` | MindCare Web |
| `apps/appointments/services.py` | `block_slot()`, `unblock_slot()` | Close or reopen a stretch of time | `POST/DELETE appointments/psychologist/calendar/blocks/` | MindCare Web |
| `apps/appointments/selectors.py` | `calendar_for()`, `open_intervals()`, `has_hours()` | Each day's hours, blocks and own sessions | `GET appointments/psychologist/calendar/` | MindCare Web |
| `apps/appointments/meetings.py` | `can_provide()`, `create_link()` | The meeting link for each provider | on confirm / accept | MindCare Web, MindCare App |
| `integrations/zoom_client/client.py` | `create_meeting()` | Zoom Server-to-Server OAuth | — | — |
| `apps/notifications/services.py` | `send_session_reminders()` | Adds the ~15-minute in-app reminder | — (`send_reminders`) | MindCare Web, MindCare App |

## Engineering standards (2026-12-28)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `core/caching.py` | `cached(), invalidate(), connect_invalidation()` | Short shared cache for non-personal lists, cleared on write | directory, reference, motivation, wellness, public stats | MindCare Web, MindCare App |
| `core/pagination.py` | `list_response()` | Opt-in pagination for lists that returned a plain array | several list endpoints | MindCare Web, MindCare App |
| `core/circuit.py` | `CircuitBreaker` | Stop calling a failing service for 60 s | AI assessment, chat | MindCare Web, MindCare App |
| `core/privacy.py` | `small_count(), age_band(), k_anonymous()` | k-anonymity for admin counts and the training export | admin overview; `export_ai_training_triples` | MindCare Web |
| `core/middleware.py` | `RequestLogMiddleware, JSONGZipMiddleware` | Request duration log; gzip for JSON | all | - |
| `core/hashers.py` | `MindCareArgon2Hasher` | Argon2id password hashing | login, register, password change | - |
| `apps/dashboard/selectors.py` | `patient_home()` | Patient home screen in one call | `GET dashboard/patient-home/` | MindCare App |
| `apps/dashboard/selectors.py` | `psychologist_today()` | Today's sessions and waiting work | `GET dashboard/psychologist-today/` | MindCare Web |
| `apps/dashboard/selectors.py` | `admin_overview()` | Overview counts, oldest applications, open cases | `GET dashboard/admin-overview/` | MindCare Web |
| `apps/appointments/selectors.py` | `patient_next_sessions(), psychologist_sessions_on()` | Sessions for the dashboards | dashboard | MindCare Web, MindCare App |
| `apps/relationships/selectors.py` | `assigned_patient_ids(), active_relationships()` | Batch ownership checks (no N+1) | session, SOS and conversation lists | MindCare Web, MindCare App |
| `apps/messaging/selectors.py` | `conversation_summaries()` | Conversation list in a fixed number of queries | `GET messaging/conversations/` | MindCare Web, MindCare App |

### Calendar v2 (2026-12-29)

| File | Function / class | What it does | Endpoint | Consumer |
|------|------------------|--------------|----------|----------|
| `apps/appointments/services.py` | `set_slot_status()` | Set a time range on a date to open, closed or break | `PUT appointments/psychologist/calendar/slots/` | MindCare Web |
| `apps/appointments/services.py` | `apply_pattern()` | Apply a day pattern to N weeks | `POST appointments/psychologist/calendar/pattern/` | MindCare Web |
| `apps/appointments/services.py` | `add_leave()`, `remove_leave()` | Time off over a date range | `GET/POST appointments/psychologist/calendar/leave/`, `DELETE .../leave/{id}/` | MindCare Web |
| `apps/appointments/selectors.py` | `calendar_for()`, `day_timeline()`, `calendar_bounds()` | Each day's intervals with status, sessions and time off | `GET appointments/psychologist/calendar/` | MindCare Web |
| `apps/appointments/selectors.py` | `leaves_for()`, `upcoming_leaves()`, `on_leave()`, `leave_days()` | Time off lookups; no slots on those days | used by booking and the calendar | MindCare Web, MindCare App |

## Psychologists in communities, public profiles, enquiries (2026-12-29)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/communities/actors.py` | `is_psychologist(), own(), created_by(), active_person(), active_creator()` | One place for "patient or psychologist" filters | — | — |
| `apps/communities/api/permissions.py` | `IsPatientOrCommunityPsychologist` | Patients, or approved psychologists while the switch is on | community endpoints | MindCare Web, MindCare App |
| `apps/communities/services.py` | `audit_psychologist_read()` | Audit what a psychologist was shown | community reads | MindCare Web |
| `apps/communities/services.py` | `stamp_psychologist_visibility()` | Sets `psychologists_visible_since` | all community endpoints | MindCare App |
| `apps/communities/selectors.py` | `psychologists_notice()` | The notice patients are shown | community objects | MindCare App |
| `apps/psychologists/selectors.py` | `get_public_profile()` | Opted-in, approved, active profile | `GET psychologists/public/{id}/` | MindCare App |
| `apps/messaging/enquiries.py` | `start_enquiry(), send_enquiry_message()` | Open or continue an enquiry within its limits | `POST messaging/enquiries/`, `.../{id}/messages/` | MindCare Web, MindCare App |
| `apps/messaging/enquiries.py` | `decline_enquiry(), block_enquiry()` | Psychologist closes an enquiry | `POST .../{id}/decline/`, `/block/` | MindCare Web |
| `apps/messaging/enquiries.py` | `request_care_from_enquiry()` | Care request from an enquiry | `POST .../{id}/care-request/` | MindCare App |
| `apps/messaging/enquiries.py` | `enquiries_for(), get_enquiry(), card()` | Own enquiries; pseudonym only for psychologists | `GET messaging/enquiries/`, `.../{id}/` | MindCare Web, MindCare App |

## Workflow pack (2026-12-29)

| File | Function / Class | Purpose | API Endpoint | Frontend Consumer |
|---|---|---|---|---|
| `apps/reference/selectors.py` | `list_provinces()` | Provinces for NGO coverage | `GET reference/provinces/` | MindCare Web |
| `apps/ngo/services.py` | `create_ngo_profile()`, `update_ngo_profile()` | Now take `contact_phone` and `coverage` | register; `PATCH ngo/me/` | MindCare Web |
| `apps/ngo/services.py` | `admin_fill_ngo_details()` | Admin fills phone and coverage | `PATCH ngo/admin/ngos/{id}/` | MindCare Web |
| `apps/ngo/selectors.py` | `missing_details()`, `admin_ngo_profiles()`, `admin_ngo_profile()` | NGOs with details to fill | `GET ngo/admin/ngos/`, `{id}/` | MindCare Web |
| `apps/emergency/selectors.py` | `nearest_city()`, `hospitals_for()`, `ngos_for()`, `helplines_for()`, `emergency_resources()` | SOS resources by location | `POST emergency/sos/`, `GET emergency/resources/`, chat SOS | MindCare App |
| `apps/accounts/services.py` | `create_admin_account()`, `resend_admin_invite()`, `revoke_admin_invite()` | Emailed admin invites | `accounts/admin/admins/`, `{id}/invite/resend/`, `/revoke/` | MindCare Web |
| `apps/accounts/services.py` | `activate_admin_account()`, `has_unaccepted_invite()` | Set a password from the link | `POST accounts/admin/activate/` | MindCare Web |
| `apps/accounts/selectors.py` | `invite_status()` | pending / expired / revoked | admin list | MindCare Web |
| `apps/contact/services.py` | `submit_contact_message()` | Store and email a contact message | `POST contact/` | MindCare Web |
| `apps/notifications/services.py` | `update_reminder_preferences()`, `_without_muted()` | Four new switches; mute rewards / community | `notifications/preferences/` | MindCare Web, MindCare App |
| `apps/journals/services.py` | `share_entry()`, `unshare_entry()` | Patient shares or takes back one entry | `POST/DELETE journals/entries/{id}/share/` | MindCare App |
| `apps/journals/services.py` | `read_shared_entries()` | Audited read by the current psychologist | `GET journals/psychologist/patients/{id}/entries/` | MindCare Web |
| `apps/journals/selectors.py` | `with_shared_at()`, `shared_entries_for()` | Share state and shared entries | entry and shared-entry lists | MindCare Web, MindCare App |
