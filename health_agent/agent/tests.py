"""
tests.py
--------
Verification suite for Person C's agent module.

Run this file directly from the project root:

    python agent/tests.py

All tests use MockLLMClient — no real API calls are made and no
API key is required. Every test should print PASS.

Cases covered:
    1.  Prompt builds without error for all 4 risk tiers
    2.  Prompt for "normal" tier contains all 4 signal names
    3.  Prompt for "low" tier references the declining signal name
    4.  Prompt for "mid" tier references both declining signal names
    5.  Prompt for "high" tier contains the dental hook sentence
    6.  build_prompt raises ValueError for unknown tier
    7.  AgentOutput has correct structure for BASELINE (normal)
    8.  AgentOutput has correct structure for SARAH (low)
    9.  AgentOutput has correct structure for MARCUS (high)
    10. Action routing maps correctly for all 4 tiers
    11. Severity is 0.0 for normal, > 0 for high
    12. LLM failure triggers fallback explanation, not a crash
    13. Fallback explanation is non-empty for all 4 tiers
    14. to_dict() returns all required keys for Person D
    15. run_agent_with_mock produces deterministic output on repeat calls
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from data.mock_data import MARCUS, SARAH, BASELINE
from data.contract import ScoreOutput
from scoring.scorer import score
from agent.prompts import build_prompt, SYSTEM_PROMPT
from agent.llm_client import MockLLMClient, LLMResponse
from agent.agent import run_agent_with_mock, AgentOutput, _map_action, _fallback_explanation


# ---------------------------------------------------------------------------
# ASSERTION HELPER
# ---------------------------------------------------------------------------

def assert_equal(label: str, actual, expected):
    if actual == expected:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label}")
        print(f"        expected : {expected}")
        print(f"        actual   : {actual}")


def assert_true(label: str, condition: bool):
    if condition:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label}")


def assert_raises(label: str, exception_type, fn, *args, **kwargs):
    """
    Asserts that calling fn(*args, **kwargs) raises exception_type.
    Prints PASS if it does, FAIL if it does not or raises the wrong type.
    """
    try:
        fn(*args, **kwargs)
        print(f"  FAIL  {label} (no exception raised)")
    except exception_type:
        print(f"  PASS  {label}")
    except Exception as e:
        print(f"  FAIL  {label} (wrong exception: {type(e).__name__}: {e})")


# ---------------------------------------------------------------------------
# HELPERS: pre-score all three patients once to avoid repetition
# ---------------------------------------------------------------------------

score_baseline = score(BASELINE)
score_sarah    = score(SARAH)
score_marcus   = score(MARCUS)

# Create a fake "mid" score by patching SARAH's result for mid-tier tests
# We need exactly 2 declining signals. We use a small helper:
from data.contract import NormalizedSignal

def _make_mid_score() -> ScoreOutput:
    """
    Builds a synthetic ScoreOutput with risk_tier="mid" and exactly
    2 declining signals. Used to test mid-tier prompt construction
    without needing a real patient that hits exactly mid.
    """
    fake_cardio = NormalizedSignal(
        name="cardiovascular",
        today=30, baseline=44.0, trend=-0.318,
        consecutive_decline_days=5, unit="hrv_ms"
    )
    fake_sleep = NormalizedSignal(
        name="sleep",
        today=0.65, baseline=0.81, trend=-0.198,
        consecutive_decline_days=4, unit="efficiency"
    )
    all_sigs = dict(score_baseline.all_signals)
    all_sigs["cardiovascular"] = fake_cardio
    all_sigs["sleep"] = fake_sleep

    return ScoreOutput(
        user_id="synthetic_mid",
        risk_tier="mid",
        declining_signals=[fake_cardio, fake_sleep],
        all_signals=all_sigs,
        days_of_concern=5,
    )

score_mid = _make_mid_score()


# ---------------------------------------------------------------------------
# TEST GROUPS
# ---------------------------------------------------------------------------

def test_prompt_builds_for_all_tiers():
    """
    Tests that build_prompt() executes without error for all 4 risk tiers
    and returns a 2-tuple of non-empty strings in each case.
    """
    print("\nGroup 1: prompt construction")

    for label, sc in [
        ("normal", score_baseline),
        ("low",    score_sarah),
        ("mid",    score_mid),
        ("high",   score_marcus),
    ]:
        sys_p, usr_p = build_prompt(sc)
        assert_true(f"build_prompt returns tuple for '{label}'",
                    isinstance(sys_p, str) and isinstance(usr_p, str))
        assert_true(f"system_prompt non-empty for '{label}'", len(sys_p) > 0)
        assert_true(f"user_prompt non-empty for '{label}'",   len(usr_p) > 0)


def test_prompt_content_normal():
    """
    Tests that the normal tier user prompt references all 4 signal names
    so the LLM can give a genuine all-clear across every signal.
    """
    print("\nGroup 2: normal prompt content")
    _, usr_p = build_prompt(score_baseline)

    for signal in ["activity", "cardiovascular", "sleep", "nutrition"]:
        assert_true(f"normal prompt contains '{signal}'",
                    signal.lower() in usr_p.lower())


def test_prompt_content_low():
    """
    Tests that the low tier user prompt references the specific
    declining signal name so the LLM mentions the right signal.
    """
    print("\nGroup 3: low prompt content")
    _, usr_p = build_prompt(score_sarah)
    declining_name = score_sarah.declining_signals[0].name

    assert_true(f"low prompt contains declining signal name '{declining_name}'",
                declining_name.lower() in usr_p.lower())


def test_prompt_content_mid():
    """
    Tests that the mid tier user prompt references both declining
    signal names so the LLM can explain the correlation.
    """
    print("\nGroup 4: mid prompt content")
    _, usr_p = build_prompt(score_mid)

    for s in score_mid.declining_signals:
        assert_true(f"mid prompt contains '{s.name}'",
                    s.name.lower() in usr_p.lower())


def test_prompt_content_high_dental():
    """
    Tests that the high tier user prompt includes the dental hook
    instruction so the LLM includes the Sun Life dental reference.
    """
    print("\nGroup 5: high prompt dental hook")
    _, usr_p = build_prompt(score_marcus)

    assert_true("high prompt contains dental reference",
                "dental" in usr_p.lower())


def test_build_prompt_raises_on_unknown_tier():
    """
    Tests that build_prompt() raises ValueError when given a ScoreOutput
    with an unrecognised risk_tier string.
    This defends against typos or scorer bugs bubbling up silently.
    """
    print("\nGroup 6: unknown tier raises ValueError")

    bad_score = ScoreOutput(
        user_id="bad",
        risk_tier="critical",          # not a valid tier
        declining_signals=[],
        all_signals=score_baseline.all_signals,
        days_of_concern=0,
    )
    assert_raises("build_prompt raises ValueError for unknown tier",
                  ValueError, build_prompt, bad_score)


def test_agent_output_structure_normal():
    """
    Tests the full AgentOutput shape for a normal (healthy) patient.
    Verifies that no action is triggered and explanation is non-empty.
    """
    print("\nGroup 7: AgentOutput structure — BASELINE (normal)")
    output = run_agent_with_mock(BASELINE)

    assert_equal("risk_tier is 'normal'",     output.risk_tier, "normal")
    assert_equal("action is 'no_action'",     output.action, "no_action")
    assert_equal("0 declining signals",       len(output.declining_signals), 0)
    assert_equal("days_of_concern is 0",      output.days_of_concern, 0)
    assert_equal("severity is 0.0",           output.severity, 0.0)
    assert_true("explanation is non-empty",   len(output.agent_explanation) > 0)
    assert_true("llm_success is True",        output.llm_success)
    assert_equal("error is None",             output.error, None)


def test_agent_output_structure_low():
    """
    Tests AgentOutput for SARAH — one declining signal, low risk.
    """
    print("\nGroup 8: AgentOutput structure — SARAH (low)")
    output = run_agent_with_mock(SARAH)

    assert_equal("risk_tier is 'low'",            output.risk_tier, "low")
    assert_equal("action is 'insight_notification'",
                 output.action, "insight_notification")
    assert_equal("1 declining signal",            len(output.declining_signals), 1)
    assert_true("severity > 0",                   output.severity > 0)
    assert_true("explanation is non-empty",       len(output.agent_explanation) > 0)
    assert_true("llm_success is True",            output.llm_success)


def test_agent_output_structure_high():
    """
    Tests AgentOutput for MARCUS — four declining signals, high risk.
    This is the primary demo scenario.
    """
    print("\nGroup 9: AgentOutput structure — MARCUS (high)")
    output = run_agent_with_mock(MARCUS)

    assert_equal("risk_tier is 'high'",           output.risk_tier, "high")
    assert_equal("action is 'contact_gp_urgently'",
                 output.action, "contact_gp_urgently")
    assert_equal("4 declining signals",           len(output.declining_signals), 4)
    assert_true("days_of_concern >= 4",           output.days_of_concern >= 4)
    assert_true("severity > 0",                   output.severity > 0)
    assert_true("severity <= 1.0",                output.severity <= 1.0)
    assert_true("explanation is non-empty",       len(output.agent_explanation) > 0)
    assert_true("llm_success is True",            output.llm_success)


def test_action_routing():
    """
    Tests that _map_action returns the correct string for every tier.
    """
    print("\nGroup 10: action routing")
    assert_equal("normal → no_action",
                 _map_action("normal"), "no_action")
    assert_equal("low → insight_notification",
                 _map_action("low"), "insight_notification")
    assert_equal("mid → suggest_gp_or_811",
                 _map_action("mid"), "suggest_gp_or_811")
    assert_equal("high → contact_gp_urgently",
                 _map_action("high"), "contact_gp_urgently")


def test_severity_values():
    """
    Tests that severity is 0.0 for a healthy patient and > 0 for Marcus.
    """
    print("\nGroup 11: severity values")
    output_baseline = run_agent_with_mock(BASELINE)
    output_marcus   = run_agent_with_mock(MARCUS)

    assert_equal("baseline severity is 0.0",  output_baseline.severity, 0.0)
    assert_true("marcus severity > 0",        output_marcus.severity > 0)
    assert_true("marcus severity <= 1.0",     output_marcus.severity <= 1.0)


def test_llm_failure_uses_fallback():
    """
    Tests that when the LLM call fails, the agent returns a fallback
    explanation rather than crashing or returning empty text.

    This is the resilience test — the system must degrade gracefully.
    """
    print("\nGroup 12: LLM failure fallback")
    output = run_agent_with_mock(MARCUS, force_failure=True)

    assert_true("llm_success is False on forced failure",  not output.llm_success)
    assert_true("fallback explanation is non-empty",       len(output.agent_explanation) > 0)
    assert_true("error message is set",                    output.error is not None)
    assert_equal("risk_tier still correct despite failure", output.risk_tier, "high")
    assert_equal("action still correct despite failure",
                 output.action, "contact_gp_urgently")


def test_fallback_non_empty_all_tiers():
    """
    Tests that _fallback_explanation returns a non-empty string for
    every risk tier, including edge cases.
    """
    print("\nGroup 13: fallback explanations all tiers")
    for tier, sc in [
        ("normal", score_baseline),
        ("low",    score_sarah),
        ("mid",    score_mid),
        ("high",   score_marcus),
    ]:
        fb = _fallback_explanation(tier, sc)
        assert_true(f"fallback non-empty for '{tier}'", len(fb) > 0)


def test_to_dict_keys():
    """
    Tests that AgentOutput.to_dict() contains all keys Person D expects.
    If any key is missing, the UI will silently fail to render a field.
    """
    print("\nGroup 14: to_dict completeness")
    output = run_agent_with_mock(MARCUS)
    d = output.to_dict()

    required_keys = [
        "user_id", "risk_tier", "agent_explanation", "action",
        "declining_signals", "days_of_concern", "severity",
        "llm_success", "error",
    ]
    for key in required_keys:
        assert_true(f"to_dict() contains key '{key}'", key in d)


def test_deterministic_mock_output():
    """
    Tests that run_agent_with_mock produces identical output on two
    consecutive calls with the same input.

    Real LLM calls vary — mock calls must not.
    This verifies the demo is fully rehearsable.
    """
    print("\nGroup 15: deterministic mock output")
    out1 = run_agent_with_mock(MARCUS)
    out2 = run_agent_with_mock(MARCUS)

    assert_equal("explanation identical on repeat calls",
                 out1.agent_explanation, out2.agent_explanation)
    assert_equal("risk_tier identical on repeat calls",
                 out1.risk_tier, out2.risk_tier)
    assert_equal("severity identical on repeat calls",
                 out1.severity, out2.severity)


# ---------------------------------------------------------------------------
# RUNNER
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 55)
    print("Running Person C agent tests (no API key required)")
    print("=" * 55)

    test_prompt_builds_for_all_tiers()
    test_prompt_content_normal()
    test_prompt_content_low()
    test_prompt_content_mid()
    test_prompt_content_high_dental()
    test_build_prompt_raises_on_unknown_tier()
    test_agent_output_structure_normal()
    test_agent_output_structure_low()
    test_agent_output_structure_high()
    test_action_routing()
    test_severity_values()
    test_llm_failure_uses_fallback()
    test_fallback_non_empty_all_tiers()
    test_to_dict_keys()
    test_deterministic_mock_output()

    print("\n" + "=" * 55)
    print("Done. All PASS = ready to wire into Person D's UI.")
    print("=" * 55)
