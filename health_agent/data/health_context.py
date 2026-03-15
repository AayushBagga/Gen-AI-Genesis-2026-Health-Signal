"""
health_context.py
-----------------
Fetches live Canadian health context. Falls back to city-specific
realistic mock data when no API key is present.
"""

import os, sys, json
from dataclasses import dataclass, field
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


@dataclass
class WeatherSnapshot:
    city: str
    province: str
    temp_celsius: float
    feels_like: float
    condition: str
    uv_index: int
    aqi: int
    frostbite_risk: bool
    heat_risk: bool
    high_uv_risk: bool
    advisory: Optional[str] = None


@dataclass
class HealthAdvisory:
    source: str
    title: str
    summary: str
    severity: str
    url: Optional[str] = None


@dataclass
class LiveHealthContext:
    weather: Optional[WeatherSnapshot] = None
    advisories: list[HealthAdvisory] = field(default_factory=list)
    flu_activity: Optional[str] = None
    flu_summary: Optional[str] = None
    store_recs: list[str] = field(default_factory=list)
    fetched_ok: bool = False
    fallback_used: bool = False


# ---------------------------------------------------------------------------
# CITY-SPECIFIC MOCK DATA
# Each Canadian city gets realistic weather for March plus relevant context.
# ---------------------------------------------------------------------------

_CITY_WEATHER = {
    # (temp, feels_like, condition, uv, aqi, frostbite, heat, high_uv, advisory)
    "Toronto":       (-8,  -16, "Partly cloudy, wind chill", 2, 3, False, False, False,
                      "Wind chill making it feel like -16°C. Cover exposed skin outdoors."),
    "Vancouver":     (7,   4,  "Rainy with low cloud cover", 1, 2, False, False, False,
                      None),
    "Calgary":       (-4,  -11, "Clear and cold, chinook winds", 3, 2, False, False, False,
                      "Cold temperatures with wind chill near -11°C. Dress in layers."),
    "Montreal":      (-11, -19, "Snow flurries, overcast", 1, 3, False, False, False,
                      "Frostbite risk with wind chill near -19°C. Limit time outdoors."),
    "Ottawa":        (-13, -21, "Clear and very cold", 2, 2, False, False, False,
                      "Extreme wind chill near -21°C. Frostbite on exposed skin within 20 min."),
    "Edmonton":      (-14, -22, "Partly cloudy, strong northwest wind", 2, 2, False, False, False,
                      "Extreme cold warning. Wind chill -22°C — cover all exposed skin."),
    "Winnipeg":      (-18, -28, "Clear, bitter cold", 2, 2, True, False, False,
                      "Frostbite risk within 10 minutes on exposed skin. Stay indoors if possible."),
    "Halifax":       (-3,  -9,  "Overcast with light snow", 2, 2, False, False, False,
                      "Slippery conditions and wind chill near -9°C. Watch for ice."),
    "Saskatoon":     (-16, -24, "Clear and cold", 2, 2, False, False, False,
                      "Extreme cold. Wind chill -24°C — frostbite risk on exposed skin."),
    "Regina":        (-17, -25, "Mostly clear, cold", 2, 2, True, False, False,
                      "Frostbite warning. Wind chill -25°C — limit outdoor exposure."),
    "Quebec City":   (-14, -22, "Light snow, overcast", 1, 2, False, False, False,
                      "Wind chill near -22°C and slippery roads. Dress warmly."),
    "Whitehorse":    (-22, -32, "Clear and very cold", 1, 1, True, False, False,
                      "Extreme cold. Wind chill -32°C — frostbite in under 5 minutes on exposed skin."),
    "Yellowknife":   (-26, -36, "Clear, Arctic cold", 1, 1, True, False, False,
                      "Extreme cold warning. Wind chill -36°C — stay indoors if possible."),
    "Fredericton":   (-7,  -14, "Light snow, cloudy", 2, 2, False, False, False,
                      "Wind chill near -14°C. Watch for icy sidewalks."),
    "Charlottetown": (-6,  -13, "Overcast, light flurries", 2, 2, False, False, False,
                      "Wind chill near -13°C. Dress warmly for outdoor activities."),
    "St. John's":    (-4,  -12, "Cloudy with rain/snow mix", 2, 2, False, False, False,
                      "Wind chill near -12°C with wet conditions. Waterproof and warm layers."),
}

