"""FastAPI service exposing the canonical XGBoost model (3-class Anxiety Level
target) for single-patient inference.

Decision-support only — per CLAUDE.md's critical workflow constraint, no
prediction from this service may reach a patient without psychologist
review. This service does not enforce that constraint itself (it has no
concept of a patient-facing UI); the calling system is responsible for
routing predictions through psychologist review before any patient sees
them.

Run with: uvicorn src.api.main:app --reload
"""

from __future__ import annotations

import hashlib
import math
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import joblib
import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from src.chat.assistant import ChatRequest, ChatResponse, ChatUnavailable, generate_reply, require_service_token
from src.inference.activity_check import activity_check
from src.inference.confidence import apply_sleep_rule, confidence_label
from src.inference.input_validation import ALL_FEATURES, InputValidationError, validate_patient
from src.inference.key_factors import contributions_towards_high, key_factors
from src.inference.stress_scale import PSS_FIELDS, PSS_ITEM_MAX, PSS_ITEM_MIN, estimate_stress_level
from src.inference.template_advice import CAVEAT as SUMMARY_CAVEAT
from src.inference.template_advice import TEMPLATE_VERSION, estimate_tier, render


ROOT = Path(__file__).resolve().parents[2]
MANUAL_TEST_FORM_PATH = Path(__file__).resolve().parent / "static" / "manual_test_form.html"
# Canonical model: 11-feature "v2" XGBoost since 2026-10-02 - the 12-feature XGBoost with Sweating
# Level removed (reports/feature_reduction_sweatlevel_3class.md; built by
# src/models/adopt_11feature_v2_model.py). "v2" because *_11feature.* is the superseded 2026-09-22
# Random Forest set (no Age, with Sweating Level). The 12-feature artifacts are kept for history.
PREPROCESSOR_PATH = ROOT / "data" / "processed" / "mindcare_preprocessor_11feature_v2.pkl"
MODEL_PATH = ROOT / "data" / "processed" / "mindcare_final_model_11feature_v2_xgb.pkl"
LABEL_ENCODER_PATH = ROOT / "data" / "processed" / "mindcare_label_encoder_3class.pkl"

# Priority-review flag on P(High). 0.025 for XGBoost (was 0.10 for the Random Forest): the level at
# which XGBoost matches the Random Forest's validation coverage - 158/165 true-High rows and 10/17
# true-High rows predicted Medium (src/models/adopt_xgboost_12feature_model.py). Unchanged for the
# 11-feature v2 model, which catches the same 158/165 at 0.025 (411 flagged instead of 410).
HIGH_PROBA_THRESHOLD = 0.025

# Clinical safety rule on top of the model: Sleep Hours below 5 forces the priority-review flag and
# makes the class at least Medium (borderline with High); below 3 makes it High. The model cannot see
# this - XGBoost does not extrapolate below the training minimum (2.3h), its output is flat from ~4h
# down, and sleep barely moves P(High). `probabilities` stay the model's own. Both cutoffs (3h and 5h,
# set 2026-12-23; the flag alone was 4h before) are provisional, pending psychologist/supervisor sign-off.
SEVERE_SLEEP_DEPRIVATION_HOURS = 5.0
EXTREME_SLEEP_DEPRIVATION_HOURS = 3.0
SEVERE_SLEEP_WARNING = (
    "Sleep Hours={sleep} is below {cutoff:g}h - severe sleep deprivation is clinically alarming on its "
    "own. Priority review forced by a safety rule, independent of the model's prediction (the model "
    "barely responds to low sleep)."
)
SLEEP_RAISED_WARNING = " The model itself predicted {model_class}; the rule raised the result to {shown_class}."

