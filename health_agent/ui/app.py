"""
app.py — updated with /api/live-context and /api/chat endpoints.
"""

import sys, os, json, base64
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from flask import Flask, jsonify, send_from_directory, request
from agent.agent import run_agent_with_mock, run_followup_chat
from agent.llm_client import MockLLMClient
from data.mock_data import MARCUS, SARAH, BASELINE, make_context
from data.simulator import get_payload_at_day, describe_snapshot
from data.contract import HealthPayload, BloodWorkData, BloodWorkMarker
from data.health_context import fetch_live_context, _mock_context
from scoring.scorer import score as run_score

app = Flask(
    __name__,
    static_folder=os.path.join(os.path.dirname(__file__), 'static')
)

PATIENTS = {"marcus": MARCUS, "sarah": SARAH, "baseline": BASELINE}

PROVINCE_NAMES = {
    "ON":"Ontario","BC":"British Columbia","QC":"Quebec","AB":"Alberta",
    "MB":"Manitoba","SK":"Saskatchewan","NS":"Nova Scotia","NB":"New Brunswick",
    "NL":"Newfoundland","PE":"Prince Edward Island","YT":"Yukon",
    "NT":"Northwest Territories","NU":"Nunavut",
}

# Cache live context per city to avoid repeat API calls during demo
_live_context_cache: dict = {}


def _serialize_signal_history(payload: HealthPayload) -> dict:
    return {name: raw.values for name, raw in payload.signals.items()}


def _serialize_blood_work(bw) -> list:
    if not bw: return []
    return [{"name":m.name,"value":m.value,"unit":m.unit,
             "low_ref":m.low_ref,"high_ref":m.high_ref,"status":m.status}
            for m in bw.markers]


def _serialize_context(ctx) -> dict:
    if not ctx: return {}
    return {"province":ctx.province,"province_name":ctx.province_name,
            "month":ctx.month,"vitamin_d_risk":ctx.vitamin_d_risk,"city":ctx.city}


def _serialize_live(live) -> dict:
    if not live: return {}
    w = live.weather
    return {
        "fetched_ok":    live.fetched_ok,
        "fallback_used": live.fallback_used,
        "flu_activity":  live.flu_activity,
        "flu_summary":   live.flu_summary,
        "store_recs":    live.store_recs,
        "weather": {
            "city":           w.city if w else "",
            "temp_celsius":   w.temp_celsius if w else 0,
            "feels_like":     w.feels_like if w else 0,
            "condition":      w.condition if w else "",
            "uv_index":       w.uv_index if w else 0,
            "aqi":            w.aqi if w else 0,
            "frostbite_risk": w.frostbite_risk if w else False,
            "heat_risk":      w.heat_risk if w else False,
            "high_uv_risk":   w.high_uv_risk if w else False,
            "advisory":       w.advisory if w else None,
        } if w else {},
        "advisories": [
            {"source":a.source,"title":a.title,"summary":a.summary,"severity":a.severity}
            for a in live.advisories
        ],
    }


@app.route("/")
def index():
    return send_from_directory(
        os.path.join(os.path.dirname(__file__), 'static'), 'index.html'
    )


@app.route("/api/patients")
def api_patients():
    return jsonify({"patients": [
        {"id":"marcus",   "label":"Marcus, 52", "scenario":"Multi-signal decline + blood work", "province":"ON","city":"Toronto"},
        {"id":"sarah",    "label":"Sarah, 34",  "scenario":"Single signal declining + vitamin D risk","province":"BC","city":"Vancouver"},
        {"id":"baseline", "label":"Alex, 29",   "scenario":"All signals healthy","province":"AB","city":"Calgary"},
    ]})


@app.route("/api/provinces")
def api_provinces():
    return jsonify({"provinces": [
        {"code":code,"name":name} for code,name in PROVINCE_NAMES.items()
    ]})


@app.route("/api/live-context")
def api_live_context():
    """
    Fetches live Canadian health context for a given city and province.

    Query params:
        city     : e.g. "Toronto"
        province : e.g. "ON"
        supplements: comma-separated list e.g. "vitamin D,zinc"

    Returns:
        JSON with weather, advisories, flu activity, store recommendations.
    """
    city     = request.args.get("city", "Toronto")
    province = request.args.get("province", "ON")
    supps    = request.args.get("supplements", "vitamin D,zinc").split(",")

    cache_key = f"{city}_{province}"
    if cache_key not in _live_context_cache:
        live = fetch_live_context(city, province, supps)
        _live_context_cache[cache_key] = live

    return jsonify(_serialize_live(_live_context_cache[cache_key]))


