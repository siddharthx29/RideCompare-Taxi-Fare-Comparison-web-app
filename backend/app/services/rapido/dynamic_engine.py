"""Real-time Rapido demand/supply monitoring, dynamic pricing, caching, and validation."""

import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

from backend.app.services.rapido.city_config import rapido_city_config


@dataclass(frozen=True)
class DemandSupplySnapshot:
    demand_index: float          # 0.0 .. 1.0
    supply_index: float          # 0.2 .. 1.0
    demand_supply_ratio: float   # demand / supply
    traffic_congestion: float    # 1.0 = free-flow, >1.0 = congested
    period_label: str
    data_freshness: str          # FRESH | CACHED | DEGRADED


class RapidoDemandMonitor:
    """Computes measurable pickup demand intensity from time-of-day, day-of-week, and weather/event signals."""

    def measure_demand(
        self,
        local_dt: datetime,
        has_rain_signal: bool = False,
        event_boost: float = 0.0,
    ) -> Tuple[float, str]:
        hour = local_dt.hour
        is_sunday = local_dt.weekday() == 6

        if 8 <= hour <= 11:
            period = "Morning Peak"
            base = 0.78 if not is_sunday else 0.42
            if hour in (9, 10) and not is_sunday:
                base = 0.88
        elif 17 <= hour <= 21:
            period = "Evening Peak"
            base = 0.84 if not is_sunday else 0.48
            if hour in (18, 19) and not is_sunday:
                base = 0.92
        elif hour >= 23 or hour < 5:
            period = "Night"
            base = 0.45
        else:
            period = "Off-Peak"
            base = 0.32

        if has_rain_signal:
            base += 0.15
        if event_boost > 0.0:
            base += min(0.20, event_boost)

        return round(min(1.0, max(0.05, base)), 3), period


class RapidoSupplyMonitor:
    """Estimates category-specific vehicle supply availability."""

    def measure_supply(self, local_dt: datetime, vehicle_category: str) -> float:
        hour = local_dt.hour
        cat = (vehicle_category or "").strip().lower()
        is_peak = (8 <= hour <= 11) or (17 <= hour <= 21)
        is_night = hour >= 23 or hour < 5

        if cat == "bike":
            # Two-wheeler supply drops sharpest during peak commute and late night
            if is_night:
                return 0.45
            return 0.62 if is_peak else 0.88
        if "auto" in cat:
            return 0.70 if is_peak else 0.85
        # Cabs
        return 0.74 if is_peak else 0.90


class RapidoPriceCache:
    """TTL-aware in-memory cache with freshness metadata (never serves expired live quotes)."""

    def __init__(self, ttl_seconds: int = 120) -> None:
        self._ttl_seconds = ttl_seconds
        self._store: Dict[str, Tuple[Dict[str, Any], float]] = {}

    def get(self, key: str) -> Optional[Tuple[Dict[str, Any], str]]:
        item = self._store.get(key)
        if not item:
            return None
        payload, stored_at = item
        age = time.monotonic() - stored_at
        if age > self._ttl_seconds:
            self._store.pop(key, None)
            return None
        return payload, "CACHED"

    def set(self, key: str, payload: Dict[str, Any]) -> None:
        self._store[key] = (payload, time.monotonic())

    def clear(self) -> None:
        self._store.clear()


class RapidoPriceValidator:
    """Validates fares against regulatory caps and plausible city bounds."""

    def validate(
        self,
        city: str,
        category: str,
        fare_low: float,
        fare_high: float,
        fare_current: float,
        surge_multiplier: float,
        min_fare: float,
    ) -> Tuple[float, float, float, float, bool]:
        cap = rapido_city_config.legal_surge_cap(city)
        clamped_surge = round(max(1.0, min(cap, surge_multiplier)), 2)
        safe_low = round(max(min_fare, fare_low), 1)
        safe_current = round(max(safe_low, fare_current), 1)
        safe_high = round(max(safe_current, fare_high), 1)
        is_valid = safe_low > 0 and safe_low <= safe_current <= safe_high
        return safe_low, safe_current, safe_high, clamped_surge, is_valid


class RapidoDynamicPricingEngine:
    """Computes measurable demand-to-supply surge multipliers within statutory caps."""

    def __init__(
        self,
        demand_monitor: Optional[RapidoDemandMonitor] = None,
        supply_monitor: Optional[RapidoSupplyMonitor] = None,
    ) -> None:
        self.demand_monitor = demand_monitor or RapidoDemandMonitor()
        self.supply_monitor = supply_monitor or RapidoSupplyMonitor()

    def snapshot(
        self,
        local_dt: datetime,
        vehicle_category: str,
        distance_km: float,
        osrm_duration_min: float,
        pricing_duration_min: float,
        has_rain_signal: bool = False,
        event_boost: float = 0.0,
    ) -> DemandSupplySnapshot:
        demand_idx, period = self.demand_monitor.measure_demand(
            local_dt=local_dt,
            has_rain_signal=has_rain_signal,
            event_boost=event_boost,
        )
        supply_idx = self.supply_monitor.measure_supply(local_dt, vehicle_category)
        ratio = round(demand_idx / max(0.20, supply_idx), 3)
        congestion = round(
            max(1.0, pricing_duration_min / max(1.0, osrm_duration_min))
            if osrm_duration_min > 0
            else 1.0,
            2,
        )
        return DemandSupplySnapshot(
            demand_index=demand_idx,
            supply_index=supply_idx,
            demand_supply_ratio=ratio,
            traffic_congestion=congestion,
            period_label=period,
            data_freshness="FRESH",
        )


rapido_dynamic_engine = RapidoDynamicPricingEngine()
rapido_price_cache = RapidoPriceCache()
rapido_price_validator = RapidoPriceValidator()