# Clinical safety rule for vital signs, independent of the model. The extremes sweep
# (reports/extremes_sweep_11feature_v2.md) found heart rate 30-220 bpm and breathing 5-60/min never
# flag a low or moderate patient: P(High) moves by <=0.001, and is flat outside the training range
# (HR 60-119, breathing 12-29). Provisional cutoffs (added 2026-11-10), pending clinical sign-off.
HEART_RATE_ALARM_BPM = (40.0, 130.0)  # alarm if strictly below the first or above the second
BREATHING_RATE_ALARM_PER_MIN = (8.0, 30.0)
ABNORMAL_VITAL_WARNING = (
    "{feature}={value} is outside {low:g}-{high:g} - an abnormal resting vital sign. Consider medical "
    "follow-up as well as psychological review. Priority review forced by a safety rule, independent "
    "of the model's prediction (the model barely responds to this vital sign)."
)

# Why uncertainty_flag is set, so a client can say why without parsing warning text.
# Empty list = not flagged. Codes are stable; the wording a client shows is up to it.
ReviewReason = Literal["model_p_high", "severe_sleep", "abnormal_vital_signs"]

# Average caffeine content per serving (mg) - commonly-cited USDA/Mayo-Clinic-style figures.
# These are population averages, not measurements: actual caffeine content varies substantially
# by brand, brew strength, and serving size. Used only to convert a patient-friendly serving
# count into the mg/day figure the model was actually trained on.
COFFEE_MG_PER_CUP = 95
TEA_MG_PER_CUP = 47
ENERGY_DRINK_MG_PER_CAN = 80
SODA_MG_PER_CAN = 35


def estimate_caffeine_mg(cups_of_coffee: int, cups_of_tea: int, energy_drinks: int, cans_of_soda: int) -> float:
    """Estimate total daily caffeine intake (mg) from serving counts.

    Uses fixed average mg-per-serving figures (see module-level constants above,
    stated explicitly since this is an approximation, not a measurement):
    coffee ~95mg/cup, tea ~47mg/cup, energy drink ~80mg/can, soda ~35mg/can.
    The result is fed through the same "Caffeine Intake (mg/day)" validation
    bounds and preprocessing as before - only how the mg figure is obtained
    from the patient has changed, not what the model receives.
    """
    return (
        cups_of_coffee * COFFEE_MG_PER_CUP
        + cups_of_tea * TEA_MG_PER_CUP
        + energy_drinks * ENERGY_DRINK_MG_PER_CAN
        + cans_of_soda * SODA_MG_PER_CAN
    )


def model_version() -> str:
    """Name plus the first 8 hex digits of the served files' SHA-256, so it changes whenever any of
    them does, with nothing to bump by hand. Covers the model only, not thresholds or safety rules."""
    digest = hashlib.sha256()
    for path in (PREPROCESSOR_PATH, MODEL_PATH, LABEL_ENCODER_PATH):
        digest.update(path.read_bytes())
    return f"11feature_v2_xgb-{digest.hexdigest()[:8]}"


# Populated once at startup (see `lifespan` below) - never reloaded per-request.
ml_artifacts: dict[str, object] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    ml_artifacts["preprocessor"] = joblib.load(PREPROCESSOR_PATH)
    ml_artifacts["model"] = joblib.load(MODEL_PATH)
    ml_artifacts["label_encoder"] = joblib.load(LABEL_ENCODER_PATH)
    class_names = list(ml_artifacts["label_encoder"].classes_)
    ml_artifacts["class_names"] = class_names
    ml_artifacts["high_index"] = class_names.index("High")
    ml_artifacts["model_version"] = model_version()
    yield
    ml_artifacts.clear()


app = FastAPI(
    title="MindCare Anxiety Level API",
    description="Decision-support inference for the XGBoost model (3-class Anxiety Level "
    "target). All predictions require psychologist review before reaching a patient.",
    version="1.0.0",
    lifespan=lifespan,
)


OccupationValue = Literal[
    "Artist", "Athlete", "Chef", "Doctor", "Engineer", "Freelancer", "Lawyer",
    "Musician", "Nurse", "Other", "Scientist", "Student", "Teacher",
]
YesNoValue = Literal["Yes", "No"]