_CITY_ADVISORIES = {
    "Toronto": [
        HealthAdvisory("Toronto Public Health", "Respiratory illness elevated",
                       "RSV and influenza A activity elevated in the GTA. Vulnerable residents should avoid crowded spaces.",
                       "warning"),
        HealthAdvisory("Environment Canada", "Wind chill advisory",
                       "Wind chill values near -15 to -20°C this week. Frostbite possible within 30 minutes.",
                       "warning"),
    ],
    "Vancouver": [
        HealthAdvisory("BC Centre for Disease Control", "Respiratory illness circulating",
                       "Norovirus and respiratory illness circulating across Metro Vancouver. Practice frequent handwashing.",
                       "info"),
        HealthAdvisory("Metro Vancouver", "Air quality satisfactory",
                       "Air quality is currently satisfactory. Good conditions for outdoor activity.",
                       "info"),
    ],
    "Calgary": [
        HealthAdvisory("Alberta Health Services", "Cold weather health advisory",
                       "Temperatures below -10°C expected this week. Check on elderly neighbours and vulnerable individuals.",
                       "info"),
    ],
    "Montreal": [
        HealthAdvisory("Direction régionale de santé publique", "Grippe active",
                       "Influenza activity is moderate across the Montreal region. Vaccination still available at pharmacies.",
                       "warning"),
        HealthAdvisory("Environment Canada", "Winter storm watch",
                       "10–15 cm of snow expected over the next 24 hours. Plan travel accordingly.",
                       "alert"),
    ],
    "Winnipeg": [
        HealthAdvisory("Winnipeg Regional Health Authority", "Extreme cold warning",
                       "Temperatures below -20°C with wind chill near -28°C. Hypothermia and frostbite risk is high.",
                       "alert"),
    ],
}

_DEFAULT_ADVISORIES = [
    HealthAdvisory("Health Canada", "Respiratory illness activity elevated",
                   "Influenza and RSV activity remains elevated across Canada. Wash hands frequently and stay home if symptomatic.",
                   "warning"),
]

