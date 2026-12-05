from typing import Any, Tuple
from backend.app.services.providers.base import BaseProviderCalculator


class LocalTaxiPricingCalculator(BaseProviderCalculator):
    """Statutory local metered taxis/autos and regional operators (Hala Taxi, inDrive, Bolt, Grab, etc.)."""

    provider_key = "local_taxi"

    def _is_metered(self, card: Any) -> bool:
        svc = (getattr(card, "service", "") or "").lower()
        rt = (getattr(card, "ride_type", "") or "").lower()
        return svc == "localtaxi" or "hala taxi" in rt or "metered" in rt or "kaali peeli" in rt

    def get_pricing_type(self, card: Any) -> str:
        return "METERED" if self._is_metered(card) else "ESTIMATED"

    def get_surge_profile(
        self,
        card: Any,
        surge_low: float,
        surge_high: float,
        surge_current: float,
        period_name: str,
    ) -> Tuple[float, float, float, str]:
        if self._is_metered(card):
            return 1.0, 1.08, 1.0, "Metered Tariff"
        return surge_low, surge_high, surge_current, period_name