# Sane upper bound on each caffeine serving count - catches obvious data-entry errors (e.g. a
# stray extra digit) at the schema level. Values within this range but still unusually high
# (see estimate_caffeine_mg()) are NOT rejected here - they flow through to the same warn/reject
# two-tier check as every other feature, applied to the computed mg total.
MAX_SERVINGS = 20


class PatientFeatures(BaseModel):
    """The 11 raw feature values the canonical model uses, using the exact
    column names from CLAUDE.md as JSON keys (via Field aliases) - except
    caffeine, which is collected as four patient-friendly serving counts
    instead of a raw mg/day figure (see estimate_caffeine_mg()), and Stress
    Level, which is collected as the 4 PSS-4 items instead of a raw 1-10
    rating (see src/inference/stress_scale.py's estimate_stress_level()).

    Age was re-added on 2026-09-22 (clinical/UX decision, see
    reports/feature_addition_age_3class.md). Alcohol Consumption
    (drinks/week), Dizziness, Smoking, Recent Major Life Event, and
    Medication remain dropped (reports/feature_reduction_3class.md), and
    Sweating Level (1-5) was dropped on 2026-10-02
    (reports/feature_reduction_sweatlevel_3class.md). None are part of this
    schema; if a caller still sends one, it is silently ignored.

    Age's schema bound (0-120) only catches impossible values. The supported
    range for a prediction is narrower, 18-49 (decided 2026-09-27), and is
    enforced by validate_patient(), with a 422 whose message differs by side
    (decided 2026-09-28): under 18 = not eligible for MindCare at all
    (registration should have blocked them); 50+ = refer the person directly
    to a psychologist."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "example": {
                "Age": 34,
                "Sleep Hours": 8.2,
                "Physical Activity (hrs/week)": 5.5,
                "cups_of_coffee": 1,
                "cups_of_tea": 0,
                "energy_drinks": 0,
                "cans_of_soda": 0,
                "pss_uncontrollable": 0,
                "pss_confident": 3,
                "pss_going_your_way": 4,
                "pss_difficulties_piling_up": 0,
                "Heart Rate (bpm)": 68,
                "Breathing Rate (breaths/min)": 14,
                "Therapy Sessions (per month)": 0,
                "Diet Quality (1-10)": 9,
                "Occupation": "Teacher",
                "Family History of Anxiety": "No",
            }
        },
    )

    age: int = Field(alias="Age", ge=0, le=120)
    sleep_hours: float = Field(alias="Sleep Hours")
    physical_activity_hrs_week: float = Field(alias="Physical Activity (hrs/week)")
    cups_of_coffee: int = Field(ge=0, le=MAX_SERVINGS)
    cups_of_tea: int = Field(ge=0, le=MAX_SERVINGS)
    energy_drinks: int = Field(ge=0, le=MAX_SERVINGS)
    cans_of_soda: int = Field(ge=0, le=MAX_SERVINGS)
    # PSS-4 items, each 0=Never ... 4=Very often, "in the last month". pss_confident and
    # pss_going_your_way are positively worded and reverse-scored in estimate_stress_level().
    pss_uncontrollable: int = Field(ge=PSS_ITEM_MIN, le=PSS_ITEM_MAX)
    pss_confident: int = Field(ge=PSS_ITEM_MIN, le=PSS_ITEM_MAX)
    pss_going_your_way: int = Field(ge=PSS_ITEM_MIN, le=PSS_ITEM_MAX)
    pss_difficulties_piling_up: int = Field(ge=PSS_ITEM_MIN, le=PSS_ITEM_MAX)
    heart_rate_bpm: float = Field(alias="Heart Rate (bpm)")
    breathing_rate_breaths_min: float = Field(alias="Breathing Rate (breaths/min)")
    therapy_sessions_per_month: float = Field(alias="Therapy Sessions (per month)")
    diet_quality: float = Field(alias="Diet Quality (1-10)")
    occupation: OccupationValue = Field(alias="Occupation")
    family_history_of_anxiety: YesNoValue = Field(alias="Family History of Anxiety")
    # Optional band reading, never sent to the model (src/inference/activity_check.py): the highest
    # step count in one minute, over the vitals' minute and the 10 minutes before it.
    motion_steps_per_min: float | None = Field(default=None, alias="Motion (steps/min)", ge=0, le=300)


class KeyFactor(BaseModel):
    feature: str
    text: str
    source: Literal["safety_rule", "model"]


class ActivityCheck(BaseModel):
    state: Literal["active", "not_active", "unknown"]
    high_vitals: list[str]
    text: str


class PredictionResponse(BaseModel):
    predicted_class: Literal["Low", "Medium", "High"]
    probabilities: dict[str, float]
    uncertainty_flag: bool
    review_reasons: list[ReviewReason]
    warnings: list[str]
    estimated_caffeine_mg: float
    estimated_stress_level: int
    # Confident / borderline label (src/inference/confidence.py).
    confidence: float
    confidence_label: Literal["confident", "borderline"]
    borderline_reasons: list[str]
    borderline_between: list[str] | None
    # What raised this result (src/inference/key_factors.py). Empty does not mean safe.
    key_factors: list[KeyFactor]
    # Context for the vitals from band motion; "active" also skips the high-vitals alarm.
    activity_check: ActivityCheck
    model_version: str


class HealthResponse(BaseModel):
    status: Literal["ok", "not_ready"]
    model_loaded: bool
    preprocessor_loaded: bool
    label_encoder_loaded: bool


def _json_safe(value: object) -> object:
    """Write NaN/Infinity as text: JSON has no such numbers, so encoding them raises."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


