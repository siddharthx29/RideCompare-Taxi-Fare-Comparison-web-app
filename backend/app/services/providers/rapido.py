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
        if cat == "bike":
            # Bike taxis have lower peak variance than 4-wheeler cabs
            return surge_low, round(min(surge_high, 1.25), 2), round(min(surge_current, 1.15), 2), period_name
        return surge_low, surge_high, surge_current, period_name
