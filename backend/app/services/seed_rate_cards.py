import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from backend.app.models.db_models import CoverageRegion, RateCard, ServiceStatus, PricingObservation

logger = logging.getLogger(__name__)

# GeoJSON Bounding Polygons for Seed Cities
# Format: GeoJSON Polygon [[[lng, lat], [lng, lat], ...]]
REGIONS_DATA = [
    {
        "region_id": "bengaluru",
        "name": "Bengaluru",
        "state": "Karnataka",
        "country": "IN",
        "legal_surge_cap": 2.0,  # Motor Vehicle Aggregator Guidelines 2025: max 2.0x
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 30.0,
            "free_km": 2.0,
            "per_km": 15.0,
            "night_multiplier": 1.25,
            "currency": "INR",
            "currency_symbol": "₹"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [77.30, 12.75], [77.85, 12.75], [77.85, 13.25], [77.30, 13.25], [77.30, 12.75]
            ]]
        },
        "services": [
            {"name": "Namma Yatri", "status": "active"},
            {"name": "Uber", "status": "active"},
            {"name": "Ola", "status": "active"},
            {"name": "Rapido", "status": "active"},
            {"name": "inDrive", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    },
    {
        "region_id": "kochi",
        "name": "Kochi",
        "state": "Kerala",
        "country": "IN",
        "legal_surge_cap": 2.0,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 30.0,
            "free_km": 1.5,
            "per_km": 15.0,
            "night_multiplier": 1.25,
            "currency": "INR",
            "currency_symbol": "₹"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [75.90, 9.65], [76.65, 9.65], [76.65, 10.30], [75.90, 10.30], [75.90, 9.65]
            ]]
        },
        "services": [
            {"name": "Kerala Savari", "status": "active"},
            {"name": "Namma Yatri", "status": "active"},
            {"name": "Uber", "status": "active"},
            {"name": "Ola", "status": "active"},
            {"name": "Rapido", "status": "active"},
            {"name": "inDrive", "status": "active"}
        ]
    },
    {
        "region_id": "mumbai",
        "name": "Mumbai",
        "state": "Maharashtra",
        "country": "IN",
        "legal_surge_cap": 1.5,  # Maharashtra Draft Aggregator Rules (Khatua Committee): 1.5x cap
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 23.0,
            "free_km": 1.5,
            "per_km": 15.33,
            "night_multiplier": 1.25,
            "currency": "INR",
            "currency_symbol": "₹"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [72.75, 18.88], [73.05, 18.88], [73.05, 19.32], [72.75, 19.32], [72.75, 18.88]
            ]]
        },
        "services": [
            {"name": "Uber", "status": "active"},
            {"name": "Ola", "status": "active"},
            {"name": "Rapido", "status": "active"},
            {"name": "inDrive", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    },
    {
        "region_id": "delhi",
        "name": "Delhi",
        "state": "Delhi NCR",
        "country": "IN",
        "legal_surge_cap": 2.0,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 30.0,
            "free_km": 1.5,
            "per_km": 11.0,
            "night_multiplier": 1.25,
            "currency": "INR",
            "currency_symbol": "₹"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [76.85, 28.40], [77.40, 28.40], [77.40, 28.88], [76.85, 28.88], [76.85, 28.40]
            ]]
        },
        "services": [
            {"name": "Uber", "status": "active"},
            {"name": "Ola", "status": "active"},
            {"name": "Rapido", "status": "active"},
            {"name": "inDrive", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    },
    {
        "region_id": "goa",
        "name": "Goa",
        "state": "Goa",
        "country": "IN",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": False,  # App aggregator license restricted; GoaMiles is monopoly
        "intercity_enabled": False,
        "metered_auto_fare": {},
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [73.65, 14.90], [74.30, 14.90], [74.30, 15.80], [73.65, 15.80], [73.65, 14.90]
            ]]
        },
        "services": [
            {"name": "GoaMiles", "status": "active"},
            {"name": "Uber", "status": "suspended", "reason": "Suspended by State Transport Department"},
            {"name": "Ola", "status": "suspended", "reason": "Suspended by State Transport Department"}
        ]
    },
    {
        "region_id": "london",
        "name": "London",
        "state": "Greater London",
        "country": "GB",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 3.80,
            "free_km": 1.0,
            "per_km": 1.80,
            "night_multiplier": 1.25,
            "currency": "GBP",
            "currency_symbol": "£"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [-0.45, 51.30], [0.15, 51.30], [0.15, 51.70], [-0.45, 51.70], [-0.45, 51.30]
            ]]
        },
        "services": [
            {"name": "Uber", "status": "active"},
            {"name": "Bolt", "status": "active"},
            {"name": "FreeNow", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    },
    {
        "region_id": "new_york",
        "name": "New York",
        "state": "New York",
        "country": "US",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 3.00,
            "free_km": 0.32,
            "per_km": 2.17,
            "night_multiplier": 1.15,
            "currency": "USD",
            "currency_symbol": "$"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [-74.25, 40.50], [-73.70, 40.50], [-73.70, 40.92], [-74.25, 40.92], [-74.25, 40.50]
            ]]
        },
        "services": [
            {"name": "Uber", "status": "active"},
            {"name": "Lyft", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    },
    {
        "region_id": "san_francisco",
        "name": "San Francisco",
        "state": "California",
        "country": "US",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 4.15,
            "free_km": 0.32,
            "per_km": 2.05,
            "night_multiplier": 1.15,
            "currency": "USD",
            "currency_symbol": "$"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [-122.52, 37.70], [-122.35, 37.70], [-122.35, 37.82], [-122.52, 37.82], [-122.52, 37.70]
            ]]
        },
        "services": [
            {"name": "Uber", "status": "active"},
            {"name": "Lyft", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    },
    {
        "region_id": "singapore",
        "name": "Singapore",
        "state": "Singapore",
        "country": "SG",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": False,
        "metered_auto_fare": {
            "base_fare": 4.60,
            "free_km": 1.0,
            "per_km": 0.675,
            "night_multiplier": 1.25,
            "currency": "SGD",
            "currency_symbol": "S$"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [103.60, 1.20], [104.05, 1.20], [104.05, 1.48], [103.60, 1.48], [103.60, 1.20]
            ]]
        },
        "services": [
            {"name": "Grab", "status": "active"},
            {"name": "Gojek", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    },
    {
        "region_id": "dubai",
        "name": "Dubai",
        "state": "Dubai",
        "country": "AE",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 5.0,
            "free_km": 0.0,
            "per_km": 2.19,
            "night_multiplier": 1.15,
            "currency": "AED",
            "currency_symbol": "AED "
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [55.05, 24.95], [55.55, 24.95], [55.55, 25.35], [55.05, 25.35], [55.05, 24.95]
            ]]
        },
        "services": [
            {"name": "Careem", "status": "active"},
            {"name": "Uber", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    },
    {
        "region_id": "thiruvananthapuram",
        "name": "Thiruvananthapuram",
        "state": "Kerala",
        "country": "IN",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 30.0,
            "free_km": 1.5,
            "per_km": 15.0,
            "night_multiplier": 1.25,
            "currency": "INR",
            "currency_symbol": "₹"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [76.80, 8.35], [77.15, 8.35], [77.15, 8.65], [76.80, 8.65], [76.80, 8.35]
            ]]
        },
        "services": [
            {"name": "Kerala Savari", "status": "active"},
            {"name": "Uber", "status": "active"},
            {"name": "Ola", "status": "active"},
            {"name": "Rapido", "status": "active"},
            {"name": "inDrive", "status": "active"}
        ]
    },
    {
        "region_id": "kozhikode",
        "name": "Kozhikode",
        "state": "Kerala",
        "country": "IN",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 30.0,
            "free_km": 1.5,
            "per_km": 15.0,
            "night_multiplier": 1.25,
            "currency": "INR",
            "currency_symbol": "₹"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [75.65, 11.10], [75.95, 11.10], [75.95, 11.40], [75.65, 11.40], [75.65, 11.10]
            ]]
        },
        "services": [
            {"name": "Kerala Savari", "status": "active"},
            {"name": "Uber", "status": "active"},
            {"name": "Ola", "status": "active"},
            {"name": "Rapido", "status": "active"},
            {"name": "inDrive", "status": "active"}
        ]
    },
    {
        "region_id": "chennai",
        "name": "Chennai",
        "state": "Tamil Nadu",
        "country": "IN",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 25.0,
            "free_km": 1.8,
            "per_km": 12.0,
            "night_multiplier": 1.50,
            "currency": "INR",
            "currency_symbol": "₹"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [80.05, 12.85], [80.35, 12.85], [80.35, 13.25], [80.05, 13.25], [80.05, 12.85]
            ]]
        },
        "services": [
            {"name": "Namma Yatri", "status": "active"},
            {"name": "Uber", "status": "active"},
            {"name": "Ola", "status": "active"},
            {"name": "Rapido", "status": "active"},
            {"name": "inDrive", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    },
    {
        "region_id": "hyderabad",
        "name": "Hyderabad",
        "state": "Telangana",
        "country": "IN",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 20.0,
            "free_km": 1.5,
            "per_km": 12.0,
            "night_multiplier": 1.50,
            "currency": "INR",
            "currency_symbol": "₹"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [78.20, 17.20], [78.65, 17.20], [78.65, 17.60], [78.20, 17.60], [78.20, 17.20]
            ]]
        },
        "services": [
            {"name": "Uber", "status": "active"},
            {"name": "Ola", "status": "active"},
            {"name": "Rapido", "status": "active"},
            {"name": "inDrive", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    },
    {
        "region_id": "pune",
        "name": "Pune",
        "state": "Maharashtra",
        "country": "IN",
        "legal_surge_cap": 1.5,
        "auto_rickshaw_metered_available": True,
        "intercity_enabled": True,
        "metered_auto_fare": {
            "base_fare": 25.0,
            "free_km": 1.5,
            "per_km": 15.0,
            "night_multiplier": 1.25,
            "currency": "INR",
            "currency_symbol": "₹"
        },
        "geofence": {
            "type": "Polygon",
            "coordinates": [[
                [73.70, 18.40], [74.02, 18.40], [74.02, 18.66], [73.70, 18.66], [73.70, 18.40]
            ]]
        },
        "services": [
            {"name": "Uber", "status": "active"},
            {"name": "Ola", "status": "active"},
            {"name": "Rapido", "status": "active"},
            {"name": "LocalTaxi", "status": "active"}
        ]
    }
]

