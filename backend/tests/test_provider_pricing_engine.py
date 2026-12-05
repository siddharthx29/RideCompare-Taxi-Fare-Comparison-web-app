import unittest
from types import SimpleNamespace
from backend.app.services.providers import provider_pricing_engine
from backend.app.services.providers.uber import UberPricingCalculator
from backend.app.services.providers.ola import OlaPricingCalculator
from backend.app.services.providers.rapido import RapidoPricingCalculator
from backend.app.services.providers.namma_yatri import NammaYatriPricingCalculator
from backend.app.services.providers.kerala_savari import KeralaSavariPricingCalculator
from backend.app.services.providers.goamiles import GoaMilesPricingCalculator
from backend.app.services.providers.local_taxi import LocalTaxiPricingCalculator


def _card(**kwargs):
    defaults = {
        "service": "Uber",
        "ride_type": "Uber Go",
        "vehicle_category": "Cab",
        "base_fare": 45.0,
        "per_km": 12.5,
        "per_min": 1.0,
        "booking_fee": 6.0,
        "min_fare": 65.0,
        "free_km": 1.5,
        "long_distance_threshold": None,
        "long_distance_rate": None,
        "night_multiplier": 1.25,
        "tax_pct": 0.05,
        "is_verified": False,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


class TestProviderPricingEngine(unittest.TestCase):
    def test_provider_registry_dispatch(self):
        self.assertIsInstance(provider_pricing_engine.get_calculator("Uber"), UberPricingCalculator)
        self.assertIsInstance(provider_pricing_engine.get_calculator("Ola"), OlaPricingCalculator)
        self.assertIsInstance(provider_pricing_engine.get_calculator("Rapido"), RapidoPricingCalculator)
        self.assertIsInstance(provider_pricing_engine.get_calculator("Namma Yatri"), NammaYatriPricingCalculator)
        self.assertIsInstance(provider_pricing_engine.get_calculator("Kerala Savari"), KeralaSavariPricingCalculator)
        self.assertIsInstance(provider_pricing_engine.get_calculator("GoaMiles"), GoaMilesPricingCalculator)
        self.assertIsInstance(provider_pricing_engine.get_calculator("LocalTaxi"), LocalTaxiPricingCalculator)

    def test_metered_providers_never_surge(self):
        for svc, rt in [("Kerala Savari", "Kerala Savari Auto"), ("GoaMiles", "GoaMiles Hatchback"), ("LocalTaxi", "Mumbai Kaali Peeli")]:
            c = _card(service=svc, ride_type=rt, is_verified=True, tax_pct=0.0)
            res = provider_pricing_engine.estimate_card(c, distance_km=10.0, duration_min=20.0, surge_low=1.0, surge_high=1.35, surge_current=1.26, period_name="Evening Peak")
            self.assertEqual(res.pricing_type, "METERED")
            self.assertEqual(res.surge_current, 1.0)
            self.assertEqual(res.confidence, "MEDIUM")

    def test_confidence_classification_never_claims_high_without_live_api(self):
        verified_card = _card(service="Namma Yatri", ride_type="Namma Yatri Auto", is_verified=True)
        unverified_card = _card(service="Uber", ride_type="Uber Go", is_verified=False)
        v_res = provider_pricing_engine.estimate_card(verified_card, 8.0, 15.0, 1.0, 1.3, 1.15, "Morning Peak")
        u_res = provider_pricing_engine.estimate_card(unverified_card, 8.0, 15.0, 1.0, 1.3, 1.15, "Morning Peak")
        self.assertEqual(v_res.confidence, "MEDIUM")
        self.assertEqual(u_res.confidence, "LOW")

    def test_short_medium_long_and_airport_scenarios(self):
        rapido_bike = _card(service="Rapido", ride_type="Rapido Bike", vehicle_category="Bike", base_fare=15.0, free_km=2.0, per_km=5.5, per_min=0.0, booking_fee=0.0, min_fare=25.0, tax_pct=0.05, is_verified=True)
        uber_go = _card(service="Uber", ride_type="Uber Go", vehicle_category="Cab", base_fare=45.0, free_km=1.5, per_km=12.5, per_min=1.0, booking_fee=6.0, min_fare=65.0, long_distance_threshold=15.0, long_distance_rate=16.5, tax_pct=0.05, is_verified=False)

        for dist, dur in [(2.0, 6.0), (8.0, 16.0), (13.27, 20.0), (38.0, 50.0)]:
            bike_res = provider_pricing_engine.estimate_card(rapido_bike, dist, dur, 1.0, 1.3, 1.1, "Morning Peak")
            cab_res = provider_pricing_engine.estimate_card(uber_go, dist, dur, 1.0, 1.3, 1.1, "Morning Peak")
            self.assertLessEqual(bike_res.fare_low, bike_res.fare_current)
            self.assertLessEqual(bike_res.fare_current, bike_res.fare_high)
            self.assertLess(bike_res.fare_current, cab_res.fare_current)
            self.assertGreater(cab_res.breakdown.base_fare, 0)

    def test_breakdown_math_matches_total(self):
        card = _card(base_fare=45.0, free_km=1.5, per_km=12.5, per_min=1.0, booking_fee=6.0, tax_pct=0.05)
        res = provider_pricing_engine.estimate_card(card, 10.0, 20.0, 1.0, 1.0, 1.0, "Off-Peak")
        b = res.breakdown
        expected = round(b.base_fare + b.distance_charge + b.time_charge + b.platform_fee + b.tax, 1)
        self.assertAlmostEqual(res.fare_current, expected, places=1)


if __name__ == "__main__":
    unittest.main()
