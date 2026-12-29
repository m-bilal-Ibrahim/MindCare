# Validation rules

**The single source of truth for input validation.** The backend
(`core/validators.py`, applied on model fields and serializers), MindCare Web
(`src/utils/validation.ts`) and MindCare App (`lib/core/utils/validators.dart`) all
implement exactly these rules, **in this order**, with **exactly these messages**.
Each check stops at the first failure, so a field shows one message at a time.

The hard rule behind this file is in @../CLAUDE.md ("validate every input field").
A module isn't done until every one of its fields appears here and is validated on
both sides.

In messages, `{Label}` is the field label from the field table (bottom of this file).

## How enforcement works (backend)

- Validators live in `core/validators.py` and are attached to **model fields**
  (via the field classes in `core/fields.py`), so Django admin forms validate them.
- Models with user-entered fields use `core.models.ValidatedModelMixin`: `save()`
  runs `full_clean()` (field rules only; uniqueness and foreign keys are left to the
  database), so services and management commands are covered too. A failure becomes a
  `DomainValidationError`, which the API returns as a 400.
  - `save(update_fields=[...])` validates only those fields, so old rows that
    predate a rule (e.g. a name with digits) can still log in. The rule applies the
    next time that field is written.
  - **Not covered:** `bulk_create()`, `QuerySet.update()` and raw SQL. Don't use them
    on user-entered fields.
- Serializers run the same validator, so the API answers with the field's own key
  (e.g. `profile.city`) before anything reaches the model.

## Normalisation (applied before validation, on every side)

| Kind | What happens |
|---|---|
| Single-line text (names, identifiers, phones, emails, URLs, search) | Control characters removed; leading/trailing spaces removed; runs of spaces collapsed to one |
| Multi-line text (bio, qualifications, description, quote text) | `\r\n` → `\n`; control characters except `\n` removed (a tab becomes a space); spaces collapsed within each line; leading/trailing whitespace removed |
| Identifiers (license / registration numbers) | Single-line normalisation, then UPPERCASE |
| Email | Single-line normalisation, then lowercase |
| Phone | Spaces, dashes, dots and brackets removed; a leading `00` becomes `+`; a Pakistani local number (a single leading `0` then 9–10 digits, e.g. `03001234567`, `0421234567`) becomes `+92…` without the `0` |

## Rules by type

### Person name
Used for: full name, city name, quote author.
1. Only Unicode letters (any script, including Urdu, with its combining marks),
   spaces, hyphens `-`, apostrophes `'` `’` and dots `.`
   → `{Label} can only contain letters, spaces, hyphens (-), apostrophes (') and dots (.).`
2. Length 2–100 characters (after normalisation)
   → `{Label} must be between 2 and 100 characters.`
3. At least 2 letters → `{Label} must contain at least 2 letters.`

### Organisation name
Used for: NGO organisation name, license issuing authority, registering authority, and
admin-edited reference names (country, language, specialization).
1. Only letters, digits, spaces and `& , . ' ’ - ( ) /`
   → `{Label} can only contain letters, numbers, spaces and & , . ' - ( ) /`
2. Length 2–150 characters (reference names: 2–100)
   → `{Label} must be between 2 and 150 characters.`
3. At least 2 letters → `{Label} must contain at least 2 letters.`

### Free text
Used for: qualifications, bio, NGO description, quote text; later reasons, complaints
and notes.
1. Length between the field's min and max (after normalisation)
   → `{Label} must be between {min} and {max} characters.`
2. No HTML: rejected if it contains `<` followed by a letter, `/`, `!` or `?`
   (a plain `<` or `>` like "< 6 months" is fine) → `{Label} can't contain HTML tags.`
3. At least 3 letters (so not just spaces, digits or symbols)
   → `{Label} must contain at least 3 letters.`

Optional free-text fields may be left empty; the rules apply only when something is
entered.

### Identifier
Used for: license number, NGO registration number.
1. Only letters, digits, spaces, dots, slashes and hyphens (after uppercasing)
   → `{Label} can only contain letters, numbers, spaces, dots (.), slashes (/) and hyphens (-).`
2. Length 3–64 → `{Label} must be between 3 and 64 characters.`
3. At least one digit → `{Label} must contain at least one number.`

The AHPC registration number uses this rule. AHPC doesn't publish its number
format, so nothing stricter is assumed.

### CNIC / NICOP
Used for: psychologist registration. Written as `12345-1234567-1` or 13 digits;
stored as the 13 digits, **encrypted**, and deleted after the approval decision.
Anything else → `Enter a 13-digit CNIC or NICOP number (e.g. 12345-1234567-1).`
The message never repeats what was typed, and the value is never logged.

### Phone
Used for: patient phone number, NGO official phone.
After normalisation, must be E.164: `+`, a non-zero digit, then 6–14 more digits
→ `Enter a phone number in international format (e.g. +923001234567), or a Pakistani number starting with 0 (e.g. 03001234567).`

