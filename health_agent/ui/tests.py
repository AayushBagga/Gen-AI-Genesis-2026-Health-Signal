"""
tests.py
--------
Verification suite for Person D's UI layer (Flask API).

Run from the project root:
    python ui/tests.py

Tests the Flask API endpoints directly without a browser.
No server needs to be running — the tests use Flask's built-in
test client which runs the app in-process.

Cases covered:
    1.  GET / returns 200 and HTML content
    2.  GET /api/patients returns all 3 patients
    3.  GET /api/run default (marcus day 7) returns high risk
    4.  GET /api/run marcus day 3 returns normal risk
    5.  GET /api/run marcus day 6 returns mid risk
    6.  GET /api/run sarah day 7 returns low risk
    7.  GET /api/run baseline day 7 returns normal risk
    8.  GET /api/run response has all required JSON keys
    9.  GET /api/run signal_history has all 4 signal keys
    10. GET /api/run signal_history each signal has 7 values
    11. GET /api/run invalid patient returns 400
    12. GET /api/run invalid day returns 400
    13. GET /api/run day 1 returns valid response (edge case)
    14. GET /api/run day 7 returns valid response (edge case)
    15. Severity is 0.0 for baseline, > 0 for marcus day 7
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import json
from ui.app import app


# ── TEST CLIENT ──
client = app.test_client()
app.config["TESTING"] = True


# ── ASSERTION HELPERS ──
def assert_equal(label, actual, expected):
    if actual == expected:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label}")
        print(f"        expected : {expected}")
        print(f"        actual   : {actual}")

def assert_true(label, condition):
    if condition:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label} (condition was False)")

def assert_in(label, key, container):
    if key in container:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label} ('{key}' not found in {list(container)[:6]}...)")


# ── REQUIRED JSON KEYS ──
REQUIRED_RUN_KEYS = [
    "user_id", "risk_tier", "agent_explanation", "action",
    "declining_signals", "days_of_concern", "severity",
    "llm_success", "error", "signal_history", "day", "snapshot_label"
]


# ── TESTS ──

def test_index_serves_html():
    """
    Tests that GET / returns a 200 with HTML content.
    If this fails the dashboard won't load in a browser.
    """
    print("\nGroup 1: index route")
    res = client.get("/")
    assert_equal("GET / returns 200",              res.status_code, 200)
    assert_true("response contains HTML doctype",
                b"<!DOCTYPE html>" in res.data or b"<!doctype html>" in res.data.lower())


def test_patients_endpoint():
    """
    Tests that /api/patients returns all 3 demo patients.
    """
    print("\nGroup 2: /api/patients")
    res = client.get("/api/patients")
    assert_equal("status 200", res.status_code, 200)
    data = json.loads(res.data)
    assert_in("has 'patients' key", "patients", data)
    assert_equal("3 patients returned", len(data["patients"]), 3)
    ids = [p["id"] for p in data["patients"]]
    assert_true("marcus in patients",   "marcus"   in ids)
    assert_true("sarah in patients",    "sarah"    in ids)
    assert_true("baseline in patients", "baseline" in ids)


def test_marcus_day7_high():
    """
    Tests that Marcus on day 7 returns high risk — the primary demo scenario.
    """
    print("\nGroup 3: marcus day 7 → high")
    res = client.get("/api/run?patient=marcus&day=7")
    assert_equal("status 200", res.status_code, 200)
    data = json.loads(res.data)
    assert_equal("risk_tier is high",  data["risk_tier"], "high")
    assert_equal("action is contact_gp_urgently",
                 data["action"], "contact_gp_urgently")


def test_marcus_day3_normal():
    """
    Tests that Marcus on day 3 returns normal — pattern hasn't emerged yet.
    This is the demo's "before" state.
    """
    print("\nGroup 4: marcus day 3 → normal")
    res = client.get("/api/run?patient=marcus&day=3")
    data = json.loads(res.data)
    assert_equal("risk_tier is normal", data["risk_tier"], "normal")


def test_marcus_day6_mid():
    """
    Tests that Marcus on day 6 returns mid — pattern is emerging.
    This is the demo's midpoint escalation.
    """
    print("\nGroup 5: marcus day 6 → mid")
    res = client.get("/api/run?patient=marcus&day=6")
    data = json.loads(res.data)
    assert_equal("risk_tier is mid",    data["risk_tier"], "mid")
    assert_equal("action is suggest_gp_or_811",
                 data["action"], "suggest_gp_or_811")


def test_sarah_day7_low():
    """
    Tests that Sarah on day 7 returns low — one signal declining.
    """
    print("\nGroup 6: sarah day 7 → low")
    res = client.get("/api/run?patient=sarah&day=7")
    data = json.loads(res.data)
    assert_equal("risk_tier is low",   data["risk_tier"], "low")
    assert_equal("action is insight_notification",
                 data["action"], "insight_notification")
    assert_equal("1 declining signal", len(data["declining_signals"]), 1)


def test_baseline_day7_normal():
    """
    Tests that the healthy baseline patient returns normal on day 7.
    False-positive check for the UI layer.
    """
    print("\nGroup 7: baseline day 7 → normal")
    res = client.get("/api/run?patient=baseline&day=7")
    data = json.loads(res.data)
    assert_equal("risk_tier is normal", data["risk_tier"], "normal")
    assert_equal("action is no_action", data["action"], "no_action")
    assert_equal("0 declining signals", len(data["declining_signals"]), 0)


def test_response_keys():
    """
    Tests that the /api/run response contains every key Person D's
    frontend expects. Missing keys cause silent UI failures.
    """
    print("\nGroup 8: response key completeness")
    res = client.get("/api/run?patient=marcus&day=7")
    data = json.loads(res.data)
    for key in REQUIRED_RUN_KEYS:
        assert_in(f"response has key '{key}'", key, data)


def test_signal_history_keys():
    """
    Tests that signal_history contains all 4 signal names.
    The frontend renders 4 sparklines — missing any crashes the UI.
    """
    print("\nGroup 9: signal_history has all 4 signals")
    res = client.get("/api/run?patient=marcus&day=7")
    data = json.loads(res.data)
    history = data["signal_history"]
    for sig in ["activity", "cardiovascular", "sleep", "nutrition"]:
        assert_in(f"signal_history has '{sig}'", sig, history)


def test_signal_history_length():
    """
    Tests that each signal in signal_history has exactly 7 values.
    Sparklines need exactly 7 data points to render correctly.
    """
    print("\nGroup 10: signal_history each signal has 7 values")
    res = client.get("/api/run?patient=marcus&day=7")
    data = json.loads(res.data)
    for name, values in data["signal_history"].items():
        assert_equal(f"{name} has 7 values", len(values), 7)


def test_invalid_patient_400():
    """
    Tests that an unknown patient name returns HTTP 400.
    Prevents silent failures when the frontend sends a bad value.
    """
    print("\nGroup 11: invalid patient → 400")
    res = client.get("/api/run?patient=dr_house&day=7")
    assert_equal("status 400 for unknown patient", res.status_code, 400)


def test_invalid_day_400():
    """
    Tests that a day value outside 1-7 returns HTTP 400.
    """
    print("\nGroup 12: invalid day → 400")
    res_low  = client.get("/api/run?patient=marcus&day=0")
    res_high = client.get("/api/run?patient=marcus&day=8")
    assert_equal("day 0 returns 400", res_low.status_code,  400)
    assert_equal("day 8 returns 400", res_high.status_code, 400)


def test_edge_day_1():
    """
    Tests that day=1 (minimum) returns a valid response without error.
    Edge case: only 1 real data point, padded to 7.
    """
    print("\nGroup 13: edge case day 1")
    res = client.get("/api/run?patient=marcus&day=1")
    assert_equal("status 200 for day 1", res.status_code, 200)
    data = json.loads(res.data)
    assert_true("risk_tier is a string", isinstance(data["risk_tier"], str))
    assert_true("agent_explanation non-empty", len(data["agent_explanation"]) > 0)


def test_edge_day_7():
    """
    Tests that day=7 (maximum) returns a valid response.
    """
    print("\nGroup 14: edge case day 7")
    res = client.get("/api/run?patient=marcus&day=7")
    assert_equal("status 200 for day 7", res.status_code, 200)
    data = json.loads(res.data)
    assert_true("explanation non-empty", len(data["agent_explanation"]) > 0)


def test_severity_values():
    """
    Tests that severity is 0.0 for healthy patient and > 0 for Marcus.
    The UI severity bar depends on this being correct.
    """
    print("\nGroup 15: severity values via API")
    res_base   = client.get("/api/run?patient=baseline&day=7")
    res_marcus = client.get("/api/run?patient=marcus&day=7")
    base_sev   = json.loads(res_base.data)["severity"]
    marc_sev   = json.loads(res_marcus.data)["severity"]

    assert_equal("baseline severity is 0.0", base_sev, 0.0)
    assert_true("marcus severity > 0",       marc_sev > 0)
    assert_true("marcus severity <= 1.0",    marc_sev <= 1.0)


# ── RUNNER ──
if __name__ == "__main__":
    print("=" * 55)
    print("Running Person D UI layer tests")
    print("=" * 55)

    test_index_serves_html()
    test_patients_endpoint()
    test_marcus_day7_high()
    test_marcus_day3_normal()
    test_marcus_day6_mid()
    test_sarah_day7_low()
    test_baseline_day7_normal()
    test_response_keys()
    test_signal_history_keys()
    test_signal_history_length()
    test_invalid_patient_400()
    test_invalid_day_400()
    test_edge_day_1()
    test_edge_day_7()
    test_severity_values()

    print("\n" + "=" * 55)
    print("Done. All PASS = dashboard is ready to demo.")
    print("=" * 55)