@app.exception_handler(RequestValidationError)
async def request_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI's default 422, except that its echoed `input` is made JSON-safe first. Without this,
    a request with NaN or Infinity in an integer field (e.g. "Age": Infinity) is rejected by the
    schema but then crashes with a 500 while writing that rejection.

    For /chat the echo is left out: it would repeat the patient's message text."""
    errors = exc.errors()
    if request.url.path == "/chat":
        errors = [{key: error[key] for key in ("type", "loc", "msg")} for error in errors]
    return JSONResponse(status_code=422, content={"detail": _json_safe(jsonable_encoder(errors))})


@app.get("/form", include_in_schema=False)
def manual_test_form() -> FileResponse:
    """A plain HTML page for manually exercising POST /predict from a browser.

    Local dev/manual-testing convenience only - not part of the documented,
    deployed API contract (docs/api_usage.md), and not shown in the OpenAPI
    schema (/docs, /redoc)."""
    return FileResponse(MANUAL_TEST_FORM_PATH)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    model_loaded = "model" in ml_artifacts
    preprocessor_loaded = "preprocessor" in ml_artifacts
    label_encoder_loaded = "label_encoder" in ml_artifacts
    return HealthResponse(
        status="ok" if (model_loaded and preprocessor_loaded and label_encoder_loaded) else "not_ready",
        model_loaded=model_loaded,
        preprocessor_loaded=preprocessor_loaded,
        label_encoder_loaded=label_encoder_loaded,
    )