# Store recs are now dicts with full detail fields
# Each entry: {store, address, hours, product, price, why, emoji}
_CITY_STORE_RECS = {
    "Toronto": [
        {
            "store":   "Shoppers Drug Mart",
            "address": "700 Bay St, Toronto (multiple GTA locations)",
            "hours":   "Mon–Fri 8am–10pm · Sat–Sun 9am–9pm",
            "product": "Life Brand Vitamin D3 1000 IU, 200 tablets",
            "price":   "~$8",
            "why":     "Supports immunity and bone health — especially important during low-sunlight months in Ontario.",
            "emoji":   "💊",
        },
        {
            "store":   "Costco",
            "address": "900 Warden Ave, Scarborough / 75 Billy Bishop Way, Etobicoke",
            "hours":   "Mon–Fri 10am–8:30pm · Sat 9:30am–6pm · Sun 10am–6pm",
            "product": "Kirkland Vitamin D3 + K2, 180 softgels",
            "price":   "~$18",
            "why":     "K2 helps direct calcium to bones rather than arteries — better combination than D3 alone.",
            "emoji":   "🛒",
        },
        {
            "store":   "Walmart",
            "address": "900 Dufferin St, Toronto / 3185 Howard Ave, Mississauga",
            "hours":   "Open daily 7am–11pm",
            "product": "Jamieson Zinc + Echinacea, 60 capsules",
            "price":   "~$12",
            "why":     "Zinc supports immune response. Echinacea may reduce cold duration — useful given elevated flu activity.",
            "emoji":   "🛍",
        },
        {
            "store":   "Rexall",
            "address": "55 Bloor St W, Toronto (multiple downtown locations)",
            "hours":   "Mon–Fri 8am–9pm · Sat 9am–8pm · Sun 10am–6pm",
            "product": "Cold FX Extra Strength, 45 capsules",
            "price":   "~$30",
            "why":     "Evidence-backed immune support for early cold and flu symptoms. Best taken at first sign of illness.",
            "emoji":   "🏥",
        },
    ],
    "Vancouver": [
        {
            "store":   "Shoppers Drug Mart",
            "address": "1125 Davie St, Vancouver (multiple Metro Vancouver locations)",
            "hours":   "Mon–Fri 8am–10pm · Sat–Sun 9am–9pm",
            "product": "Life Brand Vitamin D3 1000 IU, 200 tablets",
            "price":   "~$8",
            "why":     "Vancouver's overcast winters mean limited sun exposure — D3 supplementation is widely recommended by BC physicians.",
            "emoji":   "💊",
        },
        {
            "store":   "London Drugs",
            "address": "1187 Robson St, Vancouver / 2230 W Broadway",
            "hours":   "Mon–Sat 9am–9pm · Sun 10am–7pm",
            "product": "Jamieson Vitamin D3 + Calcium, 120 tablets",
            "price":   "~$14",
            "why":     "Combined D3 and calcium supports bone density — important during low-activity periods.",
            "emoji":   "🛍",
        },
        {
            "store":   "Costco",
            "address": "605 Expo Blvd, Burnaby / 13700 Smallwood Pl, Richmond",
            "hours":   "Mon–Fri 10am–8:30pm · Sat 9:30am–6pm · Sun 10am–6pm",
            "product": "Kirkland Omega-3 Fish Oil, 400 softgels",
            "price":   "~$22",
            "why":     "Omega-3 supports cardiovascular health and reduces inflammation — relevant given HRV trends.",
            "emoji":   "🛒",
        },
        {
            "store":   "Save-On-Foods",
            "address": "1131 Robson St / 2285 W Broadway, Vancouver",
            "hours":   "Open daily 7am–11pm",
            "product": "Natural Factors Vitamin C 1000 mg, 90 tablets",
            "price":   "~$10",
            "why":     "High-dose vitamin C supports immune function during periods of physical stress.",
            "emoji":   "🏪",
        },
    ],
    "Calgary": [
        {
            "store":   "Shoppers Drug Mart",
            "address": "225 Crowfoot Cres NW / 5075 Falconridge Blvd NE (multiple locations)",
            "hours":   "Mon–Fri 8am–10pm · Sat–Sun 9am–9pm",
            "product": "Life Brand Vitamin D3 1000 IU, 200 tablets",
            "price":   "~$8",
            "why":     "Alberta winters mean very limited UV exposure from October through March.",
            "emoji":   "💊",
        },
        {
            "store":   "Costco",
            "address": "150 Beacon Hill Dr SW / 5149 Country Hills Blvd NW, Calgary",
            "hours":   "Mon–Fri 10am–8:30pm · Sat 9:30am–6pm · Sun 10am–6pm",
            "product": "Kirkland Vitamin D3 + K2, 180 softgels",
            "price":   "~$18",
            "why":     "D3 + K2 combination is the gold standard for winter supplementation in northern climates.",
            "emoji":   "🛒",
        },
        {
            "store":   "Walmart",
            "address": "3715 61 Ave SE / 11520 Sarcee Trl NW, Calgary",
            "hours":   "Open daily 7am–11pm",
            "product": "Centrum Adults Multivitamin, 200 tablets",
            "price":   "~$18",
            "why":     "Broad-spectrum coverage during periods of reduced nutrition intake.",
            "emoji":   "🛍",
        },
        {
            "store":   "London Drugs",
            "address": "Market Mall, 3625 Shaganappi Trl NW / Chinook Centre",
            "hours":   "Mon–Sat 9am–9pm · Sun 11am–6pm",
            "product": "Floradix Liquid Iron + Herbs, 500 mL",
            "price":   "~$28",
            "why":     "Liquid iron is gentler on digestion than tablets — important when hemoglobin is low.",
            "emoji":   "🏥",
        },
    ],
    "Montreal": [
        {
            "store":   "Pharmaprix",
            "address": "1500 Atwater Ave / 901 Ste-Catherine O (multiple locations)",
            "hours":   "Lun–ven 8h–22h · Sam–dim 9h–21h",
            "product": "Vita-D Vitamin D3 1000 UI, 200 comprimés",
            "price":   "~$9",
            "why":     "Quebec has some of the highest vitamin D deficiency rates in Canada due to extended winters.",
            "emoji":   "💊",
        },
        {
            "store":   "Costco",
            "address": "300 Chemin du Tremblay, Brossard / 685 Bouchard, Kirkland",
            "hours":   "Lun–ven 10h–20h30 · Sam 9h30–18h · Dim 10h–18h",
            "product": "Kirkland Vitamin D3, 360 capsules",
            "price":   "~$18",
            "why":     "Best value D3 in Canada — enough supply to last through the full Quebec winter.",
            "emoji":   "🛒",
        },
        {
            "store":   "Jean Coutu",
            "address": "5350 Côte-des-Neiges / 3877 St-Denis (multiple locations)",
            "hours":   "Lun–ven 8h–21h · Sam–dim 9h–18h",
            "product": "Omega-3 Fish Oil, 200 capsules",
            "price":   "~$15",
            "why":     "Cardiovascular and anti-inflammatory support — relevant given Montreal's high influenza activity.",
            "emoji":   "🏥",
        },
        {
            "store":   "Walmart",
            "address": "Marché Central, 900 Chabanel O, Montréal",
            "hours":   "Lun–dim 7h–23h",
            "product": "Jamieson Zinc 50 mg, 100 comprimés",
            "price":   "~$10",
            "why":     "Zinc reduces cold duration and supports immune defence — especially relevant with high flu activity.",
            "emoji":   "🛍",
        },
    ],
}

