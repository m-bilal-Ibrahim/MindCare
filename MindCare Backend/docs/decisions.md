# Architecture Decisions

## 2026-09-12 - Chose Django + DRF over FastAPI for the core backend
**Why:** Team's Python familiarity, and the need for an admin panel + ORM + built-in auth given the number of entities in this system.
**Alternatives considered:** FastAPI — faster and more "modern" for pure APIs, but would have required building admin tooling, auth, and ORM integration from scratch.

## 2026-09-12 - Chose a modular monolith (Django apps per domain) over microservices
**Why:** Unified backend requirement across MindCare Web and MindCare App, plus the FYP timeline doesn't allow for the operational overhead of running and deploying separate services.
**Alternatives considered:** Microservices per domain (accounts, appointments, payments, etc.) — better long-term scalability and isolation, but far too much infrastructure and deployment complexity for the timeline.

## 2026-09-12 - Kept AI inference as a separate FastAPI service, not merged into the Django monolith
**Why:** Different runtime needs (AI/ML dependencies vs. web framework dependencies) and a clean API boundary between the two services.
**Alternatives considered:** Running inference inside the Django process — simpler deployment, but couples unrelated dependency sets and runtime characteristics together.

## 2026-09-12 - Chose service/selector pattern over strict hexagonal Clean Architecture
**Why:** Pragmatic tradeoff that fits Django's ORM-centric style and avoids repository-interface boilerplate that fights the framework.
**Alternatives considered:** Hexagonal/Clean Architecture with repository interfaces — more testable/portable in theory, but adds significant boilerplate for a Django project of this size and timeline.

## 2026-09-12 - Chose PostgreSQL via Supabase/Neon, Redis via Redis Cloud, hosting via Render
**Why:** Free-tier student budget — these providers offer usable free tiers for a project at FYP scale.
**Alternatives considered:** Self-hosted Postgres/Redis on a VPS — more control, but more setup/maintenance burden and no free tier.

## 2026-09-15 - Auth events logged via structured logging, not a DB-backed audit trail (for now)
**Why:** `core/audit.py` is explicitly not a Django app (see @architecture.md), so it
can't own a model/migration on its own, and building a dedicated `apps/audit` app was
judged out of scope for the auth/RBAC foundation task. Auth events (login, failed
login, logout, token refresh, register) are emitted as structured JSON log lines via
a dedicated `mindcare.audit` logger instead.
**Alternatives considered:** A new `apps/audit` app with a DB-backed `AuditLog` model,
queryable for a future admin security dashboard — deferred, but with a hard
deadline: a DB-backed audit trail for PHI access must ship before or with Phase 5
(journals / clinical notes; see @roadmap.md), the first phase that stores PHI. This
is not contingent on an admin-facing audit view existing first — structured log
lines are acceptable for auth events, not for PHI access.

## 2026-09-15 - Deferred the super-admin promote/demote workflow; only the `is_super_admin` field ships now
**Why:** The auth/RBAC foundation task needed a bootstrap mechanism for the system's
first super-admin before any admin-management endpoints exist, so `User` gets an
`is_super_admin` boolean (default `False`) and `create_superuser()` sets it `True`.
The actual workflow — an existing super-admin creating sub-admin accounts, promoting
a sub-admin to super-admin, a super-admin demoting themselves, and the invariant that
at least one super-admin must always exist (checked atomically to avoid a race) — is
deferred to **Phase 2.5: Admin Management** (see @roadmap.md), which also owns the
admin-approval-workflow endpoints (see the auth/RBAC design doc's Section 2 non-goals,
`docs/superpowers/specs/2026-09-15-auth-rbac-design.md`).
**Alternatives considered:** Building the full promote/demote workflow now — rejected
as out of scope; the auth/RBAC task's job is the foundation (the field), not the
admin-management feature built on top of it.

## 2026-09-26 - Added Phase 2.5 (Admin Management) to the roadmap and gave the PHI audit trail a hard deadline
**Why:** Two Phase 1 deferrals had no owner in the phase list. The super-admin
promote/demote workflow and the admin approval endpoints now belong to Phase 2.5,
placed right after profiles so the Django-admin approval stopgap doesn't last long.
The DB-backed audit trail's trigger was changed from "once an admin audit view needs
it" to "before or with Phase 5", because PHI access has to be auditable from the
first moment PHI is stored. Both are recorded in @roadmap.md.
**Alternatives considered:** Leaving both open-ended until a consumer showed up —
rejected, because nothing in the roadmap would have triggered either one.

## 2026-09-26 - Patient privacy: pseudonym + public flag behind one display-identity selector
**Why:** Patients need to take part in the platform (communities, psychologist
requests) without showing their real name to other users unless they choose to.
Phase 2 gives `PatientProfile` an auto-generated pseudonym (`Patient-` + 6 random hex
characters, unique, never usable for login) and `is_profile_public` (default
`False`). A single selector in `apps/patients/selectors.py`,
`get_patient_display_identity()`, decides which one a viewer sees: the real name if
the profile is public, otherwise the pseudonym. The patient always sees their own real
identity. Two hardcoded exceptions see the real name regardless of the flag:
- **The patient's assigned psychologist.** Normal care relationship, not logged.
- **Any admin.** This covers display identity only (name vs. pseudonym) and never
  gives access to PHI (journals, clinical notes, health data). Every time an admin
  resolves a *private* patient's real identity, an `identity_reveal` event is logged
  via `mindcare.audit` (viewer id, patient id, no names).

Enforcement is split across phases, and the later phases **must** use this selector
and not reimplement the rule:
- **Phase 3** (psychologist ↔ patient relationship) must wire the
  assigned-psychologist exception into `get_patient_display_identity()` once the
  relationship model exists. Until then, psychologists get the pseudonym for private
  profiles like any other viewer.
- **Phase 11** (communities) must show every patient's identity through this
  selector.
- **Phase 11's community-creator application must require `is_profile_public=True`**
  as a precondition. A community creator's story is tied to their real identity.
**Alternatives considered:** Per-viewer permission grants (patient chooses who sees
their name) — more flexible, but much more complex, and a single flag plus fixed
exceptions covers the stated need. Unlogged admin access — rejected under HIPAA's
"minimum necessary" principle; admin identity access is kept but made auditable.

## 2026-09-26 - Pseudonyms are immutable; going public is a permanent disclosure
**Why:** Regenerating the pseudonym when a patient goes back to private would only
partly protect them. The display identity is worked out when content is viewed, so
anything the patient wrote while public would switch to the new pseudonym, and anyone
who saw it before could link the two again from the content itself. Rather than
promise a privacy reset the system can't deliver, the pseudonym never changes and the
API contract states that switching to public is a disclosure that can't be undone:
people who saw the real name may still recognise the patient later. The default of
`is_profile_public=False` is the real protection.

**Open question, owned by Phase 11:** should community content show the author's
identity as of when it was posted, or as of when it is viewed? This decides whether
a post's attribution can ever be separated from a real name, and so whether
pseudonym regeneration could become meaningful. Phase 11 must settle it before it
ships community posting.
**Alternatives considered:** Regenerating the pseudonym on public → private (see
above: partial protection that suggests more privacy than it gives); deferring the
whole question to Phase 11 (rejected for the pseudonym itself, which later phases,
e.g. moderation reports, may reference and so needs to be stable now).

## 2026-09-26 - `GET /stats/public/` ships in Phase 2 with an interim `people_in_care`
**Why:** MindCare Web (PR #10) already calls `GET /stats/public/` for
`{ people_in_care, verified_therapists, cities }`, unauthenticated, and shows 0 until
the endpoint exists. `verified_therapists` (approved psychologists) and `cities`
(from the new profile city field) can be built fully now. `people_in_care` really
means "patients with an accepted psychologist", which needs the Phase 3 relationship
model. Rather than block the endpoint, it ships now using **registered patient count
as a temporary definition**, marked in the code as temporary. **Phase 3 must switch
it** to patients with an accepted psychologist.

**Expected early undercount in `cities` (not a bug):** psychologist and NGO profiles
are created at registration with their city filled in, but patient profiles start
empty and get a city only when the patient fills in their profile later (see the
profile-creation entry below). So for a while after launch, `cities` will reflect
psychologist/NGO locations fully and patient locations only partly. A low
number early on is expected.
**Alternatives considered:** Returning 0 or leaving out `people_in_care` until Phase 3
— rejected, since the frontend already copes with 0 and an honest interim count is
more useful; waiting on Phase 3 for the whole endpoint — rejected, as the other two
counts don't depend on it.

## 2026-09-26 - Profile creation: at registration for psychologist/NGO, auto-created empty for patients
**Why:** Psychologist and NGO accounts are admin-approved (Phase 2.5), and an admin
can only review real material, not just a name. So their registration request
carries the role's credential fields (psychologist: license / qualifications; NGO:
organisation registration details), and `register_user()` creates the `User` and
the profile in one transaction. Patients need no approval and signup on MindCare App
should be quick, so a patient's profile is auto-created empty at registration
(just the pseudonym) and filled in later. Every user of these three roles therefore
always has a profile, and later phases never have to handle a missing one.
`NGOProfile` is pulled forward into Phase 2 (in `apps/ngo`) because of this. The
rest of NGO onboarding stays in Phase 12.
**Alternatives considered:** Empty profiles for everyone, filled in after
registration — rejected for psychologist/NGO, because pending accounts can't log in,
so they'd need a limited "complete your application" access state just to submit
credentials. Creating profiles on first edit — rejected, because every later phase
would then have to handle "no profile yet".

## 2026-09-26 - Pakistan-first, open to international users from day one: hybrid location model + timezone
**Why:** MindCare is a Pakistani hospital's product (its home market), but it is
open to international psychologists and patients from launch, not "international
later". Location is therefore modelled as:
- a `Country` table of all ISO 3166-1 countries, seeded by a data migration from a
  list stored in the repo (no new package), required on every profile;
- a `City` table (country FK, name unique per country ignoring case), **seeded with
  major Pakistani cities**. For other countries users type a city name, which the
  service cleans up (trim, collapse whitespace, compare ignoring case) and matches to
  an existing row or creates one. Remaining duplicates (abbreviations, alternative
  spellings) are fixed by admins in Django admin.

`/stats/public/`'s `cities` counts distinct `City` rows used by at least one profile.
Every profile also stores an IANA `timezone` now, because Phase 4 schedules sessions
across timezones and backfilling one later would be awkward. Psychologist
credentials record the **issuing country and issuing authority** alongside the
license number: licenses are jurisdiction-specific, and an admin can't verify one
without knowing where it was issued.

The religious content in the motivation corner (Quran / Hadith recitations and
readings) reflects the product's Pakistan-first, Islamic identity. It stays
**opt-in** as specified in @project-vision.md §20, which also keeps it appropriate for
international users.
**Alternatives considered:** Free-text city (breaks the distinct-city count and Phase
13's region matching); a fully controlled global city list (~150k rows, needs an
outside dataset or package); Pakistan-only controlled list (blocks international users).

## 2026-09-26 - FYP defence note: data minimisation serves both HIPAA and GDPR
**Why:** Because international patients (including EU residents) are in scope, GDPR
applies alongside HIPAA. Several design choices already made serve both, and are
worth stating explicitly in the FYP defence write-up:
- **Pseudonym by default** (`is_profile_public=False`): other users see no real
  identity unless the patient chooses otherwise (data minimisation / "minimum necessary").
- **Admin identity access is narrow and audited**: identity only, never PHI, and every
  reveal of a private patient's identity is logged (`identity_reveal`).
- **PHI never in application logs**; a DB-backed PHI access audit trail is due with Phase 5.
- **Opt-in religious-content preference**: under GDPR Art. 9 a stored preference that
  reveals religious belief is *special category* data, so when the motivation corner
  is built this preference must be opt-in, minimal, and treated as sensitive, not as
  an ordinary setting.
**Alternatives considered:** — (records existing choices for the write-up; nothing new decided).

## 2026-09-26 - Phase 2 patient profile holds demographics only; no health data before the Phase 5 audit trail
**Why:** The DB-backed PHI access audit trail is due with Phase 5 (see above), so
Phase 2 must not store health information. The Phase 2 `PatientProfile` holds identity,
demographics and preferences only: pseudonym, `is_profile_public`, country/city,
timezone, and optional `date_of_birth`, `gender`, `phone_number`,
`preferred_language`. Deliberately left out:
- **Presenting concerns, diagnoses, medications, history.** Clinical data, so it
  goes to Phase 5 behind the audit trail.
- **Emergency / trusted contacts.** Third parties' personal data, collected for
  escalation, so it moves to **Phase 13** and is designed with the emergency flow.
- **Bio and avatar.** An avatar needs file storage (Phase 2.5); a free-text bio is
  exactly where patients would write health details, so both are left out for now.

Strictly, under HIPAA a name plus date of birth held by a healthcare provider is
already PHI. Phase 2 follows the narrower working definition in @../CLAUDE.md (names,
journals, clinical notes, health data) and relies on the protections already in place
(pseudonym by default, audited admin identity access, no PHI in logs).
**Alternatives considered:** A fuller intake profile in Phase 2 (concerns, history,
emergency contacts) — rejected, since it would store health data and third-party
contacts three phases before they can be audited or properly designed.

## 2026-09-26 - `PatientProfile.phone_number` is a contact field, not a login identifier
**Why:** `PatientProfile.phone_number` exists so the patient can be contacted. It is
**not** the deferred phone-number-login feature, which is recorded here for the first
time and is unscheduled (see @roadmap.md). Phone login has to work across every role,
so it would need its own field on `User` (unique, verified), not on a role-specific
profile. The two must stay separate fields: a contact number has no uniqueness or
verification requirement, and merging them would force login rules onto a contact
field (or the reverse). The model carries a comment saying the same.
**Alternatives considered:** Reusing `PatientProfile.phone_number` for login later —
rejected: patient-only, unverified, and not unique.

## 2026-09-26 - Gender and date of birth never go through the general display-identity selector
**Why:** `gender` and `date_of_birth` exist on `PatientProfile` from Phase 2, but
`get_patient_display_identity()` (used for ordinary community content such as posts
and comments) must **never** return them. Age + gender + city next to a pseudonym is
a well-known re-identification combination and would undo the anonymity the pseudonym
exists to provide.

**Phase 11 design note:** the outing / volunteer-matching feature
(@project-vision.md §24, an unscheduled Phase 11 sub-feature) has a real safety need
to show gender and approximate age when strangers arrange to meet. It must use its
**own narrow query**, scoped to that matching context, that exposes gender and an
**approximate age (e.g. an age band), never the exact `date_of_birth`**. It must not
widen the general selector. How approximate, and who in the match sees it, is for
Phase 11 to decide; Phase 2 only ensures the fields exist.
**Alternatives considered:** Adding optional demographic fields to the general
selector — rejected for the re-identification risk above.

## 2026-09-26 - Adults only (18+), self-declared at registration; minors explicitly out of scope
**Decision:** Registration requires an explicit "I confirm I am 18 or older"
declaration. The backend rejects registration without it, and stores the time it was
made on the account (`User.adult_confirmed_at`) so it can be audited. `date_of_birth`
stays optional (see above), but if a patient enters one, it must show them as 18 or
older or validation rejects it.

**Why minors are out of scope** (for citation in the FYP defence):
1. **Pakistani law.** The age of majority is 18. A minor generally can't consent to
   treatment alone, so a psychologist could not lawfully take a minor on as a client
   through the platform without a guardian's involvement.
2. **GDPR parental-consent thresholds.** Since international users (including EU
   residents) are in scope, GDPR Art. 8 requires parental consent to process a
   child's data on the basis of consent below an age each member state sets between
   13 and 16. Supporting that means verifying the parent and recording consent for
   each jurisdiction.
3. **Conflict with the privacy design.** Guardians commonly have rights to see a
   minor's health records (as under HIPAA's parent-as-personal-representative rule).
   That directly contradicts the promise that the patient journal belongs to the
   patient (@project-vision.md §11) and the pseudonym-by-default identity system.
   Supporting minors would mean redesigning both around guardian access, not
   adding a flag.
4. **Scope.** Doing it properly needs guardian accounts, consent records,
   guardian-visibility rules and psychologist obligations. That's a subsystem of
   its own, beyond the FYP timeline.

Self-declaration is the standard approach for adult-only telehealth services. It is
self-reported, which is an accepted limitation. A required date of birth would be
equally self-reported, so it wouldn't be more reliable, and it would slow signup.
**Alternatives considered:** Required date of birth checked to be 18+ (no more
reliable than a declaration, and reverses the optional-DOB decision); minors with
guardian consent (see reasons 1–4).

## 2026-09-26 - Psychologist profile fields, visibility, and a placeholder specialization list
**Decision:** The psychologist profile is sent at registration with: license number
(**admin-only**), issuing country, issuing authority, qualifications,
specializations (at least one), years of experience, languages (at least one),
country / city / timezone, and optional gender and professional bio. Everything
except the license number is visible to patients (the Phase 3 directory). The
consultation fee goes to Phase 9. License numbers are **unique per
`(issuing_country, license_number)`**. A duplicate is rejected with a general error
that doesn't confirm who holds the license.

`Specialization` (and `Language`) are **DB-backed, admin-editable tables**, the same
pattern as `City`: seeded once by a data migration, then corrected in Django admin
with no code change or new migration. Entries are retired with an `is_active` flag,
not deleted, so existing profiles never point to a missing row.

**The seeded specialization list is a PLACEHOLDER, not a finished taxonomy.** It
must be reviewed by an actual clinical advisor before real launch. Starter list:
anxiety, depression, trauma / PTSD, couples / relationship, grief, addiction /
substance use, stress management, OCD, eating disorders, sleep issues, anger
management, family therapy.
**Alternatives considered:** Free-text specializations (can't be filtered reliably in
Phase 3); a `TextChoices` list baked into code (every correction becomes a code
change plus a migration).

## 2026-09-26 - NGO profile fields and country-or-city service areas
**Decision:** The NGO profile is sent at registration with: organisation name,
registration number (**admin-only**), registration country, registering authority,
headquarters country / city / timezone, official phone and email (admin-only for now;
Phase 13 decides who else sees them), optional website and description, and **at
least one service area**. The account holder (`User.full_name`) is the NGO's
representative, not the organisation itself. Registration numbers are **unique per
`(registration_country, registration_number)`**, matching the psychologist license rule.

A **service area** is a country plus an optional city. **No city means the whole
country.** So a national NGO covers all of Pakistan with one row, and a local one
lists specific cities. The service areas are what Phase 13 will match on, since it
alerts NGOs "according to the region". Headquarters location alone would not do.

**Deliberately not collected:** the kinds of emergency support an NGO offers (crisis
line, ambulance, shelter, etc.). That belongs to Phase 13's escalation design, which
must not be invented ahead of time.

