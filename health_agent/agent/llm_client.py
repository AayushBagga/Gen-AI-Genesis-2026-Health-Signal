"""
llm_client.py — mock responses updated to include weather, store refs, follow-up.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from dotenv import load_dotenv
load_dotenv()

MODEL = "claude-opus-4-6"
MAX_TOKENS = 400


class LLMResponse:
    def __init__(self, text, success, error=None, input_tokens=0, output_tokens=0):
        self.text = text; self.success = success; self.error = error
        self.input_tokens = input_tokens; self.output_tokens = output_tokens

    def __repr__(self):
        if self.success:
            p = self.text[:60]+"..." if len(self.text)>60 else self.text
            return f"LLMResponse(success=True, text='{p}')"
        return f"LLMResponse(success=False, error='{self.error}')"


def call_llm(system_prompt: str, user_prompt: str) -> LLMResponse:
    """
    Calls the Anthropic Claude API. Never raises — all errors returned as
    failed LLMResponse objects.
    """
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return LLMResponse("", False, "ANTHROPIC_API_KEY not found in .env file.")
    try:
        import anthropic
        client  = anthropic.Anthropic(api_key=key)
        message = client.messages.create(
            model=MODEL, max_tokens=MAX_TOKENS,
            system=system_prompt,
            messages=[{"role":"user","content":user_prompt}]
        )
        if not message.content or not message.content[0].text.strip():
            return LLMResponse("", False, "API returned empty response.")
        return LLMResponse(
            message.content[0].text.strip(), True,
            input_tokens=message.usage.input_tokens,
            output_tokens=message.usage.output_tokens,
        )
    except Exception as e:
        return LLMResponse("", False, f"{type(e).__name__}: {str(e)}")


class MockLLMClient:
    """
    Drop-in mock. Responses now include weather, store names, and
    prevention-first language matching the updated prompt structure.

    Attributes:
        call_count    : Times call() was invoked.
        last_prompts  : (system, user) from most recent call.
        force_failure : If True all calls return failed LLMResponse.
    """

    MOCK_RESPONSES = {
        "normal": (
            "Your health signals all look good this week — cardiovascular, sleep, "
            "activity, and nutrition are all within your normal range. "
            "With the current wind chill in Toronto making it feel like -16°C, "
            "make sure to cover exposed skin when heading outside. "
            "Since it's a low-sunlight month, consider picking up Vitamin D3 1000 IU "
            "at Shoppers Drug Mart (Life Brand, around $8) to keep your levels up."
        ),
        "low": (
            "Over the past 4 days your activity level has dropped about 40% below "
            "your usual average. With respiratory illness circulating in Ontario right "
            "now, this kind of fatigue-driven activity drop is worth watching. "
            "Try a 15-minute walk after dinner for the next 3 days and aim for "
            "consistent sleep timing. You can pick up Cold FX at Shoppers Drug Mart "
            "as an early immune support measure. If activity stays low for another "
            "4 days or you develop fatigue that sleep doesn't fix, call 811 and "
            "mention your activity has been declining for over a week."
        ),
        "mid": (
            "Your cardiovascular and sleep signals have both been declining for 5 days "
            "— HRV down 27% and sleep efficiency at 68%. Two signals declining together "
            "is a pattern, not noise. With influenza A currently circulating in Ontario, "
            "this combination is consistent with early viral stress on your body. "
            "Prioritise 8 hours of sleep, cut caffeine after 2pm, and pick up "
            "Jamieson Zinc + Echinacea at Walmart for immune support. "
            "If no improvement in 3 days, call 811 and tell them your HRV and sleep "
            "have been declining together for 5 days and you'd like guidance."
        ),
        "high": (
            "Over 6 days your cardiovascular, sleep, activity, and nutrition signals "
            "have all declined significantly — HRV down 32%, sleep at 61%, steps down "
            "71%, and calories down 26%. Your recent blood work also shows low "
            "hemoglobin and elevated glucose, which may be amplifying your fatigue. "
            "With respiratory illness active in Ontario and cold weather stressing "
            "your immune system, this pattern warrants action. Start by prioritising "
            "sleep and picking up Floradix iron supplement at Shoppers Drug Mart. "
            "If you develop chest tightness, shortness of breath, or fever above "
            "38.5°C, call 811 immediately and mention your declining HRV and low "
            "hemoglobin. Bring your blood work to your next appointment. Sustained "
            "stress like this can also appear in your oral health — worth mentioning "
            "at your next dental visit."
        ),
    }

    MOCK_FOLLOWUP = (
        "Based on your current pattern — declining HRV and low hemoglobin — "
        "I'd focus on iron-rich foods tonight: lentil soup, spinach salad with "
        "lemon dressing (the vitamin C helps iron absorption), and lean red meat "
        "if that works for you. Avoid coffee or tea with your meal as they block "
        "iron absorption. You can also pick up Floradix liquid iron at Shoppers "
        "Drug Mart — it's gentler on the stomach than tablets."
    )

    def __init__(self, force_failure=False):
        self.call_count = 0; self.last_prompts = None
        self.force_failure = force_failure

    def call(self, risk_tier, system_prompt, user_prompt) -> LLMResponse:
        """
        Returns a pre-written mock response for the given tier.

        Args:
            risk_tier     : One of "normal","low","mid","high".
            system_prompt : Stored, not used.
            user_prompt   : Stored, not used.

        Returns:
            LLMResponse with mock text or failure.
        """
        self.call_count += 1
        self.last_prompts = (system_prompt, user_prompt)
        if self.force_failure:
            return LLMResponse("", False, "Simulated API failure.")
        if risk_tier not in self.MOCK_RESPONSES:
            raise ValueError(f"Unknown tier '{risk_tier}'")
        return LLMResponse(
            self.MOCK_RESPONSES[risk_tier], True,
            input_tokens=140, output_tokens=110,
        )