_DEFAULT_STORE_RECS = [
    {
        "store":   "Shoppers Drug Mart",
        "address": "Multiple locations across Canada",
        "hours":   "Mon–Fri 8am–10pm · Sat–Sun 9am–9pm",
        "product": "Life Brand Vitamin D3 1000 IU, 200 tablets",
        "price":   "~$8",
        "why":     "Vitamin D supplementation is recommended across Canada during low-sunlight months.",
        "emoji":   "💊",
    },
    {
        "store":   "Costco",
        "address": "Multiple locations — check costco.ca for nearest",
        "hours":   "Mon–Fri 10am–8:30pm · Sat 9:30am–6pm · Sun 10am–6pm",
        "product": "Kirkland Vitamin D3 + K2, 180 softgels",
        "price":   "~$18",
        "why":     "Best value D3 + K2 combination for winter supplementation.",
        "emoji":   "🛒",
    },
    {
        "store":   "Walmart",
        "address": "Multiple locations — check walmart.ca for nearest",
        "hours":   "Open daily 7am–11pm",
        "product": "Jamieson Zinc + Echinacea, 60 capsules",
        "price":   "~$12",
        "why":     "Zinc and echinacea support immune response during periods of physiological stress.",
        "emoji":   "🛍",
    },
    {
        "store":   "Rexall",
        "address": "Multiple locations across Canada",
        "hours":   "Mon–Fri 8am–9pm · Sat 9am–8pm · Sun 10am–6pm",
        "product": "Cold FX Extra Strength, 45 capsules",
        "price":   "~$30",
        "why":     "Clinically studied immune support — best taken at first signs of cold or flu.",
        "emoji":   "🏥",
    },
]

_FLU_BY_PROVINCE = {
    "ON": ("moderate", "Influenza A and RSV activity is moderate across Ontario this week."),
    "BC": ("low",      "Respiratory illness activity is low in BC. Norovirus circulating in some regions."),
    "QC": ("high",     "Influenza activity is high in Quebec. Cases elevated across all age groups."),
    "AB": ("low",      "Respiratory illness activity is low in Alberta this week."),
    "MB": ("moderate", "Influenza B activity moderate in Manitoba. Hospitalizations slightly elevated."),
    "SK": ("low",      "Respiratory illness low in Saskatchewan."),
    "NS": ("moderate", "Influenza A moderate in Nova Scotia. RSV circulating among children."),
    "NB": ("low",      "Respiratory illness activity low in New Brunswick."),
    "NL": ("moderate", "Influenza activity moderate in Newfoundland."),
    "PE": ("low",      "Respiratory illness low in PEI."),
    "YT": ("low",      "Low respiratory illness activity in Yukon."),
    "NT": ("low",      "Low respiratory illness activity in Northwest Territories."),
    "NU": ("low",      "Low respiratory illness activity in Nunavut."),
}