### Email
Valid address (Django's `EmailValidator`), max 254 characters, lowercased
→ `Enter a valid email address.`
Account email is unique → `A user with this email already exists.`

### HTTPS URL
Used for: NGO website; later video links (allowed domains `zoom.us`,
`meet.google.com`, including subdomains).
1. Valid URL starting with `https://`
   → `{Label} must be a full https:// address (e.g. https://example.org).`
2. Max 200 characters (Teams link: 500) → `{Label} must be at most 200 characters.`
3. Where domains are restricted: host is one of them or a subdomain
   → `{Label} must be a link on one of: {domains}.`

### Date of birth
1. Not in the future → `Date of birth can't be in the future.`
2. Age 18 or over on today's date → `You must be 18 or older to use MindCare.`
3. Age 120 or under → `Enter a real date of birth (age 120 or under).`

### Numbers
Whole numbers unless stated. Out of range or not a number
→ `{Label} must be a whole number between {min} and {max}.` (decimals:
`{Label} must be a number between {min} and {max}.`)

### Choices
Only the listed values. DRF's messages: `"{value}" is not a valid choice.` /
`Choose a valid option.` (services). The frontends offer only the listed values
(dropdowns, radio buttons), so these normally never show.

### Password
Django's validators, run with the user's email and name so similarity is checked:
- `This password is too short. It must contain at least 8 characters.`
- `This password is too common.`
- `This password is entirely numeric.`
- `The password is too similar to the {email / full name}.`

The frontends check length (8+) and "not only digits" while typing. "Too common" and
"too similar" are checked only by the backend, and its message is shown.

### Unknown fields
Any key a serializer doesn't declare → `This field can't be set.`
(`RejectUnknownFieldsMixin`). List endpoints' query strings follow the same rule
(`RejectUnknownQueryKeysMixin`; `page` and `page_size` are always allowed) for the
6.7, 6.8 and 6.11 admin and community lists.

### Service number
Used for: helpline and hospital numbers (admin-entered), which include short codes
such as `1122` that E.164 refuses. Single-line normalisation.
1. Only digits, spaces, `+` and `-`
   → `{Label} can only contain digits, spaces, plus (+) and hyphens (-).`
2. Length 2–20 → `{Label} must be between 2 and 20 characters.`
3. At least 2 digits → `{Label} must contain at least 2 digits.`

### Message
Used for: patient ↔ psychologist messages (1–2000) and AI chat messages (6.7,
1–1000). Multi-line normalisation. Looser than free text so short replies ("ok",
"10?") work.
1. Length 1–2000 (chat: 1–1000) → `Message must be between 1 and 2000 characters.`
   (chat: `... 1 and 1000 characters.`)
2. No HTML (same test as free text) → `Message can't contain HTML tags.`
3. At least one letter or digit (not only spaces or symbols)
   → `Message must contain at least one letter or number.`

### Search text (query parameters)
Single-line normalisation, max 120 characters. Not stored, so no character rule.
(`GET /reference/cities/` rejects a null character with `Null characters are not
allowed.` instead of stripping it.)

### File uploads
Introduced with the storage foundation. Each upload field lists its allowed types; the
type is detected from the file's first bytes (magic bytes), never the extension or the
browser's content type. The stored name is a random UUID plus the detected extension;
the original filename is never used as a path.
- Wrong type → `{Label} must be one of: {types}.`
- Too big → `{Label} must be {max} MB or smaller.`
- Empty → `{Label} is empty.`
- Image that can't be decoded → `{Label} isn't a readable image.`
- Image with too many pixels (over 40 million) → `{Label} is too large in pixels.`

Images (JPG, PNG, WEBP) are re-encoded on the server, which removes EXIF data such
as GPS location. Audio types: MP3, M4A, OGG. Documents: PDF.

## Field table

| Field (API key) | Where | Label | Type | Required | Extra |
|---|---|---|---|---|---|
| `email` | register (all roles), login | Email | Email | yes | unique |
| `password` | register, login | Password | Password | yes | login: required only |
| `full_name` | register (all roles) | Full name | Person name | yes | |
| `is_adult_confirmed` | register | — | Choice (`true`) | yes | `You must confirm you are 18 or older.` |
| `profile.timezone` | register, profiles | Timezone | Choice (IANA) | yes | `'{value}' is not a recognised IANA timezone.`; set by the device / a dropdown |
| `profile.city`, `city` | psychologist and NGO register/profile, patient profile | City | Person name | psychologist/NGO yes; patient no | matched to an existing city, else created unverified |
| `profile.country`, `country` | profiles | Country | Choice (ISO code) | psychologist/NGO yes | |
| `date_of_birth` | patient profile | Date of birth | Date of birth | no | can be corrected, never cleared once set |
| `gender` | patient/psychologist profile | Gender | Choice | no | |
| `phone_number` | patient profile | Phone number | Phone | no | |
| `preferred_language` | patient profile | Preferred language | Choice | no | |
| `is_profile_public` | patient profile | — | Choice (true/false) | no | covers the real name and the photo |
| `photo` | patient / psychologist `me/photo/` (multipart) | Photo | File: JPG, PNG, WEBP; 5 MB; shrunk to 1024 px | yes (on PUT) | missing → `Choose a photo to upload.` |
| history `concerns` | patient `me/history/` | — | Choice (active specialization slugs), any number | no | |
| history `previous_diagnosis`, `current_medication` | patient `me/history/` | — | Choice (`yes`, `no`, `prefer_not_to_say`) | no | |
| history `previous_therapy` | patient `me/history/` | — | Choice (`yes`, `no`) | no | |
| history `notes` | patient `me/history/` | Notes | Free text 10–1000 | no | |
| `ahpc_registration_number` | psychologist register | AHPC registration number | Identifier | when `REQUIRE_AHPC_VERIFICATION` is on | missing → `Enter your AHPC registration number.`; locked after registration; a duplicate is accepted and flagged to the admin |
| `cnic` | psychologist register | CNIC / NICOP number | CNIC / NICOP | when `REQUIRE_AHPC_VERIFICATION` is on | missing → `Enter your CNIC or NICOP number.`; write-only |
| `checked_on_ahpc_portal` | admin approve | — | Choice (true/false) | psychologists, when the switch is on | `Tick 'Checked on AHPC portal' before approving a psychologist.`; `This application has no AHPC registration number.`; `Another verified psychologist already has this AHPC number.` |
| `registration_expiry_date` | admin approve | — | Date: today to 30 years ahead | no; only with the tick | `Choose an expiry date from today up to 30 years ahead. An expired registration can't be approved.` |
| `license_number` | psychologist register | License number | Identifier | yes | unique per issuing country; locked after registration |
| `license_issuing_country` | psychologist register | Issuing country | Choice | yes | locked |
| `license_issuing_authority` | psychologist register | Issuing authority | Organisation name | yes | locked |
| `qualifications` | psychologist register | Qualifications | Free text 10–1000 | yes | locked |
| `specializations` | psychologist register/profile | Specializations | Choice, at least 1 | yes | |
| `languages` | psychologist register/profile | Languages | Choice, at least 1 | yes | |
| `years_of_experience` | psychologist register/profile | Years of experience | Number 0–60 | yes | |
| `bio` | psychologist register/profile | Bio | Free text 30–2000 | no | |
| `license_document` | psychologist register (multipart) | License document | File: PDF, JPG, PNG; 5 MB | only when the server sets `REQUIRE_CREDENTIAL_DOCS` (off by default) | missing → `Upload your license document.` |
| `degree_document` | psychologist register (multipart) | Degree certificate | File: PDF, JPG, PNG; 5 MB | only when the server sets `REQUIRE_CREDENTIAL_DOCS` (off by default) | missing → `Upload your degree certificate.` |
| `other_documents` | psychologist register (multipart) | Other document | File: PDF, JPG, PNG; 5 MB; at most 3 | no | more than 3 → `Upload at most 3 other documents.` |
| `data` | psychologist register (multipart only) | — | JSON object (the register body) | yes, when sending multipart | otherwise → `Send the registration details as JSON in the 'data' field.` |
| `organization_name` | NGO register | Organisation name | Organisation name | yes | locked |
| `registration_number` | NGO register | Registration number | Identifier | yes | unique per country; locked |
| `registration_country` | NGO register | Registration country | Choice | yes | locked |
| `registering_authority` | NGO register | Registering authority | Organisation name | yes | locked |
| `official_phone` | NGO register/profile | Official phone | Phone | yes | |
| `official_email` | NGO register/profile | Official email | Email | yes | not unique |
| `website` | NGO register/profile | Website | HTTPS URL | no | any domain |
| `description` | NGO register/profile | Description | Free text 30–2000 | no | |
| `service_areas[].country` / `.city` | NGO register/profile | Country / City | Choice / Person name | country yes, city no | at least one area |
| `accepting` + `reason` | psychologist availability | — | Choice | reason required when off | |
| `reason` | decline / end relationship | — | Choice | decline no, end yes | |
| `psychologist` | patient request | — | Number ≥ 1 | yes | |
| `search` | directory, cities | Search | Search text | no | |
| AI form: `Age` | AI assessment | Age | Number 18–49 | yes | `Age must be a whole number between 18 and 49.` (the AI's supported range) |
| AI form: `Sleep Hours` | AI assessment | Sleep hours | Decimal 0–24 | yes | |
| AI form: `Physical Activity (hrs/week)` | AI assessment | Physical activity | Decimal 0–168 | yes | |
| AI form: `Heart Rate (bpm)` | AI assessment | Heart rate | Decimal 30–220 | yes | |
| AI form: `Breathing Rate (breaths/min)` | AI assessment | Breathing rate | Decimal 5–60 | yes | |
| AI form: `Therapy Sessions (per month)` | AI assessment | Therapy sessions | Decimal 0–31 | yes | |
| AI form: `Diet Quality (1-10)` | AI assessment | Diet quality | Decimal 1–10 | yes | |
| AI form: caffeine servings (4 fields) | AI assessment | Cups of coffee / Cups of tea / Energy drinks / Cans of soda | Number 0–20 | yes | |
| AI form: PSS answers (4 fields) | AI assessment | Stress question 1–4 | Number 0–4 (radio) | yes | |
| AI form: `Occupation`, `Family History of Anxiety` | AI assessment | — | Choice | yes | |
| AI form: `Gender` | AI assessment | — | Choice (`Female`, `Male`, `Other`) | no | may be null; only fills recommendation wording |
| AI form: `Alcohol Consumption (drinks/week)` | AI assessment | Alcohol consumption | Decimal 0–100 | no | may be null |
| `email` | `accounts/password/reset/`, `/reset/confirm/` | Email | Email | yes | not checked for existence; the request always answers 200 |
| `code` | `accounts/password/reset/confirm/` | — | Exactly 6 digits | yes | `Enter the 6-digit code from the email.`; any bad code → `That code is wrong or has expired. Request a new one.` |
| `new_password` | `accounts/password/reset/confirm/` | — | Password | yes | a rule failure doesn't use up the code |
| `current_password` | `accounts/password/change/` | — | Password (checked against the account) | yes | wrong → `Your current password is incorrect.` |
| `new_password` | `accounts/password/change/` | — | Password | yes | the same as the current one → `Choose a password different from your current one.` |
| new admin `email`, `full_name` | `accounts/admin/admins/` (super-admin) | Email / Full name | Email (unique) / Person name | yes | |
| `into` | `reference/admin/cities/{id}/merge/` | — | Number ≥ 1 (a city in the same country) | yes | `Choose a different city.`, `That city doesn't exist.`, `Choose a city in the same country.` |
| admin cities `status`, `country`, `search` | `reference/admin/cities/` (query) | — | Choice (`unverified`, `verified`, `all`) / 2-letter code / Search text | no | |
| admin psychologists `accepting`, `status`, `search` | `accounts/admin/psychologists/` (query) | — | true/false / Choice / Search text | no | |
| content `is_active` | `motivation/admin/...` (body and query) | — | true/false | no | |
| Dua `sort_order` | `motivation/admin/duas/` | Sort order | Number 0–32767 | no | |
| `audio` | `motivation/admin/duas/{id}/audio/` and `surahs/{id}/audio/` (multipart) | Recitation | File: MP3, M4A, OGG; 15 MB | yes (on PUT) | missing → `Choose an audio file to upload.` |
| Quote `text` | Django admin, `motivation/admin/quotes/` | Quote | Free text 10–500 | yes | |
| Quote `author` | Django admin, admin API | Author | Person name | no | |
| Quote `category` | Django admin, admin API | — | Choice | no | |
| Country / Language / Specialization `name` | Django admin | Name | Organisation name 2–100 | yes | |
| Country `code` | Django admin | — | 2 uppercase letters | yes | `Enter a two-letter ISO country code, e.g. PK.` |
| Language `code` | Django admin | — | 2 lowercase letters | yes | `Enter a two-letter ISO 639-1 code, e.g. ur.` |
| City `name` | Django admin | City | Person name | yes | |
| `opted_in` | patient `motivation/religious/preference/` | — | Choice (true/false) | yes | `false` deletes the opt-in |
| Dua `title` | Django admin, admin API | Title | Organisation name 2–120 | yes | |
| Dua `reference` | Django admin, admin API | Reference | Letters, numbers, spaces, `. : , ( ) ' -`, 3–60 | yes | `Reference can only contain letters, numbers, spaces and . : , ( ) ' - (3–60 characters), e.g. Quran 21:87.` |
| Dua / Surah `arabic` | Django admin, admin API | Arabic text | Free text 3–5000 (surah 3–50000) | yes | |
| Dua / Surah `translation` | Django admin, admin API | Translation | Free text 10–5000 (surah 10–50000) | yes | |
| Dua / Surah `transliteration` | Django admin, admin API | Transliteration | Free text 3–20000 | no | |
| Surah `number` | Django admin, admin API | Surah number | Number 1–114 | yes | unique |
| Surah `name_arabic` | Django admin, admin API | Arabic name | Free text 3–100 | yes | |
| Surah `name_english`, `name_meaning` | Django admin, admin API | English name / Meaning | Organisation name 2–100 | yes | |
| Surah `ayah_count` | Django admin, admin API | Ayah count | Number 1–286 | yes | |
| Recitation upload | Django admin (dua / surah) | Recitation | File: MP3, M4A, OGG; 15 MB | no | replaces the current audio |
| `latitude`, `longitude` | `emergency/sos/` | Latitude / Longitude | Decimal −90–90 / −180–180 | no | both or neither (`Send both latitude and longitude, or neither.`); a bad pair is dropped and never blocks the SOS; stored rounded to 3 decimals |
| contact `name` | `emergency/contacts/` | Name | Person name | yes | encrypted at rest |
| contact `relationship` | `emergency/contacts/` | — | Choice (`parent`, `sibling`, `spouse_partner`, `child`, `relative`, `friend`, `other`) | yes | |
| contact `email` | `emergency/contacts/` | Email | Email | yes | not unique; encrypted |
| contact `phone` | `emergency/contacts/` | Phone | Phone | no | encrypted |
| `consent_confirmed` | `emergency/contacts/` (POST) | — | Choice (`true`) | yes | `Confirm this person agreed to be your emergency contact.` |
| contact count | `emergency/contacts/` (POST) | — | at most 3 | — | `You can add up to 3 emergency contacts.` |
| `outcome` | `emergency/admin/sos/{id}/close/` | — | Choice (`patient_safe`, `contacted_patient`, `referred_emergency_services`, `false_alarm`, `unreachable`, `other`) | yes | |
| admin SOS `status` | `emergency/admin/sos/` (query) | — | Choice (`open`, `cancelled`, `followed_up`, `closed`) | no | |
| Helpline `name`, Hospital `name` | Django admin | Name | Organisation name | yes | |
| Helpline `number`, Hospital `phone` | Django admin | Number / Phone | Service number | yes | |
| Helpline `description` | Django admin | Description | Free text 10–300 | no | |
| Hospital `address` | Django admin | Address | Free text 10–300 | yes | |
| `mood` | `journals/check-ins/` | Mood | Number 1–5 | yes (on POST) | `Mood must be a whole number between 1 and 5.` |
| `tags` | `journals/check-ins/` | — | Choice (`calm`, `happy`, `grateful`, `hopeful`, `motivated`, `tired`, `anxious`, `stressed`, `sad`, `lonely`, `angry`, `overwhelmed`), at most 5, duplicates dropped | no | more than 5 → `Choose at most 5 feelings.` |
| `note` | `journals/check-ins/` | Note | Free text 10–500 | no | encrypted; private to the patient |
| one per day | `journals/check-ins/` (POST) | — | — | — | `You've already checked in today. Edit today's check-in instead.` |
| edit window | `journals/check-ins/{id}/` (PATCH) | — | — | — | `A check-in can only be edited on the day it was made.` |
| `days` | `journals/psychologist/patients/{id}/moods/` (query) | — | Choice (7, 30, 90) | no | default 30 |
| `session_minutes` | `appointments/psychologist/settings/` | — | Choice (30, 50, 60) | no | default 50 |
| `fee_pkr` | `appointments/psychologist/settings/` | Session fee | Number 100–100000 (PKR) | needed to be bookable | `Session fee must be a whole number between 100 and 100000.` |
| `video_link` (old field) | `appointments/psychologist/settings/` | Video link | HTTPS URL, domains `zoom.us`, `meet.google.com` | no | saved under that provider |
| `zoom_link`, `google_meet_link`, `teams_link` | `appointments/psychologist/settings/` | Zoom link / Google Meet link / Teams link | HTTPS URL on `zoom.us` / `meet.google.com` / `teams.microsoft.com`, `teams.live.com` (Teams: up to 500 characters) | no | encrypted; empty clears |
| `default_provider`, `provider` | settings; `sessions/{id}/confirm/`, `/propose/` | — | Choice (`zoom`, `google_meet`, `teams`, `jitsi`) | no | no link for it → `Add your {provider} link before confirming sessions, or choose Jitsi.` |
| `from`, `to` | `appointments/psychologist/calendar/` (query) | — | Date; `to` ≥ `from`; `from` at most 13 months back, `to` at most 6 months ahead | yes | `The end date can't be before the start date.`, `You can look back 13 months.`, `You can look 6 months ahead.` |
| `date`, `start_time`, `end_time`, `status` | `appointments/psychologist/calendar/slots/` (PUT) | — | Date today to 365 days ahead; `HH:MM` quarter hours; Choice (`open`, `closed`, `break`) | yes | `Times must be on the quarter hour (e.g. 09:00, 09:15).`, `End time must be after the start time.`, `You have a session on {date} at that time. Cancel or move it first.` |
| `start_date`, `weeks`, `slots[]` | `appointments/psychologist/calendar/pattern/` (POST) | Weeks | Date; Number 1–26 ending within 365 days; 1–112 ranges of `weekday` 0–6, `start_time`, `end_time`, `status` | yes | `Working hours on the same day can't overlap.`, `A pattern can have at most 112 ranges.`, `The pattern must end within the next 365 days.` |
| `start_date`, `end_date`, `label` | `appointments/psychologist/calendar/leave/` (POST) | — | Dates today to 365 days ahead; Choice (`leave`, `vacation`, `sick`) | yes | `That date is in the past.`, `The last day can't be before the first day.`, `You already have time off on some of those days.`, `You have sessions on those days. Cancel or move them first.`; patient booking there → `Your psychologist is away on that date. Pick another slot.` |
| `closed`, `intervals` | `appointments/psychologist/calendar/overrides/{date}/` (PUT) | — | `closed: true` or 1-3 intervals (`HH:MM`, window rules); date today to 365 days ahead | one of them | `Send either closed: true or at least one interval.`, `That date is in the past.` |
| `starts_at`, `ends_at` | `appointments/psychologist/calendar/blocks/` (POST) | — | Future date-time within 365 days; 15 minutes to 12 hours | `starts_at` | `You can only block a future time.`, `A blocked slot must be between 15 minutes and 12 hours.`, `You have a session at that time. Cancel or move it first.`, `That time is already blocked.` |
| `windows[]` | `appointments/psychologist/working-hours/` (PUT) | — | at most 21; `weekday` Choice 0–6 (Monday = 0), `start_time` / `end_time` `HH:MM` | yes (may be empty) | `Times must be on the quarter hour (e.g. 09:00, 09:15).`, `End time must be after the start time.`, `Each window must fit at least one session.`, `Working hours on the same day can't overlap.`, `You can set at most 3 windows per day.` |
| `date` | `appointments/psychologist/days-off/` | — | Date (psychologist's local day) | yes | `A day off can't be in the past.`, `Choose a day within the next 365 days.`, `That day is already a day off.`, `You have sessions on that day. Cancel or move them first.` |
| `starts_at` | `appointments/sessions/` (POST), `psychologist/sessions/{id}/propose/` | — | ISO 8601 date-time with offset; one of the free slots | yes | `Book at least 12 hours ahead.`, `You can book up to 30 days ahead.`, `That time isn't available any more. Pick another slot.`, `Choose a different time from the current one.` |
| upcoming limit | `appointments/sessions/` (POST) | — | — | — | `You can have at most 2 upcoming sessions.` |
| `outcome` | `appointments/psychologist/sessions/{id}/outcome/` | — | Choice (`completed`, `no_show`) | yes | before the session ends → `You can mark the outcome once a confirmed session has ended.` |
| `view` | `appointments/psychologist/sessions/` (query) | — | Choice (`requests`, `upcoming`, `past`) | no | default `upcoming` |
| `observations`, `interventions`, `plan` | `clinical-notes/patients/{id}/notes/` | Observations / Interventions / Plan | Free text 10–5000 | no | encrypted; `""` clears a section while the note is editable |
| `progress_rating` | `clinical-notes/patients/{id}/notes/` | Progress | Number 1–10 | no | `Progress must be a whole number between 1 and 10.` |
| `risk_level` | `clinical-notes/patients/{id}/notes/` | — | Choice (`low`, `medium`, `high`) | no | encrypted |
| at least one | `clinical-notes/patients/{id}/notes/` | — | — | — | `Write at least one section or add a progress rating or risk level.` |
| `session` | `clinical-notes/patients/{id}/notes/` (POST) | — | Number ≥ 1: one of the pair's confirmed / completed / no-show sessions | no | `Choose one of this patient's confirmed or past sessions.`; `This session already has a note. Open it instead.` |
| edit window | `clinical-notes/patients/{id}/notes/{note}/` (PATCH) | — | — | — | after 24 h → `This note is locked (24 hours after it was written). Add an addendum instead.` |
| addendum `text` | `clinical-notes/.../notes/{note}/addenda/` | Addendum | Free text 10–5000 | yes | encrypted; can't be edited |
| summary `text` | `clinical-notes/patients/{id}/summary/` (PUT) | Summary | Free text 10–2000 | yes | encrypted; the patient sees it |
| `body` | `messaging/conversations/{id}/messages/` (POST) | Message | Message 1–2000 | yes | encrypted; missing → `Write a message.` |
| `before`, `limit` | `messaging/conversations/{id}/messages/` (query) | — | Number ≥ 1 / Number 1–50 | no | default limit 30 |
| delete window | `messaging/.../messages/{id}/` (DELETE) | — | — | — | `Messages can only be deleted within 5 minutes of sending.`, `This message was already deleted.`, someone else's → 403 `You can only delete your own messages.` |
| `unread` | `notifications/` (query) | — | true/false | no | `Must be a valid boolean.` |
| `type` | `notifications/` (query) | — | Choice (the notification types in `docs/handoff/notifications.md`) | no | |
| body | `notifications/{id}/read/`, `notifications/read-all/` (POST) | — | empty | — | any key → `This field can't be set.` |
| goal `title`, task `title` | `recommendations/psychologist/patients/{id}/care-plan/goals/`, `.../goals/{id}/tasks/` | Title | Free text 3–120, single line | yes (on POST) | encrypted |
| goal `description` | care-plan goals | Description | Free text 10–1000 | no | encrypted; `""` clears it |
| goal `category` | care-plan goals | — | Choice (`exercise`, `sleep`, `diet`, `mindfulness`, `social`, `therapy_homework`, `other`) | yes (on POST) | |
| goal `target_date` | care-plan goals | — | Date, today to one year ahead (patient's local day) | no | `Target date must be between today and one year from now.`; only checked when it changes |
| goal `status` | care-plan goals (PATCH) | — | Choice (`active`, `achieved`, `dropped`) | no | never deleted |
| task `instructions` | care-plan tasks | Instructions | Free text 10–1000 | no | encrypted |
| task `frequency` | care-plan tasks | — | Choice (`once`, `daily`, `weekly`) | yes (on POST) | |
| task `times_per_week` | care-plan tasks | Times per week | Number 1–7 | weekly only | weekly without it → `Choose how many times a week (1 to 7).`; other frequencies → `Times per week is only for weekly tasks.` |
| task `start_date`, `end_date` | care-plan tasks | — | Date, today to one year ahead | no | `Dates must be between today and one year from now.` (only when changed); `End date can't be before the start date.` |
| task `status` | care-plan tasks (PATCH) | — | Choice (`active`, `archived`) | no | never deleted |
| care-plan limits | care-plan goals / tasks | — | — | — | `A care plan can have at most 10 active goals.`, `A goal can have at most 10 active tasks.`, `A care plan can have at most 30 active tasks.`, `You can only add tasks to an active goal.` |
| completion `local_date` | `recommendations/care-plans/{id}/tasks/{task}/completions/` | — | Date: today or yesterday (patient's local day) | no (default today) | `You can mark a task done for today or yesterday only.`, `This task isn't scheduled for that day.` |
| completion `note` | care-plan completions | Note | Free text 10–500 | no | encrypted; the current psychologist reads it |
| completion `difficulty` | care-plan completions | Difficulty | Number 1–5 | no | |
| completion rules | care-plan completions | — | — | — | `You've already marked this task done for that day.`, `This one-off task is already done.`, `This task isn't active any more.`; read-only plan → 403 `This care plan is read-only because care with this psychologist has ended or is paused.`; undo after the day → `You can only undo a completion on the day you marked it.` |
| `days` | care-plan `completions/` (query, both sides) | — | Choice (7, 30, 90) | no | default 30 |
| journal `title` | `journals/entries/` | Title | Free text 3–120, single line | no | encrypted |
| journal `body` | `journals/entries/` | Entry | Free text 10–10000 | yes (on POST) | encrypted; missing → `Write something in your entry.` |
| journal `tags` | `journals/entries/` | — | Choice (the 12 check-in feelings), at most 5, duplicates dropped | no | encrypted; more than 5 → `Choose at most 5 feelings.` |
| journal `check_in` | `journals/entries/` | — | Number ≥ 1: your check-in from the entry's local day, or null | no | `Choose your mood check-in from the same day as this entry.` |
| entries per day | `journals/entries/` (POST) | — | at most 20 per local day | — | `You can write at most 20 journal entries a day.` |
| `date_from`, `date_to`, `tag` | `journals/entries/` (query) | — | Date / Date / Choice (feelings) | no | `The start date must be on or before the end date.` |
| `period` | `reports/psychologist/patients/{id}/report/` (query) | — | Choice (`week`, `month`, `custom`) | no | default `week` |
| `start` | report (query) | — | Date (patient's local day) | custom yes; else no | week / month: any day in it, default the current one. Custom without both → `Choose a start and an end date for a custom period.`; after today → `The period can't start in the future.`; ending before care started → `Choose a period after care with this patient started on {YYYY-MM-DD}.` |
| `end` | report (query) | — | Date (patient's local day) | custom only | with week / month → `An end date is only for custom periods.`; `The end date can't be before the start date.`; longer than 183 days → `A custom period can be at most 183 days.` |
| unknown query keys | report (query) | — | — | — | `This field can't be set.` |
| `kind` | `wellness/admin/items/` | — | Choice (`article`, `practice`, `routine`) | yes (on POST) | |
| `category` | `wellness/admin/items/`, `wellness/items/` (query) | — | Choice (`nutrition`, `exercise`, `yoga`, `stress_reduction`, `mindfulness`, `relaxation`, `sleep`) | admin POST yes; query no | |
| `title` | `wellness/admin/items/` | Title | Free text 3–120, single line | yes (on POST) | |
| `summary` | `wellness/admin/items/` | Summary | Free text 10–300 | yes (on POST) | |
| `body` | `wellness/admin/items/` | Body | Free text 30–20000 | articles yes | articles without it → `Write the article text.` |
| `steps[]` | `wellness/admin/items/` | Step | Free text 3–500 each, single line; at most 20 | practices and routines: at least 1 | `Add at most 20 steps.`; missing → `Add at least one step.` |
| `duration_minutes` | `wellness/admin/items/` | Duration | Number 1–180 | yes (on POST) | |
| `difficulty` | `wellness/admin/items/`, `wellness/items/` (query) | — | Choice (`gentle`, `moderate`, `demanding`) | no | default `gentle` |
| `safety_note` | `wellness/admin/items/` | Safety note | Free text 10–500 | no | |
| `source` | `wellness/admin/items/` | Source | Free text 3–200, single line | no | |
| `video_url` | `wellness/admin/items/` | Video link | HTTPS URL, domains `youtube.com`, `youtu.be`, `vimeo.com` | no | `""` clears it |
| breathing pattern | `wellness/admin/items/` | Breath in / Hold / Breath out / Hold after breathing out | Number 1–20 / 0–20 / 1–20 / 0–20 | no | all four or none → `Set all four breathing times, or none.`; not a practice → `A breathing pattern is only for practices.` |
| `sort_order` | `wellness/admin/items/` | Sort order | Number 0–32767 | no | |
| `is_published` | `wellness/admin/items/` (body and query) | — | true/false | no | new items default `false` |
| `image` | `wellness/admin/items/{id}/image/` (multipart) | Cover image | File: JPG, PNG, WEBP; 5 MB; shrunk to 1600 px | yes (on PUT) | missing → `Choose an image to upload.` |
| `audio` | `wellness/admin/items/{id}/audio/` (multipart) | Audio | File: MP3, M4A, OGG; 15 MB | yes (on PUT) | missing → `Choose an audio file to upload.` |
| delete | `wellness/admin/items/{id}/` (DELETE) | — | — | — | ever linked to a care plan → `This item has been used in a care plan. Hide it instead.` |
| `kind`, `max_duration`, `search` | `wellness/items/` (query) | — / Maximum duration / Search | Choice / Number 1–180 / Search text | no | |
| favourites | `wellness/items/{id}/favourite/` (PUT) | — | — | — | more than 200 → `You can save up to 200 items.`; unpublished → 404 |
| task `content` | care-plan tasks (POST, PATCH) | — | Number ≥ 1: a published wellness item, or null | no | `Choose a published item from the wellness library.`; null clears it |
| `check_in_reminders`, `care_plan_reminders`, `session_reminder_emails` | `notifications/preferences/` (PATCH) | — | Choice (true/false) | no (any subset) | `Must be a valid boolean.`; any other key → `This field can't be set.` |
| `--only` | `manage.py send_reminders` / `run_maintenance` (command option) | — | Comma-separated Choice (`sessions`, `care_requests`, `care_plan`, `check_in` / `notifications`, `sos_locations`, `reset_codes`, `sent_reminders`, `community_content`) or `all` | no | `Unknown job(s): {names}. Choose from: {jobs}.` |
| `story` | `communities/applications/` | Story | Free text 100–3000 | yes | encrypted; private profile → `Make your profile public before applying to create communities. Your real name is shown on communities you create.` |
| `motivation` | `communities/applications/` | Motivation | Free text 20–1000 | yes | encrypted |
| `reason` | `communities/admin/applications/{id}/reject/`, `/revoke/` | Reason | Free text 10–500 | no | shown to the applicant |
| `name` | `communities/` (POST) | Community name | Organisation name 3–60 | yes | unique ignoring case → `A community with this name already exists.`; fourth open community → `You can run at most 3 open communities. Close one first.` |
| `description` | `communities/` (POST) | Description | Free text 10–1000 | yes | |
| `topic` | `communities/` (body and query) | — | Choice (13 topics, `docs/handoff/community.md`) | body yes; query no | |
| `search`, `joined`, `status` | community lists (query) | — | Search text / true-false / Choice | no | |
| `body` | `communities/{id}/posts/` | Post | Message rule, 1–2000 | yes | encrypted |
| `body` | `communities/posts/{id}/comments/` | Comment | Message rule, 1–1000 | yes | encrypted |
| `is_anonymous` | posts and comments | — | true/false | no | default `true`; `false` with a private profile → `Make your profile public to post under your real name.` |
| `kind` | `posts/{id}/reactions/{kind}/` | — | Choice (`heart`, `hug`) | yes | `Choose heart or hug.` |
| `activity_type` | `communities/{id}/activities/` | — | Choice (`walk`, `coffee`, `meal`, `hike`, `other`) | yes | |
| `title` | activities | Title | Free text 3–80, single line | yes | |
| `description` | activities | Description | Free text 10–1000 | yes | encrypted |
| `meeting_place` | activities | Meeting place | Free text 5–200 | yes | encrypted |
| `city` | activities | — | Id of a verified city | yes | `Choose a city from the list.` |
| `starts_at` | activities | — | Date and time, 1 hour to 90 days ahead | yes | `Choose a time at least 1 hour from now and no more than 90 days ahead.` |
| `spots` | activities | Spots | Whole number 2–50 | yes | |
| `when` | activities (query) | — | Choice (`upcoming`, `past`) | no | default `upcoming` |
| `target`, `id` | `communities/reports/` | — | Choice (`post`, `comment`, `activity`, `community`) + number ≥ 1 | yes | your own → `You can't report your own content.`; twice → `You've already reported this.` |
| `reason` | `communities/reports/`, `remove-and-ban/` | — | Choice (9 reasons, `docs/handoff/community.md`) | yes | |
| `description` | `communities/reports/` | Description | Free text 10–1000 | no | encrypted |
| `days` | `moderation/admin/content-cases/{id}/remove-and-ban/` | — | Choice (7, 15, 30) | yes | `Choose 7, 15 or 30 days.` |
| `reason` | `payments/admin/{id}/refund/` | — | Choice (`service_not_provided`, `payment_error`, `complaint_upheld`, `other`) | yes | |
| `status` | `payments/admin/` (query) | — | Choice (`awaiting_confirmation`, `paid`, `refund_pending`, `refunded`, `refund_failed`) | no | |
| `proof` | `payments/{id}/proof/` (multipart) | Screenshot | File: JPG, PNG, WEBP; 5 MB; shrunk to 2000 px; EXIF removed | yes | missing → `Choose a screenshot to upload.`; only while the payment waits for payment or confirmation (`You can't upload a screenshot for this payment now.`) |
| `received_amount_pkr` | `payments/admin/{id}/confirm/` | Amount received | Number 1–1000000 | yes | must equal the session fee → `The amount received must match the session fee.` |
| `reason` | `payments/admin/{id}/reject/` | — | Choice (`amount_not_received`, `wrong_amount`, `unreadable_proof`, `wrong_reference`, `other`) | yes | |
| method `account_title`, `account_number` | Django admin (payment method details) | Account title / Account number | Organisation name / Identifier | yes | `kind` is JazzCash, Easypaisa, NayaPay, Raast or bank transfer; `is_demo` marks fake details |
| QR image | Django admin (payment method details) | QR image | File: JPG, PNG, WEBP; 5 MB; shrunk to 1000 px | no | |
| body | `payments/sessions/{id}/manual/` (POST) | — | empty | — | the amount comes from the session |
| body | `payments/sessions/{id}/checkout/`, `/refresh/` | — | empty | — | amounts come from the session, never the client |
| `enabled` | `rewards/me/settings/` (PATCH) | — | Boolean | yes | |
| `voucher_id` | `payments/sessions/{id}/checkout/`, `/manual/` | — | Whole number ≥ 1 | no | must be your own, unused, unexpired voucher → `This reward can't be used.` |
| `points` | Django admin (points correction) | Points | Whole number −1000 to 1000, not 0 | yes | |
| `reason` | Django admin (points correction) | Reason | Free text 10–200 | yes | `Enter a reason.` when empty |
| body | `rewards/me/wellness/{item_id}/done/` (POST) | — | empty | — | the points come from the server |
| AI draft form (all AI form keys except `Age`) | `recommendations/psychologist/patients/{id}/ai-drafts/` (POST) | as the AI form above | as above | as above | `Age` is refused (`This field can't be set.`): it comes from the patient's date of birth; no date of birth → `AI recommendations aren't available for this patient: there is no date of birth on file. Write the plan yourself in the care plan.`; outside 18-49 → `AI recommendations are only available for patients aged 18 to 49, the range the AI is validated for. Write the plan yourself in the care plan.`; an open draft → `This patient already has an open AI draft. Approve, reject or discard it first.` |
| draft `items[]` | `.../ai-drafts/{draft}/` (PATCH) | Title / Instructions / Times per week | `category` Choice (`exercise`, `sleep`, `diet`); `title` Free text 3-120 single line; `instructions` Free text 10-1000 (may be empty); `frequency` Choice (`once`, `daily`, `weekly`); `times_per_week` Number 1-7; `source_index` whole number ≥ 0, optional (the AI suggestion it came from; null for an added item; a missing or non-existent or repeated one → `An item points to an AI suggestion that doesn't exist or is used twice.`) | the whole list replaces the current one | weekly without times → `Choose how many times a week (1 to 7).`; times on another frequency → `Times per week is only for weekly tasks.`; more than 10 in a category or 30 in total → `A draft can have at most 10 items per category and 30 in total.`; approving none → `Keep at least one item before approving.`; finalised → `This draft is no longer open.`; past 30 days → `This draft has expired. Generate a new one.` |
| draft `reason`, `note` | `.../ai-drafts/{draft}/reject/` | Note | `reason` Choice (`not_appropriate`, `too_generic`, `conflicts_with_care`, `other`); `note` Free text 10-500 | reason yes, note no | encrypted; never exported for training |
| `granted` | patient `recommendations/patient/ai-training-consent/` (PUT) | — | Boolean | yes | off by default; withdrawing leaves every earlier draft out of any future export |
| chat `text` | `chat/conversations/{id}/messages/` (POST) | Message | Message 1–1000 | yes | encrypted; missing → `Write a message.`; closed or full (50 messages) → `This conversation has ended. Start a new one.`; last message still unanswered → `Aida hasn't answered your last message yet. Send it again first.`; 20 per 10 minutes and 100 a day → 429 |
| chat `version` | `chat/notice/` (POST) | — | Text, must equal the current notice version | yes | old version → `This notice has been updated. Please read it again.`; chatting without accepting → 409 `Please read and accept the chat notice first.` |
| chat `tone` | `chat/preferences/` (PUT) | — | Choice (`gentle`, `direct`, `playful`, `analytical`) | yes | style only, never the safety wording |
| new conversation | `chat/conversations/` (POST) | — | empty body | — | more than 5 started in 24 hours → `You can start up to 5 conversations a day.` |
| retry | `chat/conversations/{id}/retry/` (POST) | — | empty body | — | nothing unanswered → `There is no unanswered message to send again.` |
| `latitude`, `longitude` | `chat/conversations/{id}/sos/` | as `emergency/sos/` | as `emergency/sos/` | no | never blocks the SOS, like `emergency/sos/` |
| `level`, `status` | admin `chat/admin/flags/` (query) | — | Choice (`concern`, `crisis`; default `crisis`) / Choice (`open`, `reviewed`) | no | |

### Integration gaps (2026-12-27)

| Field | Where | Label | Rule | Required | Messages |
|---|---|---|---|---|---|
| `email` | register (all roles), sign-up code, NGO `official_email`, Django admin user form | Email | Email, and the domain must accept mail and not be a disposable one. A failed lookup allows | yes | `This email domain can't receive mail`, `Temporary email addresses aren't allowed` |
| `email`, `role` | `accounts/register/email-code/` | Email / — | Email / Choice (`patient`, `psychologist`, `ngo`) | `email` only | 3 per address per hour (429) |
| `code` | `accounts/register/email-code/verify/` | — | Exactly 6 digits, 15 minutes, 5 wrong tries | yes | `That code is wrong or has expired.` |
| `email_code` | `accounts/register/` while the code is on | — | As above | yes | `Verify your email again.` |
| Hospital `opening_hours` | admin hospitals API, Django admin | Opening hours | 2-100 characters | no | |
| Hospital `latitude`, `longitude` | admin hospitals API, Django admin | — | -90 to 90 / -180 to 180, both or neither | no | |
| `is_active`, `country`, `city`, `search` | `emergency/admin/...` (query) | — | true/false / code / id / Search text | no | |
| `note` | `appointments/sessions/{id}/cancel/` | Note | Free text 2-500, encrypted | no | |
| `starts_at` | `appointments/sessions/{id}/reschedule/` | — | A free slot, 12 hours to 30 days ahead, not the current time | yes | `This session can't be rescheduled any more.`, `A confirmed session can only be moved 24 hours or more ahead.`, `This session has a payment. Cancel it (it's refunded) and book a new time.` |
| `mood` | `journals/entries/` | Mood | Number 1-5 | no | may be null |
| `days`, `weeks` | `accounts/admin/overview/` (query) | — | 7, 30, 90 (default 30) / 4, 12, 26, 52 (default 12) | no | |
| `search` | `relationships/patients/` (query) | — | Search text, matched on the patient's name | no | |
| `password` | `patients/me/export/`, `patients/me/deletion-request/` | — | The account's password | yes | `Your password is incorrect.` |
| (one open request) | `patients/me/deletion-request/` | — | — | — | `You've already asked us to delete your account.` |
| `confirm` | `patients/admin/deletion-requests/{id}/complete/` | — | Must be true | yes | `Confirm that this can't be undone.` |
| `status` | `patients/admin/deletion-requests/` (query) | — | `open` (default), `completed`, `declined`, `withdrawn` | no | |

### Psychologists in communities, public profiles and enquiries (2026-12-29)

| Field | Where | Label | Rule | Required | Messages |
|---|---|---|---|---|---|
| `is_anonymous` | posts and comments, psychologist | — | omitted or `false` | no | `true` → `Psychologists always post under their real name.` |
| `target` | `communities/reports/`, psychologist | — | Choice (`post`) | yes | `Psychologists can report posts.` |
| `is_profile_public` | `psychologists/me/` (PATCH) | — | Choice (true/false) | no | default `false` |
| `psychologist` | `messaging/enquiries/` (POST) | — | Number ≥ 1: a public profile | yes | `This psychologist isn't available.` |
| `body` | `messaging/enquiries/`, `.../{id}/messages/` | Message | Message 1–1000 | yes | encrypted; missing → `Write a message.` |
| open enquiry | `messaging/enquiries/` (POST) | — | one per psychologist | — | `You already have an open enquiry with this psychologist.`; in care → `You're already in care with this psychologist. Use your conversation.` |
| new enquiries | `messaging/enquiries/` (POST) | — | at most 3 in 24 hours | — | `You can send at most 3 new enquiries a day.` |
| after a decline | `messaging/enquiries/` (POST) | — | 30 days | — | `You can send this psychologist another enquiry on {date}.` |
| patient replies | `.../{id}/messages/` | — | at most 3 without a reply; 30 per enquiry | — | `Wait for a reply before sending more.`, `This enquiry has reached its limit.`, declined / blocked / in care → `This enquiry is closed.` |
| body | `.../{id}/decline/`, `/block/`, `/care-request/` | — | empty | — | any key → `This field can't be set.` |

### Workflow pack (2026-12-29)

| Field | Where | Label | Rule | Required | Messages |
|---|---|---|---|---|---|
| `contact_phone` | NGO register, `ngo/me/`, `ngo/admin/ngos/{id}/` | Contact phone | Pakistani mobile (`+92 3…`) or landline (`+92 2…`, `+92 4-9…`); local `0…` form accepted; stored E.164 | register: only with `REQUIRE_NGO_CONTACT` (or a Pakistani `official_phone`) | `Enter a Pakistani mobile or landline number (e.g. 03001234567 or 0421234567).` |
| `coverage.nationwide` | as above | — | true/false; true excludes provinces and cities | one of the three | `Nationwide coverage can't list provinces or cities.`, `Choose nationwide, at least one province or at least one city.` |
| `coverage.provinces` | as above | — | Province codes from `reference/provinces/`, at most 20 | | `Choose provinces from the list.` |
| `coverage.cities` | as above | — | Ids of verified Pakistani cities, at most 200 | | `Choose cities from the list.` |
| `official_phone` | NGO register | Official phone | Phone | yes, unless `contact_phone` is sent | |
| `service_areas` | NGO register | — | Older form of coverage; not together with `coverage`; must include Pakistan only with `REQUIRE_NGO_CONTACT` | yes, unless `coverage` is sent | `Send either coverage or service_areas, not both.` |
| `missing` | `ngo/admin/ngos/` (query) | — | true/false | no | |
| Province `name`, `code` | Django admin | Name | Organisation name 2-100; slug | yes | |
| City `latitude`, `longitude` | Django admin | — | -90 to 90 / -180 to 180 | no | |
| `token` | `accounts/admin/activate/` | — | Text, at most 128 | yes | `This link is invalid or has expired. Ask a super-admin to send a new one.` |
| `new_password` | `accounts/admin/activate/` | — | Password | yes | |
| `name` | `contact/` | Name | Person name, at most 60 | yes | |
| `email` | `contact/` | Email | Email | yes | |
| `topic` | `contact/` | — | Choice (`General question`, `Therapy & sessions`, `Partnerships`, `Press`, `Feedback`) | yes | |
| `message` | `contact/` | Message | Free text 10-1000, encrypted | yes | |
| `website` | `contact/` | — | Honeypot, at most 200; anything in it is discarded | no | |
| `reward_notifications`, `community_notifications`, `aida_check_ins`, `product_updates` | `notifications/preferences/` (PATCH) | — | true/false | no | |
| share / unshare | `journals/entries/{id}/share/` (POST, DELETE) | — | empty body | — | `You need a current psychologist to share an entry.` |
