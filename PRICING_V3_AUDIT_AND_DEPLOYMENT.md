# RideCompare V3 Pricing Engine Audit, Reconstruction & Deployment Report

## 1. Phase 1 Audit Findings (Root Causes of Prior Discrepancies)
1. **Duplicate / Legacy Pricing Paths**: The active `/api/estimate` endpoint (`backend/app/routers/estimate.py` -> `backend/app/services/fare_engine.py`) coexisted with legacy `backend/app/services/pricing.py` (`fares.json`) and `frontend/src/services/MockFareProvider.ts`.
2. **Coarse Kochi Rapido Categories**: `seed_rate_cards.py` previously seeded only `Rapido Bike`, `Rapido Auto`, and a single generic `Rapido Cab` with low rates (`₹25 + ₹13/km` for Auto, `₹15 + ₹5.5/km` for Bike), omitting `Cab Economy`, `Cab Premium`, and `Cab XL` tiers and underestimating Kochi Rapido mobile web quotes by ~45–50%.
3. **Zero-Spread Static Bands at 1.0x Surge**: When surge equaled `1.0x`, `fare_low` collapsed to `fare_high`, hiding the real-world booking-screen variance (`[min, max]`) observed on mobile web platforms.
4. **Missing Observation Separation**: Web booking-screen quotes (`rapido_mobile_web`) and unverified mobile app reports (`rapido_android`, e.g., `₹226` with unconfirmed category/timestamp/coordinates) lacked a dedicated immutable `PricingObservation` table.

## 2. V3 Modular Provider Architecture
- `backend/app/services/providers/base.py`: `BaseProviderCalculator`, `FareBreakdown`, `ProviderEstimateResult` (`pricing_label`, `model_version`).
- `backend/app/services/providers/{uber,ola,rapido,namma_yatri,kerala_savari,goamiles,local_taxi}.py`: Independent provider calculators; regulated metered providers (`Kerala Savari`, `LocalTaxi`, `GoaMiles`) never invent aggregator surge.
- `backend/app/services/providers/engine.py`: `ProviderPricingEngine` dispatcher.
- `backend/app/services/providers/calibration.py`: `MODEL_VERSION = "v3.0.0"`, `summarize_verified_residuals`, `apply_statistical_range`, and `resolve_pricing_label`.
- **OSRM Integrity**: `get_route_distance_and_duration` in `backend/app/services/fare_engine.py` returns exact OSRM `distance_km` and `duration_min` with zero arbitrary multipliers.

## 3. Immutable Benchmark Observation Database
- Added `PricingObservation` (`pricing_observations`) in `backend/app/models/db_models.py` and immutable seeding (`OBSERVATIONS_DATA`) in `backend/app/services/seed_rate_cards.py`.
- Verified `rapido_mobile_web` benchmarks (`Kalamassery -> Ernakulam South`, `12.5 km`, `28 min`):
  - **Bike**: Observed `₹142 – ₹173` (midpoint `₹157.5`) | V3 Calibrated `₹141 – ₹172` (point `₹156.5`)
  - **Auto**: Observed `₹307 – ₹376` (midpoint `₹341.5`) | V3 Calibrated `₹304 – ₹372` (point `₹337.1`)
  - **Cab Economy**: Observed `₹315 – ₹384` (midpoint `₹349.5`) | V3 Calibrated `₹315 – ₹384` (point `₹348.7`)
  - **Cab Premium**: Observed `₹328 – ₹401` (midpoint `₹364.5`) | V3 Calibrated `₹331 – ₹405` (point `₹367.9`)
  - **Cab XL**: Observed `₹462 – ₹565` (midpoint `₹513.5`) | V3 Calibrated `₹459 – ₹561` (point `₹509.7`)
- Kochi Rapido estimate ranges and peak multipliers are calibrated separately against the verified booking-screen observations; these historical benchmarks are not live quotes and do not alter other cities' pricing.
- Separated unverified `rapido_android` (`₹226`, `verification_status = "unverified_category_pending"`) from `rapido_mobile_web` calibration.

## 4. City Coverage & Timezones
- Expanded `REGIONS_DATA`, `RATE_CARDS_DATA`, and `REGION_TIMEZONES` (`Asia/Kolkata`) to include **Kochi**, **Thiruvananthapuram**, **Kozhikode**, and **Chennai** alongside **Bengaluru**, **Mumbai**, **Delhi**, **Goa**, and global hubs.

## 5. Standardized UI Transparency Labels
Wired `pricing_label` and `model_version` across `/api/estimate`, Web (`frontend/src/types/ride.ts`, `frontend/src/App.tsx`, `frontend/src/components/RideComparison.tsx`), and Flutter (`mobile_app/lib/models/ride_models.dart`, `mobile_app/lib/screens/results_screen.dart`):
- `LIVE VERIFIED QUOTE`
- `VERIFIED RATE-CARD ESTIMATE`
- `MARKET-BASED ESTIMATE`
- `LOW-CONFIDENCE ESTIMATE`
- `PRICE UNAVAILABLE`

## 6. Deployment & Monitoring Checklist
1. Deploy updated backend; startup invokes `seed_coverage_and_rate_cards(db)` to upsert Kochi Rapido tiers, new cities (`Thiruvananthapuram`, `Kozhikode`, `Chennai`), and immutable `PricingObservation` rows.
2. Verify `/api/estimate` responses return `pricing_label`, `confidence`, `pricing_type`, `breakdown`, and `model_version = "v3.0.0"`.
3. Log future user-submitted or booking-screen quotes into `pricing_observations` with explicit `booking_interface` and `verification_status` before recalibrating any rate card.
