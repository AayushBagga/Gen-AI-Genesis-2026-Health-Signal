"""
prompts.py — updated to inject live health context, weather advisories,
flu surveillance, and store recommendations into every prompt.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from data.contract import ScoreOutput
from data.health_context import (
    LiveHealthContext,
    format_weather_for_prompt,
    format_advisories_for_prompt,
    format_stores_for_prompt,
    format_flu_for_prompt,
)

SYSTEM_PROMPT = """You are a proactive personal health intelligence agent \
helping Canadians prevent health problems before they need a doctor.

Your job is to reason over a person's passive health data and give them \
genuinely useful, specific guidance — not generic advice.

Hard rules:
- Only reference the specific data you are given. Never invent numbers.
- Never diagnose. Never name specific diseases unless the data obviously \
  points to one (e.g. SpO2 below 92%).
- Always follow this structure: what you noticed → what it might mean → \
  what to do at home → when to escalate → who to contact.
- Write in second person (you / your), directly to the person.
- Keep responses under 180 words.
- Write in natural flowing sentences. No bullet points or lists.
- Reference 811 (Health Link) for non-emergency escalation.
- When referencing 811, tell the person WHAT TO SAY when they call.
- Incorporate weather and health advisory context when relevant.
- If store recommendations are provided, name the specific store and product.
- Mention seasonal context (vitamin D, winter, UV) when relevant.
- Do not start your response with "I"."""


def _format_signal_evidence(score: ScoreOutput) -> str:
    if not score.declining_signals:
        return "No signals declining."
    lines = []
    for s in score.declining_signals:
        pct = abs(round(s.trend * 100))
        direction = "above" if s.name in {
            "screen_time","noise_exposure","gait_asymmetry","wrist_temp"
        } else "below"
        lines.append(
            f"- {s.name.replace('_',' ').capitalize()} ({s.unit}): "
            f"today {s.today} — {pct}% {direction} your 7-day average "
            f"for {s.consecutive_decline_days} consecutive days"
        )
    return "\n".join(lines)


def _format_all_signals(score: ScoreOutput) -> str:
    core = ["activity","cardiovascular","sleep","nutrition"]
    lines = []
    for name in core:
        s = score.all_signals.get(name)
        if not s: continue
        pct = round(abs(s.trend * 100))
        direction = "above" if s.trend >= 0 else "below"
        lines.append(f"- {name.capitalize()}: {s.today} {s.unit} ({pct}% {direction} your average)")
    return "\n".join(lines)


def _format_blood_work(score: ScoreOutput) -> str:
    if not score.blood_work_flags:
        return ""
    lines = ["Recent blood work flagged:"]
    for m in score.blood_work_flags:
        direction = "above" if m.status in ("high","critical_high") else "below"
        lines.append(
            f"- {m.name}: {m.value} {m.unit} "
            f"({direction} normal range {m.low_ref}–{m.high_ref} {m.unit})"
        )
    return "\n".join(lines)


def _format_canadian_context(score: ScoreOutput) -> str:
    if not score.context:
        return ""
    parts = [f"Patient is in {score.context.city}, {score.context.province_name}, Canada."]
    if score.vitamin_d_risk:
        parts.append(
            f"It is month {score.context.month} — low-sunlight season in "
            f"{score.context.province_name}. Vitamin D deficiency risk is elevated."
        )
    return " ".join(parts)


def _format_prevention(score: ScoreOutput) -> str:
    if not score.prevention_actions: return ""
    return "Suggested home actions: " + "; ".join(score.prevention_actions[:3])


def _format_escalation(score: ScoreOutput) -> str:
    if not score.escalation_criteria: return ""
    return "Escalate if: " + "; ".join(score.escalation_criteria[:3])


def _format_811_script(score: ScoreOutput) -> str:
    if not score.declining_signals: return ""
    summary = ", ".join(
        f"{s.name.replace('_',' ')} down {abs(round(s.trend*100))}%"
        for s in score.declining_signals[:3]
    )
    return (
        f"If calling 811, tell the nurse: your {summary} have been "
        f"declining for {score.days_of_concern} days and you'd like "
        f"guidance on whether to see your family doctor."
    )


def _live_section(live: LiveHealthContext) -> str:
    """Combines all live context into one injectable block."""
    if not live or not live.fetched_ok:
        return ""
    parts = []
    w = format_weather_for_prompt(live)
    if w: parts.append(w)
    a = format_advisories_for_prompt(live)
    if a: parts.append(a)
    f = format_flu_for_prompt(live)
    if f: parts.append(f)
    s = format_stores_for_prompt(live)
    if s: parts.append(s)
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# PROMPT BUILDERS
# ---------------------------------------------------------------------------

def _prompt_normal(score: ScoreOutput, live: LiveHealthContext) -> str:
    signals  = _format_all_signals(score)
    context  = _format_canadian_context(score)
    live_sec = _live_section(live)

    seasonal = ""
    if score.vitamin_d_risk and live and live.store_recs:
        seasonal = (
            "Vitamin D risk is elevated this season. "
            "Name one specific store and product from the store recommendations "
            "where they can pick up vitamin D."
        )

    return f"""All health signals are within normal range today.

