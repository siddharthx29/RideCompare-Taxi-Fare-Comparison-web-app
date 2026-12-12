"""Calibrated Rapido tariff table (single source of truth).

Rapido publishes no open price list, so its per-city level is derived from the
only authoritative public number available in each market: the government
notified metered-auto tariff held in ``coverage_regions.metered_auto_fare``
(mirrored in ``global_rate_cards.METERED_AUTO_BY_CITY``).

Rapido consistently prices:

  * **Bike taxi** well below the auto meter -- roughly 45-75 % of the metered
    auto rate per km depending on how congested and price-sensitive the city is.
  * **Auto** at or slightly above the meter, because the platform absorbs the
    driver's willingness to refuse metered trips -- roughly 95-115 % of the
    metered rate, higher in Kerala where auto unions price above meter.

``per_km`` is *solved* (see ``solve_per_km``) so that a reference 10 km urban
trip lands on the target effective price, with a fixed, realistic billing
structure per category. Because both ``/api/estimate`` (rate cards) and
``/api/route`` (``fares.json``) read this table, the two endpoints agree.

Kochi is deliberately excluded from ``rate_card_for`` overrides: its cards are
anchored to genuine verified booking-screen quotes and must not be re-derived.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

# Billing structure per category. Kept identical across cities because these are
# Rapido's platform-level components (base pickup, per-minute wait, platform fee).
TARIFF_STRUCTURE: Dict[str, Dict[str, float]] = {
    "Bike": {"base_fare": 12.0, "per_min": 0.6, "booking_fee": 4.0, "min_fare": 25.0, "free_km": 1.5, "tax_pct": 0.05},
    "Auto": {"base_fare": 22.0, "per_min": 1.0, "booking_fee": 8.0, "min_fare": 30.0, "free_km": 1.5, "tax_pct": 0.0},
    "Cab": {"base_fare": 45.0, "per_min": 1.2, "booking_fee": 8.0, "min_fare": 60.0, "free_km": 1.5, "tax_pct": 0.05},
}

# Government notified metered-auto per-km rate (Rs/km) used as the price ruler.
METERED_AUTO_PER_KM: Dict[str, float] = {
    "Ahmedabad": 12.0,
    "Bengaluru": 15.0,
    "Chennai": 12.0,
    "Coimbatore": 12.0,
    "Delhi": 11.0,
    "Hyderabad": 12.0,
    "Jaipur": 12.0,
    "Kochi": 15.0,
    "Kolkata": 15.0,
    "Kozhikode": 15.0,
    "Mumbai": 15.33,
    "Pune": 15.0,
    "Thiruvananthapuram": 15.0,
}

# Bike taxi as a fraction of the city's metered-auto rate.
BIKE_RATE_VS_METER: Dict[str, float] = {
    "Ahmedabad": 0.52,
    "Bengaluru": 0.45,
    "Chennai": 0.60,
    "Coimbatore": 0.60,
    "Delhi": 0.50,
    "Hyderabad": 0.50,
    "Jaipur": 0.52,
    "Kochi": 0.75,
    "Kolkata": 0.58,
    "Kozhikode": 0.68,
    "Mumbai": 0.45,
    "Pune": 0.50,
    "Thiruvananthapuram": 0.68,
}

# App-based auto as a fraction of the city's metered-auto rate.
AUTO_RATE_VS_METER: Dict[str, float] = {
    "Ahmedabad": 1.05,
    "Bengaluru": 0.98,
    "Chennai": 1.10,
    "Coimbatore": 1.05,
    "Delhi": 1.05,
    "Hyderabad": 1.05,
    "Jaipur": 1.05,
    "Kochi": 1.55,
    "Kolkata": 1.00,
    "Kozhikode": 1.20,
    "Mumbai": 0.98,
    "Pune": 1.00,
    "Thiruvananthapuram": 1.35,
}

# Rapido cab tiers sit above the auto tier by a stable premium per city.
CAB_PREMIUM_VS_AUTO = 1.30

# States where bike taxis are not permitted, so no Bike tier may be quoted.
NO_BIKE_TAXI_CITIES = {"Mumbai", "Pune", "Goa"}

# Reference trip used to solve per_km: 10 km, 25 min, no surge.
REFERENCE_DISTANCE_KM = 10.0
REFERENCE_DURATION_MIN = 25.0

# Plausible effective Rs/km window relative to the city meter, per category.
# Used as a safety guard so a mis-keyed rate card can never produce an absurd
# quote (e.g. a 2 km auto ride at Rs 34/km).
PLAUSIBLE_BAND: Dict[str, Tuple[float, float]] = {
    "bike": (0.28, 0.85),
    "auto": (0.65, 1.45),
    "auto priority": (0.75, 1.60),
    "cab": (1.00, 2.60),
    "cab economy": (1.00, 2.60),
    "cab premium": (1.20, 3.10),
    "cab xl": (1.50, 3.80),
}

_CITY_ALIASES = {"bangalore": "Bengaluru", "delhi ncr": "Delhi", "trivandrum": "Thiruvananthapuram"}


def canonical_city(city: Optional[str]) -> str:
    raw = (city or "").strip()
    return _CITY_ALIASES.get(raw.lower(), raw)


def meter_per_km(city: Optional[str]) -> Optional[float]:
    return METERED_AUTO_PER_KM.get(canonical_city(city))


def target_rate_per_km(city: Optional[str], vehicle_category: Optional[str]) -> Optional[float]:
    """Effective Rs/km Rapido should reach for this city and category."""
    canon = canonical_city(city)
    meter = METERED_AUTO_PER_KM.get(canon)
    if meter is None:
        return None
    cat = (vehicle_category or "").strip().lower()
    if cat == "bike":
        ratio = BIKE_RATE_VS_METER.get(canon)
    elif cat in ("auto", "auto priority"):
        ratio = AUTO_RATE_VS_METER.get(canon)
        if cat == "auto priority":
            ratio *= 1.13
    elif cat.startswith("cab"):
        ratio = AUTO_RATE_VS_METER.get(canon, 1.0) * CAB_PREMIUM_VS_AUTO
    else:
        return None
    return None if ratio is None else meter * ratio


def solve_per_km(structure: Dict[str, float], target_total: float, distance_km: float, duration_min: float) -> float:
    """Binary-search the per_km that produces ``target_total`` for the trip.

    Monotonic in per_km, so bisection converges immediately. Used at import time
    to build ``TARIFFS`` rather than by hand, so the table cannot drift from the
    targets.
    """
    lo, hi = 0.0, 80.0
    for _ in range(90):
        mid = (lo + hi) / 2.0
        if statutory_total(structure, mid, distance_km, duration_min) < target_total:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2.0, 2)


def statutory_total(structure: Dict[str, float], per_km: float, distance_km: float, duration_min: float) -> float:
    billable = max(0.0, distance_km - float(structure.get("free_km", 0.0)))
    subtotal = (
        float(structure["base_fare"])
        + billable * per_km
        + duration_min * float(structure["per_min"])
        + float(structure["booking_fee"])
    )
    subtotal = max(float(structure["min_fare"]), subtotal)
    return subtotal * (1.0 + float(structure["tax_pct"]))


def _build_tariffs() -> Dict[str, Dict[str, Dict[str, Any]]]:
    table: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for city in METERED_AUTO_PER_KM:
        per_city: Dict[str, Dict[str, Any]] = {}
        for category, ratios in (("Bike", BIKE_RATE_VS_METER), ("Auto", AUTO_RATE_VS_METER)):
            if category == "Bike" and city in NO_BIKE_TAXI_CITIES:
                continue
            ratio = ratios[city]
            structure = TARIFF_STRUCTURE[category]
            target = METERED_AUTO_PER_KM[city] * ratio * REFERENCE_DISTANCE_KM
            per_city[category] = {
                **structure,
                "per_km": solve_per_km(structure, target, REFERENCE_DISTANCE_KM, REFERENCE_DURATION_MIN),
                "rate_ratio": ratio,
            }
        cab_ratio = AUTO_RATE_VS_METER[city] * CAB_PREMIUM_VS_AUTO
        cab_structure = TARIFF_STRUCTURE["Cab"]
        cab_target = METERED_AUTO_PER_KM[city] * cab_ratio * REFERENCE_DISTANCE_KM
        per_city["Cab"] = {
            **cab_structure,
            "per_km": solve_per_km(cab_structure, cab_target, REFERENCE_DISTANCE_KM, REFERENCE_DURATION_MIN),
            "rate_ratio": round(cab_ratio, 3),
        }
        table[city] = per_city
    return table


# city -> category -> full rate-card fields (per_km solved from the meter ruler).
TARIFFS: Dict[str, Dict[str, Dict[str, Any]]] = _build_tariffs()

# Cities whose cards are anchored to verified booking-screen quotes. They keep
# their own audited structure, so only the plausibility band is applied to them.
VERIFIED_ANCHORED_CITIES = {"Kochi"}


def rate_card_for(city: Optional[str], vehicle_category: Optional[str]) -> Optional[Dict[str, Any]]:
    """Return the calibrated tariff for a city/category, or None if unknown.

    Kochi is excluded because its rate cards were hand-verified against real
    Rapido booking screens and must not be re-derived from the meter ruler.
    """
    canon = canonical_city(city)
    if canon in VERIFIED_ANCHORED_CITIES:
        return None
    cat_lower = (vehicle_category or "").strip().lower()
    if cat_lower == "auto priority":
        cat = "Auto"
    elif cat_lower.startswith("cab"):
        cat = "Cab"
    else:
        cat = cat_lower.capitalize()
    entry = TARIFFS.get(canon, {}).get(cat)
    if not entry:
        return None
    card = {k: v for k, v in entry.items() if k != "rate_ratio"}
    if (vehicle_category or "").strip().lower() == "auto priority":
        # Priority dispatch is the same meter with a faster-allocation premium.
        card["base_fare"] = round(card["base_fare"] * 1.15, 1)
        card["per_km"] = round(card["per_km"] * 1.13, 2)
        card["booking_fee"] = round(card["booking_fee"] * 1.4, 1)
        card["min_fare"] = round(card["min_fare"] * 1.2, 1)
    return card


def plausible_fare_range(city: Optional[str], vehicle_category: Optional[str], distance_km: float) -> Optional[Tuple[float, float]]:
    """Rs band a fare for this trip *should* sit in, from the city meter ruler.

    Returns ``(low, high)`` or None when the city/category is unknown. This is a
    guard, not a price source: it only rejects quotes that are implausible for
    the market, so a mis-keyed rate card cannot silently ship a nonsense number.
    Short trips legitimately price above the per-km band because base fare and
    platform fee dominate, hence the fixed allowance on the upper bound.
    """
    meter = meter_per_km(city)
    if meter is None or distance_km <= 0:
        return None
    band = PLAUSIBLE_BAND.get((vehicle_category or "").strip().lower())
    if band is None:
        return None
    fixed_allowance = 30.0
    return (
        max(20.0, distance_km * meter * band[0]),
        distance_km * meter * band[1] + fixed_allowance,
    )
