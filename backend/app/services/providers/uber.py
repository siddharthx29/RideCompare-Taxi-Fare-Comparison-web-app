from backend.app.services.providers.base import BaseProviderCalculator


class UberPricingCalculator(BaseProviderCalculator):
    """Uber India & global dynamic fare estimator (upfront model without live partner API)."""

    provider_key = "uber"
