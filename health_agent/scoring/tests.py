"""
tests.py
--------
Verification suite for Person B's scoring engine.

Run this file directly to check all scenarios pass before handing
off to Person C:

    python scoring/tests.py

All three test scenarios must print PASS. Any FAIL means the scorer
has a bug that will break Person C's agent loop and Person D's demo.

Scenarios covered:
    1. BASELINE patient  → expect "normal", 0 declining signals
    2. SARAH patient     → expect "low",    1 declining signal (activity)
    3. MARCUS patient    → expect "high",   4 declining signals
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from data.mock_data import MARCUS, SARAH, BASELINE
from scoring.scorer import score, score_with_severity


def assert_equal(label: str, actual, expected):
    """
    Simple assertion helper. Prints PASS or FAIL with details.

    Args:
        label    : Description of what is being tested.
        actual   : The value produced by the code under test.
        expected : The value we expect.
    """
    if actual == expected:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label}")
        print(f"        expected: {expected}")
        print(f"        actual:   {actual}")


def test_baseline_patient():
    """
    Tests that a healthy patient with no meaningful signal changes
    produces a "normal" risk tier and zero declining signals.

    This is the false-positive check. If this fails the scorer is
    generating alerts when it shouldn't be.
    """
    print("\nScenario 1: BASELINE (healthy patient)")
    result = score(BASELINE)

    assert_equal("risk_tier is 'normal'", result.risk_tier, "normal")
    assert_equal("0 declining signals",   len(result.declining_signals), 0)
    assert_equal("days_of_concern is 0",  result.days_of_concern, 0)


def test_sarah_one_signal():
    """
    Tests that a patient with one declining signal (activity only)
    produces a "low" risk tier and exactly one declining signal.

    Also verifies the declining signal is the correct one (activity).
    """
    print("\nScenario 2: SARAH (one signal declining)")
    result = score(SARAH)

    assert_equal("risk_tier is 'low'",       result.risk_tier, "low")
    assert_equal("1 declining signal",        len(result.declining_signals), 1)
    assert_equal("declining signal is activity",
                 result.declining_signals[0].name, "activity")


def test_marcus_multi_signal():
    """
    Tests that Marcus's 7-day multi-signal decline produces a "high"
    risk tier with all 4 signals flagged.

    This is the primary demo scenario. If this fails the core value
    proposition of the system doesn't work.
    """
    print("\nScenario 3: MARCUS (multi-signal decline)")
    result = score(MARCUS)

    declining_names = sorted(s.name for s in result.declining_signals)

    assert_equal("risk_tier is 'high'",     result.risk_tier, "high")
    assert_equal("4 declining signals",     len(result.declining_signals), 4)
    assert_equal("all 4 signals flagged",   declining_names,
                 ["activity", "cardiovascular", "nutrition", "sleep"])
    assert_equal("days_of_concern >= 4",    result.days_of_concern >= 4, True)


def test_severity_score():
    """
    Tests that compute_severity_score returns a float in [0.0, 1.0]
    for both a healthy patient (should be 0.0) and Marcus (should be > 0).

    Also verifies the tuple return from score_with_severity.
    """
    print("\nScenario 4: severity score shape checks")

    _, severity_baseline = score_with_severity(BASELINE)
    assert_equal("baseline severity is 0.0", severity_baseline, 0.0)

    _, severity_marcus = score_with_severity(MARCUS)
    assert_equal("marcus severity > 0",      severity_marcus > 0, True)
    assert_equal("marcus severity <= 1.0",   severity_marcus <= 1.0, True)


def test_all_signal_fields_present():
    """
    Verifies that ScoreOutput.all_signals always contains all 4 signal
    keys regardless of risk tier.

    Person D's UI expects all 4 sparklines to be renderable even when
    risk is "normal". This test catches any accidental filtering.
    """
    print("\nScenario 5: all_signals completeness")
    result = score(BASELINE)
    expected_keys = {"activity", "cardiovascular", "sleep", "nutrition"}

    assert_equal("all 4 keys present in all_signals",
                 set(result.all_signals.keys()), expected_keys)


if __name__ == "__main__":
    print("=" * 50)
    print("Running Person B scoring engine tests")
    print("=" * 50)

    test_baseline_patient()
    test_sarah_one_signal()
    test_marcus_multi_signal()
    test_severity_score()
    test_all_signal_fields_present()

    print("\n" + "=" * 50)
    print("Done. All PASS = ready to hand off to Person C.")
    print("=" * 50)
