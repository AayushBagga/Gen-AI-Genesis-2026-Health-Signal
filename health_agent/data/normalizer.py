"""
normalizer.py
-------------
Converts raw 7-day signal histories into NormalizedSignal objects.
Handles both core and extended signals.
Also validates blood work markers and computes seasonal vitamin D risk.
"""

import numpy as np
from data.contract import (
    RawSignal, NormalizedSignal, HealthPayload, BloodWorkData,
    BloodWorkMarker, CanadianContext
)

# Core signals every patient must have
REQUIRED_SIGNALS = {"activity", "cardiovascular", "sleep", "nutrition"}

# Extended signals are optional — present on wearable users
EXTENDED_SIGNALS = {
    "screen_time", "noise_exposure", "gait_asymmetry", "spo2", "wrist_temp"
}

WINDOW_SIZE = 7


def calculate_baseline(values: list[float]) -> float:
    """
    Computes personal baseline as mean of 7-day window.

    Args:
        values : List of 7 floats, oldest first.

    Returns:
        Float mean rounded to 2 decimal places.
    """
    return round(float(np.mean(values)), 2)


def calculate_trend(values: list[float]) -> float:
    """
    Computes fractional deviation of today's value from baseline.

    Formula: (today - baseline) / baseline

    For signals where HIGHER is worse (screen_time, noise_exposure,
    gait_asymmetry, wrist_temp), the trend sign is inverted so that
    a positive trend always means "getting better" and negative always
    means "getting worse" — consistent with core signals.

    Args:
        values : List of 7 floats, newest last.

    Returns:
        Float trend rounded to 3 decimal places.
    """
    baseline = calculate_baseline(values)
    if baseline == 0:
        return 0.0
    today = values[-1]
    return round((today - baseline) / baseline, 3)


def calculate_trend_inverted(values: list[float]) -> float:
    """
    Inverted trend for signals where increasing is bad.
    screen_time going up is a negative health trend.
    noise_exposure going up is a negative health trend.
    gait_asymmetry going up is a negative health trend.
    wrist_temp deviation going up is a negative health trend.

    Returns negative value when signal is worsening (going up),
    consistent with the scorer's DECLINE_THRESHOLD < 0 convention.
    """
    return -calculate_trend(values)


def calculate_consecutive_decline_days(values: list[float]) -> int:
    """
    Counts consecutive days counting backwards from today where
    the signal has been moving in the bad direction.

    For normal signals (higher = better): counts days where value
    was lower than previous day.

    Args:
        values : List of 7 floats, oldest first.

    Returns:
        Integer count of consecutive bad days ending on day 7.
    """
    count = 0
    for i in range(len(values) - 1, 0, -1):
        if values[i] < values[i - 1]:
            count += 1
        else:
            break
    return count


def calculate_consecutive_increase_days(values: list[float]) -> int:
    """
    For signals where HIGHER is worse, counts consecutive days
    where value increased (i.e. worsened).

    Used for: screen_time, noise_exposure, gait_asymmetry, wrist_temp.

    Args:
        values : List of 7 floats, oldest first.

    Returns:
        Integer count of consecutive worsening days.
    """
    count = 0
    for i in range(len(values) - 1, 0, -1):
        if values[i] > values[i - 1]:
            count += 1
        else:
            break
    return count


def normalize_signal(name: str, raw: RawSignal) -> NormalizedSignal:
    """
    Processes a single RawSignal into a NormalizedSignal.

    Handles direction inversion for signals where higher = worse:
    screen_time, noise_exposure, gait_asymmetry, wrist_temp.
    spo2 uses normal direction (lower = worse).

    Args:
        name : Signal name string.
        raw  : RawSignal with values list and unit string.

    Returns:
        NormalizedSignal with all computed fields.

    Raises:
        ValueError if values list is not exactly WINDOW_SIZE items.
    """
    if len(raw.values) != WINDOW_SIZE:
        raise ValueError(
            f"Signal '{name}' must have exactly {WINDOW_SIZE} values. "
            f"Got {len(raw.values)}."
        )

    # Signals where increasing is bad — invert trend and use increase days
    inverted_signals = {"screen_time", "noise_exposure", "gait_asymmetry", "wrist_temp"}

    if name in inverted_signals:
        trend = calculate_trend_inverted(raw.values)
        decline_days = calculate_consecutive_increase_days(raw.values)
    else:
        trend = calculate_trend(raw.values)
        decline_days = calculate_consecutive_decline_days(raw.values)

    return NormalizedSignal(
        name=name,
        today=raw.values[-1],
        baseline=calculate_baseline(raw.values),
        trend=trend,
        consecutive_decline_days=decline_days,
        unit=raw.unit,
    )


def normalize_payload(payload: HealthPayload) -> dict[str, NormalizedSignal]:
    """
    Normalizes all signals in a HealthPayload.

    Validates required signals are present. Extended signals are
    normalized if present but not required.

    Args:
        payload : A HealthPayload with signals dict.

    Returns:
        Dict mapping signal name -> NormalizedSignal for all signals present.

    Raises:
        ValueError if any required signal is missing.
    """
    missing = REQUIRED_SIGNALS - set(payload.signals.keys())
    if missing:
        raise ValueError(
            f"HealthPayload for '{payload.user_id}' is missing required "
            f"signals: {missing}"
        )

    return {
        name: normalize_signal(name, raw)
        for name, raw in payload.signals.items()
    }


def validate_blood_work(blood_work: BloodWorkData) -> list[BloodWorkMarker]:
    """
    Returns a list of blood work markers that are outside normal range.

    Markers with status "low", "high", "critical_low", or "critical_high"
    are flagged. Normal markers are excluded from the returned list.

    Args:
        blood_work : BloodWorkData with list of markers.

    Returns:
        List of BloodWorkMarker objects that are out of range.
        Empty list if all markers are normal or blood_work is None.
    """
    if not blood_work:
        return []

    return [
        m for m in blood_work.markers
        if m.status != "normal"
    ]


def compute_vitamin_d_risk(context: CanadianContext) -> bool:
    """
    Returns True if the patient's province and current month indicate
    elevated vitamin D deficiency risk.

    Already computed in mock_data.make_context() and stored on the
    CanadianContext object. This function is provided for cases where
    context is built outside mock_data.

    Args:
        context : CanadianContext with province and month.

    Returns:
        bool — same as context.vitamin_d_risk.
    """
    if not context:
        return False
    return context.vitamin_d_risk
