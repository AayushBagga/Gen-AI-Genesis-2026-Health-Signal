"""
thresholds.py
-------------
All scoring thresholds in one place with rationale for each.
Expanded to cover extended signals and blood work reference ranges.
"""

# ---------------------------------------------------------------------------
# SIGNAL DECLINE DETECTION
# ---------------------------------------------------------------------------

DECLINE_THRESHOLD = -0.15
"""
A signal is declining if its trend is at or below -0.15 (15% from baseline).
Clinical wearable research typically uses 10-20% as meaningful deviation.
"""

MIN_DECLINE_DAYS = 3
"""
Signal must decline for at least 3 consecutive days to count as a pattern.
1-2 days = noise. 3+ days = pattern worth acting on.
"""

# ---------------------------------------------------------------------------
# RISK TIER THRESHOLDS
# ---------------------------------------------------------------------------

LOW_RISK_SIGNAL_COUNT  = 1
MID_RISK_SIGNAL_COUNT  = 2
HIGH_RISK_SIGNAL_COUNT = 3

# ---------------------------------------------------------------------------
# SIGNAL WEIGHTS
# Extended signals included with clinical rationale for each weight.
# ---------------------------------------------------------------------------

SIGNAL_WEIGHTS = {
    # Core signals
    "cardiovascular": 1.4,  # HRV strongest early physiological stress marker
    "sleep":          1.2,  # Sleep efficiency drives immune + cognitive function
    "activity":       1.0,  # Behavioural baseline
    "nutrition":      0.8,  # Most voluntarily variable signal

    # Extended signals
    "spo2":           1.5,  # Blood oxygen — highest weight, direct safety signal
    "wrist_temp":     1.3,  # Temperature deviation = early illness onset
    "gait_asymmetry": 1.0,  # Neurological / fatigue / injury indicator
    "screen_time":    0.7,  # Behavioural — correlates with sleep onset delay
    "noise_exposure": 0.6,  # Environmental — stress + hearing health
}

# ---------------------------------------------------------------------------
# EXTENDED SIGNAL ABSOLUTE THRESHOLDS
# These override the percentage-based DECLINE_THRESHOLD for signals
# where absolute values carry clinical meaning.
# ---------------------------------------------------------------------------

SPO2_CONCERN_THRESHOLD = 95.0
"""
SpO2 below 95% warrants attention regardless of trend.
Below 92% is a medical emergency — agent should escalate immediately.
"""

SPO2_EMERGENCY_THRESHOLD = 92.0
"""SpO2 below this → escalate to urgent care regardless of other signals."""

NOISE_CONCERN_DB = 70.0
"""
Sustained exposure above 70 dB increases stress hormone levels.
Above 85 dB risks hearing damage with extended daily exposure.
"""

NOISE_DAMAGE_DB = 85.0
"""Sustained noise above this level risks measurable hearing damage."""

GAIT_ASYMMETRY_CONCERN = 5.0
"""
Gait asymmetry above 5% deviation warrants monitoring.
Sudden increases (not gradual) are more clinically significant.
"""

SCREEN_TIME_CONCERN_HOURS = 8.0
"""
Screen time above 8 hours/day consistently correlates with
poor sleep onset, increased anxiety markers, and sedentary behaviour.
"""

WRIST_TEMP_CONCERN_DELTA = 0.8
"""
Wrist temperature deviation above 0.8°C from personal baseline
is associated with illness onset, inflammatory response, or ovulation.
Combined with other declining signals it is a strong early illness marker.
"""

# ---------------------------------------------------------------------------
# BLOOD WORK SEVERITY WEIGHTS
# How much each abnormal blood work marker elevates the overall score.
# ---------------------------------------------------------------------------

BLOOD_WORK_WEIGHTS = {
    "Hemoglobin":          1.3,  # Anemia — affects fatigue, cardiovascular load
    "Fasting Glucose":     1.4,  # Pre-diabetes / diabetes risk
    "WBC":                 1.2,  # Infection / immune response indicator
    "Vitamin D (25-OH)":   1.0,  # Deficiency — immune, mood, bone health
    "LDL Cholesterol":     1.1,  # Cardiovascular risk marker
    "HbA1c":               1.5,  # Long-term glucose control — highest weight
    "Creatinine":          1.2,  # Kidney function
    "TSH":                 1.1,  # Thyroid function
    "Ferritin":            1.0,  # Iron stores
    "CRP":                 1.2,  # Inflammation marker
}

# ---------------------------------------------------------------------------
# PREVENTION ACTION LIBRARY
# Mapped by signal name — used by scorer to populate ScoreOutput.prevention_actions
# ---------------------------------------------------------------------------

