"""
mock_data.py — expanded with city field on all patients.
Marcus: Toronto, ON. Sarah: Vancouver, BC. Baseline: Calgary, AB.
"""

from data.contract import (
    HealthPayload, RawSignal, BloodWorkData, BloodWorkMarker, CanadianContext
)

PROVINCE_NAMES = {
    "ON":"Ontario","BC":"British Columbia","QC":"Quebec","AB":"Alberta",
    "MB":"Manitoba","SK":"Saskatchewan","NS":"Nova Scotia","NB":"New Brunswick",
    "NL":"Newfoundland","PE":"Prince Edward Island","YT":"Yukon",
    "NT":"Northwest Territories","NU":"Nunavut",
}

VITAMIN_D_RISK_MONTHS = {
    "ON":[10,11,12,1,2,3,4],"BC":[10,11,12,1,2,3],"QC":[10,11,12,1,2,3,4],
    "AB":[10,11,12,1,2,3],"MB":[9,10,11,12,1,2,3,4],"SK":[9,10,11,12,1,2,3,4],
    "NS":[10,11,12,1,2,3,4],"NB":[10,11,12,1,2,3,4],"NL":[9,10,11,12,1,2,3,4,5],
    "PE":[10,11,12,1,2,3,4],"YT":[8,9,10,11,12,1,2,3,4,5],
    "NT":[8,9,10,11,12,1,2,3,4,5],"NU":[7,8,9,10,11,12,1,2,3,4,5,6],
}


def make_context(province: str, month: int, city: str = None) -> CanadianContext:
    """
    Builds a CanadianContext with vitamin D risk and city.
    City defaults to the province capital if not provided.
    """
    default_cities = {
        "ON":"Toronto","BC":"Vancouver","QC":"Montreal","AB":"Calgary",
        "MB":"Winnipeg","SK":"Regina","NS":"Halifax","NB":"Fredericton",
        "NL":"St. John's","PE":"Charlottetown","YT":"Whitehorse",
        "NT":"Yellowknife","NU":"Iqaluit",
    }
    return CanadianContext(
        province=province,
        month=month,
        vitamin_d_risk=month in VITAMIN_D_RISK_MONTHS.get(province, []),
        province_name=PROVINCE_NAMES.get(province, province),
        city=city or default_cities.get(province, "Toronto"),
    )


def _make_payload(user_id, raw, blood_work=None, province="ON", month=3, city=None):
    return HealthPayload(
        user_id=user_id,
        signals={name: RawSignal(values=vals, unit=unit) for name,(vals,unit) in raw.items()},
        blood_work=blood_work,
        context=make_context(province, month, city),
    )


MARCUS_BLOOD_WORK = BloodWorkData(
    collected_on="2026-02-20", lab_name="LifeLabs Ontario",
    markers=[
        BloodWorkMarker("Hemoglobin",      118,  "g/L",    130, 175, "low"),
        BloodWorkMarker("Fasting Glucose", 6.4,  "mmol/L", 3.9, 5.6, "high"),
        BloodWorkMarker("WBC",             10.8, "10^9/L", 4.0,10.0, "high"),
        BloodWorkMarker("Vitamin D (25-OH)",28,  "nmol/L", 50, 250,  "low"),
        BloodWorkMarker("LDL Cholesterol", 3.8,  "mmol/L", 0,  3.4,  "high"),
    ]
)

MARCUS = _make_payload("marcus_52", {
    "activity":       ([7800,7200,7500,6100,4900,3200,2100], "steps"),
    "cardiovascular": ([42,41,43,39,36,33,28],               "hrv_ms"),
    "sleep":          ([0.81,0.79,0.80,0.76,0.72,0.68,0.61], "efficiency"),
    "nutrition":      ([1900,1850,1880,1700,1600,1500,1400], "kcal"),
    "screen_time":    ([5.2,5.5,6.1,7.2,8.4,9.1,9.8],       "hours"),
    "noise_exposure": ([62,64,63,65,67,68,71],               "dB"),
    "gait_asymmetry": ([3.1,3.2,3.4,3.8,4.5,5.2,6.1],       "percent"),
    "spo2":           ([97,97,96,96,95,94,94],               "percent"),
    "wrist_temp":     ([0.1,0.0,0.2,0.4,0.6,0.8,1.1],       "deg_c_delta"),
}, blood_work=MARCUS_BLOOD_WORK, province="ON", month=3, city="Toronto")

SARAH = _make_payload("sarah_34", {
    "activity":       ([8200,8000,7800,7200,6400,5600,4800], "steps"),
    "cardiovascular": ([55,56,54,57,55,56,55],               "hrv_ms"),
    "sleep":          ([0.84,0.83,0.85,0.84,0.83,0.85,0.84], "efficiency"),
    "nutrition":      ([2100,2050,2100,2080,2100,2050,2100], "kcal"),
    "screen_time":    ([4.1,4.3,4.0,4.2,4.1,4.3,4.2],       "hours"),
    "noise_exposure": ([58,57,59,58,57,58,59],               "dB"),
    "gait_asymmetry": ([2.8,2.9,2.8,2.9,2.8,2.9,2.8],       "percent"),
    "spo2":           ([98,98,99,98,98,99,98],               "percent"),
    "wrist_temp":     ([0.0,0.1,0.0,0.1,0.0,0.1,0.0],       "deg_c_delta"),
}, province="BC", month=11, city="Vancouver")

BASELINE = _make_payload("baseline_patient", {
    "activity":       ([7500,7600,7400,7800,7500,7700,7600], "steps"),
    "cardiovascular": ([44,43,45,44,43,45,44],               "hrv_ms"),
    "sleep":          ([0.81,0.82,0.80,0.83,0.81,0.82,0.81], "efficiency"),
    "nutrition":      ([1950,1900,1950,1900,1950,1900,1950], "kcal"),
    "screen_time":    ([3.8,4.0,3.9,4.1,3.8,4.0,3.9],       "hours"),
    "noise_exposure": ([55,54,56,55,54,55,56],               "dB"),
    "gait_asymmetry": ([2.5,2.6,2.5,2.6,2.5,2.5,2.6],       "percent"),
    "spo2":           ([99,99,98,99,99,98,99],               "percent"),
    "wrist_temp":     ([0.0,0.1,0.0,0.0,0.1,0.0,0.0],       "deg_c_delta"),
}, province="AB", month=7, city="Calgary")


def get_all_patients():
    return [MARCUS, SARAH, BASELINE]
