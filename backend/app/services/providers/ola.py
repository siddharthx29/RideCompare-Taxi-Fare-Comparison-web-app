from backend.app.services.providers.base import BaseProviderCalculator


class OlaPricingCalculator(BaseProviderCalculator):
    """Ola Cabs India dynamic fare estimator."""

    provider_key = "ola"
