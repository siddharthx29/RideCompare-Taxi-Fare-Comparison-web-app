"""Authoritative RapidoProviderService & RapidoFareEstimator facade."""

from datetime import datetime
from typing import Any, Dict, Optional

from backend.app.services.rapido.city_config import rapido_city_config
from backend.app.services.rapido.dynamic_engine import (
    DemandSupplySnapshot,
    rapido_dynamic_engine,
    rapido_price_validator,
)


class RapidoFareEstimator:
    """Computes explainable Rapido fare metadata and demand adjustments."""

    def build_demand_metadata(
        self,
        city: str,
        vehicle_category: str,
        local_dt: datetime,
        distance_km: float,
        osrm_duration_min: float,
        pricing_duration_min: float,
        surge_multiplier: float,
        base_subtotal: float,
    ) -> Dict[str, Any]:
        snap: DemandSupplySnapshot = rapido_dynamic_engine.snapshot(
            local_dt=local_dt,
            vehicle_category=vehicle_category,
            distance_km=distance_km,
            osrm_duration_min=osrm_duration_min,
            pricing_duration_min=pricing_duration_min,
        )
        demand_adjustment = round(max(0.0, base_subtotal * max(0.0, surge_multiplier - 1.0)), 2)
        return {
            "demand_index": snap.demand_index,
            "supply_index": snap.supply_index,
            "demand_supply_ratio": snap.demand_supply_ratio,
            "traffic_congestion": snap.traffic_congestion,
            "demand_adjustment": demand_adjustment,
            "data_freshness": snap.data_freshness,
            "city_supported": rapido_city_config.is_category_supported(city, vehicle_category),
        }


class RapidoProviderService:
    """Single authoritative service coordinating Rapido config, pricing, and validation."""

    def __init__(self, estimator: Optional[RapidoFareEstimator] = None) -> None:
        self.estimator = estimator or RapidoFareEstimator()

    def is_available(self, city: str, vehicle_category: str) -> bool:
        return rapido_city_config.is_category_supported(city, vehicle_category)

    def validate_quote(
        self,
        city: str,
        category: str,
        fare_low: float,
        fare_high: float,
        fare_current: float,
        surge_multiplier: float,
        min_fare: float,
    ):
        return rapido_price_validator.validate(
            city=city,
            category=category,
            fare_low=fare_low,
            fare_high=fare_high,
            fare_current=fare_current,
            surge_multiplier=surge_multiplier,
            min_fare=min_fare,
        )


rapido_provider_service = RapidoProviderService()
