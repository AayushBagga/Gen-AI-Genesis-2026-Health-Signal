from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RawSignal:
    """
    One health signal's raw 7-day history.
    values : List of 7 floats, oldest first, newest last.
    unit   : Human-readable unit string.
    """
    values: list[float]
    unit: str


@dataclass
class NormalizedSignal:
    """
    Cleaned, computed version of a RawSignal after normalization.
    """
    name: str
    today: float
    baseline: float
    trend: float
    consecutive_decline_days: int
    unit: str


@dataclass
class BloodWorkMarker:
    """Single blood work result with reference range context."""
    name: str
    value: float
    unit: str
    low_ref: float
    high_ref: float
    status: str


@dataclass
class BloodWorkData:
    """Parsed blood work results from an uploaded lab report."""
    markers: list[BloodWorkMarker]
    collected_on: str
    lab_name: Optional[str] = None


@dataclass
class CanadianContext:
    """
    Canadian-specific contextual data.
    city           : City name e.g. "Toronto"
    province       : Two-letter province code e.g. "ON"
    month          : Current month integer 1-12.
    vitamin_d_risk : True if low-sunlight season for this province.
    province_name  : Full province name.
    """
    province: str
    month: int
    vitamin_d_risk: bool
    province_name: str
    city: str = "Toronto"


@dataclass
class HealthPayload:
    """
    Top-level object passed between all modules.

    signals    : Dict mapping signal name -> RawSignal.
    blood_work : Optional uploaded blood work data.
    context    : Optional Canadian contextual data.
    """
    user_id: str
    signals: dict[str, RawSignal]
    blood_work: Optional[BloodWorkData] = None
    context: Optional[CanadianContext] = None


@dataclass
class ScoreOutput:
    """
    Output of Person B's scoring engine. Person C consumes this.
    """
    user_id: str
    risk_tier: str
    declining_signals: list[NormalizedSignal]
    all_signals: dict[str, NormalizedSignal]
    days_of_concern: int
    blood_work_flags: list[BloodWorkMarker] = field(default_factory=list)
    vitamin_d_risk: bool = False
    context: Optional[CanadianContext] = None
    prevention_actions: list[str] = field(default_factory=list)
    escalation_criteria: list[str] = field(default_factory=list)
