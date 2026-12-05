import statistics
import unittest
from types import SimpleNamespace

from backend.app.services.providers import provider_pricing_engine
from backend.app.services.providers.calibration import (
    MODEL_VERSION,
    PRICING_LABELS,
    resolve_pricing_label,
    summarize_verified_residuals,
)


def _card(**kwargs):
    defaults = {
        "service": "Rapido",
        "ride_type": "Rapido Bike",
        "vehicle_category": "Bike",
        "base_fare": 20.0,
        "per_km": 10.0,
        "per_min": 0.5,
        "booking_fee": 5.0,
        "min_fare": 25.0,
        "free_km": 1.5,
        "long_distance_threshold": None,
        "long_distance_rate": None,
        "night_multiplier": 1.25,
        "tax_pct": 0.05,
        "is_verified": True,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


class TestV3PricingValidation(unittest.TestCase):
    KOCHI_RAPIDO_CARDS = [
        {
            "ride_type": "Rapido Bike",
            "vehicle_category": "Bike",
            "base_fare": 20.0,
            "per_km": 10.0,
            "per_min": 0.5,
            "booking_fee": 5.0,
            "min_fare": 25.0,
            "free_km": 1.5,
            "tax_pct": 0.05,
            "obs_min": 142.0,
            "obs_max": 173.0,
        },
        {
            "ride_type": "Rapido Auto",
            "vehicle_category": "Auto",
            "base_fare": 35.0,
            "per_km": 23.5,
            "per_min": 1.2,
            "booking_fee": 10.0,
            "min_fare": 40.0,
            "free_km": 1.5,
            "tax_pct": 0.0,
            "obs_min": 307.0,
            "obs_max": 376.0,
        },
        {
            "ride_type": "Rapido Cab Economy",
            "vehicle_category": "Cab Economy",
            "base_fare": 50.0,
            "per_km": 21.5,
            "per_min": 1.2,
            "booking_fee": 12.0,
            "min_fare": 70.0,
            "free_km": 1.5,
            "tax_pct": 0.05,
            "obs_min": 315.0,
            "obs_max": 384.0,
        },
        {
            "ride_type": "Rapido Cab Premium",
            "vehicle_category": "Cab Premium",
            "base_fare": 58.0,
            "per_km": 22.0,
            "per_min": 1.3,
            "booking_fee": 14.0,
            "min_fare": 85.0,
            "free_km": 1.5,
            "tax_pct": 0.05,
            "obs_min": 328.0,
            "obs_max": 401.0,
        },
        {
            "ride_type": "Rapido Cab XL",
            "vehicle_category": "Cab XL",
            "base_fare": 85.0,
            "per_km": 30.0,
            "per_min": 1.8,
            "booking_fee": 20.0,
            "min_fare": 120.0,
            "free_km": 1.5,
            "tax_pct": 0.05,
            "obs_min": 462.0,
            "obs_max": 565.0,
        },
    ]

    def test_kochi_rapido_mobile_web_benchmarks(self):
        """Validates Kalamassery -> Ernakulam South (12.5 km, 28 min) across all 5 Rapido tiers."""
        abs_errors = []
        pct_errors = []
        over_count = 0
        under_count = 0

        for item in self.KOCHI_RAPIDO_CARDS:
            card = _card(
                service="Rapido",
                ride_type=item["ride_type"],
                vehicle_category=item["vehicle_category"],
                base_fare=item["base_fare"],
                per_km=item["per_km"],
                per_min=item["per_min"],
                booking_fee=item["booking_fee"],
                min_fare=item["min_fare"],
                free_km=item["free_km"],
                tax_pct=item["tax_pct"],
            )
            est = provider_pricing_engine.estimate_card(
                card=card,
                distance_km=12.5,
                duration_min=28.0,
                surge_low=1.0,
                surge_high=1.0,
                surge_current=1.0,
                period_name="Normal",
                is_night=False,
            )
            obs_mid = (item["obs_min"] + item["obs_max"]) / 2.0
            err = est.fare_current - obs_mid
            abs_errors.append(abs(err))
            pct_errors.append(abs(err) / obs_mid * 100.0)
            if err > 0:
                over_count += 1
            elif err < 0:
                under_count += 1

            # Point estimate must fall inside the observed mobile web range
            self.assertGreaterEqual(est.fare_current, item["obs_min"])
            self.assertLessEqual(est.fare_current, item["obs_max"])
            # Calibrated range must overlap tightly with observed range
            self.assertLessEqual(est.fare_low, item["obs_max"])
            self.assertGreaterEqual(est.fare_high, item["obs_min"])
            self.assertEqual(est.model_version, MODEL_VERSION)

        mae = sum(abs_errors) / len(abs_errors)
        mape = sum(pct_errors) / len(pct_errors)
        median_ape = statistics.median(pct_errors)

        self.assertLess(mae, 10.0)
        self.assertLess(mape, 3.0)
        self.assertLess(median_ape, 2.0)
        self.assertEqual(over_count + under_count, len(self.KOCHI_RAPIDO_CARDS))

    def test_residual_calibration_separates_unverified_app_observations(self):
        observations = [
            {
                "booking_interface": "rapido_mobile_web",
                "verification_status": "verified_benchmark",
                "observed_min_fare": 142.0,
                "observed_max_fare": 173.0,
            },
            {
                "booking_interface": "rapido_android",
                "verification_status": "unverified_category_pending",
                "exact_quoted_fare": 226.0,
            },
        ]
        summary = summarize_verified_residuals(
            observations=observations,
            predicted_midpoints=[156.5, 156.5],
            booking_interface="rapido_mobile_web",
        )
        self.assertIsNotNone(summary)
        self.assertEqual(summary.sample_count, 1)
        self.assertEqual(summary.booking_interface, "rapido_mobile_web")

        app_summary = summarize_verified_residuals(
            observations=observations,
            predicted_midpoints=[156.5, 156.5],
            booking_interface="rapido_android",
        )
        self.assertIsNone(app_summary)

    def test_multi_regime_scenario_suite(self):
        """Evaluates Short, Medium, Long, Extended, Airport, Railway, Peak, and Off-Peak regimes."""
        scenarios = [
            ("Short (1-3 km)", 2.2, 7.0, 1.0, False),
            ("Medium (4-10 km)", 6.8, 18.0, 1.0, False),
            ("Long (11-25 km)", 16.5, 36.0, 1.15, False),
            ("Extended (25+ km)", 31.0, 58.0, 1.0, False),
            ("Airport", 28.0, 48.0, 1.1, False),
            ("Railway", 12.5, 28.0, 1.0, False),
            ("Peak", 9.0, 29.0, 1.35, False),
            ("Off-Peak Night", 9.0, 17.0, 1.0, True),
        ]
        card = _card(
            service="Uber",
            ride_type="Uber Go",
            vehicle_category="Cab",
            base_fare=45.0,
            per_km=12.5,
            per_min=1.0,
            booking_fee=6.0,
            min_fare=65.0,
            free_km=1.5,
            tax_pct=0.05,
            is_verified=False,
        )
        for name, dist_km, dur_min, surge, is_night in scenarios:
            est = provider_pricing_engine.estimate_card(
                card=card,
                distance_km=dist_km,
                duration_min=dur_min,
                surge_low=1.0,
                surge_high=max(1.2, surge),
                surge_current=surge,
                period_name=name,
                is_night=is_night,
            )
            self.assertGreater(est.fare_current, 0.0, msg=name)
            self.assertLessEqual(est.fare_low, est.fare_current, msg=name)
            self.assertLessEqual(est.fare_current, est.fare_high, msg=name)

    def test_kochi_rapido_android_morning_peak_screenshot(self):
        """Validates 10:19 AM morning peak Rapido Android screenshot (Bike 226, Auto 399, Cab Eco 403, Cab Prem 418)."""
        targets = {
            "Rapido Bike": 226.0,
            "Rapido Auto": 399.0,
            "Rapido Cab Economy": 403.0,
            "Rapido Cab Premium": 418.0,
        }
        # 12.3 km at 19 km/h morning peak urban speed -> 38.8 min
        peak_dur = round((12.3 / 19.0) * 60.0, 1)
        for item in self.KOCHI_RAPIDO_CARDS:
            rt = item["ride_type"]
            if rt not in targets:
                continue
            card = _card(
                service="Rapido",
                ride_type=rt,
                vehicle_category=item["vehicle_category"],
                base_fare=item["base_fare"],
                per_km=item["per_km"],
                per_min=item["per_min"],
                booking_fee=item["booking_fee"],
                min_fare=item["min_fare"],
                free_km=item["free_km"],
                tax_pct=item["tax_pct"],
            )
            est = provider_pricing_engine.estimate_card(
                card=card,
                distance_km=12.3,
                duration_min=peak_dur,
                surge_low=1.0,
                surge_high=1.32,
                surge_current=1.23,
                period_name="Morning Peak",
                is_night=False,
            )
            ape = abs(est.fare_current - targets[rt]) / targets[rt] * 100.0
            self.assertLess(ape, 6.0, msg=f"{rt}: got {est.fare_current} vs {targets[rt]}")

    def test_standardized_pricing_labels(self):
        self.assertEqual(
            resolve_pricing_label("LIVE_API", "HIGH", has_live_quote=True),
            "LIVE VERIFIED QUOTE",
        )
        self.assertEqual(
            resolve_pricing_label("METERED", "HIGH"),
            "VERIFIED RATE-CARD ESTIMATE",
        )
        self.assertEqual(
            resolve_pricing_label("ESTIMATED", "MEDIUM"),
            "MARKET-BASED ESTIMATE",
        )
        self.assertEqual(
            resolve_pricing_label("ESTIMATED", "LOW"),
            "LOW-CONFIDENCE ESTIMATE",
        )
        self.assertEqual(
            resolve_pricing_label("ESTIMATED", "LOW", unavailable=True),
            "PRICE UNAVAILABLE",
        )
        for label in PRICING_LABELS:
            self.assertIsInstance(label, str)


if __name__ == "__main__":
    unittest.main()
