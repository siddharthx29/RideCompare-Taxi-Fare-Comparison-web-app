import concurrent.futures
import time
import unittest
from datetime import datetime
from types import SimpleNamespace

from backend.app.services.providers import provider_pricing_engine
from backend.app.services.rapido import (
    RapidoPriceCache,
    rapido_city_config,
    rapido_dynamic_engine,
    rapido_provider_service,
)
from backend.app.services.rapido_tariffs import plausible_fare_range, rate_card_for


class TestRapidoComprehensive(unittest.TestCase):
    INDIAN_CITIES = (
        "Kochi",
        "Bengaluru",
        "Chennai",
        "Hyderabad",
        "Mumbai",
        "Pune",
        "Delhi",
        "Goa",
        "Kozhikode",
        "Thiruvananthapuram",
    )

    def test_all_ten_indian_cities_configured(self):
        for city in self.INDIAN_CITIES:
            rule = rapido_city_config.get_rule(city)
            self.assertIsNotNone(rule, msg=f"Missing RapidoCityRule for {city}")
            self.assertGreaterEqual(rule.legal_surge_cap, 1.5)
            self.assertTrue(rapido_city_config.is_category_supported(city, "Auto"))

        # Bike taxi restrictions respected in Mumbai, Pune, Goa
        for restricted in ("Mumbai", "Pune", "Goa"):
            self.assertFalse(rapido_city_config.is_category_supported(restricted, "Bike"))
            self.assertIsNone(rate_card_for(restricted, "Bike"))

    def test_rate_card_for_covers_bike_auto_cab_outside_kochi(self):
        for city in ("Bengaluru", "Chennai", "Hyderabad", "Delhi", "Kozhikode", "Thiruvananthapuram"):
            for cat in ("Bike", "Auto", "Cab", "Auto Priority"):
                rc = rate_card_for(city, cat)
                self.assertIsNotNone(rc, msg=f"{city} {cat} missing from rate_card_for")
                self.assertGreater(rc["per_km"], 0.0)

    def test_short_medium_long_and_airport_across_cities(self):
        regimes = [
            ("Short 2km", 2.0, 7.0, 1.0, False),
            ("Medium 8km", 8.0, 22.0, 1.15, False),
            ("Long 18km", 18.0, 42.0, 1.20, False),
            ("Airport 28km", 28.0, 52.0, 1.10, False),
            ("Night 10km", 10.0, 20.0, 1.10, True),
        ]
        for city in ("Bengaluru", "Chennai", "Hyderabad", "Delhi", "Pune"):
            rc_dict = rate_card_for(city, "Auto")
            card = SimpleNamespace(
                city=city,
                service="Rapido",
                ride_type="Rapido Auto",
                vehicle_category="Auto",
                long_distance_threshold=None,
                long_distance_rate=None,
                night_multiplier=1.25,
                is_verified=False,
                **{k: v for k, v in rc_dict.items()},
            )
            prev_fare = 0.0
            for label, dist_km, dur_min, surge, is_night in regimes:
                est = provider_pricing_engine.estimate_card(
                    card=card,
                    distance_km=dist_km,
                    duration_min=dur_min,
                    surge_low=1.0,
                    surge_high=1.30,
                    surge_current=surge,
                    period_name="Morning Peak" if surge > 1.1 else "Off-Peak",
                    is_night=is_night,
                )
                self.assertLessEqual(est.fare_low, est.fare_current)
                self.assertLessEqual(est.fare_current, est.fare_high)
                if dist_km in (2.0, 8.0, 18.0, 28.0):
                    self.assertGreater(est.fare_current, prev_fare, msg=f"{city} {label}")
                    prev_fare = est.fare_current
                band = plausible_fare_range(city, "Auto", dist_km)
                if band:
                    self.assertGreaterEqual(est.fare_current, band[0] * 0.85)

    def test_dynamic_demand_supply_and_weather_signals(self):
        peak_dt = datetime(2026, 12, 5, 10, 15)
        off_dt = datetime(2026, 12, 5, 14, 30)
        peak_snap = rapido_dynamic_engine.snapshot(peak_dt, "Bike", 12.0, 18.0, 38.0)
        off_snap = rapido_dynamic_engine.snapshot(off_dt, "Bike", 12.0, 18.0, 25.0)
        rain_snap = rapido_dynamic_engine.snapshot(off_dt, "Bike", 12.0, 18.0, 30.0, has_rain_signal=True)

        self.assertGreater(peak_snap.demand_supply_ratio, off_snap.demand_supply_ratio)
        self.assertGreater(rain_snap.demand_index, off_snap.demand_index)
        self.assertGreater(peak_snap.traffic_congestion, off_snap.traffic_congestion)

    def test_price_cache_ttl_expiry_and_validator_caps(self):
        cache = RapidoPriceCache(ttl_seconds=1)
        cache.set("k1", {"fare": 150})
        hit = cache.get("k1")
        self.assertIsNotNone(hit)
        self.assertEqual(hit[1], "CACHED")
        time.sleep(1.1)
        self.assertIsNone(cache.get("k1"))

        low, curr, high, surge, ok = rapido_provider_service.validate_quote(
            city="Chennai",
            category="Auto",
            fare_low=18.0,
            fare_high=240.0,
            fare_current=210.0,
            surge_multiplier=2.8,  # exceeds Chennai 1.5x statutory cap
            min_fare=30.0,
        )
        self.assertTrue(ok)
        self.assertEqual(surge, 1.5)
        self.assertGreaterEqual(low, 30.0)
        self.assertLessEqual(low, curr)
        self.assertLessEqual(curr, high)

    def test_concurrent_pricing_requests_deterministic(self):
        rc_dict = rate_card_for("Hyderabad", "Bike")
        card = SimpleNamespace(
            city="Hyderabad",
            service="Rapido",
            ride_type="Rapido Bike",
            vehicle_category="Bike",
            long_distance_threshold=None,
            long_distance_rate=None,
            night_multiplier=1.25,
            is_verified=False,
            **{k: v for k, v in rc_dict.items()},
        )

        def _run(_):
            return provider_pricing_engine.estimate_card(card, 9.5, 22.0, 1.0, 1.25, 1.12, "Morning Peak", False).fare_current

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            outputs = list(pool.map(_run, range(12)))
        self.assertEqual(len(set(outputs)), 1)


if __name__ == "__main__":
    unittest.main()