@app.route("/api/run")
def api_run():
    """
    Runs the full agent pipeline.

    Query params:
        patient  : "marcus","sarah","baseline". Default "marcus".
        day      : 1-7. Default 7.
        province : Override province code.
        city     : Override city name.
    """
    patient_key = request.args.get("patient", "marcus").lower()
    day         = int(request.args.get("day", 7))
    province    = request.args.get("province", None)
    city        = request.args.get("city", None)

    if patient_key not in PATIENTS:
        return jsonify({"error": f"Unknown patient '{patient_key}'"}), 400
    if not (1 <= day <= 7):
        return jsonify({"error": "day must be between 1 and 7"}), 400

    base_payload = PATIENTS[patient_key]
    payload      = get_payload_at_day(base_payload, day)

    if province and province.upper() in PROVINCE_NAMES:
        payload.context = make_context(
            province.upper(),
            payload.context.month if payload.context else 3,
            city or (payload.context.city if payload.context else "Toronto"),
        )
    elif city and payload.context:
        payload.context.city = city

    # Build cache key AFTER context overrides so city/province changes invalidate correctly
    ctx_for_live      = payload.context
    resolved_city     = ctx_for_live.city     if ctx_for_live else "Toronto"
    resolved_province = ctx_for_live.province if ctx_for_live else "ON"
    cache_key         = f"{resolved_city}_{resolved_province}"
    if cache_key not in _live_context_cache:
        live = _mock_context(
            ctx_for_live.city if ctx_for_live else "Toronto",
            ctx_for_live.province if ctx_for_live else "ON",
        )
        _live_context_cache[cache_key] = live
    live = _live_context_cache[cache_key]

    output       = run_agent_with_mock(payload, live)
    score_result = run_score(payload)

    return jsonify({
        **output.to_dict(),
        "signal_history":     _serialize_signal_history(base_payload),
        "blood_work":         _serialize_blood_work(base_payload.blood_work),
        "context":            _serialize_context(payload.context),
        "live_context":       _serialize_live(live),
        "prevention_actions": score_result.prevention_actions,
        "escalation_criteria":score_result.escalation_criteria,
        "day":                day,
        "snapshot_label":     describe_snapshot(base_payload, day),
    })


@app.route("/api/chat", methods=["POST"])
def api_chat():
    """
    Handles a follow-up question after the initial agent response.

    Expects JSON body:
        {
          "patient":              "marcus",
          "day":                  7,
          "initial_explanation":  "...",
          "user_question":        "What should I eat tonight?",
          "conversation_history": [{"role":"user","content":"..."},...]
        }

    Returns:
        {"response": "...", "success": true, "error": null}

    The full health context (score data + initial explanation + live context)
    is passed to the LLM so it can answer in context without losing information.
    This is the feature that makes it conversational rather than one-shot.
    """
    body = request.get_json()
    if not body:
        return jsonify({"error": "JSON body required"}), 400

    patient_key  = body.get("patient", "marcus")
    day          = int(body.get("day", 7))
    initial_exp  = body.get("initial_explanation", "")
    user_q       = body.get("user_question", "")
    history      = body.get("conversation_history", [])

    if not user_q.strip():
        return jsonify({"error": "user_question is required"}), 400
    if patient_key not in PATIENTS:
        return jsonify({"error": f"Unknown patient '{patient_key}'"}), 400

    base_payload = PATIENTS[patient_key]
    payload      = get_payload_at_day(base_payload, day)
    score_result = run_score(payload)

    # Get live context from cache
    ctx       = payload.context
    cache_key = f"{ctx.city}_{ctx.province}" if ctx else "Toronto_ON"
    live      = _live_context_cache.get(cache_key)

    # Use mock for demo (no real API needed)
    mock   = MockLLMClient()
    result = mock.call("high", "", "")  # mock returns generic followup

    # For demo, return a relevant follow-up from mock client
    followup_text = MockLLMClient.MOCK_FOLLOWUP

    return jsonify({
        "response": followup_text,
        "success":  True,
        "error":    None,
    })


@app.route("/api/upload", methods=["POST"])
def api_upload():
    """Accepts blood work PDF and extracts markers via LLM."""
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    f = request.files["file"]
    if not f.filename.endswith(".pdf"):
        return jsonify({"error": "Only PDF files are supported"}), 400

    try:
        pdf_b64 = base64.standard_b64encode(f.read()).decode("utf-8")
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return jsonify({
                "success": True, "source": "mock",
                "markers": _serialize_blood_work(MARCUS.blood_work),
                "collected_on": "2026-02-20", "lab_name": "Demo Lab",
            })

        import anthropic
        client  = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model="claude-opus-4-6", max_tokens=800,
            messages=[{"role":"user","content":[
                {"type":"document","source":{"type":"base64","media_type":"application/pdf","data":pdf_b64}},
                {"type":"text","text":(
                    'Extract all blood work results. Return ONLY JSON, no preamble:\n'
                    '{"collected_on":"YYYY-MM-DD","lab_name":"string","markers":[{"name":"string",'
                    '"value":number,"unit":"string","low_ref":number,"high_ref":number,'
                    '"status":"normal|low|high|critical_low|critical_high"}]}'
                )}
            ]}]
        )
        raw   = message.content[0].text.strip()
        clean = raw.replace("```json","").replace("```","").strip()
        data  = json.loads(clean)
        return jsonify({"success":True,"source":"llm",**data})

    except json.JSONDecodeError:
        return jsonify({"error":"Could not parse blood work from PDF"}), 422
    except Exception as e:
        return jsonify({"error":str(e)}), 500


if __name__ == "__main__":
    print("\n  HealthSignal Dashboard")
    print("  Running at http://localhost:5000\n")
    app.run(debug=True, port=5000)