# Initial Seed Rate Cards
# Note: Seed data is marked `is_verified: False` (unverified) unless confirmed by an official government gazette.
RATE_CARDS_DATA = [
    # --- Bengaluru ---
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Namma Yatri", "ride_type": "Namma Yatri Auto", "vehicle_category": "Auto",
        "base_fare": 30.0, "per_km": 15.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 30.0, "free_km": 2.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://transport.karnataka.gov.in/auto_tariff_guidelines",
        "last_verified_date": "2026-02-15", "is_verified": True
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Namma Yatri", "ride_type": "Namma Yatri Cab", "vehicle_category": "Cab",
        "base_fare": 50.0, "per_km": 14.0, "per_min": 0.5, "booking_fee": 0.0, "min_fare": 50.0, "free_km": 2.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://nammayatri.in/open-tariffs",
        "last_verified_date": "2026-02-15", "is_verified": True
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Uber", "ride_type": "Uber Go", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 12.5, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 65.0, "free_km": 1.5,
        "long_distance_threshold": 15.0, "long_distance_rate": 16.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/ride/",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Uber", "ride_type": "Uber Premier", "vehicle_category": "Sedan",
        "base_fare": 65.0, "per_km": 16.5, "per_min": 1.5, "booking_fee": 10.0, "min_fare": 90.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/ride/",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Uber", "ride_type": "Uber Auto", "vehicle_category": "Auto",
        "base_fare": 28.0, "per_km": 13.0, "per_min": 0.3, "booking_fee": 2.0, "min_fare": 30.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.uber.com/in/en/ride/",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Bike", "vehicle_category": "Bike",
        "base_fare": 15.0, "per_km": 5.5, "per_min": 0.0, "booking_fee": 2.0, "min_fare": 25.0, "free_km": 2.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-01-15", "is_verified": False
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Auto", "vehicle_category": "Auto",
        "base_fare": 28.0, "per_km": 13.0, "per_min": 0.3, "booking_fee": 2.0, "min_fare": 30.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-01-15", "is_verified": False
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Ola", "ride_type": "Ola Mini", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 12.8, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 65.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-01-12", "is_verified": False
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Cab", "vehicle_category": "Cab",
        "base_fare": 42.0, "per_km": 12.0, "per_min": 0.8, "booking_fee": 5.0, "min_fare": 60.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike/cabs",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Cab Sedan", "vehicle_category": "Cab",
        "base_fare": 58.0, "per_km": 15.0, "per_min": 1.2, "booking_fee": 8.0, "min_fare": 85.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike/cabs",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "inDrive", "ride_type": "inDrive Cab", "vehicle_category": "Cab",
        "base_fare": 38.0, "per_km": 11.5, "per_min": 0.5, "booking_fee": 0.0, "min_fare": 55.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://indrive.com",
        "last_verified_date": "2026-01-25", "is_verified": False
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Uber", "ride_type": "Uber XL", "vehicle_category": "Cab",
        "base_fare": 85.0, "per_km": 21.0, "per_min": 2.2, "booking_fee": 12.0, "min_fare": 125.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/ride/",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Bengaluru", "state": "Karnataka", "country": "IN",
        "service": "Ola", "ride_type": "Ola Prime Sedan", "vehicle_category": "Cab",
        "base_fare": 62.0, "per_km": 17.0, "per_min": 1.8, "booking_fee": 10.0, "min_fare": 90.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-01-12", "is_verified": False
    },

    # --- Kochi ---
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Kerala Savari", "ride_type": "Kerala Savari Auto", "vehicle_category": "Auto",
        "base_fare": 30.0, "per_km": 15.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 30.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://mvd.kerala.gov.in/en/fare-revision",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Kerala Savari", "ride_type": "Kerala Savari Cab", "vehicle_category": "Cab",
        "base_fare": 75.0, "per_km": 13.5, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 75.0, "free_km": 3.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://mvd.kerala.gov.in/en/fare-revision",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Uber", "ride_type": "Uber Go", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 12.5, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 65.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/cities/kochi/",
        "last_verified_date": "2026-01-20", "is_verified": False
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Auto", "vehicle_category": "Auto",
        "base_fare": 35.0, "per_km": 23.5, "per_min": 1.2, "booking_fee": 10.0, "min_fare": 40.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": True
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Auto Priority", "vehicle_category": "Auto Priority",
        "base_fare": 45.0, "per_km": 26.5, "per_min": 1.4, "booking_fee": 15.0, "min_fare": 55.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": True
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Cab Economy", "vehicle_category": "Cab Economy",
        "base_fare": 50.0, "per_km": 21.5, "per_min": 1.2, "booking_fee": 12.0, "min_fare": 70.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike/cabs",
        "last_verified_date": "2026-04-01", "is_verified": True
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Cab Premium", "vehicle_category": "Cab Premium",
        "base_fare": 58.0, "per_km": 22.0, "per_min": 1.3, "booking_fee": 14.0, "min_fare": 85.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike/cabs",
        "last_verified_date": "2026-04-01", "is_verified": True
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Cab XL", "vehicle_category": "Cab XL",
        "base_fare": 85.0, "per_km": 30.0, "per_min": 1.8, "booking_fee": 20.0, "min_fare": 120.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike/cabs",
        "last_verified_date": "2026-04-01", "is_verified": True
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "inDrive", "ride_type": "inDrive Cab", "vehicle_category": "Cab",
        "base_fare": 40.0, "per_km": 11.5, "per_min": 0.5, "booking_fee": 0.0, "min_fare": 55.0, "free_km": 2.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://indrive.com",
        "last_verified_date": "2026-01-25", "is_verified": False
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Bike", "vehicle_category": "Bike",
        "base_fare": 20.0, "per_km": 10.0, "per_min": 0.5, "booking_fee": 5.0, "min_fare": 25.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": True
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Namma Yatri", "ride_type": "Namma Yatri Auto", "vehicle_category": "Auto",
        "base_fare": 30.0, "per_km": 15.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 30.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://nammayatri.in",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Kochi", "state": "Kerala", "country": "IN",
        "service": "Ola", "ride_type": "Ola Mini", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 12.8, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 65.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-01-12", "is_verified": False
    },

    # --- Mumbai ---
    {
        "city": "Mumbai", "state": "Maharashtra", "country": "IN",
        "service": "LocalTaxi", "ride_type": "Mumbai Kaali Peeli", "vehicle_category": "Cab",
        "base_fare": 28.0, "per_km": 18.66, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 28.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://transport.maharashtra.gov.in/taxi-tariffs",
        "last_verified_date": "2026-01-05", "is_verified": True
    },
    {
        "city": "Mumbai", "state": "Maharashtra", "country": "IN",
        "service": "LocalTaxi", "ride_type": "Mumbai Metered Auto", "vehicle_category": "Auto",
        "base_fare": 23.0, "per_km": 15.33, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 23.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://transport.maharashtra.gov.in/auto-tariffs",
        "last_verified_date": "2026-01-05", "is_verified": True
    },
    {
        "city": "Mumbai", "state": "Maharashtra", "country": "IN",
        "service": "Uber", "ride_type": "Uber Go", "vehicle_category": "Cab",
        "base_fare": 48.0, "per_km": 13.5, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 68.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/cities/mumbai/",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Mumbai", "state": "Maharashtra", "country": "IN",
        "service": "Ola", "ride_type": "Ola Mini", "vehicle_category": "Cab",
        "base_fare": 48.0, "per_km": 13.8, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 68.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Mumbai", "state": "Maharashtra", "country": "IN",
        "service": "Ola", "ride_type": "Ola Prime Sedan", "vehicle_category": "Cab",
        "base_fare": 68.0, "per_km": 17.5, "per_min": 2.0, "booking_fee": 10.0, "min_fare": 95.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Mumbai", "state": "Maharashtra", "country": "IN",
        "service": "Uber", "ride_type": "Uber Premier", "vehicle_category": "Cab",
        "base_fare": 72.0, "per_km": 18.0, "per_min": 2.0, "booking_fee": 10.0, "min_fare": 100.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/cities/mumbai/",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Mumbai", "state": "Maharashtra", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Cab", "vehicle_category": "Cab",
        "base_fare": 48.0, "per_km": 14.0, "per_min": 1.4, "booking_fee": 5.0, "min_fare": 68.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike/cabs",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Mumbai", "state": "Maharashtra", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Auto", "vehicle_category": "Auto",
        "base_fare": 23.0, "per_km": 15.0, "per_min": 0.0, "booking_fee": 2.0, "min_fare": 25.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-01-15", "is_verified": False
    },
    {
        "city": "Mumbai", "state": "Maharashtra", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Bike", "vehicle_category": "Bike",
        "base_fare": 15.0, "per_km": 5.5, "per_min": 0.0, "booking_fee": 2.0, "min_fare": 25.0, "free_km": 2.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-01-15", "is_verified": False
    },
    {
        "city": "Mumbai", "state": "Maharashtra", "country": "IN",
        "service": "inDrive", "ride_type": "inDrive Cab", "vehicle_category": "Cab",
        "base_fare": 44.0, "per_km": 13.0, "per_min": 1.0, "booking_fee": 0.0, "min_fare": 65.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://indrive.com",
        "last_verified_date": "2026-01-25", "is_verified": False
    },

    # --- Delhi ---
    {
        "city": "Delhi", "state": "Delhi NCR", "country": "IN",
        "service": "LocalTaxi", "ride_type": "Delhi Metered Auto", "vehicle_category": "Auto",
        "base_fare": 30.0, "per_km": 11.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 30.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://transport.delhi.gov.in/auto_tariff_revision_gazette",
        "last_verified_date": "2026-01-10", "is_verified": True
    },
    {
        "city": "Delhi", "state": "Delhi NCR", "country": "IN",
        "service": "Uber", "ride_type": "Uber Go", "vehicle_category": "Cab",
        "base_fare": 48.0, "per_km": 13.0, "per_min": 1.4, "booking_fee": 8.0, "min_fare": 65.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/cities/delhi/",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Delhi", "state": "Delhi NCR", "country": "IN",
        "service": "Uber", "ride_type": "Uber Premier", "vehicle_category": "Cab",
        "base_fare": 65.0, "per_km": 16.5, "per_min": 1.8, "booking_fee": 10.0, "min_fare": 90.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/cities/delhi/",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Delhi", "state": "Delhi NCR", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Cab", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 12.5, "per_min": 1.2, "booking_fee": 5.0, "min_fare": 60.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike/cabs",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Delhi", "state": "Delhi NCR", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Auto", "vehicle_category": "Auto",
        "base_fare": 25.0, "per_km": 11.0, "per_min": 0.0, "booking_fee": 2.0, "min_fare": 30.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-01-15", "is_verified": False
    },
    {
        "city": "Delhi", "state": "Delhi NCR", "country": "IN",
        "service": "inDrive", "ride_type": "inDrive Cab", "vehicle_category": "Cab",
        "base_fare": 40.0, "per_km": 12.0, "per_min": 1.0, "booking_fee": 0.0, "min_fare": 58.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://indrive.com",
        "last_verified_date": "2026-01-25", "is_verified": False
    },
    {
        "city": "Delhi", "state": "Delhi NCR", "country": "IN",
        "service": "Ola", "ride_type": "Ola Mini", "vehicle_category": "Cab",
        "base_fare": 48.0, "per_km": 13.0, "per_min": 1.5, "booking_fee": 8.0, "min_fare": 65.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Delhi", "state": "Delhi NCR", "country": "IN",
        "service": "Ola", "ride_type": "Ola Prime Sedan", "vehicle_category": "Cab",
        "base_fare": 62.0, "per_km": 16.0, "per_min": 1.8, "booking_fee": 10.0, "min_fare": 85.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-01-10", "is_verified": False
    },
    {
        "city": "Delhi", "state": "Delhi NCR", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Bike", "vehicle_category": "Bike",
        "base_fare": 15.0, "per_km": 5.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 20.0, "free_km": 2.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-01-10", "is_verified": False
    },

    # --- Goa ---
    {
        "city": "Goa", "state": "Goa", "country": "IN",
        "service": "GoaMiles", "ride_type": "GoaMiles Hatchback", "vehicle_category": "Cab",
        "base_fare": 100.0, "per_km": 22.0, "per_min": 1.0, "booking_fee": 25.0, "min_fare": 150.0, "free_km": 3.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.goamiles.com/rates",
        "last_verified_date": "2026-01-20", "is_verified": True
    },

    # --- London ---
    {
        "city": "London", "state": "Greater London", "country": "GB",
        "service": "Uber", "ride_type": "UberX", "vehicle_category": "Cab",
        "base_fare": 2.50, "per_km": 0.95, "per_min": 0.18, "booking_fee": 1.50, "min_fare": 5.00, "free_km": 0.0,
        "night_multiplier": 1.20, "currency": "GBP", "currency_symbol": "£", "tax_pct": 0.0,
        "source_url": "https://www.uber.com/gb/en/cities/london/",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "London", "state": "Greater London", "country": "GB",
        "service": "Uber", "ride_type": "Uber Comfort", "vehicle_category": "Cab Premium",
        "base_fare": 3.50, "per_km": 1.25, "per_min": 0.24, "booking_fee": 1.75, "min_fare": 7.50, "free_km": 0.0,
        "night_multiplier": 1.20, "currency": "GBP", "currency_symbol": "£", "tax_pct": 0.0,
        "source_url": "https://www.uber.com/gb/en/cities/london/",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "London", "state": "Greater London", "country": "GB",
        "service": "Bolt", "ride_type": "Bolt Standard", "vehicle_category": "Cab",
        "base_fare": 2.30, "per_km": 0.90, "per_min": 0.17, "booking_fee": 1.20, "min_fare": 4.80, "free_km": 0.0,
        "night_multiplier": 1.20, "currency": "GBP", "currency_symbol": "£", "tax_pct": 0.0,
        "source_url": "https://bolt.eu/en-gb/cities/london/",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "London", "state": "Greater London", "country": "GB",
        "service": "FreeNow", "ride_type": "FreeNow Ride", "vehicle_category": "Cab",
        "base_fare": 2.60, "per_km": 1.00, "per_min": 0.19, "booking_fee": 1.50, "min_fare": 5.20, "free_km": 0.0,
        "night_multiplier": 1.20, "currency": "GBP", "currency_symbol": "£", "tax_pct": 0.0,
        "source_url": "https://www.free-now.com/uk/",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "London", "state": "Greater London", "country": "GB",
        "service": "LocalTaxi", "ride_type": "London Black Cab (TfL)", "vehicle_category": "Cab",
        "base_fare": 4.40, "per_km": 2.57, "per_min": 0.25, "booking_fee": 0.0, "min_fare": 4.40, "free_km": 0.4,
        "night_multiplier": 1.25, "currency": "GBP", "currency_symbol": "£", "tax_pct": 0.0,
        "source_url": "https://tfl.gov.uk/modes/taxis-and-minicabs/taxi-fares",
        "last_verified_date": "2026-04-25", "is_verified": True
    },

    # --- New York ---
    {
        "city": "New York", "state": "New York", "country": "US",
        "service": "Uber", "ride_type": "UberX", "vehicle_category": "Cab",
        "base_fare": 2.75, "per_km": 1.35, "per_min": 0.75, "booking_fee": 4.25, "min_fare": 10.50, "free_km": 0.0,
        "night_multiplier": 1.15, "currency": "USD", "currency_symbol": "$", "tax_pct": 0.08875,
        "source_url": "https://www.uber.com/us/en/cities/new-york/",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "New York", "state": "New York", "country": "US",
        "service": "Uber", "ride_type": "Uber Comfort", "vehicle_category": "Cab Premium",
        "base_fare": 4.00, "per_km": 1.65, "per_min": 0.90, "booking_fee": 4.25, "min_fare": 14.00, "free_km": 0.0,
        "night_multiplier": 1.15, "currency": "USD", "currency_symbol": "$", "tax_pct": 0.08875,
        "source_url": "https://www.uber.com/us/en/cities/new-york/",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "New York", "state": "New York", "country": "US",
        "service": "Lyft", "ride_type": "Lyft Standard", "vehicle_category": "Cab",
        "base_fare": 2.70, "per_km": 1.32, "per_min": 0.74, "booking_fee": 4.25, "min_fare": 10.25, "free_km": 0.0,
        "night_multiplier": 1.15, "currency": "USD", "currency_symbol": "$", "tax_pct": 0.08875,
        "source_url": "https://www.lyft.com/rider/cities/new-york-ny",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "New York", "state": "New York", "country": "US",
        "service": "LocalTaxi", "ride_type": "NYC Yellow Cab (TLC)", "vehicle_category": "Cab",
        "base_fare": 3.00, "per_km": 2.17, "per_min": 0.30, "booking_fee": 4.00, "min_fare": 7.00, "free_km": 0.32,
        "night_multiplier": 1.15, "currency": "USD", "currency_symbol": "$", "tax_pct": 0.0,
        "source_url": "https://www.nyc.gov/site/tlc/passengers/taxi-fare.page",
        "last_verified_date": "2026-04-01", "is_verified": True
    },

    # --- San Francisco ---
    {
        "city": "San Francisco", "state": "California", "country": "US",
        "service": "Uber", "ride_type": "UberX", "vehicle_category": "Cab",
        "base_fare": 2.50, "per_km": 1.25, "per_min": 0.45, "booking_fee": 3.50, "min_fare": 9.50, "free_km": 0.0,
        "night_multiplier": 1.15, "currency": "USD", "currency_symbol": "$", "tax_pct": 0.08625,
        "source_url": "https://www.uber.com/us/en/cities/san-francisco/",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "San Francisco", "state": "California", "country": "US",
        "service": "Lyft", "ride_type": "Lyft Standard", "vehicle_category": "Cab",
        "base_fare": 2.45, "per_km": 1.22, "per_min": 0.45, "booking_fee": 3.50, "min_fare": 9.25, "free_km": 0.0,
        "night_multiplier": 1.15, "currency": "USD", "currency_symbol": "$", "tax_pct": 0.08625,
        "source_url": "https://www.lyft.com/rider/cities/san-francisco-ca",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "San Francisco", "state": "California", "country": "US",
        "service": "LocalTaxi", "ride_type": "SF Yellow Cab (SFMTA)", "vehicle_category": "Cab",
        "base_fare": 4.15, "per_km": 2.05, "per_min": 0.30, "booking_fee": 0.0, "min_fare": 4.15, "free_km": 0.32,
        "night_multiplier": 1.15, "currency": "USD", "currency_symbol": "$", "tax_pct": 0.0,
        "source_url": "https://www.sfmta.com/getting-around/taxi/taxi-rates",
        "last_verified_date": "2026-04-01", "is_verified": True
    },

    # --- Singapore ---
    {
        "city": "Singapore", "state": "Singapore", "country": "SG",
        "service": "Grab", "ride_type": "GrabCar", "vehicle_category": "Cab",
        "base_fare": 3.80, "per_km": 0.65, "per_min": 0.20, "booking_fee": 0.80, "min_fare": 6.50, "free_km": 0.0,
        "night_multiplier": 1.25, "currency": "SGD", "currency_symbol": "S$", "tax_pct": 0.09,
        "source_url": "https://www.grab.com/sg/transport/grabcar/",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Singapore", "state": "Singapore", "country": "SG",
        "service": "Gojek", "ride_type": "GoCar", "vehicle_category": "Cab",
        "base_fare": 3.60, "per_km": 0.65, "per_min": 0.18, "booking_fee": 0.70, "min_fare": 6.00, "free_km": 0.0,
        "night_multiplier": 1.25, "currency": "SGD", "currency_symbol": "S$", "tax_pct": 0.09,
        "source_url": "https://www.gojek.com/sg",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Singapore", "state": "Singapore", "country": "SG",
        "service": "LocalTaxi", "ride_type": "Singapore Metered Taxi", "vehicle_category": "Cab",
        "base_fare": 4.60, "per_km": 0.675, "per_min": 0.18, "booking_fee": 0.0, "min_fare": 4.60, "free_km": 1.0,
        "night_multiplier": 1.25, "currency": "SGD", "currency_symbol": "S$", "tax_pct": 0.0,
        "source_url": "https://www.lta.gov.sg/content/ltagov/en/getting_around/taxis_private_hire_cars.html",
        "last_verified_date": "2026-04-01", "is_verified": True
    },

    # --- Dubai ---
    {
        "city": "Dubai", "state": "Dubai", "country": "AE",
        "service": "Careem", "ride_type": "Hala Taxi", "vehicle_category": "Cab",
        "base_fare": 5.00, "per_km": 2.45, "per_min": 0.35, "booking_fee": 4.00, "min_fare": 13.00, "free_km": 0.0,
        "night_multiplier": 1.15, "currency": "AED", "currency_symbol": "AED ", "tax_pct": 0.0,
        "source_url": "https://www.careem.com/en-ae/hala-taxi/",
        "last_verified_date": "2026-04-01", "is_verified": True
    },
    {
        "city": "Dubai", "state": "Dubai", "country": "AE",
        "service": "Careem", "ride_type": "Careem Comfort", "vehicle_category": "Cab Premium",
        "base_fare": 8.00, "per_km": 2.55, "per_min": 0.45, "booking_fee": 3.50, "min_fare": 15.00, "free_km": 0.0,
        "night_multiplier": 1.20, "currency": "AED", "currency_symbol": "AED ", "tax_pct": 0.05,
        "source_url": "https://www.careem.com/en-ae/",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Dubai", "state": "Dubai", "country": "AE",
        "service": "Uber", "ride_type": "UberX", "vehicle_category": "Cab",
        "base_fare": 7.50, "per_km": 2.15, "per_min": 0.40, "booking_fee": 3.00, "min_fare": 14.00, "free_km": 0.0,
        "night_multiplier": 1.20, "currency": "AED", "currency_symbol": "AED ", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/ae/en/cities/dubai/",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Dubai", "state": "Dubai", "country": "AE",
        "service": "LocalTaxi", "ride_type": "Dubai RTA Taxi", "vehicle_category": "Cab",
        "base_fare": 5.00, "per_km": 2.19, "per_min": 0.25, "booking_fee": 0.0, "min_fare": 12.00, "free_km": 0.0,
        "night_multiplier": 1.15, "currency": "AED", "currency_symbol": "AED ", "tax_pct": 0.0,
        "source_url": "https://www.rta.ae/wps/portal/rta/ae/public-transport/taxi",
        "last_verified_date": "2026-04-01", "is_verified": True
    },

    # --- Thiruvananthapuram ---
    {
        "city": "Thiruvananthapuram", "state": "Kerala", "country": "IN",
        "service": "Kerala Savari", "ride_type": "Kerala Savari Auto", "vehicle_category": "Auto",
        "base_fare": 30.0, "per_km": 15.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 30.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://mvd.kerala.gov.in/en/fare-revision",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Thiruvananthapuram", "state": "Kerala", "country": "IN",
        "service": "Kerala Savari", "ride_type": "Kerala Savari Cab", "vehicle_category": "Cab",
        "base_fare": 75.0, "per_km": 13.5, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 75.0, "free_km": 3.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://mvd.kerala.gov.in/en/fare-revision",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Thiruvananthapuram", "state": "Kerala", "country": "IN",
        "service": "Uber", "ride_type": "Uber Go", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 12.5, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 65.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/cities/thiruvananthapuram/",
        "last_verified_date": "2026-02-01", "is_verified": False
    },
    {
        "city": "Thiruvananthapuram", "state": "Kerala", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Bike", "vehicle_category": "Bike",
        "base_fare": 18.0, "per_km": 8.0, "per_min": 0.4, "booking_fee": 4.0, "min_fare": 25.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Thiruvananthapuram", "state": "Kerala", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Auto", "vehicle_category": "Auto",
        "base_fare": 32.0, "per_km": 18.0, "per_min": 0.8, "booking_fee": 6.0, "min_fare": 35.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Thiruvananthapuram", "state": "Kerala", "country": "IN",
        "service": "Ola", "ride_type": "Ola Mini", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 12.8, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 65.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-02-01", "is_verified": False
    },

    # --- Kozhikode ---
    {
        "city": "Kozhikode", "state": "Kerala", "country": "IN",
        "service": "Kerala Savari", "ride_type": "Kerala Savari Auto", "vehicle_category": "Auto",
        "base_fare": 30.0, "per_km": 15.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 30.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://mvd.kerala.gov.in/en/fare-revision",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Kozhikode", "state": "Kerala", "country": "IN",
        "service": "Kerala Savari", "ride_type": "Kerala Savari Cab", "vehicle_category": "Cab",
        "base_fare": 75.0, "per_km": 13.5, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 75.0, "free_km": 3.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://mvd.kerala.gov.in/en/fare-revision",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Kozhikode", "state": "Kerala", "country": "IN",
        "service": "Uber", "ride_type": "Uber Go", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 12.2, "per_min": 0.9, "booking_fee": 6.0, "min_fare": 60.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/",
        "last_verified_date": "2026-02-01", "is_verified": False
    },
    {
        "city": "Kozhikode", "state": "Kerala", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Bike", "vehicle_category": "Bike",
        "base_fare": 18.0, "per_km": 7.5, "per_min": 0.4, "booking_fee": 4.0, "min_fare": 25.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Kozhikode", "state": "Kerala", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Auto", "vehicle_category": "Auto",
        "base_fare": 30.0, "per_km": 16.5, "per_min": 0.6, "booking_fee": 5.0, "min_fare": 35.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": False
    },

    # --- Chennai ---
    {
        "city": "Chennai", "state": "Tamil Nadu", "country": "IN",
        "service": "Namma Yatri", "ride_type": "Namma Yatri Auto", "vehicle_category": "Auto",
        "base_fare": 30.0, "per_km": 15.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 30.0, "free_km": 1.8,
        "night_multiplier": 1.50, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://nammayatri.in",
        "last_verified_date": "2026-02-01", "is_verified": True
    },
    {
        "city": "Chennai", "state": "Tamil Nadu", "country": "IN",
        "service": "Uber", "ride_type": "Uber Go", "vehicle_category": "Cab",
        "base_fare": 50.0, "per_km": 13.0, "per_min": 1.2, "booking_fee": 8.0, "min_fare": 75.0, "free_km": 2.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/cities/chennai/",
        "last_verified_date": "2026-02-01", "is_verified": False
    },
    {
        "city": "Chennai", "state": "Tamil Nadu", "country": "IN",
        "service": "Ola", "ride_type": "Ola Mini", "vehicle_category": "Cab",
        "base_fare": 50.0, "per_km": 13.5, "per_min": 1.2, "booking_fee": 8.0, "min_fare": 75.0, "free_km": 2.0,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-02-01", "is_verified": False
    },
    {
        "city": "Chennai", "state": "Tamil Nadu", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Bike", "vehicle_category": "Bike",
        "base_fare": 20.0, "per_km": 8.5, "per_min": 0.5, "booking_fee": 4.0, "min_fare": 25.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Chennai", "state": "Tamil Nadu", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Auto", "vehicle_category": "Auto",
        "base_fare": 35.0, "per_km": 17.5, "per_min": 0.8, "booking_fee": 6.0, "min_fare": 40.0, "free_km": 1.8,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Chennai", "state": "Tamil Nadu", "country": "IN",
        "service": "LocalTaxi", "ride_type": "Chennai Metered Auto", "vehicle_category": "Auto",
        "base_fare": 25.0, "per_km": 12.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 25.0, "free_km": 1.8,
        "night_multiplier": 1.50, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://tnsta.gov.in",
        "last_verified_date": "2026-02-01", "is_verified": True
    },

    # --- Hyderabad ---
    {
        "city": "Hyderabad", "state": "Telangana", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Bike", "vehicle_category": "Bike",
        "base_fare": 12.0, "per_km": 6.0, "per_min": 0.6, "booking_fee": 4.0, "min_fare": 25.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Hyderabad", "state": "Telangana", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Auto", "vehicle_category": "Auto",
        "base_fare": 22.0, "per_km": 13.0, "per_min": 1.0, "booking_fee": 8.0, "min_fare": 30.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Hyderabad", "state": "Telangana", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Cab", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 14.0, "per_min": 1.2, "booking_fee": 8.0, "min_fare": 60.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike/cabs",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Hyderabad", "state": "Telangana", "country": "IN",
        "service": "Uber", "ride_type": "Uber Go", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 12.5, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 65.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/cities/hyderabad/",
        "last_verified_date": "2026-02-01", "is_verified": False
    },
    {
        "city": "Hyderabad", "state": "Telangana", "country": "IN",
        "service": "Ola", "ride_type": "Ola Mini", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 12.8, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 65.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-02-01", "is_verified": False
    },
    {
        "city": "Hyderabad", "state": "Telangana", "country": "IN",
        "service": "LocalTaxi", "ride_type": "Hyderabad Metered Auto", "vehicle_category": "Auto",
        "base_fare": 20.0, "per_km": 12.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 20.0, "free_km": 1.5,
        "night_multiplier": 1.50, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://transport.telangana.gov.in",
        "last_verified_date": "2026-02-01", "is_verified": True
    },

    # --- Pune ---
    {
        "city": "Pune", "state": "Maharashtra", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Auto", "vehicle_category": "Auto",
        "base_fare": 25.0, "per_km": 15.0, "per_min": 1.0, "booking_fee": 8.0, "min_fare": 30.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://www.rapido.bike",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Pune", "state": "Maharashtra", "country": "IN",
        "service": "Rapido", "ride_type": "Rapido Cab", "vehicle_category": "Cab",
        "base_fare": 45.0, "per_km": 16.0, "per_min": 1.2, "booking_fee": 8.0, "min_fare": 60.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.rapido.bike/cabs",
        "last_verified_date": "2026-04-01", "is_verified": False
    },
    {
        "city": "Pune", "state": "Maharashtra", "country": "IN",
        "service": "Uber", "ride_type": "Uber Go", "vehicle_category": "Cab",
        "base_fare": 48.0, "per_km": 13.5, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 68.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.uber.com/in/en/cities/pune/",
        "last_verified_date": "2026-02-01", "is_verified": False
    },
    {
        "city": "Pune", "state": "Maharashtra", "country": "IN",
        "service": "Ola", "ride_type": "Ola Mini", "vehicle_category": "Cab",
        "base_fare": 48.0, "per_km": 13.8, "per_min": 1.0, "booking_fee": 6.0, "min_fare": 68.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.05,
        "source_url": "https://www.olacabs.com",
        "last_verified_date": "2026-02-01", "is_verified": False
    },
    {
        "city": "Pune", "state": "Maharashtra", "country": "IN",
        "service": "LocalTaxi", "ride_type": "Pune Metered Auto", "vehicle_category": "Auto",
        "base_fare": 25.0, "per_km": 15.0, "per_min": 0.0, "booking_fee": 0.0, "min_fare": 25.0, "free_km": 1.5,
        "night_multiplier": 1.25, "currency": "INR", "currency_symbol": "₹", "tax_pct": 0.0,
        "source_url": "https://transport.maharashtra.gov.in",
        "last_verified_date": "2026-02-01", "is_verified": True
    }
]