`Language` follows the `City` / `Specialization` pattern (DB-backed, seeded with
ISO 639-1, admin-editable). The product interface is English-only: `Language`
records the languages a psychologist can hold sessions in (and a patient's
preferred session language); it is not interface translation and is not
enforced on text input. The 18+ declaration (`User.adult_confirmed_at`) applies
to **all** public registration roles.
**Alternatives considered:** City-only service areas (forces national NGOs to list
every city); headquarters-only location (can't represent where an NGO operates).

## 2026-09-26 - Credential fields are locked after registration; Phase 2 access and API-shape choices
**Decision:** Once registered, the fields an admin reviews for approval can't be
changed through the API: psychologist `license_number`, `license_issuing_country`,
`license_issuing_authority`, `qualifications`; NGO `registration_number`,
`registration_country`, `registering_authority`, `organization_name`. A profile
update that tries to change them is rejected. Every other field (bio, languages,
specializations, city, service areas, etc.) stays editable. Real corrections are
made by an admin in Django admin for now, until Phase 2.5 adds a "request credential
change → re-review" flow (see @roadmap.md).
**Why:** If credentials could be edited after approval, the approval would no longer
guarantee that the credentials an admin checked are the ones on the account. Sending
the account back to `pending` on any edit would lock working psychologists out over
typo fixes before Phase 2.5 has the review tools to clear them quickly.

**Also settled for Phase 2:**
- **Access:** a profile can be read and edited only by its owner and by admins.
  There is no psychologist directory for patients and no psychologist access to
  patient profiles until Phase 3 adds the relationship-based ownership check.
- **`/stats/public/`:** anonymous rate limiting plus a cache of about 5 minutes, so
  an unauthenticated endpoint that counts across tables can't be used to overload
  the database.
- **Register request shape:** `POST /api/v1/accounts/register/` keeps its path and
  takes a nested `profile` object whose fields depend on `role`. This is a
  contract change both frontends must adopt.
**Alternatives considered:** Returning to `pending` on credential edits (too harsh
without Phase 2.5 tooling); allowing edits and only logging them (approval stops
guaranteeing anything).

## 2026-09-27 - Phase 6 must store the full recommendation triple, and needs separate training-use consent
**Decision (for Phase 6, recorded now so it isn't lost):** Every AI recommendation
record must store three things as **distinct fields**, not only the final result:
1. **The input**: the patient data snapshot sent to the AI service to produce the
   suggestion. A snapshot, not a live reference, because the profile and other
   inputs will change later.
2. **The AI's raw suggestion**, exactly as the AI service returned it.
3. **The psychologist's final version**: approved unchanged, or modified (and
   rejected, if Phase 6 allows rejection).

**Why:** This triple (input → AI suggestion → psychologist's correction) is the
training data for future model improvement described in @project-vision.md §13.
If only the approved result is stored, the feedback signal (what the psychologist
changed and why) is lost for good, and records from before the fix can't be
reconstructed.

**Consent precondition. Must be resolved before Phase 6 is built:** Using a
patient's data to improve the model is a **different purpose** from producing a
recommendation for that patient. The patient consent wording must cover
future-model-improvement use **explicitly and separately** from consenting to
receive recommendations. Under GDPR this is a separate processing purpose that needs
its own lawful basis, and health data is special-category data (Art. 9). Under
HIPAA, using PHI beyond treatment needs its own authorisation or de-identification.
Patients who decline training use must still be able to receive recommendations, and
their triples must be excluded from any training export.

**Deliberately not decided now:** retraining mechanism, model versioning, evaluation
and validation process, de-identification method for training exports, and
deployment of retrained models. @project-vision.md §13 says these need careful
design; they are a full design task for when Phase 6 is actually underway.
**Alternatives considered:** Storing only the final approved recommendation, which
loses the feedback signal permanently; treating recommendation consent as covering
training use, which conflates two purposes and isn't defensible under GDPR or HIPAA.

## 2026-09-27 - Phase 6: AI-assisted recommendations only for patients aged 18–50; unknown age means manual-only
**Decision (Phase 6 forward-note; related to the 18+ registration decision and the
recommendation-triple entry above):** AI-assisted recommendations are limited to
patients aged **18–50**, the population the model is trained and validated for.
Patients over 50 register normally and use the whole platform, but get
**psychologist-only manual recommendations**. For them the AI step is **skipped
entirely**, not just deprioritised.

**Eligibility requires positive evidence.** It depends on `date_of_birth`, which
stays optional at registration. A patient with no `date_of_birth` on file gets the
manual-only flow, the same as a patient confirmed to be outside 18–50. Unknown age
is **never** treated as AI-eligible.

**Updated 2026-10-06 (Phase 3):** a patient must have a `date_of_birth` before they
can request a psychologist, and once set it can be corrected but never cleared (see
the Phase 3 entries below). So **every patient who has a psychologist always has a
date of birth**. The manual-only fallback for a missing date of birth now covers
only patients who never requested a psychologist.

**How Phase 6 must apply this:**
- **The check runs in the backend before any call to the AI service.** An
  ineligible patient's data is never sent to the AI service at all, not even to be
  thrown away afterwards.
- **Age is calculated when the recommendation is generated**, not at registration.
  A patient who turns 51 moves to manual-only from then on. Working reading of
  "18–50": whole years, inclusive, so eligible from the 18th birthday until the day
  before the 51st. Confirm this when Phase 6 is designed.
- **Each recommendation records whether AI was used and why** (e.g. `ai_used`,
  plus a reason such as `no_date_of_birth` / `outside_validated_age_range`). For a
  manual-only recommendation, the AI-suggestion field of the triple is empty, not
  filled with placeholder data. This keeps the training data clean and makes the
  gate auditable.
- The psychologist dashboard should say *why* AI assistance isn't available for a
  patient (e.g. "no date of birth on file"). That's a UX note for Phase 6, not a
  backend rule.

`date_of_birth` is self-reported and the patient can edit it (validated 18+ when
set), so eligibility is only as reliable as what the patient declares. This is the
same accepted limitation as the 18+ declaration. Under-18s remain fully out of scope
under the 18+ registration decision; they are not a separate case here.
**Why:** It avoids claiming the model is valid for a population outside the range
it was trained and evaluated on. Defaulting unknown age to manual-only means a
missing field can never quietly put a patient into an unvalidated AI flow.
**Alternatives considered:** Making `date_of_birth` required (rejected; that reopens
the quick-signup decision); treating unknown age as eligible (rejected; eligibility
would then depend on missing evidence, not positive evidence); showing AI
suggestions for over-50s with a warning (rejected; it still presents unvalidated
model output to a psychologist as if it were valid).

## 2026-09-27 - Resolved: patients send `profile.timezone` at registration, set automatically by the device
**Decision:** The patient register request includes `profile.timezone` (required,
IANA name). MindCare App reads it from the device, so the patient never types or
picks it. This resolves the open question raised in the Phase 2 spec review
(2026-09-26), where two earlier entries seemed to conflict: patient profiles are
"auto-created empty (just the pseudonym)", while "every profile stores an IANA
`timezone`".
**Why:** The "quick signup" goal behind the empty patient profile was about
**avoiding manual data entry**, not about keeping the profile empty for its own sake.
A value filled in automatically adds no friction, so it doesn't reopen the
empty-profile decision. Every other patient field is still filled in later by the
patient.
**Alternatives considered:** A server-side default of `Asia/Karachi` (a guess that
would silently mis-schedule international patients in Phase 4); leaving it empty
until the patient sets it (every Phase 4 scheduling path would then have to handle a
missing timezone).

## 2026-09-28 - Tests never inherit `DATABASE_URL`; they run only against a local, disposable Postgres
**Decision:** `config/settings/test.py` sets its own `DATABASES` from
`TEST_DATABASE_URL`, defaulting to the docker-compose `db` service
(`localhost:5432/mindcare`), and raises `ImproperlyConfigured` if the host isn't
`localhost`, `127.0.0.1` or `::1`. There is deliberately **no override flag**.
**Why:** `DATABASE_URL` in a developer's `.env` can point at the production Supabase
project. Before this change the test settings inherited it, so every test run would
create and drop a `test_<name>` database on that server. Tests must never be able to
reach production. The guard makes a misconfiguration fail loudly before any
connection, instead of silently using a remote database. CI sets `TEST_DATABASE_URL`
to its own localhost Postgres service.
**Alternatives considered:** SQLite for tests (fast, but diverges from Postgres
behaviour this project relies on, such as functional and conditional unique
indexes); a `TEST_DATABASE_URL` without a host guard (one wrong env var away from
the same risk); an escape-hatch flag for remote test DBs (rejected — an override
that exists will eventually be used by accident).

## 2026-09-29 - Phase 11 forward-note: community moderation reports, admin review, and time-limited bans
**Decided (direction for Phase 11):**
- **Reports aggregate per content item, not per user.** Each reported message, post,
  image or video accumulates its own reports.
- **Admin review screen** shows the flagged content, the report reason(s), and lets
  the admin open the surrounding community thread for context before deciding.
- **Admin actions:** *dismiss* (no violation found) or *ban for a fixed period*
  (e.g. 15 days). The ban **lifts automatically** when the period ends.
- **Ban actions are audited:** acting admin (viewer), target user, reason, duration.

**Open choices, not yet made** (Phase 11 must settle these; they were left as
placeholders when this note was written):
1. **Which path surfaces an item to admin review:**
   - *Volume path*: N reports from distinct accounts surface it;
   - *Severity path*: a report tagged with a severity reason (e.g. self-harm,
     threat) surfaces immediately regardless of count;
   - or both together.
2. **Ban scope: account-wide (cannot log in) or community-only.**
   - An account-wide ban on a *patient* would also cut off their psychologist
     sessions, recommendations and emergency assistance (SOS, Phase 13).
   - A community-only ban leaves care access intact.
   - This is a patient-safety decision, not just a moderation one.
3. **Severity reasons that signal risk to the reporter's or poster's safety**
   (e.g. self-harm) may need to reach the emergency / psychologist flow (Phase 13),
   not only the moderation queue. Phase 11 and Phase 13 must decide this together,
   and the thresholds must not be invented (see @project-vision.md §27).

**Also deferred to Phase 11 design:**
- the exact report/volume threshold (N);
- the list of severity reasons;
- whether repeat bans escalate in length;
- whether a banned user is told the reason.

**Why recorded now:** these rules shape the moderation data model: per-item report
aggregation, ban records with an expiry, and an audit trail of ban actions. Writing
them down before Phase 11 keeps them from being rediscovered or reversed. The open
choices are listed explicitly so they aren't mistaken for decisions.
**Alternatives considered:** Per-user report counts (rejected: one bad post
shouldn't be judged against a user's whole history, and it makes pile-on
brigading easier); permanent bans by default (rejected: a fixed period that lifts
automatically is the stated intent).

## 2026-09-29 - Phase 11 forward-note: community feed performance and attachment storage
**Decided (direction for Phase 11):**
- **Paginated message lists.** A bounded page size, never the full history in one
  response.
- **No N+1 queries.** Fetching a page loads author, reactions and attachment
  metadata in one or two round trips (`select_related` / `prefetch_related`), not
  once per message.
- **Short read cache for popular community lists,** the same pattern as
  `GET /stats/public/` (cached for a few minutes, anonymous-safe).
- **Attachments live in object storage (Supabase Storage)** behind
  `integrations/storage_client/`, the same storage integration Phase 2.5 builds for
  credential documents (see @roadmap.md). **The database stores only a reference**
  (URL or file key), never the file bytes.

**Open choice, not yet made** (left as a placeholder when this note was written):
1. **Attachment scope:** *photos only, video deferred*, or *photos and video from
   the start*. If video is deferred, video attachments are explicitly out of scope
   for the FYP, revisited only if time remains after the core roadmap.

**Privacy points Phase 11 must address** (these follow from existing decisions;
they are not new rules):
- **Access to files:** Phase 2.5 credential documents are private, with
  short-lived signed URLs. Phase 11 must choose between the same, or public URLs,
  for community attachments. Patients posting in mental-health communities are
  pseudonymous by default, and a public, guessable file URL would bypass the
  community's own access rules.
- **Metadata in photos:** EXIF data, especially GPS location, can identify a
  patient and would defeat the pseudonym system (see the 2026-09-26
  display-identity and demographics entries). Phase 11 should strip EXIF from
  uploaded images.

**Also deferred to Phase 11 design:**
- the exact page size;
- attachment size and type limits;
- whether attachments need admin moderation review before they become visible
  (see the moderation forward-note above).

**Why recorded now:** pagination, query shape and the storage split determine the
community data model and API contract. The storage integration is shared with
Phase 2.5, so both phases should build on one `storage_client` rather than two.
**Alternatives considered:** Storing files in Postgres (rejected: bloats the
free-tier database and backups, and file serving belongs in object storage);
unpaginated feeds (rejected: responses and queries grow without bound).

## 2026-09-29 - Phase 11 forward-note: soft-delete for community messages and attachments
**Decided (direction for Phase 11):**
- **Deletion is soft-delete, not an immediate hard delete.** Deleting sets
  `deleted_at`. The item disappears from the community feed, but the row and its
  attachment reference stay.
- **Why:** a message under an open moderation report (see the moderation
  forward-note above) must still be visible to the reviewing admin even if its
  author deletes it. Otherwise, deleting would destroy the evidence.
- **Scheduled hard delete.** A scheduled job permanently removes soft-deleted items
  after a fixed window (e.g. 30 days), **unless a report is open against them**.
  Those are kept until the report is resolved and are hard-deleted at the next run
  after that. This matches the data-minimisation position recorded for the FYP
  defence (2026-09-26): deleted content isn't kept indefinitely.
- **Attachment access is revoked at soft-delete time,** separately from the later
  hard-delete cleanup. After soft-delete, no one can fetch the file through normal
  community access. The only exception is an admin reviewing an open report, who
  gets access through an admin-only, short-lived signed URL (consistent with the
  private-storage question in the feed/attachments note above).
- **Copying content** (screenshots, saving an image) happens on the client and
  needs no backend support. The backend can't prevent it, and that limitation
  applies to any messaging system.

**Dependency:** the scheduled hard-delete job needs Celery beat (periodic tasks) on
Redis, which the roadmap first introduces in **Phase 7**. Phase 11 builds on that
and doesn't add its own scheduler.

**Also deferred to Phase 11 design:**
- the exact hard-delete window;
- whether a user can undo a delete within a grace period;
- whether edit history is kept alongside delete (if it is, edits to a reported
  message must stay visible to the reviewing admin, for the same reason as above);
- how a whole-account erasure request (e.g. a GDPR right-to-erasure request)
  interacts with open reports.

**Alternatives considered:** Immediate hard delete (rejected: authors could
destroy reported content before review); soft-delete kept forever (rejected:
conflicts with data minimisation).

## 2026-09-28 - Two new apps (`reference`, `stats`) and direct-call profile orchestration
**Why:** Country/City/Language/Specialization are shared by three profile apps and
`core/` can't own models, so they get one owner, `apps/reference`. `GET
/stats/public/` must live at `/api/v1/stats/` to match the URL contract MindCare
Web already calls, so it gets `apps/stats`, which has no models. `register_user()`
creates each profile by calling that app's service directly inside one
transaction, not through a signal: "every user has a profile, or neither exists"
must stay visible and testable.
**Alternatives considered:** Reference tables in `accounts` (unrelated to auth);
stats in `reports` (wrong URL); `post_save` signals (the rollback guarantee would
depend on a handler that's easy to break without anyone noticing).

## 2026-09-29 - Cities typed at registration are unverified until an admin verifies them; `/stats/public/` counts only vetted profiles' cities
**Decision:** `City` gets `is_verified` (default `False`). Seeded cities (the major
Pakistani ones) are verified by migration 0003. A city typed at registration is
created unverified: it works on the profile that created it (the owner still sees it
in `/me/`, and a second profile typing the same name reuses it), but it is left out
of the public `GET /reference/cities/` dropdown until an admin verifies it in Django
admin (list-editable flag or the "Mark selected cities as verified" action).
`/stats/public/`'s `cities` count now includes only active patients' cities and the
cities of psychologists and NGOs that are active **and** approved; pending, rejected
and deactivated ones don't count.
**Why:** Registration is anonymous, so without this an attacker could publish
arbitrary text into a patient-facing dropdown and inflate a public number with
throwaway registrations. Admin verification and the approval gate put a human
between anonymous input and public output.
**Alternatives considered:** Showing only cities used by approved profiles (an
unapproved profile's city would then never appear, and a city's visibility would
change silently when profiles are approved or deactivated); a character allow-list
only (blocks markup but not spam or false places).

## 2026-09-30 - Phase 13 forward-note: NGOs have no dashboard, by product design
**Decided:** NGOs have **no dashboard**. This is deliberate, not an oversight. An NGO
registers once through the public signup (profile sent at registration, see the
2026-09-26 NGO-profile entry), is approved by an admin, and otherwise does not log in
to operate anything on the platform. Its registered profile (service areas,
headquarters location) exists specifically to be **surfaced to patients during
Phase 13's emergency flow, matched by region** (@project-vision.md §27; service-area
design in the 2026-09-26 entry). **Until Phase 13 exists, an approved NGO account has
no visible effect anywhere in the product. That is expected, not a bug.**

**Consistency notes for Phase 12/13** (existing facts that sit next to this decision,
recorded so they're resolved deliberately rather than by accident):
- **NGO login still exists and is used for one thing.** Approved NGOs can log in, and
  Phase 2 ships owner-only `GET`/`PATCH /api/v1/ngo/me/` so an NGO can keep its
  service areas, contact details and description current (credentials stay locked).
  "No dashboard" therefore means no operational features, not no login. If NGOs
  should never log in, profile upkeep has to move to admins instead; decide in
  Phase 12.
- **Vision §27 also mentions NGOs being *alerted*** ("relevant NGOs … may potentially
  be alerted according to the region"). That is a different flow from surfacing
  NGOs to a patient: alerting needs an outbound channel (e.g. the official phone or
  email, or a Phase 10 notification) and possibly an acknowledgement. Phase 13 must
  decide whether it surfaces NGOs to patients, alerts NGOs, or both. Either way it
  must not invent the thresholds (§27).
- **Contact details are admin-only today.** `official_phone` / `official_email` are
  visible only to the NGO itself and admins ("Phase 13 decides who else sees them",
  2026-09-26). Surfacing an NGO to a patient requires Phase 13 to decide exactly which
  fields a patient sees.
- **Roadmap Phase 12 ("NGO onboarding")** should be re-scoped with this in mind. With
  signup, approval (Phase 2.5) and the profile already in place, what's left for
  Phase 12 is mainly credential documents / re-review (already Phase 2.5) and any
  admin-side NGO management.

**Alternatives considered:** An NGO dashboard (case management, incident inbox) —
not part of the product; an NGO's role is to be found and contacted in an emergency,
not to operate in the app.

## 2026-10-06 - Phase 3: one psychologist at a time, request lifecycle, and limits
**Decision:** (Full design: `docs/superpowers/specs/2026-10-05-phase3-relationships-design.md`.)
- A patient has **at most one open row**: one pending request *or* one accepted
  psychologist, enforced by a conditional unique constraint. To switch, the patient
  ends the current relationship from their profile (with a confirmation step), then
  requests someone else.
- One `CareRelationship` row per request in a new `apps/relationships` app; statuses
  `pending → accepted → ended`, or `pending → declined / cancelled / expired`. Every
  ending goes through one service, `end_relationship()`.
- **Requests expire after 3 days** unanswered (evaluated on read; no job). The
  patient can cancel a pending request.
- A psychologist can **decline** with an optional reason from a fixed list
  (`outside_specializations`, `language_or_timezone_mismatch`,
  `case_type_not_taken`, `other`). A decline starts a **30-day cooldown** before that
  patient can request that psychologist again. Cancel, expiry and endings start no
  cooldown: a psychologist who doesn't want a returning patient can simply decline,
  which starts the cooldown, so a separate post-ending cooldown adds nothing.
- A psychologist can **end** a relationship with a required reason
  (`treatment_completed`, `referred_elsewhere`, `other`). `patient_unresponsive` was
  considered and removed: a vanished patient's care ends through Phase 9's
  subscription lapse.
- Psychologists set **"accepting new patients" on/off** themselves, with a required
  reason (`fully_booked`, `away`, `other`) when off; it never changes on its own.
  Patients see only on/off; the reason stays private. Pending requests are
  unaffected and can still be answered.
- Accounts: deactivated or rejected → their relationships end (`system /
  account_unavailable`) and pending requests expire. A psychologist moved back to
  `pending` (Phase 2.5 re-review) is **paused, not ended**: the row stays accepted,
  they lose access (selectors require approved and active; see 2026-10-07: the
  permission class now returns 403 on every psychologist endpoint), the patient can still end
  it. Phase 2.5 decides what the patient sees during a pause.
- **Relationships are free until Phase 9.**
**Why:** "The patient's psychologist" must mean exactly one person for Phases 4–6 and
9. Short expiry suits patients who need help soon; the cooldown stops repeated
requests to someone who said no; ending on deactivation keeps patients from being
stuck with an unreachable psychologist, while a re-review shouldn't cut off care.
**Alternatives considered:** several psychologists at once (every later phase would
have to pick one); several parallel pending requests (auto-cancel complexity); a
7-day expiry (too slow); ending care whenever a psychologist stops being approved
(too harsh for a temporary re-review).

## 2026-10-06 - Phase 3: who sees what, date of birth at request time, last active
**Decision:**
- **Before accepting**, a psychologist sees only the requester's pseudonym, preferred
  language, timezone, country, gender and **age in whole years** — through a narrow
  selector, never the general display-identity selector. A declined or expired
  request never reveals who the patient was.
- **After accepting**, the assigned psychologist (accepted row, psychologist approved
  and active) sees the real name and profile, but **age, never the exact date of
  birth**. This is the assigned-psychologist exception in
  `get_patient_display_identity()`, unlogged.
- **When care ends, access ends immediately**; the former psychologist sees the
  pseudonym only in their history. Defence wording: "Access ends when care ends;
  psychologists remain bound by their professional confidentiality duties."
- **Date of birth is required to send a request** (400 `{"date_of_birth": ["Add your
  date of birth to your profile before requesting a psychologist."]}`), not at
  registration (the register body stays `{timezone}`). Once set it can be corrected
  but **never cleared**. It stays a field on `PatientProfile`; no new table.
- **Psychologists' "last active"** is shown to patients as bands (`today`,
  `this_week`, `this_month`, `over_a_month`, `never` = "Not active yet"), recorded
  from any authenticated request at most every 15 minutes, for psychologists only.
- The directory is for logged-in patients only and never shows the license number.
**Why:** age, gender, language, timezone and country answer "can I serve this
person?" without identifying them; an exact birth date adds little to that decision
and is a strong identifier. Requiring the date of birth only at request time keeps
signup quick and avoids another breaking change.
**Alternatives considered:** showing the full profile on request (every psychologist
asked, including those who decline, learns who the patient is); exact date of birth
(re-identification risk); requiring date of birth at registration (breaks the
just-reviewed signup contract).

## 2026-10-06 - No free-text notes on requests or declines (for now); rules for any future note
**Decision:** Phase 3 stores **no free text** on relationships: no patient note with a
request, no psychologist note with a decline. If a note is ever added, it must be
**hidden on read once `cooldown_until` passes** (not rely on a background job),
**never logged**, and **never shown in Django admin**.
**Why:** patients would write symptoms in a note, which is health data, and the
2026-09-26 rule says no health data before Phase 5's audit trail. Dropping the notes
means Phase 3 needs no exception to that rule.
**Alternatives considered:** a 500-character patient note with safeguards; a
300-character decline note wiped after the cooldown.

## 2026-10-06 - Phase 9 forward-note: subscriptions plug into the relationship; pro-rata refunds
**Superseded 2026-10-28 (Phase 2 module 4, Q27 A):** the fee is now per session,
set by the psychologist; there is no subscription. See "Phase 2 module 4: booking
and fees" below. Kept for the record.

**Decision (record only):**
- Phase 9 adds `Subscription → CareRelationship` (additive). Lapse calls
  `end_relationship(…, ended_by="system", reason="subscription_lapsed")`; the reason
  exists already. `get_active_relationship()` gains "and paid".
- **Patient ends:** a warning that money already paid isn't refunded; no refund.
- **Psychologist ends:** pro-rata refund for every plan (weekly, monthly, yearly) and
  every end reason: `refund = amount paid for the current period × days left ÷ days
  in the period`. The psychologist is paid for every day worked. A vanished patient's
  subscription simply lapses; an abusive patient is handled by reporting messages
  (admin ban) or ending with the pro-rata refund.
- Mechanism: Stripe partial refunds (`amount`) with Stripe Connect and
  `reverse_transfer=true`, so the psychologist's share is pulled back automatically
  and no "didn't pay back" reporting is needed.
- **Stripe is test mode only for this prototype.** Whether Stripe supports payouts to
  psychologists in Pakistan is a **launch-time check, not a blocker.**
**Why recorded now:** Phase 3's relationship is designed around these hooks so Phase
9 integrates without schema changes to relationships or a restart.

## 2026-10-06 - Forward-notes: misconduct reports, erasure, Phase 5 notes, Phase 10 emails
**Decided direction (record only, build nothing now):**
- **Misconduct reports (both directions):** a patient can report a psychologist for
  misconduct; a psychologist can report a patient's messages. The **moderation app**
  owns report records and submission; **Phase 2.5 admin tools** own review, dismiss
  and ban. A ban calls `end_for_unavailable_account`. Scheduled after Phase 3.
- **Erasure requests:** when a patient asks to be deleted, **anonymise rather than
  delete**: blank the name, email and profile, keep a bare relationship row with dates
  and status. Erasure has legal exceptions, and the row is referenced by psychologist
  history, reports and Phase 9 financial records. We do not delete data completely.
  **Needs legal review before launch.**
- **Phase 5 clinical notes belong to the patient–psychologist pair,** shared across
  all `CareRelationship` rows for that pair (each request creates a new row, so a
  returning patient continues the same notes). Patient X with Dr A and with Dr B have
  separate notes; Dr B never sees Dr A's notes. ~~After care ends, the psychologist
  keeps read access to their **own** notes about the former patient, identified by
  pseudonym~~ (**replaced 2026-11-18**, Phase 2 module 5: only the current
  psychologist reads notes; access ends with care); access to the real name and
  profile ends. Phase 5 decides the details;
  Phase 3 needs no schema change for this.
- **Phase 10:** email the psychologist on each new request and a reminder 3–5 hours
  before it expires (`expires_at` is stored for this; the scheduler comes with Phase
  7); notify the patient when a psychologist ends the relationship.

## 2026-10-07 - Phase 3: paused psychologists get 403 on every psychologist endpoint
**Decision:** Every Phase 3 psychologist endpoint (inbox, accept, decline, current
patients, patient detail, end, history, and `/psychologists/me/availability/`)
requires `IsAuthenticated` + `IsPsychologist` + `IsApprovedPsychologist`, so only an
active, approved psychologist gets through. A psychologist moved back to `pending`
(paused for a Phase 2.5 re-review) gets **403 on all of them, including history**;
the same applies to rejected and deactivated psychologists. This replaces the
original Phase 3 spec §11 line that let a paused psychologist keep a pseudonym-only
history. The Phase 2 `/me/` profile endpoints are unchanged (a pending psychologist
still needs them). The patient side is unchanged: a patient can still end a paused
relationship. **Phase 2.5 may revisit this** when it designs the re-review
experience.
**Why:** One simple rule (approved + active) for every psychologist endpoint is
easier to audit than per-endpoint exceptions. A psychologist under re-review
shouldn't act on, or browse, patient-related data. On the psychologist side, the
`psychologist_inbox()` and `psychologist_patients()` / `psychologist_patient()`
selectors and the `accept_request()`, `decline_request()` and
`psychologist_end_relationship()` services also check approved and active themselves.
`psychologist_history()` and `set_accepting_status()` don't, so for those two the
permission class is the only gate. Patient-side selectors deliberately don't require
it, because a patient must still see and end a paused relationship.
**Alternatives considered:** Letting paused psychologists keep pseudonym-only
history (the original spec §11), rejected for simplicity and least privilege; Phase
2.5 may revisit.

## 2026-10-07 - AI gateway: psychologist-only, nothing stored or logged, new `apps/ai`
**Decision:** `POST /api/v1/ai/anxiety-prediction/` forwards a body to the MindCare
AI service's `POST /predict` (base URL from the `AI_SERVICE_URL` env var; client in
`integrations/ai_service/client.py`, stdlib `urllib`, no new package) and returns
the AI's response unchanged.
- **Approved, active psychologists only** (`IsPsychologist` +
  `IsApprovedPsychologist`); patients get 403. The prediction is decision support
  for a psychologist. Both CLAUDE.md files forbid model output reaching a patient
  without psychologist review, so "any logged-in user" was rejected.
- **The request body is never stored or logged.** It is health data, and no health
  data is stored before the Phase 5 audit trail (2026-09-26). Failures log only the
  exception type or HTTP status. Because nothing is read from or written to a
  patient record, there is no object-level ownership check: the psychologist types
  the values in. When Phase 6 links a prediction to a patient, it needs the
  ownership check, the audit trail, and the recommendation-triple rules
  (2026-09-27).
- **Errors:** timeout (60 s, for Render cold starts), connection error, 5xx, a 4xx
  other than 400/422 (e.g. Render's 404 for a missing service) or a non-JSON answer
  → 503 `{"detail": "The AI service is waking up. Please try again in a minute."}`.
  The AI's 400/422 → 400 `{"detail": "<the AI's message>"}`. Throttle
  `ai_prediction`, 20/min per user.
- **A new `apps/ai` app** (no models, like `apps/stats`) because the URL is
  `/api/v1/ai/`. Phase 6's approval workflow stays in `apps/recommendations`.
- **Age range mismatch (open):** the AI service accepts ages **18–49** and rejects
  others with a 422 (passed through as a 400). The 2026-09-27 Phase 6 note says
  **18–50**. The AI side is the one enforced today. Phase 6 must make the two
  agree (the AI's reason: almost no High cases at 50+ in the data).
- `/patient-summary` (severity tier + recommendation bundle) is not exposed yet.
**Alternatives considered:** any logged-in user (patients would see raw model
output); storing requests for later analysis (health data before the audit trail);
`requests`/`httpx` (a new dependency for one call).

## 2026-10-08 - Motivation Corner: text quotes now, religious content later in its own table; extra CORS origins only from env
**Decision:**
- New `apps/motivation` with `Quote` (text, optional author, optional category
  `hope` / `resilience` / `calm` / `self_care`, `is_active`, `created_at`) on an
  abstract `MotivationalContent` base. Migration 0002 seeds 30 short,
  non-religious quotes (classical or public-domain authors and proverbs). Admins
  add, edit and hide quotes in Django admin; the API reads the database on every
  request, so a change shows up immediately.
- `GET /api/v1/motivation/quotes/` (paginated, `?category=`) and
  `/quotes/random/` for **any logged-in user**, active quotes only, throttle
  `motivation` 60/min per user. Quotes aren't health data or personal data, so
  no ownership check applies.
- **Religious content (Dua / Surah / Hadith, with audio) will be a separate
  model and table**, not a `kind` field on `Quote`. It needs fields quotes don't
  (an audio reference through `integrations/storage_client/`, a source
  reference, a translation), and it may only be shown to patients who opted in.
  That opt-in is GDPR Art. 9 special-category data (2026-09-26). With a separate
  table and separate endpoints, the quotes endpoints can't leak it, and the
  opt-in check lives in one place.
- **CORS:** `CORS_EXTRA_ALLOWED_ORIGINS` (comma-separated env var, unset by
  default) adds origins on top of the pinned Vercel origin in `base.py` and
  `prod.py`. Used to let a local Flutter web build (`http://localhost:5000`) call
  production during a demo. `dev.py` lists `http://localhost:5000` directly
  (local only). No localhost origin is hardcoded for production.
**Why:** a "live from the database" demo needs admin edits to appear at once;
keeping religious content apart makes the opt-in rule structural, not a filter
someone must remember. Credentials aren't sent cross-origin
(`CORS_ALLOW_CREDENTIALS=False`, bearer tokens), so an extra localhost origin
exposes no cookies, but it should still be removed after the demo.
**Alternatives considered:** one content table with a `kind` field (every query
would need an opt-in filter, and audio fields would be empty on most rows);
hardcoding `http://localhost:5000` in `prod.py` (a development origin allowed in
production for good).

## 2026-10-10 - Phase 1 housekeeping: Supabase Data API off, HSTS, measured NUM_PROXIES, ruff only
**Decision:**
- **Supabase Data API is turned off** (done in the dashboard, 2026-10-10). Django
  connects to Postgres directly as the owner and never used it; with it on, any
  `public` table without RLS was readable with the project's anon key. One setting
  covers every future table, which per-table RLS would not. Supabase Storage is a
  separate service and is unaffected.
- **HSTS:** `SECURE_HSTS_SECONDS = 86400` (one day) in `prod.py`, raised to one year
  after a week without problems. No `includeSubDomains`: the host is a subdomain of
  `onrender.com`, which we don't control.
- **`NUM_PROXIES` is measured, not guessed.** DRF reads `X-Forwarded-For` from the
  right. Too low and every client shares one throttle bucket (today, with 0); too
  high and a client can forge its address and slip past the login limit. Requests
  pass through Cloudflare and Render's proxy, and neither documents how many entries
  it adds. A temporary admin-only `GET /api/v1/accounts/debug/client-ip/` shows the
  headers once on production. **Hard rule: that endpoint is removed in the very next
  PR**, whatever else that PR contains.
- **black and flake8 removed from `requirements/dev.txt`.** Pre-commit runs ruff
  (lint and format), so neither tool was ever run; dependabot PRs #21 and #30 are
  closed rather than merged.
**Alternatives considered:** RLS on every table through a migration (must be repeated
for every new table); guessing `NUM_PROXIES=1`; throttling on `CF-Connecting-IP`
(only safe if the origin can never be reached except through Cloudflare).

## 2026-10-10 - Every input field is validated by one set of rules, enforced on the models
**Decision:** (Rules and exact messages: @validation-rules.md.)
- **One rule set, three implementations.** `core/validators.py` is the authority;
  MindCare Web and MindCare App mirror it with the same messages. Rule types:
  person name, organisation name, free text, identifier, phone, email, HTTPS URL,
  date of birth, numbers, choices, password, file upload.
- **Enforced on the models, not only in serializers.** Field classes in
  `core/fields.py` normalise and validate (so Django admin forms are covered), and
  `core.models.ValidatedModelMixin.save()` runs the field rules on every save, so
  services and management commands are covered too. Relations, uniqueness and
  constraints stay with the database (no extra queries per save). Bulk operations
  and raw SQL bypass it and must not be used on user-entered fields.
- **Organisation names have their own, looser rule** (digits and `& , . ' - ( ) /`
  allowed): the strict person-name rule would reject real organisations such as
  "Rescue 1122" or "Pakistan Medical & Dental Council".
- **Existing rows are not rewritten.** The rules apply on create and update.
  `save(update_fields=[...])` validates only those fields, so an account whose name
  predates the rule can still log in; it must be fixed the next time the name is
  written (Django admin won't save the user until it is). The production check
  (2026-10-10) found 9 names that fail: the 8 demo accounts (their "(Demo)" suffix)
  plus one to fix by hand. `seed_demo` now uses plain names, keeps the demo marker in
  the bio and `@example.com` emails, and renames old demo accounts when re-run.
  `full_name` keeps its 255-character column; the 100-character limit applies to new
  values.
- **Free text:** HTML tags are rejected (a plain `<`/`>` is fine), and minimum
  lengths stop placeholder values: qualifications 10–1000, bio and NGO description
  30–2000 when given, quote text 10–500.
- **Pakistani local phone numbers** (`03…` mobiles and `0XX…` landlines) are
  accepted and stored as `+92…`.
- **Years of experience** is now 0–60 (was 0–70).
- **The AI form** gets explicit bounds mirroring the AI service's own hard limits,
  and `Age` is limited to the AI's supported 18–49, so those ages are refused with
  a clear field message before the AI is called.
- One seeded quote author ("British wartime poster, 1939") was corrected by a data
  migration, because it was our seed content, not user data.
**Alternatives considered:** Serializer-only validation (Django admin and management
commands would stay open, which is how a name with digits got in); Postgres CHECK
constraints (Unicode matching depends on the database locale, so local and Supabase
could behave differently); rewriting the invalid names with a data migration (would
silently change people's names).

## 2026-10-11 - Foundations: private object storage, a DB audit trail that fails closed, field encryption
**Decision:**
- **Storage:** uploads go to a **private Supabase Storage bucket** through its
  S3-compatible API, using `django-storages` + `boto3`, with **storage-only S3
  access keys** (not the `service_role` key, which reaches the whole database).
  `integrations/storage_client` is the only entry point: it validates, stores under
  `<folder>/<uuid>.<ext>`, and hands out **signed URLs valid for 5 minutes**. The
  database stores only keys. Development and tests use local disk. A production
  deploy without the bucket variables fails its system check (`mindcare.E002`), so
  uploads can never land on Render's temporary disk.
- **Upload checks** (`core/files.py`): type from magic bytes, never the extension or
  Content-Type; size limit per field; random stored names; images re-encoded with
  **Pillow**, which drops EXIF/GPS and anything appended to the file, with a pixel
  limit against decompression bombs.
- **Audit trail:** a new `apps/audit` app with an append-only `AccessLog` (actor id
  and role, action, resource type and id, patient user id, IP, time; no content and
  no names; ids are plain integers so rows outlive the people they mention). It can't
  be updated or deleted through the ORM or Django admin. `record_access()` must run
  **inside the transaction of the access it records**, so if the audit row can't be
  written the data isn't returned (**fail closed**). It covers health-data reads and
  writes, credential document downloads, and admin reveals of a private patient's
  identity (now written to the table as well as the log line). Auth and relationship
  events stay as structured log lines (2026-09-15).
- **Field encryption:** `core.encryption.EncryptedTextField` stores Fernet tokens
  (`cryptography`), key from `FIELD_ENCRYPTION_KEY`, with
  `FIELD_ENCRYPTION_PREVIOUS_KEYS` for rotation. Encrypted columns can't be searched
  (only `isnull` lookups work). A production deploy without a valid key fails its
  system check (`mindcare.E001`). Losing the key loses the data, so a copy lives in a
  password manager, never in the repo.
- **Static files:** `prod.py`'s `STATICFILES_STORAGE` line was removed. Django 5.1
  dropped that setting, so it had silently had no effect; static files keep the
  default storage they actually use today (WhiteNoise middleware still serves them).
**Alternatives considered:** Supabase's REST API with stdlib `urllib` (no packages,
but needs the `service_role` key on Render); logging-only audit (decisions.md
2026-09-15 rules it out for health data); fail-open auditing (data could be read
with no trace); relying only on Supabase disk encryption (doesn't protect against a
leaked database dump or an over-broad query).

## 2026-10-11 - The AI gateway forwards to `/patient-summary` on the same endpoint
**Decision:** `POST /api/v1/ai/anxiety-prediction/` now forwards to the AI service's
`POST /patient-summary` instead of `/predict`. Same URL, permissions (approved,
active psychologists only), throttle, and **no storage or logging**. It accepts two
optional keys, `Gender` (`Female` / `Male` / `Other`) and `Alcohol Consumption
(drinks/week)` (0–100), which the model never uses; they only fill the
recommendation wording. The response adds `caveat`, `estimated_severity_tier`,
`severity_tier_basis` and `recommendation_bundle`.
**Why the same endpoint (Q27 option A):** `/patient-summary`'s response is a strict
superset of `/predict`'s: the AI builds it from the `/predict` result
(`**prediction.model_dump()` in `MindCare AI/src/api/main.py`) plus the summary
fields, with the same validation and 422s. The Web's AI form merged in PR #28 keeps
working unchanged, and `web/ai-recommendations` already reads the new fields when
present, so the Web needs no change.
**Rules that stay:** psychologist-facing only. The tier is an estimate (about 78%
right with this model's predictions), and the bundle is the dataset's template text,
never clinically validated. The Web shows `caveat` first. Nothing here reaches a
patient: Phase 6's approval workflow (stored triple, separate training consent,
age gate) is still required before any recommendation can.
**Alternatives considered:** a new `/ai/patient-summary/` endpoint (option B, only if
the response weren't a superset; it is, so the Web would have changed for nothing).

## 2026-10-11 - 6.2: credential documents are uploaded with the registration request
**Decision (Q19, Q20, Q21):**
- A psychologist registers with **multipart/form-data**: a `data` part holding the
  same JSON body as before, plus `license_document` (required; optional since the
  REQUIRE_CREDENTIAL_DOCS entry below), `degree_document`
  (same) and up to 3 `other_documents`. PDF, JPG or PNG, 5 MB each, checked by
  content. Patients and NGOs keep sending JSON, and any file they send is refused.
- Every file is validated **before** anything is written. The files are stored in the
  registration transaction (`credentials/<profile id>/<uuid>.<ext>` in private
  storage); if registration fails at any point, the stored files are deleted. So
  there's no account without its documents, and no orphan files.
- `CredentialDocument` keeps kind, detected type, size and upload time, plus the
  storage key. The uploaded filename is not kept. The owner sees the list on
  `/psychologists/me/` without keys or URLs. Admins open files in 6.3 through
  audited, short-lived signed URLs; Django admin lists them read-only, with no link.
- **Required at the API boundary** (the register serializer), not in
  `register_user()`, the same as other required fields. So `seed_demo` and other
  tooling can still create psychologists. Psychologists approved before this change
  have no documents; they were approved on their text credentials.
- **Superseded the same day (see "Credential files optional until
  REQUIRE_CREDENTIAL_DOCS" below):** ~~Breaking for the Web's therapist signup:~~ a JSON psychologist registration now
  gets a 400 asking for the files. This backend PR must ship together with the Web's
  upload fields (merged back to back), so signup is never broken in production.
- Deleting a psychologist in Django admin removes the document rows (CASCADE), but
  not the files in the bucket; tidy-up of such test files is manual for now.
- **Availability (working hours), session booking and video links are deferred to
  Phase 2** with booking (Q21). The existing "accepting new patients" switch stays.
- **NGO documents are deferred to Phase 2** with 6.12 (Q20). There is no NGO signup
  screen yet.
**Alternatives considered:** a single-use upload token after registration (two
requests, plus a window where an account has no documents); letting pending accounts
log in to upload (reverses the 2026-09-26 decision).

## 2026-10-11 - Credential files optional until REQUIRE_CREDENTIAL_DOCS; NUM_PROXIES measured at 3
**Decision:**
- **Credential files don't break the live signup.** The frontend partner owns all
  Web and App work and has just shipped the current therapist signup, which sends
  JSON without files. So the license and degree files (6.2) are **optional** while
  `REQUIRE_CREDENTIAL_DOCS` is off (the default). A psychologist can register with
  JSON exactly as before, or with multipart plus any of the files; any file that is
  sent is still checked by content and stored the same way. Without files the account
  is created as before, and the admin review shows an empty `documents` list ("no
  documents uploaded"). Setting `REQUIRE_CREDENTIAL_DOCS=true` on Render, once the Web
  sends the files, makes the license and degree required again (400 with the same
  messages). This replaces the "required at registration" part of the 6.2 entry above.
- **`NUM_PROXIES = 3`.** Measured on production with the temporary probe (removed
  in #34): `X-Forwarded-For` arrives as `client, cloudflare, render-internal`. DRF
  takes the entry `NUM_PROXIES` from the right, so 3 picks the client. Set on Render
  2026-10-11. If Render or Cloudflare ever changes the chain, measure again: too low
  makes every user share one throttle bucket, too high lets a client forge its
  address.
**Alternatives considered:** keeping the files required and merging the backend
together with a Web upload step (rejected: the Web is the partner's, on her own
schedule, and live signup must keep working); a header-based client IP
(`CF-Connecting-IP`), rejected 2026-10-10.

## 2026-10-11 - 6.3 Admin panel: approvals, document review, monitoring, reports
**Decision (Q22, Q23; approvals option A agreed on 2026-10-07):**
- **Approvals** follow `MindCare Web/docs/admin-approvals-api-contract.md`:
  `GET /accounts/admin/pending/?role=psychologist|ngo`, `POST
  /accounts/admin/{id}/approve/`, `POST /accounts/admin/{id}/reject/` with an
  optional reason. **One shared service** (`review_pending_account`) is used by the
  API and by Django admin. It locks the row, refuses a non-pending account and a
  **deactivated pending account (400)**, ends relationships on rejection, and writes
  an audit log line. **No migration:** the reject reason lives only in that line.
  The pending list also carries `ngo_profile` for NGO rows, and the psychologist's
  `documents`.
- **Credential document review:** `GET /accounts/admin/documents/{id}/` returns a
  5-minute signed URL. Every call writes a `download` audit row first (fail closed).
  Django admin lists documents but has no file link, so all file access goes through
  the audited path.
- **Monitoring:** `GET /accounts/admin/overview/` (counts by role and status,
  pending approvals, relationships by status, open reports, weekly signups for 12
  weeks; numbers only). `GET /accounts/admin/users/` lists every non-admin account.
  A private patient shows only the pseudonym and no email, and **search never matches
  a patient's real name or email** (pseudonym only), so a search can't reveal an
  identity. Opening one account (`/admin/users/{id}/`) reveals a private patient's
  name and email through `get_patient_display_identity()`, which is audited. It never
  shows health data. Admins can **deactivate** (ends relationships) and
  **reactivate** (ended relationships stay ended) any non-admin account. Admin
  accounts stay with Django admin until Phase 2's super-admin workflow.
- **Reports and complaints** (`apps/moderation`): only people who are or were in care
  together can report each other. A patient sends `psychologist` (directory id) and
  needs an accepted or ended relationship with them; a psychologist sends
  `relationship`. There's a fixed reason list and an **optional description of 10–1000
  characters, encrypted at rest**, never logged, admin-only, with every write and
  admin read audited (fail closed). One open report per reporter per relationship;
  10 reports a day per user. Admins **dismiss** a report, or **uphold** it, which
  deactivates the reported account and closes every open report about them.
  Time-limited bans and community content reports belong to 6.8.
- **Storage switch moved to `base.py`:** the `SUPABASE_S3_*` variables turn on the
  bucket in any environment, so `seed_demo` run locally against production writes
  demo documents to the real bucket. Tests always use local disk. Production still
  refuses to start without the bucket.
**Alternatives considered:** time-limited suspensions now (rejected: the ban model is
designed with 6.8); unencrypted descriptions (rejected: people write about health and
harassment there); letting admins search patients by real name (rejected: it would
reveal private identities without an audited reveal).

## 2026-10-11 - 6.1: photos, one privacy switch, completion hint, encrypted mental health history
**Decision (Q13–Q18):**
- **Registration is unchanged** (Q13): name, email, password, 18+ declaration and
  device timezone. `GET /patients/me/` now returns `profile_completion.missing` (date
  of birth, gender, phone, city, language, photo, history), so the App can offer a
  skippable "complete your profile" step right after signup using the existing
  `PATCH /patients/me/`.
- **One privacy switch** (Q14): `is_profile_public` now covers the real name **and the
  photo**. `GET /patients/me/` returns a `privacy` object listing what the switch
  reveals (`full_name`, `photo`) and what is always private (date of birth, gender,
  phone, mental health history), so the App shows exactly what changes. No
  per-field switches: age, gender and city next to a pseudonym re-identify people.
- **Profile photos** for patients and psychologists (Q15, Q16):
  `PUT`/`DELETE /patients/me/photo/` and `/psychologists/me/photo/`. JPG, PNG or WEBP,
  5 MB, re-encoded (EXIF/GPS removed) and shrunk to 1024 px, stored privately, served
  through 5-minute signed URLs, with 20 uploads an hour per user. **Who sees a patient's
  photo:** the patient, their current psychologist and admins always; anyone else only
  if the profile is public (`can_see_patient_photo()`). It's never on a pending
  request. Psychologists' photos appear on directory cards.
- **Mental health history** (Q17, Q18): optional, `GET`/`PUT`/`DELETE
  /patients/me/history/`. Concerns come from the existing Specialization list, plus
  previous diagnosis (yes / no / prefer not to say), current medication (same), previous
  therapy (yes / no) and optional notes (10–1000 characters, free-text rule). **Every
  field is encrypted at rest**, including the concerns, which are stored as encrypted
  slugs rather than a relation, so which conditions a patient has is never readable in
  plain form. Readers: the patient, and **only their current assigned psychologist**
  (`GET /relationships/patients/{id}/history/`, approved and active). Never on a
  pending request, never for admins, and access ends when care ends. **Every
  psychologist read and every write is audited, fail closed.** The patient's own reads
  aren't audited: reading your own record isn't a privacy event, and auditing every
  App screen load would bury the reads that matter. `PUT` replaces the whole history;
  `DELETE` removes it.
- Psychologists who aren't approved yet may set their photo, like the other `/me/`
  endpoints.
**Alternatives considered:** per-field visibility switches (re-identification risk);
storing concerns as a relation (fast to query, but readable in plain form);
auditing the patient's own reads (noise without a privacy benefit).


## 2026-10-11 - 6.10: duas and surahs in their own tables, behind a deletable opt-in
**Decision (Q24–Q26):**
- **`Dua` and `Surah` are separate tables** from `Quote` (2026-10-08). Each has
  Arabic text, an optional transliteration, a translation, a source reference (duas) or
  number, names and ayah count (surahs), and an optional recitation (`audio_key`) in
  private storage served through 5-minute signed URLs. **Hadith is out of scope**
  (Q26: the official module list names only duas and surahs).
- **Seeded text is fetched, not typed** (Q25): 10 Quranic duas and 5 short surahs (Al-Fatiha,
  Al-Kawthar, Al-Ikhlas, Al-Falaq, An-Nas) come from the alquran.cloud API into
  `apps/motivation/data/religious_content.json`. The Arabic is the **Tanzil Quran Text
  (Simple), CC BY 3.0, copied verbatim with attribution**; the English is **Pickthall
  (1930), public domain**. As the API returns it, verse 1 of each surah except
  Al-Fatiha starts with the Bismillah. Transliteration is left empty for admins to add.
  **No audio is seeded:** admins upload recitations they hold the rights to in Django
  admin (MP3, M4A or OGG, 15 MB, checked by content). **Someone knowledgeable must check
  the text before launch.**
- **The opt-in** (`ReligiousContentPreference`, patients only, Q24) is special-category
  data under GDPR Art. 9. It's minimal: the row exists only while the patient is opted in,
  and **opting out deletes it**. It's never logged, never in profile serializers, and
  **deliberately not registered in Django admin**: admins have no need to see who is
  religious. `GET`/`PUT /motivation/religious/preference/`.
- **Access:** `/motivation/duas/`, `/duas/{id}/`, `/surahs/`, `/surahs/{number}/` for
  patients who opted in only (403 with a message explaining how to turn it on
  otherwise). Psychologists and admins get 403; admins manage the content in Django
  admin. The quotes endpoints can't return this content, because it's a different table.
- Demo: the fictional demo patient 1 is opted in.
**Alternatives considered:** a `kind` field on `Quote` (rejected 2026-10-08); an
external Quran API called at runtime (an outside dependency, and unclear audio
licensing); keeping a `false` row on opt-out (stores belief data that isn't needed);
showing the opt-in in Django admin (no purpose that needs it).


## 2026-10-15 - Phase 2 module 0: super-admin workflow and admin-panel-2
**Decision (Phase 2 answers: Q1 as specified, Q2–Q5 defaults):**
- **Admin accounts are created by a super-admin** (`POST
  /accounts/admin/admins/`) with a **one-time temporary password** returned once in
  the response and never stored or logged in plain text. The account carries
  `must_change_password=True`; while it is set, **every admin endpoint answers 403
  `password_change_required`**, and login returns `must_change_password` so the Web
  sends them to the change-password screen. `POST /accounts/password/change/` works
  for every role: current password, Django's password rules for the new one, then
  **every refresh token is revoked** and a new pair is returned for this device.
  Access tokens already issued stay valid until they expire (15 minutes).
- **Roles:** ordinary admins do everything in 6.3 and admin-panel-2. **Only
  super-admins create, promote, demote, deactivate or reactivate admins.** Ordinary
  admins are staff (not superuser) in the **"MindCare admins" group**: in Django
  admin they can edit quotes, duas, surahs and reference data, and only view users.
  Promotion makes the account a Django superuser too.
- **Invariants:** at least one active super-admin always exists. `demote_self()`
  locks every active super-admin row first, so two super-admins stepping down at
  the same moment can't both succeed. A super-admin can demote only themselves, must
  be demoted before being deactivated, and nobody deactivates their own account.
  Deactivating any account (admin or not) now also revokes its refresh tokens.
- ~~**Known gap:** an admin on a temporary password can still sign in to Django
  admin (`/admin/`), which doesn't know the flag.~~ **Closed 2026-10-19** (module
  1): MindCare's admin site refuses that login and any existing session.
- **admin-panel-2:** city verification API (list, verify, **merge** an unverified
  city into another in the same country, moving every profile and NGO service area
  and dropping duplicate areas, **reject** = delete an unused unverified city);
  content CRUD for quotes, duas and surahs with recitation upload (the same
  content check as Django admin); an admin psychologist directory with **counts
  only** (current patients, open requests), never which patients; `submitted_at`
  ("waiting since") on pending approvals, which, like open reports and unverified
  cities, are listed **oldest first**; and the Overview's
  `recent_account_actions` (deactivated or rejected in the last 30 days, private
  patients by pseudonym). NGO counts were already on the Overview.
- **New timestamps:** `User.reviewed_at` and `User.deactivated_at` (cleared on
  reactivation). Older rows are backfilled from `updated_at` as a best guess.
  `submitted_at` is the account's `created_at`; if a later re-review flow sends an
  account back to pending, it needs its own timestamp.
- **No demo admin accounts** in `seed_demo`: a known demo password on an admin
  would be a way into production.
**Alternatives considered:** admins choosing their own password via an emailed
invite (needs the email layer, which is module 1); letting any admin manage
admins (one compromised account could lock out the rest); hard-deleting used
cities (profiles PROTECT their city, and the data would be lost).


## 2026-10-19 - Phase 2 module 1: email over the provider's HTTPS API, password reset by code
**Decision (module 1 answers Q1–Q10):**
- **Email goes through each provider's HTTPS API with stdlib `urllib`**
  (`integrations/email_client`), no new package. Render's free plan blocks outbound
  SMTP (25/465/587), and the alternate ports are too fragile to rely on.
  `EMAIL_PROVIDER` is `brevo`, `resend`, `console` or `disabled`, with
  `EMAIL_PROVIDER_API_KEY` and `DEFAULT_FROM_EMAIL` from the environment, so moving
  from Brevo to Resend is a settings change only. `console` hands mail to Django's
  default mailer (`MAILERS`, which Django 6.1 introduced in place of
  `EMAIL_BACKEND`): the console in development, the in-memory outbox in tests.
  Production defaults to `disabled` (warning `mindcare.W001`); `console` there fails
  the deploy (`mindcare.E003`) because it would print codes into the logs, and a
  provider without its key fails it too (`mindcare.E004`).
- **Delivery** (`apps.notifications.services.send_email_after_commit`): after the
  caller's transaction commits (a rolled-back action emails nobody), on a
  background thread (a slow provider never delays the response, and response time
  can't reveal whether an account exists). Failures are caught and logged as
  `{"event": "email_failed", "template", "reason"}`: template name and a status
  code or exception type only, **never the address, the code or the body**, and
  never raised into the request. No retries: a lost reset email is re-requested.
- **Password reset:** a **6-digit code** by email, **valid 15 minutes, dead after 5
  wrong tries, stored hashed** (Django's password hasher), one use. `POST
  /accounts/password/reset/` always answers the same 200. Any active account in
  any role can reset, pending ones included; deactivated, rejected and unknown
  emails get the same answer and no email. Limits: 5 requests an hour per IP, 3
  codes an hour per account, and a new code supersedes the previous one. Code rows
  are deleted after a day. `POST /accounts/password/reset/confirm/` answers one
  generic message for every bad-code case. A right code with a weak password is
  not used up. On success: new password, `must_change_password` cleared, every
  refresh token revoked, and a "your password was changed" email (also sent after
  `/password/change/`).
- **Other emails in this module:** approval and rejection emails for psychologists
  and NGOs (the rejection carries the fixed reason label and `SUPPORT_EMAIL`).
  Email verification at signup is not part of it: it would change login for both
  frontends, so it needs its own module.
- **Django admin** now refuses an account on a temporary password (custom
  `MindCareAdminSite`, installed through `config.apps.MindCareAdminConfig`),
  closing module 0's known gap.
- **Module 0 temporary passwords stay as shipped** (Q9).
- **Sender (Q10):** for the demo the sender is a verified single address on
  Brevo's free plan, with no domain authentication, so some mail may land in spam.
  **Pre-release item:** authenticate a domain we own (SPF, DKIM, DMARC) before
  real users rely on these emails.
**Alternatives considered:** Django's SMTP backend on ports 2525/2587 (one firewall
change from silent failure); `django-anymail` (a new package for two HTTP calls);
sending during the request (slower, and timing would reveal which emails have
accounts); a Celery task (needs a paid worker on Render); a reset link instead of a
code (needs deep links in the App and a Web page; the code works the same in both).


## 2026-10-28 - AI gateway wording: "social anxiety"; speed mode for the rest of Phase 2
**Decision:**
- **The gateway was already correct on `main`.** `POST /api/v1/ai/anxiety-prediction/`
  forwards to `/patient-summary` (2026-10-11) and documents `caveat`,
  `estimated_severity_tier`, `severity_tier_basis` and `recommendation_bundle`, with
  optional `Gender` and `Alcohol Consumption (drinks/week)`. The AI partner's report
  came from the client constant's old name, `PREDICT_PATH`; it is now
  `PATIENT_SUMMARY_PATH`. No behaviour change.
- **User-facing wording says "social anxiety"**: the model predicts **self-rated
  social anxiety** (Low / Medium / High), not anxiety in general and not a diagnosis.
  OpenAPI summary, view docstring, module reference and handoff use it. The URL and
  the AI's own request keys stay unchanged.
- **Speed mode for the rest of Phase 2** (modules 2–5, replaces "tests first"): build
  the module, then one compact test file per module (happy path per endpoint,
  permission checks, safety rules); affected app's tests plus the full suite once
  before pushing. Validation on every field, the audit trail and encryption stay
  mandatory. Short handoff docs.
- **Working agreement:** one phase per session, partner fixes as small PRs, and a
  `docs/status/phase-<N>-summary.md` at the end of each phase (CLAUDE.md).


## 2026-10-28 - Phase 2 module 2: SOS (6.12)
**Decision (module 2 answers Q11-Q20):**
- **Manual button only** (Q11). Wearable and chatbot triggers wait for 6.5 and 6.7;
  no thresholds are invented.
- **SOS never blocks the patient.** `POST /emergency/sos/` has no throttle and always
  answers 201 with the fixed message "If you are in immediate danger, call your local
  emergency number now." plus whatever resources load. If recording the alert fails,
  `alert` is null and the failure is logged by exception type only. Malformed
  coordinates are dropped, not refused.
- **Helplines and hospitals are entered by admins in Django admin; nothing is seeded**
  in code, migrations or `seed_demo` (Q12, Q13). A helpline has a country, or none
  ("works from any country"); the patient sees their profile country's helplines plus
  the any-country ones. Hospitals are listed per city (the profile city). Numbers use a
  new **service number** rule, because short codes like 1122 fail E.164.
- **Location (Q14):** optional device coordinates, rounded to 3 decimals, stored
  encrypted for admin follow-up, and cleared after 90 days (`purge_sos_locations`, and
  on every new SOS). They are not used to pick hospitals: that would need geocoding (a
  new service or package). Helplines, hospitals and NGOs follow the profile city, then
  the profile country.
- **Emergency contacts (Q15):** up to 3, every field encrypted, the patient confirms
  each one agreed. **Email is required and phone optional**, since email is the only
  channel we send on (no SMS). Writes are audited; reads by the patient are not (same
  as the mental health history).
- **Notifications (Q16, Q20):** contacts and the current psychologist are emailed, at
  most once per 30 minutes per patient; later presses are still recorded. Contacts get
  the patient's real name (the patient chose them); the psychologist's email names the
  patient **by pseudonym only** and sends them to the app. Delivery is fire-and-forget:
  the alert records what was queued, and a failed send shows up only as an
  `email_failed` log line with the template name. No "any available psychologist" pool.
- **Psychologists** get `GET /emergency/psychologist/alerts/`: their current patients'
  alerts from the last 30 days, every row audited. Access ends when care ends.
- **NGOs shown to patients (Q17):** approved, active NGOs whose service area covers the
  profile city or the whole country: name, official phone, website, service area. The
  official email stays admin-only.
- **Admins (Q18):** list with pseudonyms (open oldest first); opening an alert is
  audited and reveals the patient (audited), their email and phone, and the
  coordinates. Statuses open / cancelled → followed up → closed with a fixed outcome.
  SOS events and contacts are not registered in Django admin, so the audited API is the
  only way in. Ordinary admins may manage helplines and hospitals.
- **Cancel (Q19):** within 5 minutes; contacts who were alerted get a "safe" email; the
  alert stays on record and admins can still follow it up.
**Alternatives considered:** seeding well-known numbers (rejected: only verified
numbers may be shown); geocoding device coordinates to pick hospitals (new dependency);
SMS to contacts (paid provider and package); alerting every accepting psychologist
(tells strangers about a crisis).


## 2026-10-28 - Phase 2 module 3: mood check-ins
**Decision (module 3 answers Q21-Q26):**
- **Lives in `apps/journals`** (`MoodCheckIn`), the app for patient-authored entries,
  under `/api/v1/journals/check-ins/`.
- **Shape (Q21):** mood 1-5 (Very low ... Great), up to 5 feelings from a fixed list of
  12, and an optional note of 10-500 characters, **encrypted** and private to the
  patient. Mood and feelings stay readable so insights can be calculated in the
  database; they hold no free text.
- **One per local day (Q22):** the patient's timezone, or Asia/Karachi if none. A
  database constraint enforces it. Editable only on that day; the streak is consecutive
  local days ending today, or yesterday if today's isn't in yet.
- **Psychologist (Q23):** the CURRENT assigned psychologist sees mood and feelings with
  insights, never the note; every read is audited (fail closed). Access ends with care.
- **Insights (Q24):** 7/30/90-day average, distribution, top 3 feelings, streak.
  Calculated, not AI.
- **Low mood (Q25):** no automatic action and no threshold; the App links to the
  helplines on the check-in screen.
- **Delete (Q26):** hard delete, audited. Every write is audited; the patient's own
  reads aren't (same as the mental health history).
- **`django.contrib.postgres` added to `INSTALLED_APPS`** (part of Django, no new
  package): Django requires it for `ArrayField`, and module 4 needs it for the
  exclusion constraint.
**Alternatives considered:** encrypting the mood too (insights would need every row
decrypted in Python, and the score isn't free text); several check-ins a day (noisy
trends, no clear streak); showing notes to the psychologist (the journal belongs to
the patient, project-vision section 11).


## 2026-10-28 - Phase 2 module 4: booking and fees
**Decision (module 4 answers Q27-Q34):**
- **Per-session fee set by the psychologist (Q27 A)**, which replaces the 2026-10-06
  subscription forward-note (marked superseded there). **PKR only (Q28 B)**, 100 to
  100,000, shown in the psychologist directory (`session_fee_pkr`). The fee is copied
  onto each session when it is booked, so later changes don't touch existing
  bookings. **Payments stay in 6.11 (Phase 3)**: nothing is charged now.
- **Length and hours (Q29):** 30, 50 or 60 minutes, always followed by a 10-minute
  gap. Weekly working windows are wall-clock times in the psychologist's profile
  timezone, on the quarter hour, at most 3 a day, no overlaps, each long enough for
  one session; plus single days off (not in the past, up to a year ahead, refused on a
  day that still has sessions). Slots start at a window's start and step by length +
  gap. Editing hours or length never moves existing sessions.
- **Who books (Q30 A):** only a patient with an accepted relationship, only with that
  psychologist (`get_active_relationship()`, so a paused psychologist can't be booked).
  Picking a slot creates a **request**; the psychologist **confirms** it or **proposes
  another free slot**, which the patient accepts (or cancels). A request or proposal
  that isn't answered **expires when its slot starts** (evaluated on read, persisted on
  the next write, like relationship expiry).
- **Rules (Q31 A):** at least 12 h notice, at most 30 days ahead, at most 2 upcoming
  sessions per patient (the patient row is locked while booking, so two parallel
  bookings can't both pass). Cancelling is free up to 24 h before a confirmed session;
  later the patient's cancellation is recorded as `is_late_cancellation` for 6.11. A
  psychologist's cancellation is never "late".
- **Video link (Q32 A):** the psychologist's personal Zoom or Meet link (https only,
  `zoom.us` or `meet.google.com` and their subdomains). Required before confirming or
  proposing; the patient sees it **only on confirmed sessions**; no email carries it.
  Stored in plain text: it's the psychologist's own contact detail, not patient data.
- **No double booking (Q33 A):** a Postgres exclusion constraint (`btree_gist`, enabled
  by `BtreeGistExtension` in the migration) refuses two requested / proposed /
  confirmed sessions of one psychologist whose `[start, end + gap)` ranges overlap. The
  slot check before it gives the clear message; the constraint settles races. Manual
  Supabase step in `docs/deployment.md`.
- **After the session (Q34 A):** the psychologist marks a confirmed session
  `completed` or `no_show` once it has ended. No reminders yet. Emails for a new
  request, confirmation, proposal, accepted proposal and cancellation go through the
  module 1 email layer after commit. **The psychologist's emails never name the
  patient**; the patient's name the psychologist.
- **Care ending** cancels the relationship's future sessions (`cancelled_by=system`, no
  email: the relationship ending is the news) inside `end_relationship()`.
- **Audit:** every session write (book, confirm, propose, accept, cancel, outcome,
  system cancel) writes an `appointment` audit row in its transaction (fail closed).
  Schedule reads aren't audited: they show times and the display name the viewer may
  already see, no health data. There's no free text on sessions, so nothing to encrypt.
- Sessions `PROTECT` their relationship and profiles (6.11's records); `seed_demo
  --remove` and the SQL in `docs/deployment.md` delete them first.
**Alternatives considered:** a subscription (the 2026-10-06 note; replaced by Q27);
instant booking without confirmation (the psychologist can't vet a time); generated
Zoom meetings through the Zoom API (an OAuth app per psychologist, out of scope); an
application-level overlap check only (two requests at the same moment would both pass).


## 2026-11-18 - Phase 2 module 5: therapy notes (6.4)
**Decision (module 5 answers Q35-Q39):**
- **Shape (Q35 A):** three optional sections (observations, interventions, plan, each
  10-5000 characters, free-text rule), an optional link to one of the pair's
  confirmed / completed / no-show sessions (at most one note per session), a
  progress rating 1-10 and a risk level low / medium / high (Q37). At least one
  section or rating is needed. **Encrypted at rest:** the sections, the risk level,
  every stored version, the addenda and the patient summary. The progress rating
  stays a plain number so it can be charted, like the mood score (2026-10-28).
- **Who (amends the 2026-10-06 forward-note):** notes still belong to the
  patient-psychologist **pair**, across every relationship row, so a returning
  patient continues the same notes. But **only the currently assigned psychologist**
  (accepted relationship, approved and active) can read or write them. The
  forward-note's "keeps read access to their own notes after care ends" is
  **replaced**: access ends when care ends and comes back if the same pair starts
  care again. Patients never see notes (Q38). **Admins never see notes** (Q39): no
  admin endpoint, and the models aren't registered in Django admin.
- **Lock (Q36 A):** editable for 24 hours after it was written, then locked. Every
  save, including the first, stores a full encrypted version; later changes are
  **addenda** (10-5000 characters, immutable). Addenda are allowed at any time.
- **No deletion (Q39 A):** there is no delete endpoint. Notes `PROTECT` the patient,
  psychologist, relationship and session, so an account with notes can't be deleted
  by accident; erasure **anonymises, never deletes** (2026-10-06). Only the test-data
  SQL in `docs/deployment.md` and `seed_demo --remove` delete them, for test accounts.
- **What the patient sees (Q38 A):** `GET /clinical-notes/me/progress/` returns
  completed and upcoming session counts, the latest summary a psychologist wrote
  **for them** (one per pair, replaced with `PUT`), and their mood insights (#81).
- **Audit:** every psychologist read (list, detail, versions, progress, summary)
  and every write writes a `therapy_note` / `progress_summary` row in the same
  transaction (fail closed). The patient's own progress read isn't audited (same rule
  as mood and history).
- **Progress over time (Q37):** `GET .../progress/` lists the rated notes oldest
  first for a chart. Ratings are the psychologist's judgement, not calculated.
**Alternatives considered:** one free-text note (no structure for 6.14's reports);
editing forever with versions (a note could be rewritten after the fact, weakening it
as a record); letting the former psychologist keep reading their notes (the user's
Q-answer: current psychologist only); showing the patient their notes (the notes are
the psychologist's working record; the summary is written for the patient).


## 2026-11-18 - In-app notifications: fixed templates, no sensitive text, 90-day retention
**Decision:** (No official module of its own: cross-cutting, supporting 6.2, 6.3, 6.4
and 6.12. Handoff: `docs/handoff/notifications.md`.)
- **`Notification` in `apps/notifications`:** recipient, a fixed `type`, title and body,
  `target_type` + `target_id` for deep links, `is_read` / `read_at`, `created_at`.
- **Title and body come only from fixed templates** (`apps/notifications/templates.py`).
  The only value filled in is a session time in the recipient's timezone. **Never**
  names (patient or psychologist), note or summary text, mood, SOS location, contact
  details or diagnosis; a test checks the templates. Because nothing sensitive is in
  them, **the rows are not encrypted**, and a psychologist's notification never names
  the patient (the same rule as the booking emails).
- **Triggers** (after the action's transaction commits, synchronously, `robust` so a
  failure never breaks the action, an SOS above all): booking (request, confirm,
  propose, proposal accepted, cancel; a psychologist cancelling a request or proposal
  is `session_declined`; completed / no-show); relationships (request, accept,
  decline, ended by the psychologist or the system; not when the patient ends it);
  SOS (new alert and cancel → the current psychologist, only when the alert emailed
  them, i.e. outside the 30-minute cooldown; → every active admin on every alert);
  psychologist / NGO registration (→ admins), approval or rejection (→ applicant);
  password changed or reset (→ user); progress summary written or updated (→ patient).
- **Access:** any role, own notifications only (anyone else's id is a 404). Only
  deletes are audited (`notification`, fail closed); reads aren't, since the rows hold
  nothing sensitive. Throttle `notifications`, 120/min per user.
- **Retention:** rows older than 90 days are deleted on every new notification and by
  `manage.py purge_notifications` (the SOS-coordinates pattern).
- **Not included:** push (FCM), new emails (the existing ones are unchanged) and
  reminders (no scheduler until Celery beat). Clients poll `unread-count/` every 60 s.
**Alternatives considered:** storing rendered text with names (a privacy leak in a
table nobody audits); encrypting title and body (no benefit once they hold nothing
sensitive); Celery for creation (needs a paid worker on Render); notifying the
psychologist on every SOS press (the 30-minute cooldown already governs alerts to them).


## 2026-11-19 - Secure messaging: one encrypted conversation per pair, participants only
**Decision:** (No official module of its own: supports 6.4 and the care relationship.
Handoff: `docs/handoff/messaging.md`.)
- **New `apps/messaging`.** One `Conversation` per patient-psychologist **pair**
  (unique), like therapy notes, so a returning patient continues the same thread.
  It is created in `accept_request()`; migration 0002 backfills pairs already in
  accepted care. Profiles are `PROTECT`ed (communication records; erasure
  anonymises, 2026-10-06).
- **Access:** the patient always reads their conversations; they can **send only
  while that psychologist is their current one** (else 403, read-only). The
  psychologist can open a conversation **only while they are the current,
  approved and active psychologist**; a former or paused one gets 404, the same
  as admins and everyone else. **Admins never see messages** (no endpoint, not
  in Django admin).
- **Messages:** text only, 1-2000 characters under a new **message rule**
  (validation-rules.md): looser than free text (one letter or digit is enough,
  so "ok" works), still no HTML. **Encrypted at rest.** No edit. The sender may
  delete within 5 minutes: `deleted_at` is set and the **text is wiped**, since
  nobody, admins included, could ever read a deleted message.
- **Audit:** sends and deletes write a `message` row (ids only, fail closed).
  **Reads aren't audited:** both participants are the intended readers, and a
  10-second poll would bury the trail. The body is never logged, audited, put in
  an error or a notification.
- **Notifications:** `new_message`, "You have a new message.", target the
  conversation; never the text or sender.
- **Safety:** a fixed `safety_notice` on the conversation detail points to SOS. No
  keyword scanning or automation (thresholds must not be invented, project-vision §27).
- **Throttles:** sending 30 per 10 minutes per user (`messages: 30/10m`; a small
  throttle subclass reads the multiplier, which DRF doesn't), reads 240/min.
  Polling only (open conversation 10 s, unread count 60 s); no websockets.
**Alternatives considered:** one conversation per relationship row (a returning
patient would lose the history); keeping deleted text for moderation (nobody may read
it, so it would be stored for no purpose); auditing every read (noise from polling);
the free-text rule (would refuse short replies such as "ok").


## 2026-11-19 - Care plan: psychologist-written goals and tasks the patient tracks
**Decision (care plan answers Q1-Q18; handoff: `docs/handoff/care-plan-journal.md`):**
- **Lives in `apps/recommendations` (Q1 A)** under `/api/v1/recommendations/`: it is the
  "approved content reaches the patient" path, so Phase 6's AI drafts can later feed the
  same plan **only after psychologist approval**. **No AI content in this module (Q2 A):**
  every goal and task is typed by the psychologist; the stored triple, training consent
  and age gate (2026-09-27) stay Phase 6 requirements.
- **Shape (Q3 A, Q4 A):** one plan per patient-psychologist **pair** (unique, like notes
  and messages), created with its first goal; plan → goals → tasks. Goal: title (3-120),
  optional description (10-1000), category (`exercise`, `sleep`, `diet`, `mindfulness`,
  `social`, `therapy_homework`, `other`), optional target date (today to +1 year), status
  `active` / `achieved` / `dropped` (Q5 A). Task: title, optional instructions,
  `once` / `daily` / `weekly` with 1-7 times a week, optional start and end dates (today
  to +1 year, end ≥ start), status `active` / `archived` (Q6 A). Dates are the
  patient's local days; ranges are checked only when a date changes, so old dates don't
  block later edits.
- **Limits (Q7 A):** 10 active goals, 10 active tasks per goal, 30 active tasks per plan
  (also checked when a goal or task is made active again).
- **Encryption (Q8 A):** titles, descriptions, instructions, completion notes and every
  version snapshot are encrypted; status, category, frequency, dates and difficulty stay
  plain so adherence is calculated in the database (the mood / progress-rating split).
- **Tracking (Q9 A, Q10 A):** the patient marks a task done for **today or yesterday**
  (their timezone), one completion per task per day (database constraint), a one-off task
  once; optional encrypted note (10-500) and difficulty 1-5. Undo only on the day it
  was logged. Completions are logged only while the task and goal are active and inside
  the task's dates.
- **Completion notes (Q11 A):** written for the plan, so the **current** psychologist
  reads them, audited.
- **Adherence (Q12 A):** calculated, not AI, over 7/30/90 days, per task, goal and plan,
  for both sides. A task's schedule runs from its start date (or the day it was added,
  if later) to its end date (or today); daily = one per day, weekly N = N per 7 days;
  extra completions don't count twice. One-off and archived tasks are left out of the
  percentages (one-off tasks show `is_done`); achieved and dropped goals are left out of
  the plan total. **Completions don't count toward 6.13 streaks yet** (6.13 owns points).
- **Editing (Q13 A, Q14 A):** the psychologist edits freely; every change bumps the plan
  version and stores a full encrypted snapshot. Completed history is never changed and
  nothing is hard-deleted (drop goals, archive tasks). Plans `PROTECT` both profiles
  (erasure anonymises, 2026-10-06).
- **Access (Q15-Q17 A):** only the CURRENT assigned psychologist (approved and active,
  by relationship id; anyone else 404, paused 403 through the permission class). When
  care ends the plan **freezes**: the patient keeps read-only access (403 on logging),
  the former psychologist loses access, and it resumes if the same pair starts care
  again. A paused psychologist's patient can read but not log. **Admins never see
  plans** (no endpoint, not in Django admin).
- **Audit:** every psychologist read (plan, completions, versions) and every write
  (goal, task, completion, undo) writes a `care_plan` / `care_plan_completion` row in
  the same transaction (fail closed). The patient's own reads aren't audited.
- **Notifications (Q18 A):** the patient gets `care_plan_updated` ("Your psychologist
  updated your care plan.") on every psychologist change; never what changed. Nothing
  to the psychologist on completions; no reminders until Celery beat; no email.
- **Throttles:** psychologist writes 120/hour, patient logging 60/hour.
**Alternatives considered:** a new `care_plans` app (would split the approved-content
path from Phase 6); a flat task list (no grouping by goal for 6.14 reports); private
completion notes (the psychologist needs the patient's feedback on the plan); hard
delete (would rewrite adherence history).


## 2026-11-19 - Patient journal: strictly private, encrypted, no scanning
**Decision (journal answers Q19-Q24):**
- **`JournalEntry` in `apps/journals` (Q19 A)**, separate from the 500-character check-in
  note: optional title (3-120), body (10-10,000), up to 5 feeling tags from the check-in
  list, optional link to the mood check-in of the same local day. Several entries a day,
  at most 20.
- **Strictly private (Q20 A):** no psychologist path, no sharing, never admins (no
  endpoint, not in Django admin) — project-vision §11, "the journal belongs to the
  patient". Sharing chosen entries was considered and declined.
- **Encryption and audit (Q21 A):** title, body and tags encrypted (tags as a
  comma-separated encrypted value, like the history concerns). Writes and deletes are
  audited (`journal_entry`, ids only, fail closed); the patient's own reads aren't.
- **Edit and delete (Q22 A):** editable at any time with no version history; hard delete
  by the patient.
- **List (Q23 A):** paginated, newest first, filter by local date range in the database
  and by tag after decryption (bounded by one patient's entries). No text search:
  encrypted columns can't be searched.
- **Safety (Q24 A):** 60 writes an hour per user; the list returns a fixed
  `safety_notice` pointing to SOS and the local emergency number. **No keyword scanning
  or alerts** (thresholds must not be invented, project-vision §27; and nobody else may
  read the journal).
**Alternatives considered:** extending the check-in note (one a day, 500 characters);
sharing entries with the current psychologist (Q20 B: new behaviour, declined); version
history (unnecessary for a private journal); risk-word flagging (conflicts with §27 and
the privacy promise).


## 2026-11-23 - 6.14 reports: on demand for the current psychologist, calculated, never stored
**Decision (reports answers Q1-Q24, all option A; handoff: `docs/handoff/reports.md`):**
- **Who (Q1-Q3):** only the CURRENT assigned psychologist (approved and active), by
  the relationship id the care plan and notes use, `GET
  /api/v1/reports/psychologist/patients/{id}/report/`. Anyone else 404; paused 403
  (permission class); patients and admins never. Throttle `patient_reports`, 30/hour.
- **Periods (Q4-Q7):** `week` (Monday-Sunday) or `month`, picked by any day in it
  (default the current one, marked `is_partial`), or `custom` up to 183 days, in the
  **patient's** local days (Asia/Karachi fallback). Never past today, and **never
  before this pair's care first started** (the earliest accepted row of the pair), so
  the report never widens mood access beyond the time in care. On demand only: no
  scheduler, no weekly job.
- **Sections (Q8-Q16):** sessions (outcomes, cancellations by who and how late,
  expired, attendance = completed ÷ (completed + no-show), minutes, next confirmed;
  no fees); therapy notes (count, progress ratings, risk levels; **never note text,
  addenda or the summary**); mood (counts, average, distribution, top 3 feelings,
  longest streak; **never the check-in note**); care plan (adherence per plan, goal and
  task, completions, difficulty, goals achieved / dropped, the psychologist's own
  titles; completion notes **counted, never returned**); SOS (count, dates, status;
  never location or contacts); `sensors: {"available": false}` until 6.5. **The
  journal is never read, not even counted.** No notifications or messages.
- **Past adherence (Q12):** `CarePlanTask.archived_at` and `CarePlanGoal.closed_at`
  are set from now on (cleared when made active again); an archived task counts until
  the day before it was archived, a closed goal's tasks until the day before it
  closed. Items archived or closed before this change have no date, are left out, and
  the report says how many (`legacy_items_excluded`). The care-plan adherence
  calculation now takes a window end (`expected_and_done()`), shared by both. In a
  report **today counts only once the task is done**, so a partial period doesn't read
  as missed (the live care-plan view is unchanged).
- **Comparison and indicators (Q17, Q18):** attendance, average mood, adherence and
  average progress rating against the previous period of the same kind (clipped to
  the care start the same way); indicators are factual statements ("Risk level went
  from medium to low.", "1 no-show."). **No clinical threshold:** any non-zero change
  is reported and the psychologist judges it (project-vision §27).
- **Output (Q19-Q21):** JSON only; series `[{"date", "value"}]` with `null` for
  empty buckets, daily up to 31 days, else weekly (labelled by the week's Monday). No
  PDF package: the Web prints with the browser. **Never stored**, so there is no extra
  copy of health data to encrypt or delete.
- **Audit (Q22):** one `patient_report` row per report (psychologist, patient user id,
  relationship id), fail closed, in the same transaction. No notification (Q23).
- **Demo (Q24):** `seed_demo` gives the demo pair about 90 days of history (care
  backdated 95 days, check-ins, rated notes, past sessions with each outcome, an older
  goal with an archived task, one closed SOS), each part added once.
- **No new tests in this module** (the user's instruction for this PR, 2026-11-23),
  a deliberate exception to the "service-layer test" rule in CLAUDE.md; verified by
  hand on the local database instead (see the PR).
**Alternatives considered:** stored snapshots (Q20 B: another copy of health data);
server-side PDF (Q21 B: a new package); rebuilding past statuses from plan versions
(Q12 B: complex); rolling 7/30/90-day windows only (Q4 B: no calendar weeks or
months); reaching back before care started (Q6 B: widens mood access).


## 2026-11-23 - 6.9 wellness library: admin-managed content, linked to care-plan tasks; seed content is a placeholder
**Decision (6.9 answers Q1-Q27, all option A except Q25: B; handoff:
`docs/handoff/wellness.md`):**
- **New `apps/wellness`** at `/api/v1/wellness/` (Q1), one `WellnessItem` table with
  `kind` = `article` / `practice` / `routine` (Q2, Q3) and one category from a fixed
  list: `nutrition`, `exercise`, `yoga`, `stress_reduction`, `mindfulness`,
  `relaxation`, `sleep` (Q4). No free tags: `difficulty` (`gentle` / `moderate` /
  `demanding`) and `duration_minutes` (1-180) are the filters (Q5).
- **Fields (Q6, Q7):** title 3-120, summary 10-300, body 30-20,000 plain text
  (required for articles), up to 20 single-line steps of 3-500 (at least one for
  practices and routines), safety note 10-500, source 3-200, sort order. Plain text
  only, no Markdown.
- **Breathing pattern (small decision, from Q26):** the App's mock breathing player
  needs seconds per phase, so a practice may carry `breath_in_seconds` (1-20),
  `breath_hold_seconds` (0-20), `breath_out_seconds` (1-20) and
  `breath_hold_after_out_seconds` (0-20): all four or none, practices only.
- **Media (Q8, Q9, Q22):** optional cover image (JPG / PNG / WEBP, 5 MB, re-encoded,
  EXIF removed, shrunk to 1600 px) and audio (MP3 / M4A / OGG, 15 MB) in private
  storage with 5-minute signed URLs; video only as an https **link** on
  `youtube.com`, `youtu.be` or `vimeo.com`, opened outside the app (no video uploads:
  free-tier storage). No media is seeded; admins upload what they hold the rights to.
- **Management (Q10-Q12):** admins only (any admin; the "MindCare admins" group gets
  the Django admin permissions), through an admin API and Django admin. **New items
  start hidden** (`is_published=False`). An item a care-plan task has **ever** linked
  to (`ever_linked`) can't be deleted, only hidden; Django admin has no bulk delete.
- **Reading (Q13-Q15):** patients and approved, active psychologists read published
  items (list with filters and title / summary search, detail); admins use the admin
  API. A fixed disclaimer comes with the list and every item.
- **Favourites (Q16):** patients save up to 200 items; private (never shown to the
  psychologist or admins, not in Django admin), ids only, not encrypted, not audited.
  **No progress tracking in the library (Q17):** progress comes from care-plan tasks.
- **Care-plan link (Q18, Q19):** a task takes an optional `content` (a published item
  id; null clears it), set only by the current psychologist through the existing task
  create / edit endpoints, so it adds a plan version (the id is in the encrypted
  snapshot), the `care_plan` audit row and the `care_plan_updated` notification. When
  the item is later hidden, the task shows "This resource is no longer available."
  and the item isn't returned. Linking admin-written content is the psychologist's
  choice, not an AI recommendation, so the Phase 6 approval rule doesn't apply here.
- **Diet (Q20):** general nutrition content only; no individual meal plans or calorie
  targets (personal, so they belong in the care plan or 6.6).
- **Seed content (Q21): 14 PLACEHOLDER items (2 per category), seeded HIDDEN by
  migration `wellness.0002`.** Written generically by the MindCare team, with no
  numbers, no claims that anything treats or cures a condition, and a safety note on
  every physical item. **A clinical advisor must review every item before an admin
  publishes it for real users.** `seed_demo` publishes nothing.
- **Audit (Q23):** none for library reads, favourites or admin edits (the same as
  quotes; admin edits write structured log lines with ids only).
- **Limits (Q24):** `wellness` 120/min, `wellness_favourites` 60/hour,
  `wellness_uploads` 20/hour (plus `admin`).
- **Tests (Q25 B):** no new tests in this module and the suite isn't run (the user's
  instruction for this PR), a deliberate exception to the service-layer test rule in
  CLAUDE.md, like 6.14.
- **Out of scope:** personalised and AI suggestions (6.6) and sensor-based ones (6.5);
  6.9 bullet 2 is deferred to them (Q27).
**Alternatives considered:** content inside `apps/motivation` (different purpose and
audience); separate tables per kind (same fields everywhere); Markdown bodies (a
renderer in both frontends); video uploads (storage size); psychologist-authored
content (a second review queue); a "practised today" log (a second tracking system
beside the care plan); seeding visible content (unreviewed text in front of patients).


## 2026-11-23 - Scheduler: GitHub Actions cron runs management commands; reminders in-app first
**Decision (scheduler answers Q1-Q24, all option A except Q22: B; setup:
`docs/deployment.md`, "Scheduler"; handoff: `docs/handoff/reminders.md`):**
- **No Celery beat or worker (Q1, Q21).** Two workflows in `.github/workflows/` run
  `manage.py run_maintenance` (daily, 03:17 Asia/Karachi) and `manage.py
  send_reminders` (every 15 minutes, off the hour) **on GitHub's runner**, connecting
  straight to Supabase. This uses no Render hours (the AI keep-alive already uses
  most of the free 750) and works while Render sleeps. `config/celery.py` and the
  package stay, unused; the Celery TODO in deployment.md remains for work queued
  from a request.
- **Least privilege (Q2, Q3).** A dedicated Postgres role, `mindcare_scheduler`,
  through the Supabase **session pooler** (GitHub's runners have no IPv6, and the
  direct connection is IPv6-only). Column-level grants on users and profiles (never
  password hashes, dates of birth or phone numbers), read-only elsewhere, writes only
  to notifications and sent-reminder records, plus deleting old reset codes and
  blanking old SOS coordinates. `config/settings/scheduler.py` needs only the
  database URL, its own `SECRET_KEY` and the email variables: **no
  `FIELD_ENCRYPTION_KEY`** (the jobs read no encrypted column), no storage keys, an
  in-memory cache (Redis gets a placeholder because base.py requires the variable).
  The commands skip system checks for that reason.
- **Email from a command is synchronous (Q4)**: the process exits after the run, so a
  background thread would be killed. `console` is refused in these settings (public
  logs).
- **Jobs (Q5):** maintenance purges notifications (90 days), SOS coordinates (90
  days), reset codes (1 day) and sent-reminder records (30 days); its queries are the
  **Supabase heartbeat (Q20)**, and an unreachable database fails the run. Reminders:
  - **sessions (Q6):** ~24 h before (2-24 h, only for sessions confirmed at least
    24 h ahead; the others just got the confirmation) and 5-90 min before, to the
    patient and the psychologist; a paused psychologist gets none;
  - **care requests (Q7):** the psychologist, when a pending request expires within
    5 hours (the 2026-10-06 forward-note);
  - **care plan (Q8):** once a day from 18:00 local, if the current psychologist's
    plan has a task due today that isn't done (daily: not done today; weekly N: not
    today and fewer than N in 7 days; one-off: never done);
  - **check-in (Q9):** once a day from 20:00 local, if there's no check-in today. No
    low-mood follow-up and no thresholds (project-vision §27).
- **Channel (Q10):** every reminder is an in-app notification from fixed templates
  (no names, task titles or mood). Email only for the 24-hour session reminder and
  the care-request reminder. The psychologist's never name the patient.
- **Time (Q11, Q12):** cron in UTC; every reminder in the recipient's profile
  timezone (Asia/Karachi fallback). Quiet hours 22:00-08:00 for the care-plan and
  check-in reminders; session and care-request reminders always go out.
- **Opt-out (Q13):** `ReminderPreference` (check-in, care plan, session-reminder
  email; all on by default; no row = defaults), `GET/PATCH
  /api/v1/notifications/preferences/`. In-app session and care-request reminders
  can't be turned off. Not health data: not encrypted, not audited.
- **Idempotency (Q14, Q15):** each reminder writes a `SentReminder` row (user, kind,
  target, slot: the session's start time or the local date) **before** it is sent,
  under a unique constraint, so re-runs and overlaps never send twice (at most once:
  if creating the notification fails after commit, it isn't retried). Plus a
  Postgres advisory lock per command and a workflow `concurrency` group. Jobs work on
  windows, so a late GitHub run still sends what's useful and skips what isn't.
- **Expiry stays evaluated on read (Q17):** no job writes `expired`.
- **Operations (Q16, Q18, Q19, Q23, Q24):** `--dry-run` runs everything in a
  transaction and rolls back (notifications and emails are on_commit, so nothing is
  sent); `--only <jobs>`; manual runs default to dry run. Output is one JSON line of
  counts: **the repository is public, so are its Actions logs.** A failed run fails
  the workflow, and GitHub emails the last editor of the cron. GitHub disables
  scheduled workflows after 60 days without repository activity; deployment.md
  explains re-enabling. Free while the repository is public; hourly if it ever
  becomes private.
- **Tests (Q22 B):** no new tests and the suite isn't run (the user's instruction for
  this PR), a deliberate exception to the service-layer test rule in CLAUDE.md, like
  6.14 and 6.9. Verified by running both commands locally (dry and real).
**Alternatives considered:** a token-protected endpoint on Render called by the
workflow (keeps credentials on Render, but keeps the free instance awake and adds a
public endpoint); the app's owner `DATABASE_URL` in GitHub (full access from a public
repository's secrets); a Celery worker and beat on Render (paid); "sent" timestamp
columns on each model (one mechanism per reminder kind instead of one); emailing
every reminder (spam risk on an unauthenticated sender domain).


## 2026-12-01 - 6.8 Community Support: vetted creators, anonymous by default, community-only bans
**Decision (13 interview answers, all option A; plan:
`docs/superpowers/plans/2026-12-01-community-support.md`; handoff:
`docs/handoff/community.md`). This settles the 2026-09-29 "Phase 11" forward-notes.**
- **Members are patients only (Q1).** Psychologists would otherwise see their own
  patients' real names under the display-identity rule. NGOs have no dashboard.
- **Creators (Q2):** a public profile, an application (story and motivation,
  encrypted) and admin approval; at most 3 open communities. One pending application;
  reapply 30 days after a rejection or revocation. A creator who turns private keeps
  their communities (shown under the pseudonym) but can't create or organise.
- **Joining is instant (Q3);** only members read posts. A member removed by the
  creator can't rejoin. The creator can't leave; closing is permanent (read only).
- **Identity (Q4, settles the 2026-09-26 open question):** posts and comments are
  anonymous by default and that choice is fixed. Anonymous items show a
  **per-community nickname**, not the app pseudonym, so changing profile privacy
  can't link them to a real name and nothing links a person across communities.
  Named items go through `get_patient_display_identity()` with **no viewer**, at view
  time (real name only while public). An anonymous item is never marked "creator".
- **Blocking never links identities:** a block from an anonymous item hides only
  that person's anonymous items in that community; from a named item, only named
  ones. **No member list:** creators remove someone through one of their items, and
  the answer is the same if the person is already gone.
- **Content (Q5-Q7):** text only (message rule: 2000 / 1000), one level of comments,
  heart and hug reactions, published immediately, no editing (so a reported item
  can't be rewritten). **Attachments are out of scope** (settles the 2026-09-29
  attachment question).
- **Activities (Q8, Q9):** organised only by the creator; 1 hour to 90 days ahead,
  2-50 spots, verified city. Meeting place and description encrypted; the place is
  shown only to the organiser and signed-up members. The organiser sees public
  profiles' names and a count of the others. No editing: cancel and create again. No
  volunteer matching, ratings, outing payments or voice calls.
- **Moderation (Q10, Q11):** creators remove posts, comments and members in their own
  community. Reports go to admins **at once**, one open case per item, self-harm and
  threats first, then most reported. **No thresholds and no auto-hide**
  (project-vision §27). One report per person per item.
- **Bans (Q12):** community-only, 7 / 15 / 30 days, ending by themselves; they stop
  applying, creating, posting, commenting, reacting, organising and signing up, and
  cancel upcoming sign-ups and activities. Reading, joining, reporting, therapy and
  SOS are never affected. Repeat bans don't escalate automatically; the member sees
  the end date and reason. Account deactivation stays the tool for severe cases.
- **Self-harm reports (Q13):** the reporter gets a fixed notice and helplines. Nobody
  else is alerted; the Phase 13 escalation question stays open.
- **Privacy:** posts, comments, applications, activity details and report
  descriptions are encrypted and never logged or put in a notification. Writes and
  every admin read of an application or case are audited (fail closed); member reads
  aren't. Admins see authors as members do, plus the user id; a private identity
  needs the audited user page. Admins see community content only through a case.
- **Retention:** deleted posts and comments are erased after 30 days by
  `run_maintenance` unless a case is open (the 2026-09-29 soft-delete note, using the
  scheduler instead of Celery beat). The job loads no encrypted column. Deleted text
  is shown to admins only while its case is open.
- **Not done:** the short cache for community lists (2026-09-29 note); lists are
  paginated without per-row queries, and each viewer's list differs.
- **JSON only** on member endpoints, because a form post would read a missing
  `is_anonymous` as "show my name".
**Alternatives considered:** the app-wide pseudonym for anonymous posts (linkable
after a privacy change); blocking or removing by account (reveals which anonymous
and named items share an author); a report threshold or auto-hide (invented
numbers, easy to abuse); account-wide bans (cut a patient off from therapy and
SOS); approval before publishing (needs staff for every post); photos (moderation
and metadata work).

## 2026-12-02 - Booking: lock the psychologist's row before setting a session time
**Why:** `ConcurrentBookingTests` failed in about half of local runs and once in CI. Two patients booking the same slot each inserted a session; each insert then waited on the other inside the exclusion constraint and Postgres aborted one with `deadlock detected` (`OperationalError`), which `book_session()` didn't catch. Double booking was never possible, but a real patient would have got a server error instead of "slot unavailable". `book_session()` now locks the psychologist's profile row (`_lock_psychologist`) after the patient row and before the slot check, so racing requests queue and the second one sees the slot taken (the normal `SLOT_UNAVAILABLE` message). `propose_time()` takes the same lock after the session row, so a proposal can't race a booking or another proposal for the same slot. Lock order: patient or session first, psychologist second; nothing takes them the other way round.
**Alternatives considered:** catching the deadlock and treating it as a lost race (relies on the error type and message, and the loser may be the wrong request); retrying the transaction (more moving parts). The exclusion constraint stays as the final guard. Cost: one psychologist's bookings and proposals are handled one at a time, which is fine at this scale.

## 2026-12-03 - 6.11 payments: Stripe test mode, pay after confirmation
**Decision (all recommended defaults, plan `docs/superpowers/plans/2026-12-03-payments.md`):**
- **Stripe test mode only**, hosted Checkout page, called with the standard library (no SDK). A key that isn't `sk_test_` and any live event are refused. Off until `PAYMENTS_ENABLED=true`.
- **When:** after the psychologist confirms. `Session.payment_required` is set at confirmation while payments are on, so earlier sessions are never charged. An unpaid session stays booked; the patient doesn't see the video link until paid. No automatic cancellation and no scheduler job.
- **Truth:** only a signed webhook or the server asking Stripe marks a payment paid. Amount and currency are checked.
- **Refunds:** automatic and full when a paid session is cancelled, except a patient's late cancellation; no-shows aren't refunded. This includes a patient ending care inside 24 hours (accepted when the plan was approved). Admins can refund any payment. A failed refund reads `refund_failed` and is retried by an admin; it never blocks a cancellation.
- **Not included:** wallet, top-ups, saved cards, subscriptions, premium or outing payments, JazzCash / Easypaisa, payouts, commission, partial refunds, PDF files.
- **Privacy:** Stripe gets the amount, the words "MindCare session" and internal ids. Payment writes and admin reads are audited; notifications carry no amount or name. Payments `PROTECT` their session and profiles.
- **Minimum fee** stays PKR 100; if Stripe refuses small amounts the patient sees "This amount can't be paid online." Check with the test account.
**Alternatives considered:** the official Stripe library (a new package); paying at booking (refunds for every declined request); auto-cancelling unpaid sessions (relies on the scheduler); a card form in the app (card data would pass through MindCare).

## 2026-12-06 - 6.11 manual payments: screenshot confirmed by an admin, demo details only
**Decision (answers to the 6-question batch: all recommended; plan
`docs/superpowers/plans/2026-12-06-manual-payments.md`):**
- **Why:** Stripe doesn't register Pakistani businesses and no gateway account exists. A
  patient can instead pay by JazzCash, Easypaisa, Raast or bank transfer outside the app,
  upload a screenshot, and an admin confirms it against the real statement.
- **Demo only (Q1):** the payment details are fake rows flagged `is_demo`, and the apps show
  "Demo, no real money". Taking real money into an account is a separate decision (it changes
  the 2026-12-03 "test money only" position, and brings fraud, accounting and legal questions).
- **Reference code (Q2):** the invoice number (`MC-2026-000123`), created when the patient
  taps Pay, so it can go on the transfer; it stays the invoice number once paid.
- **Rejected proof (Q3):** the payment returns to waiting with a fixed reason and the
  patient uploads again on the same payment. Uploading again also replaces a screenshot
  that is still waiting.
- **Confirmation (Q4):** the admin enters the amount received; it must equal the session fee.
- **Screenshot (Q5, adjusted):** private storage, re-encoded (EXIF removed), opened only by
  admins through audited 5-minute links, and **deleted when the admin confirms or rejects
  it**, when replaced, or never stored if the upload fails. A 30-day delete job was
  dropped: the scheduler role has no storage keys (2026-11-23) and nothing needs the
  file after the decision.
- **Refunds:** the same rules as card payments, but the admin sends the money back outside
  the app and marks the payment refunded; until then it reads `refund_pending`. A confirmed
  payment for a session that was cancelled meanwhile is marked for refund.
- **Switches:** `MANUAL_PAYMENTS_ENABLED` (off by default) and at least one active payment
  method (Django admin only). Either way of paying being on makes a newly confirmed session
  need payment. A session can have one open payment at a time (card or manual).
- **Stripe (Q6):** code stays, switched off.
- **Privacy:** no amounts or names in notifications (`payment_proof_received` goes to
  admins, `payment_rejected` to the patient). Uploads, admin screenshot views, confirms and
  rejects are audited, fail closed.
**Alternatives considered:** a JazzCash online gateway (needs a merchant account and a new
integration); a simulated "Pay" button for demo accounts (misleading, and the manual flow
shows the real screens); keeping screenshots 30 days (needs storage keys in the scheduler);
automatic matching of bank statements (no API).

## 2026-12-07 - 6.13 Engagement and rewards: points, levels, badges and discount vouchers, patient-only
**Decision (14 interview answers, all option A; plan:
`docs/superpowers/plans/2026-12-07-engagement-rewards.md`; handoff: `docs/handoff/rewards.md`).**
- **Events and points (Q1, Q2):** daily mood check-in 10, journal entry 5 (the content is never read),
  care-plan task done 5, wellness practice or routine done 5 (new "mark done" endpoint), completed
  therapy session 50. No-shows and cancellations earn nothing.
- **Anti-abuse (Q3):** the point ledger has a unique key (patient, event, source, day), so one award per
  event; deleting and redoing a check-in, or undoing and logging a task again, pays nothing more. Only
  today's activity counts (a task logged for yesterday earns nothing). Tasks and practices share a
  40-point daily cap. Points are never taken back automatically; an admin adds a visible, audited
  correction (Django admin only, reason 10-200 characters).
- **Streaks (Q4):** one activity streak (any qualifying activity in a local day). One missing day in any
  7 is forgiven as a rest day and not counted. The mood-check-in streak in `journals` is unchanged.
  Care-plan completions now count here, as promised on 2026-11-19.
- **Levels (Q5):** 10 fixed levels (0, 50, 150, 300, 500, 800, 1200, 1700, 2400, 3200 XP) in code; a level
  never goes down.
- **Badges (Q6):** 12 fixed badges (first check-in, 3/7/30-day streak, first journal entry, first wellness
  practice, 10 tasks, first and fifth session, levels 3/5/10), each awarded once.
- **Rewards (Q7, Q8, Q10):** unlocked automatically by reaching a level; XP is never spent. Only session
  discount vouchers now: 5% at level 3, 10% at 5, 15% at 8, 20% at 10; single use, valid 90 days.
  Premium content and other "session benefits" are **deferred**: the premium model is still undecided
  (project-vision section 28), so nothing is gated.
- **Discounts and payments (Q9):** the patient chooses a voucher when starting a payment (`voucher_id`).
  `Payment.amount_pkr` is the fee less the discount (never below PKR 100); `Session.fee_pkr` is unchanged.
  The platform absorbs the discount: the psychologist is credited the full fee and never sees the discount
  or any engagement data. A voucher is "in use" while its payment is waiting, "used" once paid, and free
  again if the payment expires or is refunded (cancelled unpaid or fully refunded). Admins confirm the
  discounted amount. Vouchers can't change an open payment; they apply when it is created.
- **Leaderboards (Q11): not built.** Competition can hurt vulnerable patients and ranking against others
  conflicts with the pseudonym rules. Listed as deferred in the PR; an opt-in board under a per-board
  nickname is the option if it is wanted later (needs its own privacy review).
- **Who sees what (Q12):** the patient only. Psychologists, admins (through the API) and reports (6.14)
  see none of it. Admins see the ledger in Django admin for support only.
- **Opt-out (Q13):** a patient setting switches engagement off: nothing shown, earned or notified; points
  already earned are kept. Vouchers already unlocked stay usable.
- **Other (Q14):** no backfill, so points start at launch. `level_up` and `badge_earned` notifications use
  fixed generic wording. No streak reminders. `seed_demo` gives demo patient 1 a 12-day streak, sessions,
  badges and an unused voucher; demo patient 2 starts fresh.
- **Wiring:** other modules call `rewards.services.earn()` right after their own write; it runs in a
  savepoint and never raises, so a rewards problem can't block a check-in, task or session. Nothing about
  the activity is logged.
**Alternatives considered:** spendable points (invites farming); separate streak per activity; database
editable levels and badges (more work than the demo needs); lowering `Session.fee_pkr` (breaks the
fee-equals-payment rule); psychologists seeing streaks (turns a game into a compliance score); backfilling
live data (a production action).

## 2026-12-08 - 6.6 AI recommendations: drafts reviewed by the psychologist, then landed in the care plan
**Decision (6 interview answers, all recommended; plan:
`docs/superpowers/plans/2026-12-08-ai-recommendations.md`; handoff:
`docs/handoff/ai-recommendations.md`). This settles the 2026-09-27 Phase 6 notes (stored triple,
separate training consent, age gate) and the 2026-10-07 "age range mismatch".**
- **Input (Q1):** the psychologist fills the existing AI form for a CURRENT patient
  (`POST psychologist/patients/{relationship_id}/ai-drafts/`). The form no longer takes `Age`: the
  backend works it out from the patient's date of birth when the draft is generated. No sensor or
  automatic prefill (6.5 later). The old stateless `/ai/anxiety-prediction/` stays unchanged (Q6).
- **Age gate:** the AI service only accepts ages **18-49**, so the gate is **18 to 49 in whole years**
  (eligible from the 18th birthday until the day before the 50th). This replaces the "18-50" working
  reading in 2026-09-27; the AI side is the one that is enforced, so the two now agree. No date of
  birth or outside the range gives a 400 with the reason and **no AI call and no record**, so
  ineligible data never leaves the backend. Such patients get the plan written by hand in the care
  plan. Because no draft exists for them, `ai_used` / skip-reason fields are not stored (nothing to
  mark); the 400 message is the "why" for the dashboard.
- **Stored triple (distinct, encrypted fields on `AIDraft`):** `input_snapshot` (the form plus the
  computed age), `ai_response` (exactly as returned), `final_version` (the approved items), plus the
  editable `items`, a `change_summary` of counts (accepted / edited / dropped / added; matched on
  category + title, so a rename counts as one dropped and one added), and the reject reason and an
  encrypted optional note. Health data is never logged; every read and write is audited (`ai_draft`,
  fail closed).
- **Landing (Q2):** the AI's three `;`-separated blocks become proposed items (exercise / sleep /
  diet; at most 10 per category). The AI never says how often, so every item starts `daily` and the
  psychologist adjusts it. The psychologist edits, drops or adds items (`PATCH`), then **approves**:
  one care-plan goal per category ("Exercise", "Sleep schedule", "Nutrition") and one task per item
  are created in **one plan version**, with the usual audit row and content-free `care_plan_updated`
  notification. Plan limits (10 goals, 30 tasks) can fail the approval, which changes nothing. Each
  approval creates new goals (no merging into existing ones); the psychologist can drop extras.
  **The patient never sees a draft or any AI text before approval**: the approved items are ordinary
  care-plan tasks.
- **Lifecycle (Q5):** `draft` -> `approved` / `rejected` (a fixed reason is required, optional note
  10-500 characters) or `discarded` (a mistaken form, no feedback) or `expired` (30 days, evaluated
  on read). One open draft per pair (partial unique constraint). A finalised draft can't change.
- **Separate training consent (Q3):** `TrainingConsent` on the patient (`GET/PUT
  recommendations/patient/ai-training-consent/`): **off by default, never needed for anything**,
  versioned wording returned by the API, withdrawable at any time (withdrawing also marks the
  patient's drafts as not usable). The consent at the moment a draft is approved or rejected is
  copied onto it; granting later does not cover earlier drafts. The psychologist never sees whether
  a patient consented.
- **Learning (Q4):** `manage.py export_ai_training_triples` writes de-identified JSON lines: only
  approved or rejected drafts with consent both when finalised and now. No ids, names, dates beyond
  the month, or the free-text reject note. **No retraining pipeline** (still deliberately undecided,
  2026-09-27). Run by hand, locally; the file holds health data and is never committed.
**Alternatives considered:** a patient-submitted form (AI output would be one step from the patient);
auto-prefilling the form from check-ins (mapping rules to invent); approving whole text blocks (no
trackable tasks); an export endpoint for the AI service (a data-leaving path before retraining is
designed); keeping an "ai_used = false" record for ineligible patients (a row with no data).

## 2026-12-11 - 6.7 AI chat assistance: a patient assistant that never replaces the psychologist
**Decision (16 interview answers, all recommended; plan:
`docs/superpowers/plans/2026-12-11-ai-chat.md`; handoff: `docs/handoff/ai-chat.md`). Settles the
6.12 "chatbot trigger deferred to 6.7" note.**
- **Where (Q1, Q15):** the AI service gets `POST /chat` and owns the system prompt, the provider call
  and the safety label; the backend owns login, storage, limits, SOS and links. Calls carry
  `X-Service-Token` (`AI_SERVICE_TOKEN`, the same on both Render services). Backend client: stdlib,
  no new package.
- **Provider (Q2):** Groq free tier, an open Llama-class model, **zero data retention switched on**.
  *(Model and use changed: see 2026-12-27.)*
  Gemini's free tier was rejected: Google may use free-tier prompts to improve products and have
  people read them. The AI partner confirms Groq's current terms before going live.
- **Scope (Q3):** the patient assistant ("Aida", App) only. The psychologist assistant (§14) is a
  later module: it would read clinical data and needs its own design.
- **Distress (Q4, Q5; 6.12 bullet 3):** the AI labels each reply `none` / `concern` / `crisis` from its
  own judgement. **No numeric thresholds or keyword lists** (project-vision §27). On `crisis` the
  backend replaces the AI's text with a fixed message (not a psychologist; call your local emergency
  number; press SOS), returns the SOS resources and a one-tap SOS action (`chat/.../sos/`, the normal
  SOS). **The assistant never presses SOS itself**: auto-pressing would email families on a model's
  false positive, an escalation rule §27 forbids inventing. A content-free `ChatSafetyFlag` (one per
  conversation and level) is the "logged for admin monitoring" part: admins get a notification and
  an audited flag list; the current psychologist gets a content-free in-app alert, at most once per
  30 minutes. `concern` is recorded quietly and adds a "message your psychologist" link. No message
  text ever goes to anyone but the patient.
- **Data sent (Q6):** the last 10 messages of the conversation, the tone, `has_psychologist` and the
  profile country code. No name, id, email, date of birth, check-ins, notes or journal.
- **Storage (Q7, Q16):** separate conversations (one open at a time, closed at 50 messages, 5 started
  per 24 hours); text encrypted; **the patient only** (no psychologist or admin path, not in Django
  admin); hard delete by the patient; deleted 30 days after the last activity (`run_maintenance`
  job `chat_conversations`). Writes audited by id; the patient's own reads aren't (journal rule).
  Flags survive deletion (no text).
- **Training (Q8):** chat is never used for training or exported; the 6.6 consent is unchanged.
- **Suggestions (Q9):** the AI returns up to 2 codes from a fixed list (`wellness:<category>`,
  `psychologist`, `check_in`, `journal`, `sos`); the backend turns them into links when read: up to 3
  **published** library items ("general resources, not a personal plan"), the patient's own
  psychologist or the directory. The model never names items or people, so the 6.6 approval rule for
  personal AI recommendations is untouched.
- **Notice (Q10):** a versioned one-time notice (not a psychologist, can be wrong, not for
  emergencies, external AI provider, 30-day deletion); chatting before accepting → 409.
- **Limits (Q11, Q12):** message 1-1,000 (message rule); 20 per 10 minutes and 100 a day; the chat
  SOS is never throttled. AI down, slow (60 s) or malformed (an unknown safety label counts as
  malformed, never as `none`) → 503 with a fixed message pointing to SOS and the psychologist; the
  patient's message is kept for `retry/`; nothing is made up.
- **Tone (Q13) and language (Q14):** tone (gentle / direct / playful / analytical) is a style hint
  only; English only for now (safety wording reviewed in English).
**Alternatives considered:** calling the provider from Django (prompts and safety in the backend);
a scripted FAQ (not AI chat); Gemini's free tier (training and human review of prompts); auto-SOS on
`crisis` (§27); sharing chats with the psychologist (breaks the patient-only promise); storing chat
only in the App (no history across devices, no server-side limits).

## 2026-12-11 - 6.6 follow-up: status lines as notes, `source_index`, a stricter de-identified export
**Decision (answers to the AI partner's questions on 6.6; three options, all recommended):**
- **Status lines are notes, not tasks.** The AI's templates mix tasks with lines that only describe the
  patient ("Current: 6.5 hrs", "Increase by 1.5 hrs", "On target", "Caffeine OK: ...", "No alcohol:
  good", "... not provided (needs ...)"). They are recognised by those fixed phrases in
  `drafts.py` and returned as read-only `notes` on the draft; they never become items or care-plan
  tasks. Tasks such as "Reduce caffeine to <200 mg/day (current: N mg)" stay. Drafts created before
  this change keep the lines in their stored items, as the psychologist saw them.
- **Edit tracking through `source_index`.** Every proposed item carries its position in the AI's list;
  the psychologist's edited list sends it back (optional: a missing one is matched by category and title,
  so the Web built in #121 keeps working). A renamed item is now one "edited", not one dropped plus one
  added. The index is stored with the final items.
- **The training export holds no text typed by the psychologist** (`schema_version` 2). Items kept exactly as
  the AI wrote them carry their template text; edited items carry only their structure and which fields
  changed; added items only category, frequency and times per week. This makes "de-identified" true by
  construction instead of relying on scrubbing free text. `patient_key` is random per export run, so a
  patient's drafts can stay on one side of a train/test split without linking exports.
- **Not built:** retraining the Low / Medium / High model. `predicted_class` is the model's own output, not a
  true label; that needs the patient's own consented 1-10 social anxiety rating recorded at the same time.
  `model_version` and `template_version` (proposed by the AI side) need nothing here: they arrive inside
  the stored `ai_response`.
- **Heads-up from the AI side:** the Severe nutrition block has exactly 10 items, which is the per-category
  cap; the AI will warn before adding an 11th.
**Alternatives considered:** dropping status lines silently (the psychologist loses the context they
carry); scrubbing the patient's name from typed text (misses names of anyone else); keeping title
matching only (renames stay invisible to learning).

## 2026-12-21 - Audit follow-ups: https-only AI URL, threaded gunicorn, mismatched Stripe payments refunded
**Decision:** After the audit of PRs #101-#125:
- `AI_SERVICE_URL` must be `https://` in production (`mindcare.E005`), because chat text and `X-Service-Token` travel there.
- Render's start command is `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --threads 4 --timeout 90` (dashboard only), so a slow AI answer doesn't block the worker.
- A paid Stripe event whose amount or currency differs from the payment is refunded in full (`refund_pending`, reason `payment_error`) and admins get `payment_needs_attention`, instead of being dropped.
- Smaller: the AI training export writes an `ai_draft` download audit row first and `*.jsonl` is git-ignored; parallel chat retries store one reply; the new list endpoints reject unknown query keys and throttle reads (`payments_read`, `rewards_read` 240/min); a creator removing a member leaves a content-free `community_member_removed` log line; the Stripe checkout idempotency key is per payment.
**Alternatives considered:** Only logging a mismatched payment (the money would stay with Stripe unnoticed); a `render.yaml` (the service is configured in the dashboard today).

## 2026-12-27 - Chat model is `openai/gpt-oss-120b`; Aida is demo-only
**Decision:**
- The chat model is `openai/gpt-oss-120b` on Groq's free tier, replacing the "Llama-class model" of
  2026-12-11 (Q2): Groq shut down its Llama chat models for free accounts on 2026-08-16 and names this
  one as a replacement.
- **Aida is demo-only, used with demo accounts and invented messages.** Groq's
  [services agreement](https://console.groq.com/docs/legal/services-agreement) (read 2026-12-11) bars
  protected health information without a separate agreement, says the services are not for consumer
  use and requires users to be 18 or older. No real person's health data may be sent to it.
- This is a rule for the people running the app: nothing in the code tells a demo account from a real
  one. Real patients need an agreement with Groq or another provider first, and a new entry here.
**Alternatives considered:** waiting for a signed agreement before shipping chat (the project could not
show the feature); another free provider (2026-12-11 rejected Gemini's free tier).

## 2026-12-27 - Integration gaps: sign-up email checks, reschedule, export and deletion
**Decision:**
- **Email domain checks** at sign-up (all roles) and wherever an email is set. There is no
  email-change endpoint; the Django admin user form is checked too.
  - Disposable domains: `core/data/disposable_email_domains.conf`, copied from
    [disposable-email-domains](https://github.com/disposable-email-domains/disposable-email-domains)
    (`disposable_email_blocklist.conf`, commit `5eb01f8b3f0a3b350f0a6100a70e99347e38e656`,
    12,730 domains, licence **CC0 1.0**). Updated by copying the file again.
  - MX then A record over DNS-over-HTTPS (`https://dns.google/resolve`, stdlib `urllib`, 2 s).
    Only the domain is sent, never the address. Answers are cached in Redis (found 24 h, not
    found 1 h). Any failure of the lookup or the cache **allows** the sign-up.
  - `EMAIL_DOMAIN_CHECK` (default `true`) switches both off. `example.com` has a null MX, so it
    is refused.
- **Sign-up email code on by default** (`REQUIRE_SIGNUP_EMAIL_CODE`, default `true`). Set it to
  `false` if the mail provider fails: both code endpoints then answer 404 and registration needs
  no code. The Web and App skip the step on 404.
- **Reschedule:** the patient picks another free slot and the session becomes a request again, for
  the psychologist to confirm; the fee stays. Refused for a confirmed session under 24 h away
  (it would dodge the late-cancellation rule) or with a payment (an unanswered request expires
  without a refund): cancel and book again.
- **Export:** the patient confirms their password and downloads JSON of what they can already see.
  No therapy notes or AI drafts.
- **Deletion:** a request an admin completes; completing **anonymises** and cannot be undone.
  Removed: history, emergency contacts, journal, AI chats, favourites, notifications, photo,
  creator application text, typed notes on check-ins, tasks and cancellations, SOS coordinates.
  Community posts and comments are deleted (erased after 30 days); name, email, phone, birth date
  and password are cleared; care ends and future sessions are cancelled and refunded.
  Kept under the pseudonym: sessions, payments and their proofs, therapy notes, care plans,
  messages with psychologists, SOS events, reports. **Needs legal review before launch.**
- **Not built** (kept as "Not available yet"): ratings, notify-circle without SOS, psychologists
  in communities, new notification settings, wearables, subscriptions, outings and listeners,
  in-call chat, audio tracks, social sign-in, NGO routing, invites and compliance data, admin
  settings tabs, retention and earnings figures. Journal, notes and sharing switches stay as
  they are.
**Alternatives considered:** a paid email-verification service; a DNS package (new dependency);
blocking sign-up when the lookup fails; hard deletion (breaks the care and payment record).

## 2026-12-28 - AHPC verification is a manual admin check behind a provider interface
**Decision:**
- Psychologists are licensed under the **AHPC Act 2022** (Allied Health Professionals
  Council), not by PMDC. AHPC has **no official public API**, so an admin checks the
  number on https://accounts.ahpc.org.pk/verification and ticks that they did. Nothing
  calls, scrapes or reverse-engineers any AHPC or PMDC endpoint.
- `apps/psychologists/verification.py` defines `VerificationProvider`; the only
  implementation is the manual one. No stub answers "verified". An official API would be
  a second provider (`method = api`); `docs/ahpc-api-request.md` asks for one.
- **One switch, `REQUIRE_AHPC_VERIFICATION` (default off)**, for the required sign-up
  fields and the required tick at approval, because the live Web sends neither. While it
  is off an approval without the tick records **no** verification.
- **CNIC / NICOP** lives encrypted in its own table (loading a profile never decrypts it;
  the scheduler role has no grant), is shown only to admins through an audited endpoint,
  and is deleted by either decision.
- **Duplicates:** registration accepts a number already in use (saying otherwise would
  reveal who is registered); the admin sees a flag, and a database constraint allows one
  **verified** profile per number.
- **Existing psychologists** are unchanged and read as "AHPC number missing". An admin can
  type a number in Django admin, which also clears any earlier verification.
- Psychiatrists are not supported yet.
**Known limits:** overseas psychologists without an AHPC number and CNIC / NICOP cannot
register once the switch is on; an expired registration does not suspend anyone
automatically; there is no re-verification screen.
**Alternatives considered:** automating the portal (not authorised); requiring the fields
immediately (breaks live sign-up); a CNIC column on the profile (decrypted on every load).

## 2026-12-28 - Psychologist calendar, meeting providers and joining
Handoff: `docs/handoff/calendar-meetings.md`. Amends 2026-10-28 (Q29, Q32 A).
- **Per-date hours** (`DateOverride`) replace the weekly windows for one date; a
  closed date is the existing `DayOff`. **Blocked slots** (`BlockedSlot`) remove
  any slot overlapping them. Neither moves an existing session.
- **Providers:** `zoom`, `google_meet`, `teams`, `jitsi`, a saved default,
  overridable on confirm and propose. Jitsi is the default for anyone without a
  saved link, so a fee and working hours are now enough to be bookable.
- **The session stores its own link** (`Session.meeting_link`), made at
  confirmation and cleared on cancel or reschedule. It and the saved links are
  **encrypted** (a link lets its holder join; replaces "stored in plain text").
  The reminder scheduler has no key and never loads the column.
- **Zoom** uses one Server-to-Server OAuth app (stdlib client, 8 s timeouts, no
  names sent, only the status logged), falling back to the saved link. A patient
  accepting a proposal is never blocked: Jitsi if nothing else works.
- **Old `video_link`** stays in the API, filed under Zoom or Meet by its host.
  The column was dropped after its values were moved and encrypted.
- **Calendar patient names** use `get_patient_display_identity()`: the current
  psychologist sees the real name whatever the public switch says (2026-09-26).
- **Calendar reads and hour changes aren't audited**, like the other schedule
  endpoints (2026-10-28). Session writes, which set links, still are.
- **Reminder** about 15 minutes before, in-app; the "1 hour" one now runs
  25-90 minutes so the two never arrive together.
- `joinable_from` is advice to the apps; the server doesn't hide the link until then.

## 2026-12-28 - Engineering standards pass: caching, hashing, compression, dashboards, k-anonymity
**Decision:** (Status of every standard: `docs/engineering-standards.md` at the repo root.)
- **Argon2id** is the primary hasher (`argon2-cffi`), with OWASP's minimum cost (19 MiB, 2
  passes, 1 lane): Django's default 100 MiB per login could exhaust the 512 MB Render
  instance. PBKDF2 stays listed, so old hashes are upgraded at the next login.
- **Redis cache** (60 s, public stats 5 min) for the directory, reference data, motivation
  content, wellness items and public stats; cleared on every write to the source models.
  Nothing per-patient is cached (favourites are added after the cached list). A Redis outage
  only means recomputing.
- **Pagination** on lists that returned a plain array is opt-in (`page` or `page_size`), so
  current Web and App keep working.
- **gzip** for JSON, never for `/api/v1/accounts/` or `/admin/` (BREACH: responses there
  carry tokens, temporary passwords or CSRF tokens). Static files: WhiteNoise with Brotli
  (`Brotli` in `requirements/prod.txt`).
- **Photos** (profile, wellness covers) are stored as WebP. Credential documents and payment
  screenshots keep their format.
- **AI circuit breaker:** 5 failures in a row stop calls for 60 s with the usual "waking up"
  503; state in the cache. The 60 s AI timeout stays (Render cold starts).
- **Dashboards** (`apps/dashboard`): one call each for patient home, psychologist today and
  admin overview, built from existing selectors, not cached.
- **Request log:** method, route pattern, status, milliseconds. No ids, query strings or users.
- **Cookies:** secure and HttpOnly, `SECURE_PROXY_SSL_HEADER` set (it was missing), HSTS
  raised to one year (planned on 2026-10-10).
- **k-anonymity (admin overview):** counts 1-4 are shown as `"<5"`; 0 stays 0.
  `pending_approvals`, per-role `pending`, `open_reports` and `open_sos_count` stay exact:
  they are work queues, and a hidden open SOS alert is a safety risk. Primary suppression
  only (a hidden figure can sometimes be worked out from totals, and an admin can list
  accounts anyway). Public stats and the per-psychologist counts are unchanged.
  `ADMIN_SUPPRESS_SMALL_COUNTS=false` switches it off. **Until the Web reads `"<5"`, its
  Users and Overview pages show wrong totals for small counts.**
- **k-anonymity (AI training export, schema 3):** `Age` becomes `age_band` (18-24, 25-34,
  35-44, 45-49), the only date is a month, and records whose (age band, gender, occupation)
  fits fewer than 5 patients in the export are dropped. A small export can be empty.
**Alternatives considered:** Django's default Argon2 cost (memory); paginating by default
(breaks both frontends); gzip everywhere (BREACH); suppressing the queue counts too
(hides SOS alerts); counting records, not patients, for k (one patient could fill a group).


## 2026-12-29 - Calendar v2: slot statuses, patterns and time off; database connection reuse
Handoff: `docs/handoff/calendar-v2.md`. Extends 2026-12-28.
- **Statuses** are `open`, `closed`, `break`, `booked`. `booked` is derived from
  sessions (requested, proposed, confirmed, completed, no-show) and can't be set.
  Closed and break are `BlockedSlot` rows (new `kind`) laid over the hours, so
  setting one slot doesn't move the other slot times. Open removes blocks and,
  outside the hours, adds the range to that date's `DateOverride`.
- **One copy of the weekly hours:** `WorkingWindow`, behind `working-hours/`. The
  Web's "Profile & availability" grid, the Settings editor and the calendar all
  read it. A date with its own override stops following later weekly changes.
  (`psychologists/me/availability/` is only the "accepting patients" switch.)
- **Patterns** write dates, not the weekly hours: each listed weekday is replaced,
  unlisted weekdays are untouched, 1-26 weeks. All or nothing.
- **Time off** (`Leave`: leave / vacation / sick) closes every date in the range;
  booking and rescheduling there are refused, and the patient never sees the label. It is refused
  while live sessions fall in the range (the same rule as a day off), so nothing
  is cancelled or refunded silently.
- **Calendar range:** 13 months back to 6 months ahead, replacing the 62-day cap.
- **Not audited**, like other schedule changes (2026-10-28, 2026-12-28). Its own
  write limit, `calendar_edits` 300/hour.
- **Connections** are kept for 60 s with health checks (`DB_CONN_MAX_AGE`). The
  scheduler keeps 0. Session pooler only: each kept connection holds a slot.

## 2026-12-29 - Psychologists in communities (named) and patients (anonymous to them); public profiles and enquiries
**Changes 6.8's "Members are patients only" (2026-12-01, Q1).** Contract:
`MindCare Web/docs/psychologist-community-api-contract.md`. Handoffs:
`docs/handoff/community-psychologists.md`, `docs/handoff/public-profiles.md`.
- **Why psychologists are named:** members must be able to judge who is giving advice.
  An answer from a verified professional carries weight only if it is visibly theirs
  and accountable, so it is always the real name, marked `is_psychologist`, and
  `is_anonymous: true` is refused.
- **Why patients are anonymous to psychologists:** the community is a place to speak
  without it reaching your clinical care. A psychologist may be reading their own
  patient and must not be able to tell. So a psychologist sees only the per-community
  nickname for **every** patient item, even one posted under a real name: no name, no
  user id, no profile or relationship id, no "creator" mark. This is why "Q1 members are
  patients only" could be lifted safely: psychologists never pass through the
  display-identity selector for patients.
- **Switched off by default** (`COMMUNITY_PSYCHOLOGISTS_ENABLED=false`). Turn it on only
  after the app shows patients the `psychologists_notice`. Communities carry
  `psychologists_visible_since`, stamped on first use after the switch.
- **Nothing written earlier is visible to them** (decided before merge): posts, comments
  and activities created before the community's `psychologists_visible_since` were
  written under "patients only", so for a psychologist they don't exist (lists skip
  them; detail, comment and report answer 404). No time recorded means nothing is
  visible. Switching the setting off and on again keeps the first time, so items written
  while it was off become visible.
- **What approved, active psychologists can do:** read communities (without joining),
  posts, comments and activities; post and comment (joined automatically on the first
  write); organise activities in any open community; report **posts**; delete their own
  items. Feed, reactions, hide, block and activity sign-up stay patient-only. They can't
  remove other people or their posts unless they created that community.
- **Creating a community:** the same application and admin approval as patient creators
  (no public-profile requirement), and the same creator powers once approved.
- **Exception to "filter psychologist querysets to own patients":** community content is
  deliberately not scoped to patients, and carries no identity that could be. Every
  post, comment and activity a psychologist is shown is audited with the author's user
  id (fail closed); patients' own reads still aren't.
- **Admins** get counts per community, still no content outside moderation cases.
- **Public profiles:** opt-in per psychologist (`is_profile_public`, default off),
  approved and active only, otherwise 404. **No sign-in needed**, so a profile can be
  shared as a link; only name, photo, bio, specialisations, languages and fee, throttled
  by IP. Never the licence, AHPC number, contact details or availability.
- **Enquiries** (in `apps/messaging`, separate tables from care conversations): a
  patient asks a public psychologist a question. No clinical data, encrypted bodies, the
  psychologist sees the pseudonym only, admins can't read them. Limits: 3 new a day, 3
  unanswered messages, 30 per enquiry, 1000 characters, plus endpoint throttles. Decline
  means 30 days before asking again. **Block is permanent and also refuses that patient's
  care requests**; the patient is shown "declined", never "blocked". A care request from
  an enquiry follows the normal relationship rules.
**Alternatives considered:** showing psychologists real names when a patient posts under
one (tells a psychologist what their patient writes); requiring psychologists to join
first (the Web has no join step); enquiries inside care conversations (they would look
like care, and would need a relationship that doesn't exist yet).

## 2026-12-29 - Workflow pack: NGO coverage, SOS by location, admin invites, contact form, switches, journal sharing
**NGO sign-up.** One required `contact_phone` (Pakistani mobile or landline, E.164) and
coverage: nationwide, or provinces and / or cities from our reference data. Provinces are
new reference data (7 for Pakistan); the 32 seeded cities got a province and an
approximate centre. The live Web form keeps working: the phone falls back to a Pakistani
`official_phone` and coverage to `service_areas`, which must include Pakistan (before,
a foreign-only list was accepted). Existing NGOs aren't backfilled; admins see them as
`missing` and fill them in.
**SOS by location.** This replaces 2026-10-28 Q14 (coordinates not used). Coordinates
are matched to the nearest known city within 200 km using our own table; nothing goes to
a geocoder. Unknown location or a country with no helplines falls back to Pakistan's.
NGOs match city, then province, then nationwide, and show one phone
(`contact_phone`, else `official_phone`). This makes an NGO's contact phone visible to
patients. SOS itself is still never blocked.
**Admin invites, off by default (`ADMIN_INVITES_ENABLED`)** because the live Web has no
activation page; while off, admin creation is unchanged (temporary password) and resend
is refused. When on, a new admin gets an emailed single-use link (48 h; SHA-256 stored;
token in the URL fragment) and sets their own password; no temporary password. A never
used account can be resent or revoked, can't be promoted or reset its password (so it
can never count as a usable super-admin). Older temporary-password admins keep the
change-password gate. Audited (`admin_invite` rows and admin log events).
**Contact form.** New `apps/contact`, as the Web's contract says. Message text is
encrypted; name and email aren't. Honeypot field `website`. Nothing typed is logged.
**Notification switches.** `reward_notifications` and `community_notifications` mute
their in-app notifications; a cancelled community activity is always sent, so nobody
travels to it. `aida_check_ins` and `product_updates` are stored only.
**Journal sharing. This changes "strictly private" (2026-11-19, Q20):** the patient may
opt in one entry at a time (any number of entries, each by choice) to their CURRENT
psychologist, and take it back. The share is tied to that care relationship, so it ends
with care and a later relationship (even with the same psychologist) doesn't revive it.
Read only; the psychologist sees later edits; every entry read is audited, fail closed.
Admins still have no access.
**Messaging.** The conversation list stays without message text. Online status, typing
and attachments are later work.
