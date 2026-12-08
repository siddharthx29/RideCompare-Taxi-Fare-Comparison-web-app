from dataclasses import dataclass, asdict
from typing import Any, Dict, Tuple

from backend.app.services.providers.calibration import (
    MODEL_VERSION,
    apply_statistical_range,
    resolve_pricing_label,
)


@dataclass
class FareBreakdown:
    base_fare: float
    distance_charge: float
    time_charge: float
    platform_fee: float
    tax: float
    surge_multiplier: float
    min_fare_applied: bool

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ProviderEstimateResult:
    fare_low: float
    fare_high: float
    fare_current: float
    surge_low: float
    surge_high: float
    surge_current: float
    surge_period: str
    confidence: str       # 'HIGH' | 'MEDIUM' | 'LOW'
    pricing_type: str     # 'LIVE_API' | 'METERED' | 'ESTIMATED'
    breakdown: FareBreakdown
    pricing_label: str = "MARKET-BASED ESTIMATE"
    model_version: str = MODEL_VERSION


class BaseProviderCalculator:
    """Base interface for provider-specific fare calculators."""

    provider_key: str = "generic"

    def get_pricing_type(self, card: Any) -> str:
        return "ESTIMATED"

    def get_confidence(self, card: Any, has_live_quote: bool = False) -> str:
        if has_live_quote:
            return "HIGH"
        if getattr(card, "is_verified", False):
            return "MEDIUM"
        return "LOW"

    def get_surge_profile(
        self,
        card: Any,
        surge_low: float,
        surge_high: float,
        surge_current: float,
        period_name: str,
    ) -> Tuple[float, float, float, str]:
        return surge_low, surge_high, surge_current, period_name

    def compute_fare_with_breakdown(
        self,
        card: Any,
        distance_km: float,
        duration_min: float,
        surge: float,
        is_night: bool = False,
    ) -> Tuple[float, FareBreakdown]:
        free_km = float(getattr(card, "free_km", 0.0) or 0.0)
        billable_km = max(0.0, distance_km - free_km)

        threshold = getattr(card, "long_distance_threshold", None)
        ld_rate = getattr(card, "long_distance_rate", None)
        per_km = float(getattr(card, "per_km", 0.0) or 0.0)
        if threshold and ld_rate and billable_km > threshold:
            dist_cost = (threshold * per_km) + ((billable_km - threshold) * float(ld_rate))
        else:
            dist_cost = billable_km * per_km

        per_min = float(getattr(card, "per_min", 0.0) or 0.0)
        time_cost = duration_min * per_min
        base_fare = float(getattr(card, "base_fare", 0.0) or 0.0)
        booking_fee = float(getattr(card, "booking_fee", 0.0) or 0.0)
        subtotal = base_fare + dist_cost + time_cost + booking_fee

        min_fare = float(getattr(card, "min_fare", 0.0) or 0.0)
        min_applied = min_fare > 0.0 and subtotal < min_fare
        effective_base = max(min_fare, subtotal)

        night_mult = float(getattr(card, "night_multiplier", 1.0) or 1.0)
        if is_night and night_mult > 1.0:
            effective_base *= night_mult

        fare_with_surge = effective_base * surge
        tax_pct = float(getattr(card, "tax_pct", 0.0) or 0.0)
        tax_amount = fare_with_surge * tax_pct
        final_fare = round(fare_with_surge + tax_amount, 1)

        breakdown = FareBreakdown(
            base_fare=round(base_fare, 2),
            distance_charge=round(dist_cost, 2),
            time_charge=round(time_cost, 2),
            platform_fee=round(booking_fee, 2),
            tax=round(tax_amount, 2),
            surge_multiplier=round(surge, 2),
            min_fare_applied=min_applied,
        )
        return final_fare, breakdown

    def estimate(
        self,
        card: Any,
        distance_km: float,
        duration_min: float,
        surge_low: float,
        surge_high: float,
        surge_current: float,
        period_name: str,
        is_night: bool = False,
    ) -> ProviderEstimateResult:
        eff_low, eff_high, eff_current, eff_period = self.get_surge_profile(
            card, surge_low, surge_high, surge_current, period_name
        )
        fare_low, _ = self.compute_fare_with_breakdown(card, distance_km, duration_min, eff_low, is_night)
        fare_high, _ = self.compute_fare_with_breakdown(card, distance_km, duration_min, eff_high, is_night)
        fare_current, breakdown = self.compute_fare_with_breakdown(card, distance_km, duration_min, eff_current, is_night)

        if fare_high < fare_low:
            fare_high = fare_low
        fare_current = max(fare_low, min(fare_high, fare_current))

        pricing_type = self.get_pricing_type(card)
        confidence = self.get_confidence(card, has_live_quote=False)
        cal_low, cal_high = apply_statistical_range(
            service=str(getattr(card, "service", "")),
            vehicle_category=str(getattr(card, "vehicle_category", "")),
            pricing_type=pricing_type,
            fare_low=fare_low,
            fare_high=fare_high,
            fare_current=fare_current,
            is_verified=bool(getattr(card, "is_verified", False)),
            city=str(getattr(card, "city", "")),
        )
        pricing_label = resolve_pricing_label(
            pricing_type=pricing_type,
            confidence=confidence,
            has_live_quote=False,
        )

        return ProviderEstimateResult(
            fare_low=cal_low,
            fare_high=cal_high,
            fare_current=fare_current,
            surge_low=eff_low,
            surge_high=eff_high,
            surge_current=eff_current,
            surge_period=eff_period,
            confidence=confidence,
            pricing_type=pricing_type,
            breakdown=breakdown,
            pricing_label=pricing_label,
            model_version=MODEL_VERSION,
        )
