"""
scorer.py
---------
Expanded scoring engine. Handles core signals, extended signals,
blood work flags, vitamin D risk, and generates prevention actions
and escalation criteria for the agent's prompts.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from data.normalizer import normalize_payload, validate_blood_work
from data.contract import (
    HealthPayload, NormalizedSignal, BloodWorkMarker, ScoreOutput
)
from scoring.thresholds import (
    DECLINE_THRESHOLD, MIN_DECLINE_DAYS,
    LOW_RISK_SIGNAL_COUNT, MID_RISK_SIGNAL_COUNT, HIGH_RISK_SIGNAL_COUNT,
    SIGNAL_WEIGHTS, BLOOD_WORK_WEIGHTS,
    SPO2_CONCERN_THRESHOLD, SPO2_EMERGENCY_THRESHOLD,
    NOISE_CONCERN_DB, GAIT_ASYMMETRY_CONCERN,
    SCREEN_TIME_CONCERN_HOURS, WRIST_TEMP_CONCERN_DELTA,
    PREVENTION_ACTIONS, ESCALATION_CRITERIA,
)


def is_signal_declining(signal: NormalizedSignal) -> bool:
    """
    Determines whether a NormalizedSignal meets the decline criteria.

    Both conditions must be true:
      1. Trend <= DECLINE_THRESHOLD (-0.15)
      2. Consecutive decline days >= MIN_DECLINE_DAYS (3)

    For extended inverted signals (screen_time, noise_exposure, etc.)
    the normalizer already inverts the trend so this function works
    identically for all signal types.

    Args:
        signal : NormalizedSignal with computed trend and decline days.

    Returns:
        True if signal qualifies as declining.
    """
    return (
        signal.trend <= DECLINE_THRESHOLD
        and signal.consecutive_decline_days >= MIN_DECLINE_DAYS
    )


def check_absolute_thresholds(signal: NormalizedSignal) -> bool:
    """
    Checks absolute value thresholds for signals where clinical
    cutoffs matter regardless of personal trend.

    SpO2 below 95% is concerning even if it's "normal" for this person.
    Noise above 70 dB is worth flagging regardless of trend.
    Screen time above 8 hours/day warrants mention.
    Gait asymmetry above 5% warrants mention.
    Wrist temp delta above 0.8°C warrants mention.

    Args:
        signal : NormalizedSignal to check.

    Returns:
        True if the absolute value crosses a clinical concern threshold.
    """
    checks = {
        "spo2":           lambda s: s.today < SPO2_CONCERN_THRESHOLD,
        "noise_exposure": lambda s: s.today > NOISE_CONCERN_DB,
        "screen_time":    lambda s: s.today > SCREEN_TIME_CONCERN_HOURS,
        "gait_asymmetry": lambda s: s.today > GAIT_ASYMMETRY_CONCERN,
        "wrist_temp":     lambda s: s.today > WRIST_TEMP_CONCERN_DELTA,
    }
    check_fn = checks.get(signal.name)
    return check_fn(signal) if check_fn else False


def classify_risk_tier(
    num_declining: int,
    has_critical_spo2: bool = False,
    has_abnormal_blood_work: bool = False,
) -> str:
    """
    Maps declining signal count plus special flags to a risk tier.

    SpO2 emergency or multiple abnormal blood work results can
    elevate the tier independently of signal count.

    Args:
        num_declining          : Count of signals passing is_signal_declining().
        has_critical_spo2      : True if SpO2 < SPO2_EMERGENCY_THRESHOLD.
        has_abnormal_blood_work: True if any blood work marker is out of range.

    Returns:
        One of: "normal", "low", "mid", "high"
    """
    if has_critical_spo2:
        return "high"

    if has_abnormal_blood_work and num_declining >= 2:
        return "high"

    if num_declining >= HIGH_RISK_SIGNAL_COUNT:
        return "high"
    elif num_declining >= MID_RISK_SIGNAL_COUNT:
        return "mid"
    elif num_declining >= LOW_RISK_SIGNAL_COUNT or has_abnormal_blood_work:
        return "low"
    else:
        return "normal"


def compute_severity_score(
    declining_signals: list[NormalizedSignal],
    blood_work_flags: list[BloodWorkMarker],
) -> float:
    """
    Computes a 0.0-1.0 severity float for the UI severity bar.

    Combines weighted signal trends with blood work flag count.
    Blood work abnormalities add a fixed 0.1 per flagged marker
    (capped at 0.3 contribution from blood work alone).

    Args:
        declining_signals : List of NormalizedSignals that are flagged.
        blood_work_flags  : List of out-of-range BloodWorkMarkers.

    Returns:
        Float between 0.0 and 1.0.
    """
    signal_score = 0.0
    if declining_signals:
        weighted = sum(
            abs(s.trend) * SIGNAL_WEIGHTS.get(s.name, 1.0)
            for s in declining_signals
        )
        signal_score = weighted / len(declining_signals)

    blood_score = min(len(blood_work_flags) * 0.1, 0.3)
    return round(min(signal_score + blood_score, 1.0), 3)


def build_prevention_actions(
    declining_signals: list[NormalizedSignal],
    blood_work_flags: list[BloodWorkMarker],
    vitamin_d_risk: bool,
) -> list[str]:
    """
    Assembles a list of specific, actionable prevention steps tailored
    to the patient's flagged signals and blood work.

    Pulls from PREVENTION_ACTIONS library in thresholds.py.
    Limits to 5 total actions to keep the agent output focused.

    Args:
        declining_signals : Flagged NormalizedSignals.
        blood_work_flags  : Out-of-range BloodWorkMarkers.
        vitamin_d_risk    : True if seasonal vitamin D risk is flagged.

    Returns:
        List of up to 5 action strings.
    """
    actions = []

    # Signal-based actions — take top action for each declining signal
    for s in declining_signals:
        signal_actions = PREVENTION_ACTIONS.get(s.name, [])
        if signal_actions:
            actions.append(signal_actions[0])

    # Blood work actions
    for marker in blood_work_flags:
        if "Glucose" in marker.name or "HbA1c" in marker.name:
            actions.extend(PREVENTION_ACTIONS.get("blood_glucose", [])[:1])
        if "Hemoglobin" in marker.name or "Ferritin" in marker.name:
            actions.extend(PREVENTION_ACTIONS.get("low_hemoglobin", [])[:1])

    # Vitamin D seasonal action
    if vitamin_d_risk:
        actions.extend(PREVENTION_ACTIONS.get("vitamin_d", [])[:1])

    # Deduplicate while preserving order, cap at 5
    seen = set()
    unique = []
    for a in actions:
        if a not in seen:
            seen.add(a)
            unique.append(a)
        if len(unique) >= 5:
            break

    return unique


def build_escalation_criteria(
    declining_signals: list[NormalizedSignal],
    blood_work_flags: list[BloodWorkMarker],
) -> list[str]:
    """
    Assembles specific escalation criteria — the symptoms that should
    trigger the patient to call 811 or see a doctor.

    Always includes at most 4 criteria to keep the message focused.

    Args:
        declining_signals : Flagged NormalizedSignals.
        blood_work_flags  : Out-of-range BloodWorkMarkers.

    Returns:
        List of up to 4 escalation criterion strings.
    """
    criteria = []

    for s in declining_signals:
        signal_criteria = ESCALATION_CRITERIA.get(s.name, [])
        if signal_criteria:
            criteria.append(signal_criteria[0])

    for marker in blood_work_flags:
        if "Glucose" in marker.name:
            criteria.extend(ESCALATION_CRITERIA.get("blood_glucose", [])[:1])
        if "Hemoglobin" in marker.name:
            criteria.extend(ESCALATION_CRITERIA.get("low_hemoglobin", [])[:1])

    seen = set()
    unique = []
    for c in criteria:
        if c not in seen:
            seen.add(c)
            unique.append(c)
        if len(unique) >= 4:
            break

    return unique


def score(payload: HealthPayload) -> ScoreOutput:
    """
    Main entry point. Runs the full scoring pipeline.

    Steps:
        1. Normalize all signals
        2. Check absolute thresholds for extended signals
        3. Identify trending-down signals
        4. Validate blood work
        5. Check vitamin D seasonal risk
        6. Classify risk tier
        7. Build prevention actions and escalation criteria
        8. Package into ScoreOutput

    Args:
        payload : HealthPayload with user_id, signals, optional blood_work
                  and optional context.

    Returns:
        ScoreOutput with complete evidence, actions, and escalation criteria.
    """
    # Step 1: normalize
    all_signals = normalize_payload(payload)

    # Step 2 & 3: identify declining signals
    # Include signals that fail trend check OR absolute threshold check
    trend_declining = [
        s for s in all_signals.values()
        if is_signal_declining(s)
    ]
    absolute_flagged = [
        s for s in all_signals.values()
        if check_absolute_thresholds(s)
        and s not in trend_declining
    ]
    declining = trend_declining + absolute_flagged

    # Step 4: blood work
    blood_work_flags = validate_blood_work(payload.blood_work)
    has_abnormal_bw = len(blood_work_flags) > 0

    # Check for emergency SpO2
    spo2_signal = all_signals.get("spo2")
    has_critical_spo2 = (
        spo2_signal is not None
        and spo2_signal.today < SPO2_EMERGENCY_THRESHOLD
    )

    # Step 5: vitamin D
    vitamin_d_risk = (
        payload.context.vitamin_d_risk
        if payload.context else False
    )

    # Step 6: classify
    risk_tier = classify_risk_tier(
        len(declining),
        has_critical_spo2=has_critical_spo2,
        has_abnormal_blood_work=has_abnormal_bw,
    )

    # Step 7: prevention + escalation
    prevention = build_prevention_actions(declining, blood_work_flags, vitamin_d_risk)
    escalation = build_escalation_criteria(declining, blood_work_flags)

    # Step 8: days of concern
    days_of_concern = max(
        (s.consecutive_decline_days for s in declining),
        default=0
    )

    return ScoreOutput(
        user_id=payload.user_id,
        risk_tier=risk_tier,
        declining_signals=declining,
        all_signals=all_signals,
        days_of_concern=days_of_concern,
        blood_work_flags=blood_work_flags,
        vitamin_d_risk=vitamin_d_risk,
        context=payload.context,
        prevention_actions=prevention,
        escalation_criteria=escalation,
    )


def score_with_severity(payload: HealthPayload) -> tuple[ScoreOutput, float]:
    """
    Convenience wrapper returning (ScoreOutput, severity_float).
    Person D uses this to drive both risk badge and severity bar.
    """
    result = score(payload)
    severity = compute_severity_score(result.declining_signals, result.blood_work_flags)
    return result, severity