Signal summary:
{signals}

{context}
{live_sec}
{seasonal}

Write a warm, brief check-in naming the specific signals. If there is a \
weather advisory or health news, mention it in one sentence as a helpful \
heads-up. If vitamin D risk is present, name a specific store and product \
from the list. Under 100 words."""


def _prompt_low(score: ScoreOutput, live: LiveHealthContext) -> str:
    evidence   = _format_signal_evidence(score)
    context    = _format_canadian_context(score)
    prevention = _format_prevention(score)
    live_sec   = _live_section(live)
    days = score.declining_signals[0].consecutive_decline_days if score.declining_signals else 0

    return f"""One health signal has been trending lower for {days} days.

Signal evidence:
{evidence}

{context}
{live_sec}
{prevention}

Write a gentle, informative message. Explain what you noticed with the \
specific numbers. What this signal typically reflects in everyday terms. \
If weather or flu activity is relevant to this signal, connect them briefly. \
Give 1-2 specific home actions. If store recommendations are available, \
name one specific product and store. Tell them when to consider calling 811. \
Under 130 words."""


def _prompt_mid(score: ScoreOutput, live: LiveHealthContext) -> str:
    evidence   = _format_signal_evidence(score)
    context    = _format_canadian_context(score)
    prevention = _format_prevention(score)
    escalation = _format_escalation(score)
    script_811 = _format_811_script(score)
    live_sec   = _live_section(live)
    days  = score.days_of_concern
    names = " and ".join(s.name.replace("_"," ") for s in score.declining_signals[:2])

    return f"""Multiple health signals have been declining together for {days} days.

Signal evidence:
{evidence}

{context}
{live_sec}
{prevention}
{escalation}
{script_811}

Write a clear, caring message. Explain that {names} declining together \
is more meaningful than either alone. If current flu activity or weather \
could be contributing, say so in one sentence. Give 2 specific home actions. \
If store recs are available name one product and store. Then the 811 script. \
Under 150 words."""


def _prompt_high(score: ScoreOutput, live: LiveHealthContext) -> str:
    evidence   = _format_signal_evidence(score)
    context    = _format_canadian_context(score)
    blood      = _format_blood_work(score)
    prevention = _format_prevention(score)
    escalation = _format_escalation(score)
    script_811 = _format_811_script(score)
    live_sec   = _live_section(live)
    days = score.days_of_concern
    num  = len(score.declining_signals)

    return f"""Several health signals have been declining significantly for {days} days. \
{num} signals declining together is an unusual pattern.

Signal evidence:
{evidence}

{blood}
{context}
{live_sec}
{prevention}
{escalation}
{script_811}

Follow this exact structure:
1. What you noticed — name each signal with its numbers.
2. What it might mean — without diagnosing. If flu activity or cold weather \
   is relevant, connect it briefly.
3. What to try at home — 2 specific actions. Name a specific Canadian store \
   and product from the store recommendations list if available.
4. When to escalate — use the escalation criteria.
5. Who to contact — 811 script for non-emergency, doctor for blood work follow-up.
6. One sentence on dental health — sustained stress can show in oral health.
Under 180 words."""


# ---------------------------------------------------------------------------
# PUBLIC ENTRY POINT
# ---------------------------------------------------------------------------

def build_prompt(
    score: ScoreOutput,
    live: LiveHealthContext = None,
) -> tuple[str, str]:
    """
    Returns (system_prompt, user_prompt).

    Args:
        score : ScoreOutput from Person B's scorer.
        live  : Optional LiveHealthContext from health_context.py.
                If None the prompt still works — just without live data.

    Returns:
        Tuple of (system_prompt, user_prompt).

    Raises:
        ValueError for unknown risk tier.
    """
    builders = {
        "normal": _prompt_normal,
        "low":    _prompt_low,
        "mid":    _prompt_mid,
        "high":   _prompt_high,
    }
    if score.risk_tier not in builders:
        raise ValueError(f"Unknown risk tier '{score.risk_tier}'")

    return SYSTEM_PROMPT, builders[score.risk_tier](score, live)