def _mock_context(city: str, province: str) -> LiveHealthContext:
    """
    Returns city-specific mock LiveHealthContext.
    Each Canadian city gets realistic weather, advisories, flu data, and store recs.
    """
    # Normalise city name for lookup
    city_key = city.strip().title()

    # Get weather — fall back to a province-based default if city not in table
    if city_key in _CITY_WEATHER:
        t, fl, cond, uv, aqi, frost, heat, high_uv, adv_str = _CITY_WEATHER[city_key]
    else:
        # Unknown city: derive rough temperature from province latitude
        cold_provs = {"MB","SK","YT","NT","NU","NL"}
        mild_provs = {"BC"}
        if province in cold_provs:
            t, fl, cond, uv, aqi = -18, -26, "Very cold, partly cloudy", 2, 2
            frost, heat, high_uv = True, False, False
            adv_str = f"Extreme cold in {province}. Wind chill near {fl}°C — cover all exposed skin."
        elif province in mild_provs:
            t, fl, cond, uv, aqi = 6, 3, "Cloudy with rain", 1, 2
            frost, heat, high_uv = False, False, False
            adv_str = None
        else:
            t, fl, cond, uv, aqi = -9, -16, "Cold and overcast", 2, 2
            frost, heat, high_uv = False, False, False
            adv_str = f"Cold temperatures in {city}. Wind chill near {fl}°C — dress warmly."

    weather = WeatherSnapshot(
        city=city_key, province=province,
        temp_celsius=t, feels_like=fl, condition=cond,
        uv_index=uv, aqi=aqi,
        frostbite_risk=frost, heat_risk=heat, high_uv_risk=high_uv,
        advisory=adv_str,
    )

    advisories = _CITY_ADVISORIES.get(city_key, _DEFAULT_ADVISORIES)
    store_recs  = _CITY_STORE_RECS.get(city_key, _DEFAULT_STORE_RECS)
    flu_act, flu_sum = _FLU_BY_PROVINCE.get(province, ("low", "Respiratory illness activity is low in your province."))

    return LiveHealthContext(
        weather=weather, advisories=advisories,
        flu_activity=flu_act, flu_summary=flu_sum,
        store_recs=store_recs, fetched_ok=True, fallback_used=True,
    )


# ---------------------------------------------------------------------------
# LIVE FETCH via Anthropic web search
# ---------------------------------------------------------------------------