@app.post("/predict", response_model=PredictionResponse)
def predict(patient: PatientFeatures) -> PredictionResponse:
    patient_dict = patient.model_dump(by_alias=True)
    motion = patient_dict.pop("Motion (steps/min)")  # context only, not a model input

    # Convert the 4 patient-friendly serving counts into the single mg/day figure the
    # model actually expects, then drop the serving-count keys so the rest of the
    # pipeline (validation, preprocessing) is unchanged from before this feature existed.
    caffeine_mg = estimate_caffeine_mg(
        patient.cups_of_coffee, patient.cups_of_tea, patient.energy_drinks, patient.cans_of_soda
    )
    for serving_field in ("cups_of_coffee", "cups_of_tea", "energy_drinks", "cans_of_soda"):
        patient_dict.pop(serving_field, None)
    patient_dict["Caffeine Intake (mg/day)"] = caffeine_mg

    # Same pattern for stress: the 4 PSS-4 answers become the single 1-10 Stress Level the
    # model was trained on. The computed value (not anything user-submitted) is what
    # validate_patient() below checks against the Stress Level (1-10) bounds.
    stress_level = estimate_stress_level(
        patient.pss_uncontrollable, patient.pss_confident,
        patient.pss_going_your_way, patient.pss_difficulties_piling_up,
    )
    for pss_field in PSS_FIELDS:
        patient_dict.pop(pss_field, None)
    patient_dict["Stress Level (1-10)"] = stress_level

    try:
        warnings = validate_patient(patient_dict)
    except InputValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    preprocessor = ml_artifacts["preprocessor"]
    model = ml_artifacts["model"]
    class_names = ml_artifacts["class_names"]
    high_index = ml_artifacts["high_index"]

    row = pd.DataFrame([{feature: patient_dict[feature] for feature in ALL_FEATURES}])
    x = preprocessor.transform(row)
    probabilities = model.predict_proba(x)[0]
    predicted_index = int(np.argmax(probabilities))
    p_high = float(probabilities[high_index])

    model_class = class_names[predicted_index]
    probability_by_class = {name: float(p) for name, p in zip(class_names, probabilities)}
    model_review_flag = p_high >= HIGH_PROBA_THRESHOLD
    sleep = patient_dict["Sleep Hours"]
    severe_sleep = sleep < SEVERE_SLEEP_DEPRIVATION_HOURS
    extreme_sleep = sleep < EXTREME_SLEEP_DEPRIVATION_HOURS
    predicted_class = model_class
    # Model flag only: a sleep-forced flag is not evidence that the model sees a possible High.
    confidence_fields = confidence_label(probability_by_class, model_class, model_review_flag)
    if severe_sleep:
        if model_class != "High":
            predicted_class = "High" if extreme_sleep else "Medium"
            confidence_fields = apply_sleep_rule(confidence_fields, probability_by_class, model_class, predicted_class)
        warning = SEVERE_SLEEP_WARNING.format(
            sleep=sleep, cutoff=EXTREME_SLEEP_DEPRIVATION_HOURS if extreme_sleep else SEVERE_SLEEP_DEPRIVATION_HOURS)
        if predicted_class != model_class:
            warning += SLEEP_RAISED_WARNING.format(model_class=model_class, shown_class=predicted_class)
        warnings.append(warning)
    safety_rule_features = ["Sleep Hours"] if severe_sleep else []
    activity = activity_check(motion, patient_dict)
    # A high vital during recent activity is expected, so it raises no alarm (decided 2026-12-28,
    # provisional like the cutoffs). A low one still does: movement does not explain it.
    active = activity["state"] == "active"
    abnormal_vitals = False
    for feature, (low, high) in (("Heart Rate (bpm)", HEART_RATE_ALARM_BPM),
                                 ("Breathing Rate (breaths/min)", BREATHING_RATE_ALARM_PER_MIN)):
        value = patient_dict[feature]
        if value < low or (value > high and not active):
            abnormal_vitals = True
            safety_rule_features.append(feature)
            warnings.append(ABNORMAL_VITAL_WARNING.format(feature=feature, value=value, low=low, high=high))
    review_reasons: list[ReviewReason] = []
    if model_review_flag:
        review_reasons.append("model_p_high")
    if severe_sleep:
        review_reasons.append("severe_sleep")
    if abnormal_vitals:
        review_reasons.append("abnormal_vital_signs")
    return PredictionResponse(
        predicted_class=predicted_class,
        probabilities=probability_by_class,
        uncertainty_flag=bool(review_reasons),
        review_reasons=review_reasons,
        warnings=warnings,
        estimated_caffeine_mg=caffeine_mg,
        estimated_stress_level=stress_level,
        **confidence_fields,
        key_factors=key_factors(
            patient_dict,
            contributions_towards_high(model, x, list(preprocessor.get_feature_names_out()), class_names),
            safety_rule_features,
        ),
        activity_check=activity,
        model_version=ml_artifacts["model_version"],
    )