# Immutable Real-World Provider Quote Observations (Web vs Mobile App strictly separated)
OBSERVATIONS_DATA: List[Dict[str, Any]] = [
    {
        "observation_uid": "obs-kochi-rapido-web-bike-001",
        "provider": "Rapido",
        "vehicle_category": "Bike",
        "city": "Kochi",
        "pickup_label": "Kalamassery, Kochi, Kerala, India",
        "drop_label": "Ernakulam South Railway Station, Kochi, Kerala, India",
        "pickup_lat": 10.0531,
        "pickup_lng": 76.3266,
        "drop_lat": 9.9685,
        "drop_lng": 76.2907,
        "road_distance_km": 12.5,
        "estimated_duration_min": 28.0,
        "booking_interface": "rapido_mobile_web",
        "observed_min_fare": 142.0,
        "observed_max_fare": 173.0,
        "exact_quoted_fare": None,
        "completed_fare": None,
        "additional_charges": "Standard mobile web range quote",
        "traffic_info": "normal",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided Rapido mobile web booking-screen observation",
        "model_version": "v3.0.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-web-auto-001",
        "provider": "Rapido",
        "vehicle_category": "Auto",
        "city": "Kochi",
        "pickup_label": "Kalamassery, Kochi, Kerala, India",
        "drop_label": "Ernakulam South Railway Station, Kochi, Kerala, India",
        "pickup_lat": 10.0531,
        "pickup_lng": 76.3266,
        "drop_lat": 9.9685,
        "drop_lng": 76.2907,
        "road_distance_km": 12.5,
        "estimated_duration_min": 28.0,
        "booking_interface": "rapido_mobile_web",
        "observed_min_fare": 307.0,
        "observed_max_fare": 376.0,
        "exact_quoted_fare": None,
        "completed_fare": None,
        "additional_charges": "Standard mobile web range quote",
        "traffic_info": "normal",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided Rapido mobile web booking-screen observation",
        "model_version": "v3.0.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-web-cab-eco-001",
        "provider": "Rapido",
        "vehicle_category": "Cab Economy",
        "city": "Kochi",
        "pickup_label": "Kalamassery, Kochi, Kerala, India",
        "drop_label": "Ernakulam South Railway Station, Kochi, Kerala, India",
        "pickup_lat": 10.0531,
        "pickup_lng": 76.3266,
        "drop_lat": 9.9685,
        "drop_lng": 76.2907,
        "road_distance_km": 12.5,
        "estimated_duration_min": 28.0,
        "booking_interface": "rapido_mobile_web",
        "observed_min_fare": 315.0,
        "observed_max_fare": 384.0,
        "exact_quoted_fare": None,
        "completed_fare": None,
        "additional_charges": "Standard mobile web range quote",
        "traffic_info": "normal",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided Rapido mobile web booking-screen observation",
        "model_version": "v3.0.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-web-cab-prem-001",
        "provider": "Rapido",
        "vehicle_category": "Cab Premium",
        "city": "Kochi",
        "pickup_label": "Kalamassery, Kochi, Kerala, India",
        "drop_label": "Ernakulam South Railway Station, Kochi, Kerala, India",
        "pickup_lat": 10.0531,
        "pickup_lng": 76.3266,
        "drop_lat": 9.9685,
        "drop_lng": 76.2907,
        "road_distance_km": 12.5,
        "estimated_duration_min": 28.0,
        "booking_interface": "rapido_mobile_web",
        "observed_min_fare": 328.0,
        "observed_max_fare": 401.0,
        "exact_quoted_fare": None,
        "completed_fare": None,
        "additional_charges": "Standard mobile web range quote",
        "traffic_info": "normal",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided Rapido mobile web booking-screen observation",
        "model_version": "v3.0.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-web-cab-xl-001",
        "provider": "Rapido",
        "vehicle_category": "Cab XL",
        "city": "Kochi",
        "pickup_label": "Kalamassery, Kochi, Kerala, India",
        "drop_label": "Ernakulam South Railway Station, Kochi, Kerala, India",
        "pickup_lat": 10.0531,
        "pickup_lng": 76.3266,
        "drop_lat": 9.9685,
        "drop_lng": 76.2907,
        "road_distance_km": 12.5,
        "estimated_duration_min": 28.0,
        "booking_interface": "rapido_mobile_web",
        "observed_min_fare": 462.0,
        "observed_max_fare": 565.0,
        "exact_quoted_fare": None,
        "completed_fare": None,
        "additional_charges": "Standard mobile web range quote",
        "traffic_info": "normal",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided Rapido mobile web booking-screen observation",
        "model_version": "v3.0.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-app-unverified-001",
        "provider": "Rapido",
        "vehicle_category": "Unconfirmed",
        "city": "Kochi",
        "pickup_label": "Ernakulam South, Kochi, Kerala, India",
        "drop_label": "Kalamassery, Kochi, Kerala, India",
        "pickup_lat": 9.9685,
        "pickup_lng": 76.2907,
        "drop_lat": 10.0531,
        "drop_lng": 76.3266,
        "road_distance_km": 12.5,
        "estimated_duration_min": 28.0,
        "booking_interface": "rapido_android",
        "observed_min_fare": None,
        "observed_max_fare": None,
        "exact_quoted_fare": 226.0,
        "completed_fare": None,
        "additional_charges": "Superseded by verified 10:19 AM screenshot observations below",
        "traffic_info": "unknown",
        "verification_status": "unverified_category_pending",
        "source_reference": "User-reported Rapido Android app observation (pending category verification)",
        "model_version": "v3.0.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-live-bike-003",
        "provider": "Rapido",
        "vehicle_category": "Bike",
        "city": "Kochi",
        "pickup_label": "My Location, Kochi, Kerala, India",
        "drop_label": "Ernakulam South, Kochi, Kerala, India",
        "pickup_lat": 10.0531,
        "pickup_lng": 76.3266,
        "drop_lat": 9.9685,
        "drop_lng": 76.2907,
        "road_distance_km": 12.5,
        "estimated_duration_min": 28.0,
        "booking_interface": "rapido_mobile_web",
        "observed_min_fare": 148.0,
        "observed_max_fare": 162.0,
        "exact_quoted_fare": 155.0,
        "completed_fare": None,
        "additional_charges": "Live Rapido Bike quote, standard demand",
        "traffic_info": "normal",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided live Rapido Bike quote (My Location -> Ernakulam South)",
        "model_version": "v3.1.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-live-auto-003",
        "provider": "Rapido",
        "vehicle_category": "Auto",
        "city": "Kochi",
        "pickup_label": "My Location, Kochi, Kerala, India",
        "drop_label": "Ernakulam South, Kochi, Kerala, India",
        "pickup_lat": 10.0531,
        "pickup_lng": 76.3266,
        "drop_lat": 9.9685,
        "drop_lng": 76.2907,
        "road_distance_km": 12.5,
        "estimated_duration_min": 28.0,
        "booking_interface": "rapido_mobile_web",
        "observed_min_fare": 278.0,
        "observed_max_fare": 300.0,
        "exact_quoted_fare": 289.0,
        "completed_fare": None,
        "additional_charges": "Live Rapido Auto quote, standard demand",
        "traffic_info": "normal",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided live Rapido Auto quote (My Location -> Ernakulam South)",
        "model_version": "v3.1.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-live-auto-priority-003",
        "provider": "Rapido",
        "vehicle_category": "Auto Priority",
        "city": "Kochi",
        "pickup_label": "My Location, Kochi, Kerala, India",
        "drop_label": "Ernakulam South, Kochi, Kerala, India",
        "pickup_lat": 10.0531,
        "pickup_lng": 76.3266,
        "drop_lat": 9.9685,
        "drop_lng": 76.2907,
        "road_distance_km": 12.5,
        "estimated_duration_min": 28.0,
        "booking_interface": "rapido_mobile_web",
        "observed_min_fare": 318.0,
        "observed_max_fare": 342.0,
        "exact_quoted_fare": 329.0,
        "completed_fare": None,
        "additional_charges": "Live Rapido Auto Priority quote, priced above standard Auto",
        "traffic_info": "normal",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided live Rapido Auto Priority quote (My Location -> Ernakulam South)",
        "model_version": "v3.1.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-app-bike-002",
        "provider": "Rapido",
        "vehicle_category": "Bike",
        "city": "Kochi",
        "pickup_label": "Ernakulam South, Kochi, Kerala, India",
        "drop_label": "Kalamassery, Kochi, Kerala, India",
        "pickup_lat": 9.9678,
        "pickup_lng": 76.2925,
        "drop_lat": 10.0545,
        "drop_lng": 76.3190,
        "road_distance_km": 12.3,
        "estimated_duration_min": 41.0,
        "booking_interface": "rapido_android",
        "observed_min_fare": None,
        "observed_max_fare": None,
        "exact_quoted_fare": 226.0,
        "completed_fare": None,
        "additional_charges": "Morning peak 10:19 AM IST (Drop 11:00 AM)",
        "traffic_info": "morning_peak",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided Rapido Android app screenshot (10:19 AM IST)",
        "model_version": "v3.0.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-app-auto-002",
        "provider": "Rapido",
        "vehicle_category": "Auto",
        "city": "Kochi",
        "pickup_label": "Ernakulam South, Kochi, Kerala, India",
        "drop_label": "Kalamassery, Kochi, Kerala, India",
        "pickup_lat": 9.9678,
        "pickup_lng": 76.2925,
        "drop_lat": 10.0545,
        "drop_lng": 76.3190,
        "road_distance_km": 12.3,
        "estimated_duration_min": 48.0,
        "booking_interface": "rapido_android",
        "observed_min_fare": None,
        "observed_max_fare": None,
        "exact_quoted_fare": 399.0,
        "completed_fare": None,
        "additional_charges": "Morning peak 10:19 AM IST (Drop 11:07 AM)",
        "traffic_info": "morning_peak",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided Rapido Android app screenshot (10:19 AM IST)",
        "model_version": "v3.0.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-app-cab-eco-002",
        "provider": "Rapido",
        "vehicle_category": "Cab Economy",
        "city": "Kochi",
        "pickup_label": "Ernakulam South, Kochi, Kerala, India",
        "drop_label": "Kalamassery, Kochi, Kerala, India",
        "pickup_lat": 9.9678,
        "pickup_lng": 76.2925,
        "drop_lat": 10.0545,
        "drop_lng": 76.3190,
        "road_distance_km": 12.3,
        "estimated_duration_min": 48.0,
        "booking_interface": "rapido_android",
        "observed_min_fare": None,
        "observed_max_fare": None,
        "exact_quoted_fare": 403.0,
        "completed_fare": None,
        "additional_charges": "Morning peak 10:19 AM IST (Drop 11:07 AM)",
        "traffic_info": "morning_peak",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided Rapido Android app screenshot (10:19 AM IST)",
        "model_version": "v3.0.0",
    },
    {
        "observation_uid": "obs-kochi-rapido-app-cab-prem-002",
        "provider": "Rapido",
        "vehicle_category": "Cab Premium",
        "city": "Kochi",
        "pickup_label": "Ernakulam South, Kochi, Kerala, India",
        "drop_label": "Kalamassery, Kochi, Kerala, India",
        "pickup_lat": 9.9678,
        "pickup_lng": 76.2925,
        "drop_lat": 10.0545,
        "drop_lng": 76.3190,
        "road_distance_km": 12.3,
        "estimated_duration_min": 48.0,
        "booking_interface": "rapido_android",
        "observed_min_fare": None,
        "observed_max_fare": None,
        "exact_quoted_fare": 418.0,
        "completed_fare": None,
        "additional_charges": "Morning peak 10:19 AM IST",
        "traffic_info": "morning_peak",
        "verification_status": "verified_benchmark",
        "source_reference": "User-provided Rapido Android app screenshot (10:19 AM IST)",
        "model_version": "v3.0.0",
    },
]