PREVENTION_ACTIONS = {
    "cardiovascular": [
        "Prioritise 7-9 hours of sleep for the next 3 nights",
        "Reduce caffeine intake after 2pm",
        "Try 10 minutes of slow breathing or light stretching before bed",
        "Avoid intense exercise until HRV recovers — walk instead",
    ],
    "sleep": [
        "Set a consistent bedtime and wake time for the next 5 days",
        "Keep your bedroom cool (16-19°C is optimal)",
        "Avoid screens for 45 minutes before bed",
        "Limit alcohol — even one drink measurably reduces sleep quality",
    ],
    "activity": [
        "Aim for a 15-minute walk after each meal",
        "Take the stairs once per day",
        "Set a reminder to stand and move for 2 minutes every hour",
    ],
    "nutrition": [
        "Add one whole food meal per day — even a simple salad counts",
        "Aim for consistent meal timing to stabilise energy levels",
        "Increase water intake — dehydration worsens every other signal",
    ],
    "screen_time": [
        "Use your phone's built-in screen time limits for social apps",
        "Keep your phone out of your bedroom at night",
        "Try a 20-20-20 rule: every 20 minutes, look 20 feet away for 20 seconds",
    ],
    "noise_exposure": [
        "Use noise-cancelling headphones on transit instead of raising volume",
        "Take 30-minute quiet breaks during your workday",
        "Consider earplugs in consistently loud environments",
    ],
    "gait_asymmetry": [
        "Gentle stretching of hip flexors and calves morning and evening",
        "Check that your footwear is not unevenly worn",
        "Reduce high-impact exercise until asymmetry stabilises",
    ],
    "spo2": [
        "Practice deep diaphragmatic breathing for 5 minutes twice a day",
        "Ensure good ventilation in your sleeping and working space",
        "Avoid sleeping on your back if you snore — try side sleeping",
    ],
    "wrist_temp": [
        "Monitor for fever symptoms — check oral temperature if wrist temp stays elevated",
        "Stay hydrated and rest if you feel unwell",
        "Avoid strenuous activity while temperature deviation persists",
    ],
    "vitamin_d": [
        "Consider a Vitamin D3 supplement of 1000-2000 IU daily through winter",
        "Get outside for 15-20 minutes around midday even in winter",
        "Discuss Vitamin D testing with your doctor at your next visit",
    ],
    "blood_glucose": [
        "Reduce refined carbohydrates and sugary drinks",
        "Add a 10-minute walk after your largest meal of the day",
        "Aim for consistent meal timing — avoid skipping meals",
    ],
    "low_hemoglobin": [
        "Increase iron-rich foods: red meat, lentils, spinach, fortified cereals",
        "Pair iron-rich foods with vitamin C to improve absorption",
        "Discuss iron supplementation with your doctor",
    ],
}

# ---------------------------------------------------------------------------
# ESCALATION CRITERIA LIBRARY
# Specific symptoms that should trigger professional consultation.
# ---------------------------------------------------------------------------

ESCALATION_CRITERIA = {
    "cardiovascular": [
        "Chest tightness, pressure, or pain",
        "Shortness of breath at rest or with minimal exertion",
        "Heart palpitations lasting more than a few minutes",
        "HRV pattern does not improve after 4 days of good sleep",
    ],
    "sleep": [
        "Sleep efficiency below 60% persisting beyond 5 days",
        "Difficulty staying awake during the day despite adequate time in bed",
        "Waking gasping or reports of snoring from a partner",
    ],
    "spo2": [
        "SpO2 reading below 94% — call 811 immediately",
        "SpO2 below 92% — this is a medical emergency, go to emergency or call 911",
        "Any SpO2 decline accompanied by chest pain or confusion",
    ],
    "wrist_temp": [
        "Oral temperature above 38.5°C",
        "Fever persisting beyond 3 days",
        "Temperature elevation accompanied by rash, stiff neck, or confusion",
    ],
    "blood_glucose": [
        "Fasting glucose persistently above 7.0 mmol/L",
        "Symptoms of high blood sugar: excessive thirst, frequent urination, blurred vision",
    ],
    "low_hemoglobin": [
        "Persistent fatigue despite adequate sleep and nutrition",
        "Shortness of breath on mild exertion",
        "Rapid or irregular heartbeat",
    ],
    "gait_asymmetry": [
        "Asymmetry above 8% or sudden worsening in a single day",
        "Pain, numbness, or tingling in legs or feet",
        "Difficulty with balance or unexplained falls",
    ],
}
