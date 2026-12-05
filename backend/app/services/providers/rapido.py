from typing import Any, Tuple
from backend.app.services.providers.base import BaseProviderCalculator


class RapidoPricingCalculator(BaseProviderCalculator):
    """Rapido Bike, Auto, and Cab pricing calculator (distinct category rules)."""

    provider_key = "rapido"

    def get_surge_profile(
        self,
        card: Any,
        surge_low: float,
        surge_high: float,
        surge_current: float,
        period_name: str,
    ) -> Tuple[float, float, float, str]:
        cat = (getattr(card, "vehicle_category", "") or "").lower()
        is_peak = period_name in ("Morning Peak", "Evening Peak")
        if cat == "bike":
            if is_peak:
                # Two-wheelers experience stronger solo-commuter demand surge during peak rush
                bike_current = round(min(max(surge_current * 1.12, 1.32), 1.42), 2)
                bike_high = round(min(max(surge_high * 1.12, bike_current), 1.48), 2)
                return surge_low, bike_high, bike_current, period_name
            return surge_low, round(min(surge_high, 1.25), 2), round(min(surge_current, 1.15), 2), period_name
        if is_peak:
            capped_current = round(min(surge_current, 1.16), 2)
            return surge_low, surge_high, capped_current, period_name
        return surge_low, surge_high, surge_current, period_name
