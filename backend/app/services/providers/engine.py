from typing import Any, Dict
from backend.app.services.providers.base import BaseProviderCalculator, ProviderEstimateResult
from backend.app.services.providers.uber import UberPricingCalculator
from backend.app.services.providers.ola import OlaPricingCalculator
from backend.app.services.providers.rapido import RapidoPricingCalculator
from backend.app.services.providers.namma_yatri import NammaYatriPricingCalculator
from backend.app.services.providers.kerala_savari import KeralaSavariPricingCalculator
from backend.app.services.providers.goamiles import GoaMilesPricingCalculator
from backend.app.services.providers.local_taxi import LocalTaxiPricingCalculator


class ProviderPricingEngine:
    """Central registry dispatching each RateCard to its provider-specific pricing module."""

    def __init__(self) -> None:
        self._calculators: Dict[str, BaseProviderCalculator] = {
            "uber": UberPricingCalculator(),
            "ola": OlaPricingCalculator(),
            "rapido": RapidoPricingCalculator(),
            "namma yatri": NammaYatriPricingCalculator(),
            "kerala savari": KeralaSavariPricingCalculator(),
            "goamiles": GoaMilesPricingCalculator(),
        }
        self._fallback = LocalTaxiPricingCalculator()

    def get_calculator(self, service_name: str) -> BaseProviderCalculator:
        key = (service_name or "").strip().lower()
        return self._calculators.get(key, self._fallback)

    def estimate_card(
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
        calc = self.get_calculator(getattr(card, "service", ""))
        return calc.estimate(
            card=card,
            distance_km=distance_km,
            duration_min=duration_min,
            surge_low=surge_low,
            surge_high=surge_high,
            surge_current=surge_current,
            period_name=period_name,
            is_night=is_night,
        )


provider_pricing_engine = ProviderPricingEngine()