class PatientSummaryRequest(PatientFeatures):
    """/predict's fields plus two OPTIONAL fields the model never uses. They only fill slots in
    the recommendation bundle; when omitted (or null), those slots say "not provided"."""

    gender: Literal["Female", "Male", "Other"] | None = Field(default=None, alias="Gender")
    alcohol_consumption: float | None = Field(default=None, alias="Alcohol Consumption (drinks/week)", ge=0, le=100)


class SeverityTierBasis(BaseModel):
    method: str
    share_of_matching_patients: float | None
    matching_patients: int


class RecommendationBundle(BaseModel):
    exercises: str
    sleep_schedule: str
    nutrition: str


class PatientSummaryResponse(BaseModel):
    # First field on purpose, so the caveat is the first thing a reader of the JSON sees.
    caveat: str
    predicted_class: Literal["Low", "Medium", "High"]
    probabilities: dict[str, float]
    uncertainty_flag: bool
    review_reasons: list[ReviewReason]
    warnings: list[str]
    estimated_caffeine_mg: float
    estimated_stress_level: int
    # Confident / borderline label (src/inference/confidence.py).
    confidence: float
    confidence_label: Literal["confident", "borderline"]
    borderline_reasons: list[str]
    borderline_between: list[str] | None
    # What raised this result (src/inference/key_factors.py). Empty does not mean safe.
    key_factors: list[KeyFactor]
    # Context for the vitals from band motion; "active" also skips the high-vitals alarm.
    activity_check: ActivityCheck
    model_version: str
    estimated_severity_tier: Literal["Minimal (1-2)", "Mild (3-4)", "Moderate (5-6)", "High (7-8)", "Severe (9-10)"]
    severity_tier_basis: SeverityTierBasis
    recommendation_bundle: RecommendationBundle
    template_version: str


@app.post("/patient-summary", response_model=PatientSummaryResponse)
def patient_summary(request: PatientSummaryRequest) -> PatientSummaryResponse:
    """Psychologist-facing summary: /predict's result, plus an ESTIMATED Severity tier and the
    dataset's recommendation bundle for it, always with SUMMARY_CAVEAT. Decision support for
    clinician review only.

    - The prediction fields come from predict() unchanged (same validation and age rules).
    - estimated_severity_tier is a best guess from the predicted 3-class label plus the
      PSS-derived Stress Level: the most common tier for that pair among the 9,350 train +
      validation rows (reports/recommendation_mapping_investigation.md; ~88% ceiling given the
      TRUE label, lower with the model's own errors). It is not the model's prediction.
    - POST, not GET: the input is patient health data, which would otherwise be written to the
      server's access logs as query parameters."""
    patient = PatientFeatures(**request.model_dump(by_alias=True, exclude={"gender", "alcohol_consumption"}))
    prediction = predict(patient)
    tier = estimate_tier(prediction.predicted_class, prediction.estimated_stress_level)
    bundle = render(tier["tier"], request.gender, request.sleep_hours,
                    int(round(prediction.estimated_caffeine_mg)), request.alcohol_consumption)
    return PatientSummaryResponse(
        caveat=SUMMARY_CAVEAT,
        **prediction.model_dump(),
        estimated_severity_tier=tier["tier"],
        severity_tier_basis=SeverityTierBasis(
            method=tier["basis"], share_of_matching_patients=tier["share"], matching_patients=tier["n"]),
        recommendation_bundle=RecommendationBundle(**bundle),
        template_version=TEMPLATE_VERSION,
    )


@app.post("/chat", response_model=ChatResponse, dependencies=[Depends(require_service_token)])
def chat(request: ChatRequest) -> ChatResponse:
    """Aida, the patient chat assistant, for the MindCare backend only (X-Service-Token). It never
    uses the anxiety model or its predictions. See src/chat/assistant.py."""
    try:
        return generate_reply(request)
    except ChatUnavailable:
        raise HTTPException(status_code=503, detail="The chat assistant is unavailable.") from None
