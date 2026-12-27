"""What raised one prediction, in plain words, for the reviewing psychologist.

Two sources, safety rules first:
- "safety_rule": a rule in src/api/main.py fired on this value (severe sleep, abnormal vital sign).
- "model": this value pushed the model from Low towards High for this patient, by exact TreeSHAP
  (XGBoost pred_contribs, contribution to High minus contribution to Low, log-odds). Only the
  strongest MAX_MODEL_FACTORS of at least MIN_CONTRIBUTION are listed.

These describe what the model reacted to in a very likely synthetic dataset. They are not causes and
not clinical findings, and an empty list does not mean the patient is safe.
"""

from __future__ import annotations

import numpy as np
import xgboost as xgb

MAX_MODEL_FACTORS = 3
# Log-odds. A display cut-off that leaves out negligible pushes; not a clinical or validated threshold.
MIN_CONTRIBUTION = 0.25

FACTOR_TEXT = {
    "Sleep Hours": "Sleep: {:g} hours",
    "Stress Level (1-10)": "Stress level: {:g} / 10",
    "Caffeine Intake (mg/day)": "Caffeine: about {:g} mg/day",
    "Physical Activity (hrs/week)": "Physical activity: {:g} hours/week",
    "Therapy Sessions (per month)": "Therapy sessions: {:g} per month",
    "Diet Quality (1-10)": "Diet quality: {:g} / 10",
    "Heart Rate (bpm)": "Heart rate: {:g} bpm",
    "Breathing Rate (breaths/min)": "Breathing rate: {:g} breaths/min",
    "Age": "Age: {:g}",
    "Occupation": "Occupation: {}",
    "Family History of Anxiety": "Family history of anxiety: {}",
}


def contributions_towards_high(model, x: np.ndarray, column_names: list[str], class_names: list[str]) -> dict[str, float]:
    """Raw feature -> its push from Low towards High for one preprocessed row. One-hot columns are summed."""
    raw = model.get_booster().predict(xgb.DMatrix(x), pred_contribs=True)[0]  # (classes, columns + bias)
    push = raw[class_names.index("High")] - raw[class_names.index("Low")]
    totals = dict.fromkeys(FACTOR_TEXT, 0.0)
    for name, value in zip(column_names, push):  # zip drops the trailing bias term
        column = name.split("__", 1)[1]
        feature = column if column in totals else column.rsplit("_", 1)[0]
        totals[feature] += float(value)
    return totals


def key_factors(patient: dict, contributions: dict[str, float], safety_rule_features: list[str]) -> list[dict]:
    """Safety-rule values first, then the model's strongest pushes, without repeating a feature."""
    ranked = sorted(contributions, key=contributions.get, reverse=True)
    from_model = [f for f in ranked if contributions[f] >= MIN_CONTRIBUTION and f not in safety_rule_features]
    return [
        {"feature": feature, "text": FACTOR_TEXT[feature].format(patient[feature]), "source": source}
        for source, features in (("safety_rule", safety_rule_features), ("model", from_model[:MAX_MODEL_FACTORS]))
        for feature in features
    ]
