from typing import Any, Tuple
from backend.app.services.providers.base import BaseProviderCalculator


class NammaYatriPricingCalculator(BaseProviderCalculator):
    """Namma Yatri zero-commission open-mobility pricing calculator."""

    provider_key = "namma_yatri"

    def get_surge_profile(
        self,
        card: Any,
        surge_low: float,
        surge_high: float,
        surge_current: float,
        period_name: str,
    ) -> Tuple[float, float, float, str]:
        # Zero-commission open network has modest tip/demand variance capped at 1.20x
        return surge_low, round(min(surge_high, 1.20), 2), round(min(surge_current, 1.12), 2), period_name