def seed_coverage_and_rate_cards(db: Session) -> Dict[str, int]:
    """Populates coverage regions, service statuses, rate cards, and immutable observations."""
    regions_added = 0
    statuses_added = 0
    cards_added = 0
    cards_removed = 0
    observations_added = 0

    for reg_data in REGIONS_DATA:
        existing = db.query(CoverageRegion).filter(CoverageRegion.region_id == reg_data["region_id"]).first()
        if not existing:
            reg = CoverageRegion(
                region_id=reg_data["region_id"],
                name=reg_data["name"],
                state=reg_data["state"],
                country=reg_data["country"],
                legal_surge_cap=reg_data["legal_surge_cap"],
                auto_rickshaw_metered_available=reg_data["auto_rickshaw_metered_available"],
                metered_auto_fare=json.dumps(reg_data["metered_auto_fare"]),
                intercity_enabled=reg_data["intercity_enabled"],
                geofence_geojson=json.dumps(reg_data["geofence"])
            )
            db.add(reg)
            regions_added += 1
        else:
            new_geojson = json.dumps(reg_data["geofence"])
            if existing.geofence_geojson != new_geojson:
                existing.geofence_geojson = new_geojson

        for svc in reg_data.get("services", []):
            st = db.query(ServiceStatus).filter(
                ServiceStatus.region_id == reg_data["region_id"],
                ServiceStatus.service_name == svc["name"]
            ).first()
            if not st:
                new_st = ServiceStatus(
                    region_id=reg_data["region_id"],
                    service_name=svc["name"],
                    status=svc.get("status", "active"),
                    status_reason=svc.get("reason"),
                    last_updated=datetime.utcnow()
                )
                db.add(new_st)
                statuses_added += 1

    for card in RATE_CARDS_DATA:
        existing = db.query(RateCard).filter(
            RateCard.city == card["city"],
            RateCard.service == card["service"],
            RateCard.ride_type == card["ride_type"]
        ).first()
        if not existing:
            rc = RateCard(**card)
            db.add(rc)
            cards_added += 1
        else:
            # Refresh every curated field so verification metadata and tariffs
            # never drift from the audited source of truth.
            for field, value in card.items():
                if getattr(existing, field) != value:
                    setattr(existing, field, value)

    # Retire superseded cards (e.g. the legacy generic "Rapido Cab" tier that
    # undercut the verified Economy/Premium/XL tiers) so stale rows can never
    # be quoted again.
    curated_keys = {(card["city"], card["service"], card["ride_type"]) for card in RATE_CARDS_DATA}
    curated_cities = {card["city"] for card in RATE_CARDS_DATA}
    cards_removed = 0
    for row in db.query(RateCard).filter(RateCard.city.in_(curated_cities)).all():
        if (row.city, row.service, row.ride_type) not in curated_keys:
            db.delete(row)
            cards_removed += 1

    for obs in OBSERVATIONS_DATA:
        existing_obs = db.query(PricingObservation).filter(
            PricingObservation.observation_uid == obs["observation_uid"]
        ).first()
        if not existing_obs:
            db.add(PricingObservation(**obs))
            observations_added += 1

    db.commit()
    logger.info(
        "Seeding complete: %d regions, %d service statuses, %d rate cards, %d observations, %d retired cards.",
        regions_added, statuses_added, cards_added, observations_added, cards_removed,
    )
    return {
        "regions": regions_added,
        "statuses": statuses_added,
        "rate_cards": cards_added,
        "observations": observations_added,
        "retired_rate_cards": cards_removed,
    }