def fetch_live_context(
    city: str, province: str,
    recommended_supplements: list[str] = None,
    api_key: str = None,
) -> LiveHealthContext:
    """
    Fetches live Canadian health context using the Anthropic web search tool.
    Falls back to city-specific mock data on any failure.
    """
    if recommended_supplements is None:
        recommended_supplements = ["vitamin D", "zinc"]

    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return _mock_context(city, province)

    try:
        import anthropic
        client = anthropic.Anthropic(api_key=key)

        prompt = f"""You are a Canadian health data assistant. Search for current information about {city}, {province}, Canada.
Return ONLY a JSON object with exactly this structure, no preamble or markdown:
{{
  "weather": {{
    "temp_celsius": number,
    "feels_like": number,
    "condition": "string",
    "uv_index": number,
    "aqi": number
  }},
  "flu_activity": "low|moderate|high|very high",
  "flu_summary": "one sentence about respiratory illness in {province}",
  "advisories": [{{"source":"string","title":"string","summary":"string","severity":"info|warning|alert"}}],
  "store_recommendations": ["Store name — Product (detail, ~CAD price)"]
}}
Search for: current weather in {city}, Health Canada {province} advisories,
flu surveillance {province} this week, {', '.join(recommended_supplements[:2])} at
Shoppers Drug Mart / Costco / Walmart in {city}."""

        message = client.messages.create(
            model="claude-opus-4-6", max_tokens=800,
            tools=[{"type": "web_search_20250305", "name": "web_search"}],
            messages=[{"role": "user", "content": prompt}]
        )

        text_blocks = [b.text for b in message.content if hasattr(b, "text") and b.text.strip()]
        raw = " ".join(text_blocks)
        start = raw.find("{"); end = raw.rfind("}") + 1
        if start == -1 or end == 0:
            raise ValueError("No JSON in response")

        data = json.loads(raw[start:end])
        w    = data.get("weather", {})
        temp = float(w.get("temp_celsius", -5))
        feels = float(w.get("feels_like", temp - 5))
        uv   = int(w.get("uv_index", 2))
        aqi  = int(w.get("aqi", 3))

        frostbite = feels <= -25
        heat      = temp >= 32
        high_uv   = uv >= 6

        adv = None
        if frostbite: adv = f"Extreme wind chill of {feels}°C. Frostbite risk within 10 minutes."
        elif feels <= -10: adv = f"Wind chill making it feel like {feels}°C. Cover exposed skin."
        elif heat: adv = f"High heat of {temp}°C. Stay hydrated and limit outdoor activity."
        elif high_uv: adv = f"UV index {uv}. Apply SPF 30+ sunscreen."

        weather = WeatherSnapshot(
            city=city.title(), province=province,
            temp_celsius=temp, feels_like=feels,
            condition=w.get("condition", "Partly cloudy"),
            uv_index=uv, aqi=aqi,
            frostbite_risk=frostbite, heat_risk=heat, high_uv_risk=high_uv,
            advisory=adv,
        )

        advisories = [
            HealthAdvisory(a.get("source","Health Canada"), a.get("title","Advisory"),
                           a.get("summary",""), a.get("severity","info"))
            for a in data.get("advisories", [])[:3]
        ]

        flu_act, flu_sum = _FLU_BY_PROVINCE.get(province, ("low",""))
        actual_flu = data.get("flu_activity", flu_act)
        actual_sum = data.get("flu_summary", flu_sum)

        return LiveHealthContext(
            weather=weather, advisories=advisories,
            flu_activity=actual_flu, flu_summary=actual_sum,
            store_recs=data.get("store_recommendations", _DEFAULT_STORE_RECS)[:4],
            fetched_ok=True, fallback_used=False,
        )

    except Exception:
        return _mock_context(city, province)


# ---------------------------------------------------------------------------
# FORMATTING HELPERS
# ---------------------------------------------------------------------------

def format_weather_for_prompt(ctx: LiveHealthContext) -> str:
    if not ctx or not ctx.weather: return ""
    w = ctx.weather
    parts = [f"Current conditions in {w.city}, {w.province}: {w.temp_celsius}°C (feels like {w.feels_like}°C), {w.condition}. UV index: {w.uv_index}. Air quality: {w.aqi}."]
    if w.advisory: parts.append(f"Safety advisory: {w.advisory}")
    return " ".join(parts)


def format_advisories_for_prompt(ctx: LiveHealthContext) -> str:
    if not ctx or not ctx.advisories: return ""
    lines = ["Active Canadian health advisories:"]
    for a in ctx.advisories[:2]:
        lines.append(f"- {a.source}: {a.title} — {a.summary}")
    return "\n".join(lines)


def format_stores_for_prompt(ctx: LiveHealthContext) -> str:
    if not ctx or not ctx.store_recs: return ""
    city = ctx.weather.city if ctx.weather else "your city"
    lines = [f"Available nearby in {city}:"]
    for s in ctx.store_recs[:3]:
        if isinstance(s, dict):
            lines.append(f"- {s['store']} ({s.get('address','').split('/')[0].strip()}): {s['product']} {s['price']}")
        else:
            lines.append(f"- {s}")
    return "\n".join(lines)


def format_flu_for_prompt(ctx: LiveHealthContext) -> str:
    if not ctx or not ctx.flu_summary: return ""
    return f"Respiratory illness activity ({ctx.flu_activity}): {ctx.flu_summary}"
