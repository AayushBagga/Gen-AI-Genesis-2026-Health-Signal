"""
agent.py — updated to accept LiveHealthContext and support follow-up chat.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from data.contract import HealthPayload, ScoreOutput
from data.health_context import LiveHealthContext, _mock_context
from scoring.scorer import score
from agent.prompts import build_prompt
from agent.llm_client import call_llm, MockLLMClient, LLMResponse


class AgentOutput:
    """
    Final structured output of one agent run.

    Attributes:
        user_id            : From HealthPayload.
        risk_tier          : "normal","low","mid","high"
        agent_explanation  : LLM-generated plain language reasoning.
        action             : Routing string for Person D.
        declining_signals  : List of flagged signal name strings.
        days_of_concern    : Max consecutive decline days.
        severity           : 0.0–1.0 float for UI bar.
        llm_success        : True if LLM call succeeded.
        error              : None or error string.
        live_context_used  : True if live weather/news was injected.
    """
    def __init__(self, user_id, risk_tier, agent_explanation, action,
                 declining_signals, days_of_concern, severity,
                 llm_success, error=None, live_context_used=False):
        self.user_id           = user_id
        self.risk_tier         = risk_tier
        self.agent_explanation = agent_explanation
        self.action            = action
        self.declining_signals = declining_signals
        self.days_of_concern   = days_of_concern
        self.severity          = severity
        self.llm_success       = llm_success
        self.error             = error
        self.live_context_used = live_context_used

    def to_dict(self) -> dict:
        return {
            "user_id":            self.user_id,
            "risk_tier":          self.risk_tier,
            "agent_explanation":  self.agent_explanation,
            "action":             self.action,
            "declining_signals":  self.declining_signals,
            "days_of_concern":    self.days_of_concern,
            "severity":           self.severity,
            "llm_success":        self.llm_success,
            "error":              self.error,
            "live_context_used":  self.live_context_used,
        }

    def __repr__(self):
        return (f"AgentOutput(user={self.user_id}, tier={self.risk_tier}, "
                f"action={self.action}, llm_ok={self.llm_success})")


def _map_action(risk_tier: str) -> str:
    return {
        "normal": "no_action",
        "low":    "insight_notification",
        "mid":    "suggest_gp_or_811",
        "high":   "contact_gp_urgently",
    }.get(risk_tier, "no_action")


def _compute_severity(score_result: ScoreOutput) -> float:
    from scoring.thresholds import SIGNAL_WEIGHTS
    if not score_result.declining_signals:
        return 0.0
    weighted = sum(
        abs(s.trend) * SIGNAL_WEIGHTS.get(s.name, 1.0)
        for s in score_result.declining_signals
    )
    raw = weighted / len(score_result.declining_signals)
    return round(min(raw, 1.0), 3)


def _fallback_explanation(risk_tier: str, score_result: ScoreOutput) -> str:
    names = ", ".join(s.name for s in score_result.declining_signals)
    return {
        "normal": "Your health signals look stable today. Monitoring continues.",
        "low":    f"Your {names} signal has been trending lower. Worth keeping an eye on.",
        "mid":    (f"Your {names} signals have been declining together for "
                   f"{score_result.days_of_concern} days. Consider calling 811."),
        "high":   (f"Multiple signals ({names}) declining for "
                   f"{score_result.days_of_concern} days. Please contact your doctor or call 811 soon."),
    }.get(risk_tier, "Unable to generate health summary.")


def _run(payload: HealthPayload, live: LiveHealthContext,
         use_mock: bool, force_failure: bool) -> AgentOutput:
    """Internal shared pipeline for both real and mock runs."""
    score_result   = score(payload)
    system_p, user_p = build_prompt(score_result, live)

    if use_mock:
        mock = MockLLMClient(force_failure=force_failure)
        llm_response = mock.call(score_result.risk_tier, system_p, user_p)
    else:
        llm_response = call_llm(system_p, user_p)

    if llm_response.success:
        explanation = llm_response.text
        llm_success = True
        error       = None
    else:
        explanation = _fallback_explanation(score_result.risk_tier, score_result)
        llm_success = False
        error       = llm_response.error

    return AgentOutput(
        user_id=score_result.user_id,
        risk_tier=score_result.risk_tier,
        agent_explanation=explanation,
        action=_map_action(score_result.risk_tier),
        declining_signals=[s.name for s in score_result.declining_signals],
        days_of_concern=score_result.days_of_concern,
        severity=_compute_severity(score_result),
        llm_success=llm_success,
        error=error,
        live_context_used=(live is not None and live.fetched_ok),
    )


def run_agent(payload: HealthPayload, live: LiveHealthContext = None) -> AgentOutput:
    """
    Runs the full agent pipeline with the real Anthropic API.

    Args:
        payload : HealthPayload with user_id and signals.
        live    : Optional LiveHealthContext from health_context.py.

    Returns:
        AgentOutput — always returns, never raises.
    """
    return _run(payload, live, use_mock=False, force_failure=False)


def run_agent_with_mock(
    payload: HealthPayload,
    live: LiveHealthContext = None,
    force_failure: bool = False,
) -> AgentOutput:
    """
    Runs the pipeline with MockLLMClient. No API calls made.

    Args:
        payload       : HealthPayload.
        live          : Optional LiveHealthContext (mock data works fine here).
        force_failure : If True simulates LLM failure.

    Returns:
        AgentOutput with mock explanation text.
    """
    return _run(payload, live, use_mock=True, force_failure=force_failure)


def run_followup_chat(
    score_result: ScoreOutput,
    initial_explanation: str,
    user_question: str,
    conversation_history: list[dict] = None,
    live: LiveHealthContext = None,
) -> dict:
    """
    Handles a follow-up question from the user after the initial agent response.

    The full health context (score data + initial explanation + live context)
    is passed back to the LLM with the user's question so the agent can
    answer in context without losing any information.

    This is what makes it a genuine conversational agent rather than a
    one-shot alerting system.

    Args:
        score_result         : The ScoreOutput from the original run.
        initial_explanation  : The agent's first response text.
        user_question        : The user's follow-up question string.
        conversation_history : Optional list of prior {role, content} turns
                               for multi-turn conversations.
        live                 : Optional LiveHealthContext for weather/store context.

    Returns:
        Dict with keys:
            "response"  : The agent's follow-up answer string.
            "success"   : bool
            "error"     : None or error string
    """
    if conversation_history is None:
        conversation_history = []

    # Build a rich context block so the LLM remembers everything
    from data.health_context import (
        format_weather_for_prompt, format_stores_for_prompt
    )

    declining_summary = ", ".join(
        f"{s.name.replace('_',' ')} ({abs(round(s.trend*100))}% below baseline)"
        for s in score_result.declining_signals
    ) or "none"

    blood_summary = ""
    if score_result.blood_work_flags:
        blood_summary = "Blood work flags: " + ", ".join(
            f"{m.name} {m.status}" for m in score_result.blood_work_flags
        )

    weather_summary = ""
    store_summary   = ""
    if live and live.fetched_ok:
        weather_summary = format_weather_for_prompt(live)
        store_summary   = format_stores_for_prompt(live)

    context_block = f"""Patient context (do not repeat all of this — use it to answer the question):
Risk tier: {score_result.risk_tier}
Declining signals: {declining_summary}
Days of concern: {score_result.days_of_concern}
{blood_summary}
{weather_summary}
{store_summary}

Initial agent response:
{initial_explanation}"""

    system = (
        "You are a personal health intelligence agent continuing a conversation "
        "with a Canadian patient. You already assessed their health data — "
        "the context above has the full picture. Answer their follow-up question "
        "directly and specifically using that context. Stay under 120 words. "
        "Never diagnose. Reference 811 for escalation if relevant. "
        "If they ask about products or supplements, name specific Canadian stores."
    )

    # Build message list: context as first user message, then history, then new question
    messages = [{"role": "user", "content": context_block}]

    for turn in conversation_history:
        messages.append({"role": turn["role"], "content": turn["content"]})

    messages.append({"role": "user", "content": user_question})

    response = call_llm(system, "\n\n".join(
        f"{m['role'].upper()}: {m['content']}" for m in messages
    ))

    return {
        "response": response.text if response.success else _fallback_explanation(
            score_result.risk_tier, score_result
        ),
        "success": response.success,
        "error":   response.error,
    }
