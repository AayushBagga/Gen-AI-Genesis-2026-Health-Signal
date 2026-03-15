"""
simulator.py
------------
Simulates new health data arriving each day by slicing the full 7-day
window to progressively shorter views.

Used by Person D to animate the demo: start with 3 days of data that
looks mostly fine, then advance to day 5, day 6, day 7 — and show the
agent escalating its risk assessment as the pattern becomes undeniable.

Design note: rather than generating new synthetic data on the fly,
the simulator works by slicing existing mock data. This keeps the demo
deterministic and rehearsable.
"""

from data.contract import HealthPayload, RawSignal
from data.mock_data import MARCUS


def get_payload_at_day(payload: HealthPayload, day: int) -> HealthPayload:
    """
    Returns a new HealthPayload representing the patient's data as it
    would appear after `day` days of the 7-day window have elapsed.

    The returned payload always has exactly 7 values per signal:
    it pads the beginning with the earliest available value if fewer
    than 7 days have elapsed. This ensures the normalizer never receives
    a short window.

    Args:
        payload : The full 7-day HealthPayload to slice from.
        day     : Integer from 1 to 7 (inclusive). Day 7 = full data.

    Returns:
        A new HealthPayload where each signal's values list reflects
        data available up to and including the specified day.

    Raises:
        ValueError if day is not between 1 and 7.

    Example:
        early = get_payload_at_day(MARCUS, 3)
        # Returns a payload where only the first 3 days are "real",
        # padded to 7 so the normalizer accepts it.
    """
    if not (1 <= day <= 7):
        raise ValueError(f"day must be between 1 and 7. Got {day}.")

    sliced_signals = {}
    for name, raw in payload.signals.items():
        real_values = raw.values[:day]
        # Pad to 7 by repeating the earliest value at the front.
        # This represents "no unusual history before the window opened."
        pad_value = real_values[0]
        padded = [pad_value] * (7 - len(real_values)) + real_values
        sliced_signals[name] = RawSignal(values=padded, unit=raw.unit)

    return HealthPayload(
        user_id=f"{payload.user_id}_day{day}",
        signals=sliced_signals,
        blood_work=payload.blood_work,
        context=payload.context,
    )


def generate_demo_sequence(payload: HealthPayload, days: list[int] = None) -> list[HealthPayload]:
    """
    Generates a sequence of HealthPayload snapshots for a demo walkthrough.

    By default produces snapshots at days 3, 5, 6, and 7 — chosen because:
        Day 3 : pattern just starting, risk likely "normal" or "low"
        Day 5 : pattern emerging, risk likely "low" or "mid"
        Day 6 : pattern clear, risk likely "mid" or "high"
        Day 7 : full data, risk at its highest — the demo climax

    Args:
        payload : The source HealthPayload (typically MARCUS).
        days    : Optional list of day integers to use instead of default.
                  Each must be between 1 and 7.

    Returns:
        List of HealthPayload objects in chronological order.

    Example:
        sequence = generate_demo_sequence(MARCUS)
        for snap in sequence:
            result = run_agent(snap)
            print(snap.user_id, result["risk_tier"])
    """
    if days is None:
        days = [3, 5, 6, 7]

    return [get_payload_at_day(payload, d) for d in days]


def describe_snapshot(payload: HealthPayload, day: int) -> str:
    """
    Returns a human-readable label for a demo snapshot.
    Used by Person D to annotate the demo UI with a day counter.

    Args:
        payload : The HealthPayload (used for user_id only).
        day     : The day integer this snapshot represents.

    Returns:
        Formatted string like "Day 3 of 7 — Marcus (early window)"
    """
    stage = {
        1: "baseline",
        2: "baseline",
        3: "early window",
        4: "pattern emerging",
        5: "pattern emerging",
        6: "pattern clear",
        7: "full window",
    }.get(day, "")
    return f"Day {day} of 7 — {payload.user_id} ({stage})"
