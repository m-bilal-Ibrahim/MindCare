# Handoff: AI social anxiety assessment with recommendations (psychologist, Web)

Implements `MindCare Web/docs/ai-recommendations-api-contract.md` (on the
`web/ai-recommendations` branch) exactly. **No Web change is needed**: that branch
already reads the new fields when they are present.

## Endpoint

`POST /api/v1/ai/anxiety-prediction/`. Unchanged URL. Bearer JWT of an **approved,
active psychologist** (anyone else gets 403). Throttle `ai_prediction`, 20/min per
user. Nothing is stored or logged.

### Request
The 17 existing keys, plus two **optional** ones (send them only if the psychologist
filled them in; `null` is also accepted):

| Key | Type | Rule |
|---|---|---|
| `Gender` | string | `Female`, `Male` or `Other` |
| `Alcohol Consumption (drinks/week)` | number | 0–100 |

Bounds and messages for all keys: `docs/validation-rules.md` (AI form rows).

### What the model predicts
**Self-rated social anxiety** (Low / Medium / High). Call it "social anxiety" on every
screen, never just "anxiety" or a diagnosis. The URL keeps its old name.

### Response 200
Full example (the AI's `/patient-summary` answer, returned unchanged):

```json
{
  "caveat": "Estimated severity and recommendation are a best-guess reconstruction (...) not validated clinical advice.",
  "predicted_class": "Medium",
  "probabilities": {"Low": 0.31, "Medium": 0.67, "High": 0.02},
  "uncertainty_flag": false,
  "warnings": [],
  "estimated_caffeine_mg": 285.0,
  "estimated_stress_level": 6,
  "confidence": 0.67,
  "confidence_label": "borderline",
  "borderline_reasons": ["top two classes are close"],
  "borderline_between": ["Low", "Medium"],
  "estimated_severity_tier": "Moderate (5-6)",
  "severity_tier_basis": {
    "method": "most common tier for this predicted level and stress level in the data",
    "share_of_matching_patients": 0.8493,
    "matching_patients": 657
  },
  "recommendation_bundle": {
    "exercises": "4-7-8 Breathing 3x/day 5 min each; ...",
    "sleep_schedule": "Target: 8 hrs/night; ...",
    "nutrition": "Protein: 50 g/day; ..."
  }
}
```

#### Every response field
From `AnxietyPredictionResponseSerializer` (`apps/ai/api/serializers.py`), which
documents the AI's answer; the backend passes it through unchanged. All fields are
always present.

| Field | Type | Notes |
|---|---|---|
| `caveat` | string | Show first: the tier and bundle are an estimate for clinician review, not validated advice |
| `predicted_class` | string | `Low`, `Medium` or `High`: predicted self-rated social anxiety |
| `probabilities` | object | `Low`, `Medium`, `High`: each a number (0–1) |
| `uncertainty_flag` | boolean | `true` when P(High) ≥ 0.025: recommend priority review |
| `warnings` | array of string | May be empty |
| `estimated_caffeine_mg` | number | From the four caffeine servings |
| `estimated_stress_level` | integer | From the four stress answers |
| `confidence` | number | 0–1 |
| `confidence_label` | string | `confident` or `borderline` |
| `borderline_reasons` | array of string | Empty when confident |
| `borderline_between` | array of string, or `null` | The two close classes, e.g. `["Low", "Medium"]` |
| `estimated_severity_tier` | string | `Minimal (1-2)`, `Mild (3-4)`, `Moderate (5-6)`, `High (7-8)` or `Severe (9-10)`. An estimate, not a model prediction |
| `severity_tier_basis` | object | See below |
| `severity_tier_basis.method` | string | How the tier was picked |
| `severity_tier_basis.share_of_matching_patients` | number (0–1), or `null` | |
| `severity_tier_basis.matching_patients` | integer | |
| `recommendation_bundle` | object | The dataset's template text for the estimated tier; decision support only, never sent to a patient without review |
| `recommendation_bundle.exercises` | string | Free text, `;`-separated items |
| `recommendation_bundle.sleep_schedule` | string | Free text, `;`-separated items |
| `recommendation_bundle.nutrition` | string | Free text, `;`-separated items |

The `;`-separated layout is the AI's current template text, not a contract: display
each bundle string as text; splitting on `;` for a list is a presentation choice.

### Errors

| Status | Body | When |
|---|---|---|
| 400 | `{"<key>": ["<message>"]}` | Invalid input, e.g. `{"Age": ["Age must be a whole number between 18 and 49."]}` |
| 400 | `{"detail": "<the AI's explanation>"}` | The AI refused the input, e.g. an implausible caffeine total |
| 401 | — | Missing or expired token (refresh, then sign in) |
| 403 | `{"detail": ...}` | Not an approved, active psychologist |
| 429 | `{"detail": ...}` | More than 20 requests a minute |
| 503 | `{"detail": "The AI service is waking up. Please try again in a minute."}` | The AI service is asleep (Render cold start) or unreachable: retry |

## Screen
**Web → therapist console → AI assessment** (`AiAssessmentPage.tsx`). Show `caveat`
first, label the tier "Estimated, not predicted", then the three bundle sections.
Psychologist-facing only: never show any of this to a patient.

## Merge order
Merge `web/ai-recommendations` right after this backend PR is deployed.

---

# Part 2 (6.6): AI drafts for a patient, approved into the care plan

Decisions: `docs/decisions.md` (2026-12-08). The stateless endpoint above is unchanged and
still useful as a scratch assessment. Everything below is **psychologist-facing (Web)**
except the consent switch, which is the patient's (App). **The patient never receives a draft
or any AI text**: they only see the care-plan goals and tasks created when you approve.

## Psychologist (MindCare Web)

Base: `/api/v1/recommendations/psychologist/patients/{relationship_id}/ai-drafts/`
(`relationship_id` is the id from the current-patients list, as for the care plan). Approved,
active psychologists only; not your current patient → 404; every read and write is audited.

| Method | Path | What |
|---|---|---|
| POST | `` | Generate a draft. Body: the AI form **without `Age`** (the backend uses the patient's date of birth). 201 → draft detail |
| GET | `` | Every draft for this patient (id, status, predicted class, tier, dates), newest first |
| GET | `{id}/` | Detail: `assessment` (the AI's answer, same shape as the scratch endpoint), `input`, `suggested_items` (never changes), `items` (your edit), `final_items`, `change_summary`, `reject_reason` |
| PATCH | `{id}/` | `{"items": [...]}` replaces the current items (edit, drop, add). Open drafts only |
| POST | `{id}/approve/` | No body. Lands one care-plan goal per category and one task per item |
| POST | `{id}/reject/` | `{"reason": "...", "note": "..."}`; `reason` required, `note` optional (10-500 characters) |
| DELETE | `{id}/` | Discard an open draft (e.g. wrong form). 204 |

Statuses: `draft`, `approved`, `rejected`, `discarded`, `expired` (30 days). One open draft per
patient at a time.

```json
POST .../ai-drafts/   (no "Age")
{"Sleep Hours": 8.2, "Physical Activity (hrs/week)": 5.5, "cups_of_coffee": 1, "cups_of_tea": 0,
 "energy_drinks": 0, "cans_of_soda": 0, "pss_uncontrollable": 0, "pss_confident": 3,
 "pss_going_your_way": 4, "pss_difficulties_piling_up": 0, "Heart Rate (bpm)": 68,
 "Breathing Rate (breaths/min)": 14, "Therapy Sessions (per month)": 0, "Diet Quality (1-10)": 9,
 "Occupation": "Teacher", "Family History of Anxiety": "No"}
→ 201 {"id": 7, "status": "draft", "assessment": {...}, "input": {..., "Age": 31},
       "suggested_items": [{"category": "exercise", "title": "Walking 30 min/day",
         "instructions": "", "frequency": "daily", "times_per_week": null}, ...],
       "items": [...same as suggested...], "final_items": null, "change_summary": null, ...}

PATCH .../ai-drafts/7/
{"items": [{"category": "exercise", "title": "Walking 30 min/day", "frequency": "weekly",
            "times_per_week": 4},
           {"category": "sleep", "title": "In bed by 22:30", "instructions": "Phone away from the bed.",
            "frequency": "daily"}]}
```

Item fields: `category` (`exercise`, `sleep`, `diet`), `title` (3-120), `instructions` (optional, 10-1000),
`frequency` (`once`/`daily`/`weekly`), `times_per_week` (1-7, weekly only). Every AI item starts
`daily`: the AI never says how often, so show that as something to review. At most 10 items per
category, 30 in total. Approval needs at least one item.

**Show first:** the `assessment.caveat`; label the tier "Estimated, not predicted"; the class is
self-rated **social** anxiety. After approval, send the psychologist to the care-plan editor, where
the new goals ("Exercise", "Sleep schedule", "Nutrition") and tasks appear and can be refined.

### Errors

| Status | Body | When |
|---|---|---|
| 400 | `{"<key>": ["<message>"]}` | Invalid form; `Age` sent (`This field can't be set.`); bad items |
| 400 | `{"non_field_errors": ["AI recommendations aren't available for this patient: there is no date of birth on file. ..."]}` | No date of birth, or the patient isn't 18-49 today: **no AI call was made**. Say why, and offer the care-plan editor |
| 400 | `{"non_field_errors": ["This patient already has an open AI draft. ..."]}` | Approve, reject or discard the open one first |
| 400 | `{"non_field_errors": ["This draft has expired. Generate a new one."]}` / `["This draft is no longer open."]` | Acting on a closed or expired draft |
| 400 | `{"non_field_errors": [...]}` | Approval blocked by care-plan limits (10 active goals, 30 active tasks) |
| 400 | `{"detail": "<the AI's explanation>"}` | The AI refused the input |
| 403 / 404 / 429 | `{"detail": ...}` | Not a psychologist / not your current patient / more than 20 generations a minute |
| 503 | `{"detail": "The AI service is waking up. Please try again in a minute."}` | AI asleep: retry |

## Patient (MindCare App): training-use consent

`GET` / `PUT /api/v1/recommendations/patient/ai-training-consent/` (patients only).

```json
GET → {"granted": false, "granted_at": null, "withdrawn_at": null, "wording_version": 1,
       "wording": "Allow MindCare to use the AI recommendations written for you, ..."}
PUT {"granted": true}  → the same object, granted: true
```

Put it in privacy settings as its **own switch, off by default**, with the returned `wording`
shown as is. It must **not** be bundled with anything else, and the app must say that care is the
same either way. Withdrawing is allowed at any time. The psychologist never sees this setting.

## Learning export (backend owner)

`python manage.py export_ai_training_triples --output triples.jsonl` writes one de-identified
JSON object per consented, approved or rejected draft: `input`, `ai_response`, `suggested_items`,
`outcome`, `final_items`, `change_summary`, `reject_reason`, `finalised_month`. Run locally by hand;
keep the file private (it is health data). Retraining is not part of this module.

## Ready-to-send prompts

**To the AI member:**
> MindCare backend 6.6 is built on branch `claude/ai-recommendations-f2b183`. For each patient the
> backend now calls your `/patient-summary` once per draft, sending the same 17 inputs (plus optional
> Gender and Alcohol) with `Age` computed from the patient's date of birth, only for ages 18-49 (your
> supported range). It stores your response exactly as returned and turns `recommendation_bundle` into
> editable items by splitting each block on `;`. Please (1) keep the response fields and the `;`
> layout stable, or tell me before changing them; (2) tell me whether a block may ever contain `;`
> inside one item; (3) say what format you want for training data. The export is JSON lines with
> `input`, `ai_response`, the psychologist's `final_items` and counts of accepted / edited / dropped /
> added items, only for patients who consented. Retraining and versioning are not decided yet.

**To the Web member (Malaika):**
> Backend 6.6 is ready: `docs/handoff/ai-recommendations.md`, "Part 2". On the patient's page, add an
> "AI draft" flow for a current patient: the existing AI form without the Age field -> POST
> `.../ai-drafts/` -> review screen (caveat first, "Estimated, not predicted", suggested items as an
> editable list with category, title, instructions, frequency, times per week) -> PATCH to save edits,
> then Approve or Reject (reason required). Show the 400 messages when the patient has no date of
> birth or isn't 18-49 (no AI is called; point to the care-plan editor), and when a draft is already
> open. After approving, link to the care plan, where the new goals and tasks appear. Never show any
> of this to a patient. Use the same validation messages as `docs/validation-rules.md`.

**To the App member (Malaika):**
> Backend 6.6 adds one patient screen only: a privacy switch "Help improve the AI" using GET/PUT
> `/api/v1/recommendations/patient/ai-training-consent/`. Off by default, show the returned `wording`
> as is, make clear that care is the same either way and that it can be withdrawn any time. The
> approved AI suggestions arrive as ordinary care-plan goals and tasks, so no AI screen is needed.
