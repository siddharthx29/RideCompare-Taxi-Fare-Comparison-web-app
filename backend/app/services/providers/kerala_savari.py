from typing import Any, Tuple
from backend.app.services.providers.base import BaseProviderCalculator


class KeralaSavariPricingCalculator(BaseProviderCalculator):
    """Kerala Savari (Kerala MVD official tariff) pricing calculator."""

    provider_key = "kerala_savari"

    def get_pricing_type(self, card: Any) -> str:
        return "METERED"

    def get_surge_profile(
        self,
        card: Any,
        surge_low: float,
        surge_high: float,
        surge_current: float,
        period_name: str,
    ) -> Tuple[float, float, float, str]:
        return 1.0, 1.08, 1.0, "Metered Tariff"
