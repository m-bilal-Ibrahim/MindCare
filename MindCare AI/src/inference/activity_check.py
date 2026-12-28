"""Was a high heart or breathing rate measured during physical activity? (band motion reading)

Context for the reviewing psychologist only. The model was never trained on motion, so motion is not
a model input: it never changes the predicted class or probabilities. "active" does one more thing: the
abnormal-vitals rule in src/api/main.py then ignores high (not low) readings.
Little movement rules out one explanation; it does not show that stress is the cause.

All three cutoffs are provisional (added 2026-12-27), pending clinical sign-off. Known gap: a step
count misses activity with few steps, such as cycling or lifting weights.
"""

from __future__ import annotations

# Highest step count in one minute, over the reading's minute and the 10 minutes before it.
ACTIVE_STEPS_PER_MIN = 60.0  # about a slow walk; below this counts as little movement
# Upper end of the usual adult resting range. "High" here only selects the wording below.
HIGH_RESTING = {"Heart Rate (bpm)": 100.0, "Breathing Rate (breaths/min)": 20.0}
VITAL_NAMES = {"Heart Rate (bpm)": "heart rate", "Breathing Rate (breaths/min)": "breathing rate"}


def activity_check(steps_per_min: float | None, vitals: dict[str, float]) -> dict:
    """state ("active", "not_active", "unknown"), the vitals above their resting range, and plain words."""
    high = [feature for feature, limit in HIGH_RESTING.items() if vitals[feature] > limit]
    names = " and ".join(VITAL_NAMES[feature] for feature in high)
    if steps_per_min is None:
        state = "unknown"
        text = (f"No motion reading, so it is not known whether the high {names} was measured during physical activity."
                if high else "No motion reading.")
    elif steps_per_min >= ACTIVE_STEPS_PER_MIN:
        state = "active"
        text = f"Recent physical activity ({steps_per_min:g} steps/min), so these are not resting readings. "
        if high:
            text += f"The high {names} may come from movement rather than stress. "
        text += "Repeat the reading after about 10 minutes of rest."
    else:
        state = "not_active"
        text = f"Little movement ({steps_per_min:g} steps/min)"
        text += (f", so the high {names} is not explained by walking or running. Stress is one possible cause; "
                 "caffeine, fever, illness and medicines are others." if high
                 else "; heart rate and breathing rate are not high.")
    return {"state": state, "high_vitals": high, "text": text}
