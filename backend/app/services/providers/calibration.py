"""Empirical residual calibration and statistical range modeling (V3)."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

MODEL_VERSION = "v3.0.0"

PRICING_LABELS = (
    "LIVE VERIFIED QUOTE",
    "VERIFIED RATE-CARD ESTIMATE",
    "MARKET-BASED ESTIMATE",
    "LOW-CONFIDENCE ESTIMATE",
    "PRICE UNAVAILABLE",
)

# Statistical relative half-spreads derived from verified booking-screen
# observations (e.g. Rapido mobile web min/max bands) by (service, category).
# Metered/government tariffs have 0.0 intrinsic spread unless surge applies.
DEFAULT_EMPIRICAL_SPREAD: Dict[Tuple[str, str], Tuple[float, float]] = {
    ("rapido", "bike"): (0.098, 0.102),
    ("rapido", "auto"): (0.098, 0.105),
    ("rapido", "cab economy"): (0.098, 0.100),
    ("rapido", "cab premium"): (0.100, 0.100),
    ("rapido", "cab xl"): (0.100, 0.100),
    ("rapido", "cab"): (0.100, 0.100),
    ("uber", "cab"): (0.085, 0.115),
    ("uber", "cab premium"): (0.085, 0.115),
    ("uber", "auto"): (0.080, 0.110),
    ("uber", "bike"): (0.085, 0.110),
    ("bolt", "cab"): (0.085, 0.115),
    ("freenow", "cab"): (0.085, 0.115),
    ("lyft", "cab"): (0.085, 0.115),
    ("grab", "cab"): (0.085, 0.115),
    ("gojek", "cab"): (0.085, 0.115),
    ("careem", "cab"): (0.000, 0.020),
    ("careem", "cab premium"): (0.085, 0.115),
    ("ola", "cab"): (0.090, 0.120),
    ("ola", "auto"): (0.085, 0.115),
    ("ola", "bike"): (0.085, 0.115),
    ("indrive", "cab"): (0.100, 0.140),
    ("namma yatri", "auto"): (0.020, 0.050),
    ("kerala savari", "auto"): (0.000, 0.000),
    ("kerala savari", "cab"): (0.000, 0.020),
    ("goamiles", "cab"): (0.000, 0.020),
    ("localtaxi", "auto"): (0.000, 0.000),
    ("localtaxi", "cab"): (0.000, 0.000),
}

CITY_EMPIRICAL_SPREAD: Dict[Tuple[str, str, str], Tuple[float, float]] = {
    ("kochi", "rapido", "bike"): (0.0921, 0.1061),
    ("kochi", "rapido", "auto"): (0.0893, 0.1154),
    ("kochi", "rapido", "cab economy"): (0.0966, 0.1012),
    ("kochi", "rapido", "cab premium"): (0.1084, 0.0900),
    ("kochi", "rapido", "cab xl"): (0.0936, 0.1085),
}


@dataclass
class ObservationResidualSummary:
    sample_count: int
    mean_residual_pct: float
    p10_ratio: float
    p90_ratio: float
    booking_interface: str


def summarize_verified_residuals(
    observations: List[Dict[str, Any]],
    predicted_midpoints: List[float],
    booking_interface: Optional[str] = None,
) -> Optional[ObservationResidualSummary]:
    """
    Computes empirical residual ratios from verified observations only.
    Strictly ignores unverified or pending-category records (e.g., unconfirmed
    mobile app reports) and keeps interfaces separated when requested.
    """
    ratios: List[float] = []
    min_ratios: List[float] = []
    max_ratios: List[float] = []
    iface_used = booking_interface or "all_verified"

    for obs, pred in zip(observations, predicted_midpoints):
        if obs.get("verification_status") != "verified_benchmark":
            continue
        if booking_interface and obs.get("booking_interface") != booking_interface:
            continue
        if pred <= 0:
            continue

        obs_min = obs.get("observed_min_fare")
        obs_max = obs.get("observed_max_fare")
        exact = obs.get("exact_quoted_fare")
        if obs_min is not None and obs_max is not None:
            mid = (float(obs_min) + float(obs_max)) / 2.0
            min_ratios.append(float(obs_min) / pred)
            max_ratios.append(float(obs_max) / pred)
        elif exact is not None:
            mid = float(exact)
            min_ratios.append(mid / pred)
            max_ratios.append(mid / pred)
        else:
            continue

        ratios.append((mid - pred) / pred)

    if not ratios:
        return None

    ratios_sorted = sorted(ratios)
    min_sorted = sorted(min_ratios)
    max_sorted = sorted(max_ratios)
    return ObservationResidualSummary(
        sample_count=len(ratios_sorted),
        mean_residual_pct=round(sum(ratios_sorted) / len(ratios_sorted), 4),
        p10_ratio=round(min_sorted[0], 4),
        p90_ratio=round(max_sorted[-1], 4),
        booking_interface=iface_used,
    )


def apply_statistical_range(
    service: str,
    vehicle_category: str,
    pricing_type: str,
    fare_low: float,
    fare_high: float,
    fare_current: float,
    is_verified: bool,
    city: str = "",
) -> Tuple[float, float]:
    """
    Produces calibrated [low, high] bounds without applying a universal fixed
    percentage spread across all providers/categories.
    """
    if pricing_type == "METERED":
        return round(fare_low, 1), round(max(fare_low, fare_high), 1)

    service_key = (service or "").strip().lower()
    category_key = (vehicle_category or "").strip().lower()
    city_key = (city or "").strip().lower()
    city_keyed_spread = CITY_EMPIRICAL_SPREAD.get((city_key, service_key, category_key))
    low_spread, high_spread = city_keyed_spread or DEFAULT_EMPIRICAL_SPREAD.get(
        (service_key, category_key),
        (0.08, 0.12) if is_verified else (0.12, 0.18),
    )

    stat_low = round(fare_current * (1.0 - low_spread), 1)
    stat_high = round(fare_current * (1.0 + high_spread), 1)

    calibrated_low = min(fare_low, stat_low) if fare_low > 0 else stat_low
    calibrated_high = max(fare_high, stat_high)
    return round(calibrated_low, 1), round(max(calibrated_low, calibrated_high), 1)


def resolve_pricing_label(
    pricing_type: str,
    confidence: str,
    has_live_quote: bool = False,
    unavailable: bool = False,
) -> str:
    """Maps internal pricing metadata to standardized UI transparency labels."""
    if unavailable:
        return "PRICE UNAVAILABLE"
    if has_live_quote or pricing_type == "LIVE_API":
        return "LIVE VERIFIED QUOTE"
    if pricing_type == "METERED" or confidence == "HIGH":
        return "VERIFIED RATE-CARD ESTIMATE"
    if confidence == "MEDIUM":
        return "MARKET-BASED ESTIMATE"
    return "LOW-CONFIDENCE ESTIMATE"
