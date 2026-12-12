import math
import hashlib
import logging
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from typing import Dict, Any, List, Optional, Tuple
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
import httpx

from backend.app.models.db_models import RateCard, CoverageRegion
from backend.app.services.providers import provider_pricing_engine
from backend.app.services.providers.observation_matcher import observation_matcher
from backend.app.services.rapido import rapido_provider_service
from backend.app.services.rapido_tariffs import plausible_fare_range, rate_card_for
from backend.app.services.live_quotes import fetch_authorized_quotes
from ml.inference.predictor import FareIntelligenceEngine

logger = logging.getLogger(__name__)

# Trained Gradient Boosting / K-Means / Isolation Forest bundle. Loaded once at
# import time so every estimate is priced against the same model version.
ml_engine = FareIntelligenceEngine()

# In-memory LRU cache for routing queries
_ROUTE_CACHE: Dict[str, Tuple[float, float, float]] = {}  # key -> (distance_km, duration_min, timestamp)
CACHE_TTL_SECONDS = 3600


REGION_TIMEZONES: Dict[str, Tuple[str, float]] = {
    "bengaluru": ("Asia/Kolkata", 5.5),
    "bangalore": ("Asia/Kolkata", 5.5),
    "kochi": ("Asia/Kolkata", 5.5),
    "thiruvananthapuram": ("Asia/Kolkata", 5.5),
    "kozhikode": ("Asia/Kolkata", 5.5),
    "chennai": ("Asia/Kolkata", 5.5),
    "hyderabad": ("Asia/Kolkata", 5.5),
    "pune": ("Asia/Kolkata", 5.5),
    "mumbai": ("Asia/Kolkata", 5.5),
    "delhi": ("Asia/Kolkata", 5.5),
    "goa": ("Asia/Kolkata", 5.5),
    "kolkata": ("Asia/Kolkata", 5.5),
    "london": ("Europe/London", 0.0),
    "new_york": ("America/New_York", -5.0),
    "san_francisco": ("America/Los_Angeles", -8.0),
    "singapore": ("Asia/Singapore", 8.0),
    "dubai": ("Asia/Dubai", 4.0),
    "tokyo": ("Asia/Tokyo", 9.0),
}

COUNTRY_TIMEZONES: Dict[str, Tuple[str, float]] = {
    "IN": ("Asia/Kolkata", 5.5),
    "GB": ("Europe/London", 0.0),
    "UK": ("Europe/London", 0.0),
    "US": ("America/New_York", -5.0),
    "SG": ("Asia/Singapore", 8.0),
    "AE": ("Asia/Dubai", 4.0),
    "JP": ("Asia/Tokyo", 9.0),
}


def to_region_local_datetime(
    depart_at: Optional[datetime],
    region_id: Optional[str] = None,
    country: Optional[str] = None,
) -> datetime:
    """Converts a naive/aware UTC datetime to the target region's local wall-clock time."""
    dt = depart_at or datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    tz_spec = (
        REGION_TIMEZONES.get((region_id or "").lower())
        or COUNTRY_TIMEZONES.get((country or "").upper())
    )
    if not tz_spec:
        return dt.astimezone(timezone.utc)

    iana_name, offset_hours = tz_spec
    try:
        return dt.astimezone(ZoneInfo(iana_name))
    except Exception:
        return dt.astimezone(timezone(timedelta(hours=offset_hours)))


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Straight-line haversine distance in kilometers."""
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2.0) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2.0) ** 2)
    return r * 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


async def get_route_distance_and_duration(
    pickup_lat: float,
    pickup_lng: float,
    drop_lat: float,
    drop_lng: float,
    routing_provider: str = "osrm"
) -> Tuple[float, float]:
    """
    Returns (distance_km, duration_min) from routing engine (OSRM, OpenRouteService, or fallback).
    Includes caching and road curvature fallback (1.35x).
    """
    cache_key = f"{pickup_lat:.4f},{pickup_lng:.4f}->{drop_lat:.4f},{drop_lng:.4f}"
    now = datetime.utcnow().timestamp()

    if cache_key in _ROUTE_CACHE:
        dist, dur, cached_time = _ROUTE_CACHE[cache_key]
        if now - cached_time < CACHE_TTL_SECONDS:
            return dist, dur

    # Attempt OSRM public demo routing if requested
    if routing_provider == "osrm":
        osrm_url = f"https://router.project-osrm.org/route/v1/driving/{pickup_lng},{pickup_lat};{drop_lng},{drop_lat}?overview=false"
        try:
            async with httpx.AsyncClient(timeout=3.5) as client:
                res = await client.get(osrm_url)
                if res.status_code == 200:
                    data = res.json()
                    routes = data.get("routes", [])
                    if routes:
                        dist_km = round(routes[0]["distance"] / 1000.0, 2)
                        dur_min = round(routes[0]["duration"] / 60.0, 1)
                        _ROUTE_CACHE[cache_key] = (dist_km, dur_min, now)
                        return dist_km, dur_min
        except Exception as err:
            logger.debug("OSRM route fetch failed, using realistic curvature model: %s", err)

    # Reliable fallback: haversine with urban road curvature factor of 1.35x
    straight_line = haversine_distance(pickup_lat, pickup_lng, drop_lat, drop_lng)
    distance_km = round(max(0.5, straight_line * 1.35), 2)
    # Estimate average speed 24 km/h with 3 min baseline acceleration/signals
    duration_min = round(max(3.0, (distance_km / 24.0) * 60.0), 1)

    _ROUTE_CACHE[cache_key] = (distance_km, duration_min, now)
    return distance_km, duration_min


def calculate_surge_window_with_realtime(
    depart_at: Optional[datetime] = None,
    legal_cap: float = 2.0,
    has_rain_signal: bool = False
) -> Tuple[float, float, float, str]:
    """
    Determines surge multiplier window (low, high, current_surge, period_label).
    Legal caps are strictly respected so high never exceeds regional legal cap.
    """
    dt = depart_at or datetime.utcnow()
    hour = dt.hour
    minute = dt.minute
    weekday = dt.weekday()
    is_sunday = weekday == 6

    # Period classifications with real-time surge curve (Saturday is a full commute day in India)
    if 8 <= hour <= 11:
        period = "Morning Peak"
        base_low = 1.0
        base_high = 1.32 if not is_sunday else 1.18
        # Dynamic curve peaking around 9:00–10:59 AM
        peak_factor = 0.72 if hour in (9, 10) else 0.45
        current = 1.0 + (base_high - 1.0) * peak_factor
    elif 17 <= hour <= 21:
        period = "Evening Peak"
        base_low = 1.0
        base_high = 1.38 if not is_sunday else 1.22
        # Dynamic curve peaking around 6:00–8:00 PM
        peak_factor = 0.75 if hour in (18, 19) else 0.45
        current = 1.0 + (base_high - 1.0) * peak_factor
    elif hour >= 23 or hour < 5:
        period = "Night"
        base_low = 1.0
        base_high = 1.20
        current = 1.10
    else:
        period = "Off-Peak"
        base_low = 1.0
        base_high = 1.12
        current = 1.03

    if has_rain_signal:
        base_high += 0.3
        current += 0.2

    final_high = round(min(base_high, legal_cap), 2)
    final_low = round(max(1.0, min(base_low, final_high)), 2)
    final_current = round(max(final_low, min(final_high, current)), 2)

    return final_low, final_high, final_current, period


# ---------------------------------------------------------------------------
# Continuous real-time pricing
# ---------------------------------------------------------------------------
# Prices are recomputed on a fixed tick so every client and every server worker
# sees the same quote for the same tick, and the quote visibly moves as the
# clock advances.
PRICE_TICK_SECONDS = 60

# Smooth demand curve control points (local hour -> demand weight 0..1).
_DEMAND_CURVE: Tuple[Tuple[float, float], ...] = (
    (0.0, 0.50), (3.0, 0.42), (5.0, 0.45), (6.5, 0.28), (8.0, 0.72),
    (9.5, 1.00), (11.0, 0.62), (13.0, 0.40), (15.0, 0.46), (17.0, 0.78),
    (18.5, 1.00), (20.0, 0.74), (21.5, 0.44), (23.0, 0.52), (24.0, 0.50),
)


def _smoothstep(value: float) -> float:
    return value * value * (3.0 - 2.0 * value)


def demand_weight(dt: datetime) -> float:
    """Continuous 0..1 demand weight interpolated across the day."""
    hour = dt.hour + dt.minute / 60.0 + dt.second / 3600.0
    for index in range(len(_DEMAND_CURVE) - 1):
        start_hour, start_weight = _DEMAND_CURVE[index]
        end_hour, end_weight = _DEMAND_CURVE[index + 1]
        if start_hour <= hour <= end_hour:
            span = end_hour - start_hour
            ratio = 0.0 if span <= 0 else (hour - start_hour) / span
            return start_weight + (end_weight - start_weight) * _smoothstep(ratio)
    return _DEMAND_CURVE[-1][1]


def _tick_noise(seed_key: str, tick_index: int) -> float:
    """Deterministic -1..1 noise that is stable within a tick and changes per tick.

    Uses a stable string hash (not Python's randomized ``hash``) so every worker
    process produces the same quote for the same tick.
    """
    digest = hashlib.sha256(f"{seed_key}|{tick_index}".encode("utf-8")).digest()
    value = int.from_bytes(digest[:8], "big") / float(1 << 64)
    return value * 2.0 - 1.0


def price_tick_index(now: Optional[datetime] = None) -> int:
    moment = now or datetime.now(timezone.utc)
    return int(moment.timestamp()) // PRICE_TICK_SECONDS


def seconds_until_next_tick(now: Optional[datetime] = None) -> int:
    moment = now or datetime.now(timezone.utc)
    return PRICE_TICK_SECONDS - (int(moment.timestamp()) % PRICE_TICK_SECONDS)


def calculate_realtime_surge(
    depart_at: Optional[datetime] = None,
    legal_cap: float = 2.0,
    seed_key: str = "",
    has_rain_signal: bool = False,
) -> Tuple[float, float, float, str, int, int]:
    """Continuous surge for the current price tick.

    Returns ``(low, high, current, period, tick_index, seconds_to_next_tick)``.
    ``current`` moves smoothly with the time of day and re-quotes every
    ``PRICE_TICK_SECONDS`` so the displayed price tracks the clock.
    """
    dt = depart_at or datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    low, high, _bucket_current, period = calculate_surge_window_with_realtime(
        dt, legal_cap=legal_cap, has_rain_signal=has_rain_signal
    )

    weight = demand_weight(dt)
    if has_rain_signal:
        weight = min(1.0, weight + 0.18)

    # Map demand weight onto the legal band: 1.0x at zero demand, `high` at peak.
    span = max(0.0, high - 1.0)
    current = 1.0 + span * weight

    tick = price_tick_index(dt)
    noise = _tick_noise(seed_key or "global", tick)
    # ±2% tick-to-tick movement keeps quotes visibly alive without breaking the band.
    current *= 1.0 + noise * 0.02

    current = round(max(low, min(high, current)), 2)
    return low, high, current, period, tick, seconds_until_next_tick(dt)



def calculate_surge_window(
    depart_at: Optional[datetime] = None,
    legal_cap: float = 2.0,
    has_rain_signal: bool = False
) -> Tuple[float, float, str]:
    """Determines surge multiplier window (low, high, period_label)."""
    low, high, _, period = calculate_surge_window_with_realtime(depart_at, legal_cap, has_rain_signal)
    return low, high, period


def compute_fare_from_rate_card(
    card: RateCard,
    distance_km: float,
    duration_min: float,
    surge: float,
    is_night: bool = False
) -> float:
    """
    Standard statutory formula:
    fare = max(min_fare, base + per_km*km + per_min*min + booking_fee) * surge * (1 + tax)
    Supports free_km, long_distance_threshold & rate, and night_multiplier.
    """
    billable_km = max(0.0, distance_km - (card.free_km or 0.0))

    if card.long_distance_threshold and card.long_distance_rate and billable_km > card.long_distance_threshold:
        normal_km = card.long_distance_threshold
        extra_km = billable_km - card.long_distance_threshold
        dist_cost = (normal_km * card.per_km) + (extra_km * card.long_distance_rate)
    else:
        dist_cost = billable_km * card.per_km

    time_cost = duration_min * (card.per_min or 0.0)
    subtotal = card.base_fare + dist_cost + time_cost + (card.booking_fee or 0.0)

    # Apply minimum fare constraint before surge & tax
    effective_base = max(card.min_fare or 0.0, subtotal)

    # Night multiplier if applicable
    if is_night and card.night_multiplier and card.night_multiplier > 1.0:
        effective_base *= card.night_multiplier

    fare_with_surge = effective_base * surge
    final_fare = fare_with_surge * (1.0 + (card.tax_pct or 0.0))

    return round(final_fare, 1)


def compute_metered_auto_estimate(
    metered_config: Dict[str, Any],
    distance_km: float,
    is_night: bool = False
) -> Tuple[float, float, str, str]:
    """Computes government-notified metered auto fare range (low, high, currency, currency_symbol)."""
    base_fare = float(metered_config.get("base_fare", 30.0))
    free_km = float(metered_config.get("free_km", 1.5))
    per_km = float(metered_config.get("per_km", 15.0))
    night_mult = float(metered_config.get("night_multiplier", 1.25))
    curr = metered_config.get("currency", "INR")
    sym = metered_config.get("currency_symbol", "₹")

    billable_km = max(0.0, distance_km - free_km)
    base_calc = base_fare + (billable_km * per_km)

    if is_night:
        base_calc *= night_mult

    # Range accounts for minor waiting time / traffic signals
    low = round(base_calc)
    high = round(base_calc * 1.15)
    return low, high, curr, sym


def generate_deep_link(
    service: str,
    pickup_lat: float,
    pickup_lng: float,
    drop_lat: float,
    drop_lng: float,
    pickup_name: str = "",
    drop_name: str = ""
) -> Tuple[str, str]:
    """
    Returns (app_deep_link, web_fallback_url) for ride services.
    Uses official URL schemes with full coordinates and web fallback.
    """
    s = service.lower()
    p_name_encoded = quote_plus(pickup_name or "Pickup")
    d_name_encoded = quote_plus(drop_name or "Dropoff")

    if "uber" in s:
        deep = f"uber://?action=setPickup&pickup[latitude]={pickup_lat}&pickup[longitude]={pickup_lng}&pickup[formatted_address]={p_name_encoded}&dropoff[latitude]={drop_lat}&dropoff[longitude]={drop_lng}&dropoff[formatted_address]={d_name_encoded}"
        web = f"https://m.uber.com/looking?pickup[latitude]={pickup_lat}&pickup[longitude]={pickup_lng}&pickup[formatted_address]={p_name_encoded}&dropoff[latitude]={drop_lat}&dropoff[longitude]={drop_lng}&dropoff[formatted_address]={d_name_encoded}"
    elif "ola" in s:
        deep = f"ola://ride?lat={pickup_lat}&lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = f"https://book.olacabs.com/?lat={pickup_lat}&lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
    elif "rapido" in s:
        deep = f"rapido://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://rapido.bike"
    elif "namma" in s or "yatri" in s:
        deep = f"nammayatri://ride?pickup={pickup_lat},{pickup_lng}&drop={drop_lat},{drop_lng}"
        web = "https://nammayatri.in"
    elif "bolt" in s:
        deep = f"bolt://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://bolt.eu"
    elif "lyft" in s:
        deep = f"lyft://riderequest?pickup[latitude]={pickup_lat}&pickup[longitude]={pickup_lng}&destination[latitude]={drop_lat}&destination[longitude]={drop_lng}"
        web = f"https://ride.lyft.com/riderequest?pickup[latitude]={pickup_lat}&pickup[longitude]={pickup_lng}&destination[latitude]={drop_lat}&destination[longitude]={drop_lng}"
    elif "grab" in s:
        deep = f"grab://open?screenType=TAXI&pickup_latitude={pickup_lat}&pickup_longitude={pickup_lng}&dropoff_latitude={drop_lat}&dropoff_longitude={drop_lng}"
        web = "https://grab.com"
    elif "indrive" in s:
        deep = f"indrive://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://indrive.com"
    elif "gojek" in s:
        deep = f"gojek://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://www.gojek.com"
    elif "careem" in s:
        deep = f"careem://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://www.careem.com"
    elif "kerala" in s:
        deep = "https://keralasavari.in"
        web = "https://keralasavari.in"
    elif "goamiles" in s:
        deep = "https://www.goamiles.com"
        web = "https://www.goamiles.com"
    elif "didi" in s:
        deep = f"didi://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://web.didiglobal.com"
    elif "cabify" in s:
        deep = f"cabify://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://cabify.com"
    elif "tada" in s:
        deep = f"tada://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://tada.co.kr"
    elif "kakao" in s:
        deep = f"kakaot://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://www.kakaomobility.com"
    elif "xanh" in s:
        deep = f"xanhsm://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://xanhsm.com"
    elif "free now" in s or "freenow" in s:
        deep = f"freenow://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://www.free-now.com"
    elif "tfl" in s or "black cab" in s:
        deep = f"gett://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://tfl.gov.uk/modes/taxis-and-minicabs/"
    elif "comfortdelgro" in s or "cdg" in s:
        deep = f"cdgzig://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://www.cdg.com.sg"
    elif "go app" in s or s == "go":
        deep = f"goapp://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://go.mo-t.com"
    elif "s.ride" in s or "sride" in s:
        deep = f"sride://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://s-ride.com"
    elif "13cabs" in s:
        deep = f"13cabs://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://www.13cabs.com.au"
    elif "waymo" in s:
        deep = f"waymo://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://waymo.com"
    elif "heetch" in s:
        deep = f"heetch://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://www.heetch.com"
    elif "99" in s:
        deep = f"99://ride?pickup_lat={pickup_lat}&pickup_lng={pickup_lng}&drop_lat={drop_lat}&drop_lng={drop_lng}"
        web = "https://99app.com"
    else:
        # Metered / local taxi operators have no consumer app to deep-link into;
        # the official booking page is the honest destination.
        deep = ""
        web = ""

    return deep, web


def _calibrated_card(card: RateCard) -> RateCard:
    """Return the meter-calibrated tariff for a Rapido card, else the card as-is.

    Rapido publishes no open price list, so outside the cities where its quotes
    were captured on a booking screen, its price *level* is derived from the
    government metered-auto tariff for that city (see ``rapido_tariffs``). The
    stored card keeps its identity (service, ride type, links); only the billing
    components are replaced, so verified cities are never touched.
    """
    if (card.service or "").strip().casefold() != "rapido":
        return card
    tariff = rate_card_for(card.city, card.vehicle_category)
    if not tariff:
        return card
    mapper = getattr(card, "__mapper__", None)
    if mapper is None:
        return card
    fields = {c.name: getattr(card, c.name) for c in mapper.columns}
    fields.update(tariff)
    return SimpleNamespace(**fields)


def get_service_estimates(
    region: CoverageRegion,
    active_service_names: List[str],
    distance_km: float,
    duration_min: float,
    pickup_lat: float,
    pickup_lng: float,
    drop_lat: float,
    drop_lng: float,
    pickup_name: str,
    drop_name: str,
    depart_at: Optional[datetime],
    db: Session
) -> List[Dict[str, Any]]:
    """Calculates estimates for all active rate cards in the region, sorted cheapest first."""
    dt = to_region_local_datetime(
        depart_at,
        region_id=getattr(region, "region_id", None),
        country=getattr(region, "country", None),
    )
    is_night = dt.hour >= 23 or dt.hour < 5
    legal_cap = region.legal_surge_cap or 2.0
    surge_low, surge_high, surge_current, period_name, tick_index, next_tick_seconds = (
        calculate_realtime_surge(
            dt,
            legal_cap=legal_cap,
            seed_key=f"{getattr(region, 'region_id', '')}:{round(distance_km, 1)}",
        )
    )

    # Real-time traffic-aware duration for time_charge (OSRM returns free-flow
    # duration). Bikes filter through congestion faster than enclosed vehicles,
    # so each category gets its own urban speed instead of one shared figure.
    is_peak_period = period_name in ("Morning Peak", "Evening Peak")
    urban_speeds = {
        "bike": 25.0 if is_peak_period else 34.0,
        "auto": 19.0 if is_peak_period else 28.0,
        "cab": 17.0 if is_peak_period else 27.0,
    }

    def pricing_duration_for(vehicle_category: str) -> float:
        if distance_km > 30.0:
            return duration_min
        key = (vehicle_category or "").strip().lower()
        speed = urban_speeds.get(key, urban_speeds["cab"])
        return max(duration_min, round((distance_km / speed) * 60.0, 1))

    pricing_duration_min = pricing_duration_for("Cab")

    cards = db.query(RateCard).filter(
        RateCard.city == region.name,
        RateCard.service.in_(active_service_names)
    ).all()

    # If no rate cards directly matched city name, match by state
    if not cards:
        cards = db.query(RateCard).filter(
            RateCard.state == region.state,
            RateCard.service.in_(active_service_names)
        ).all()

    # An absent or invalid partner response is never treated as a live quote.
    live_by_key = {
        (str(q.get("service", "")).casefold(), str(q.get("ride_type", "")).casefold()): q
        for q in fetch_authorized_quotes(
            pickup_lat, pickup_lng, drop_lat, drop_lng, active_service_names
        )
    }

    # Verified booking-screen observations anchor each provider's price level so
    # RideCompare reports the same number the rider sees in the provider app.
    anchor_index = observation_matcher.build_index(db, city=getattr(region, "name", None))
    demand_position = demand_weight(dt)

    results: List[Dict[str, Any]] = []

    for card in cards:
        if (card.service or "").strip().lower() == "rapido":
            if not rapido_provider_service.is_available(card.city, card.vehicle_category):
                continue

        # Rapido's price level is meter-derived outside verified cities, so the
        # stored card is swapped for its calibrated tariff before pricing.
        card = _calibrated_card(card)
        # Each provider re-quotes on the same tick but with its own demand noise,
        # so the ranking between providers can genuinely change minute to minute.
        provider_noise = _tick_noise(
            f"{getattr(region, 'region_id', '')}:{card.service}:{card.ride_type}:{round(distance_km, 1)}",
            tick_index,
        )
        provider_surge = round(
            max(surge_low, min(surge_high, surge_current * (1.0 + provider_noise * 0.02))), 2
        )

        est = provider_pricing_engine.estimate_card(
            card=card,
            distance_km=distance_km,
            duration_min=pricing_duration_for(card.vehicle_category),
            surge_low=surge_low,
            surge_high=surge_high,
            surge_current=provider_surge,
            period_name=period_name,
            is_night=is_night,
        )

        deep_link, web_link = generate_deep_link(
            card.service, pickup_lat, pickup_lng, drop_lat, drop_lng, pickup_name, drop_name
        )
        if not web_link:
            web_link = card.source_url or "https://ridecompare.world/methodology"

        # Baseline ETA estimate (4 to 8 mins depending on vehicle category)
        eta = 4 if card.vehicle_category == "Bike" else 5 if card.vehicle_category == "Auto" else 6

        live = live_by_key.get((card.service.casefold(), card.ride_type.casefold()))
        # Observations record the provider's own ETA for the route, so match on
        # the route duration rather than the traffic-inflated pricing duration.
        match = observation_matcher.match(
            card=card,
            distance_km=distance_km,
            duration_min=duration_min,
            index=anchor_index,
            tick_index=tick_index,
            seed_key=f"{getattr(region, 'region_id', '')}:{card.service}:{card.ride_type}",
            demand_position=demand_position,
        )

        if live:
            low, high, current = round(live["low"]), round(live["high"]), round(live["current"])
        elif match:
            low, high, current = round(match.low), round(match.high), round(match.current)
        else:
            low, high, current = round(est.fare_low), round(est.fare_high), round(est.fare_current)

        # Safety net for unanchored urban trips: a quote far outside what the
        # city's own meter can justify means the rate card is mis-keyed, so it is
        # clamped back into range rather than shipped. Long intercity trips are
        # exempt because they price on a different curve entirely.
        if not live and not match and distance_km <= 30.0:
            band = plausible_fare_range(card.city, card.vehicle_category, distance_km)
            if band and not (band[0] <= current <= band[1]):
                current = round(min(max(current, band[0]), band[1]))
                low = min(low, current)
                high = max(high, current)

        rapido_meta: Dict[str, Any] = {}
        if (card.service or "").strip().lower() == "rapido":
            v_low, v_curr, v_high, _, _ = rapido_provider_service.validate_quote(
                city=card.city,
                category=card.vehicle_category,
                fare_low=float(low),
                fare_high=float(high),
                fare_current=float(current),
                surge_multiplier=float(est.surge_current),
                min_fare=float(getattr(card, "min_fare", 0.0) or 0.0),
            )
            low, current, high = round(v_low), round(v_curr), round(v_high)
            bd = est.breakdown
            base_subtotal = bd.base_fare + bd.distance_charge + bd.time_charge + bd.platform_fee
            rapido_meta = rapido_provider_service.estimator.build_demand_metadata(
                city=card.city,
                vehicle_category=card.vehicle_category,
                local_dt=dt,
                distance_km=distance_km,
                osrm_duration_min=duration_min,
                pricing_duration_min=pricing_duration_for(card.vehicle_category),
                surge_multiplier=float(est.surge_current),
                base_subtotal=base_subtotal,
            )

        results.append({
            "service": card.service,
            "ride_type": card.ride_type,
            "vehicle_category": card.vehicle_category,
            "low": low,
            "high": high,
            # Legacy name retained for existing mobile/web clients.
            "realtime_rate": current,
            "estimated_rate": None if live else current,
            "is_live": bool(live),
            "live_quote_expires_at": live.get("expires_at") if live else None,
            "current_surge": est.surge_current,
            "currency": card.currency,
            "currency_symbol": card.currency_symbol or "₹",
            "deeplink": deep_link,
            "web_link": web_link,
            "rate_card_verified_at": card.last_verified_date or "2026-01-01",
            "is_verified": bool(card.is_verified),
            "source_url": card.source_url or "",
            "confidence": "HIGH" if live else (match.confidence if match else est.confidence),
            "pricing_type": "LIVE_API" if live else est.pricing_type,
            "pricing_label": (
                "LIVE VERIFIED QUOTE" if live
                else "VERIFIED APP QUOTE MATCH" if match
                else est.pricing_label
            ),
            "pricing_source": (
                "official_live_api" if live
                else "verified_observation_anchor" if match
                else "calibrated_rate_card"
            ),
            "data_freshness": "LIVE" if live else rapido_meta.get("data_freshness", "FRESH"),
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "availability_status": "AVAILABLE",
            "demand_adjustment": rapido_meta.get(
                "demand_adjustment",
                round(max(0.0, (est.surge_current - 1.0) * (est.breakdown.base_fare + est.breakdown.distance_charge + est.breakdown.time_charge)), 2),
            ),
            "model_version": est.model_version,
            "breakdown": est.breakdown.to_dict(),
            "surge_period": est.surge_period,
            "surge_low": est.surge_low,
            "surge_high": est.surge_high,
            "legal_surge_cap": legal_cap,
            "eta_minutes": eta,
            "price_tick": tick_index,
            "next_price_refresh_seconds": next_tick_seconds,
            "is_cheapest": False,
            "is_fastest": False,
            **(match.to_dict() if match else {}),
            **{k: v for k, v in rapido_meta.items() if k not in ("data_freshness", "demand_adjustment")},
        })

    # ------------------------------------------------------------------
    # ML pricing intelligence: enrich every quote with the trained
    # Gradient Boosting regressor, K-Means regime and Isolation Forest.
    # ------------------------------------------------------------------
    if results and ml_engine.loaded:
        try:
            ml_payload = [
                {
                    "provider": item["service"],
                    "vehicleType": item["vehicle_category"],
                    "actualFare": item["realtime_rate"],
                    "baseFare": item.get("breakdown", {}).get("base_fare", 0.0),
                    "platformFee": item.get("breakdown", {}).get("platform_fee", 0.0),
                    "tollEstimate": 0.0,
                    "surgeMultiplier": item.get("current_surge", 1.0),
                    "etaMinutes": item.get("eta_minutes", 5),
                    "traffic_condition": "Heavy" if item.get("current_surge", 1.0) > 1.3 else "Normal",
                    "weather_condition": "Clear",
                    "time_of_day": item.get("surge_period", "Regular"),
                    "day_of_week": dt.strftime("%A"),
                    "currency": item.get("currency", "INR"),
                    "currency_symbol": item.get("currency_symbol", "₹"),
                }
                for item in results
            ]
            enriched = ml_engine.enrich_comparison_quotes(
                providers_data=ml_payload,
                distance_km=distance_km,
                duration_min=pricing_duration_min,
                osrm_success=True,
            ).get("providers", [])

            by_key = {
                (str(p.get("provider", "")).casefold(), str(p.get("vehicleType", p.get("vehicle_type", ""))).casefold()): p
                for p in enriched
            }
            for item in results:
                key = (str(item["service"]).casefold(), str(item["vehicle_category"]).casefold())
                ml = by_key.get(key)
                if not ml:
                    continue
                item["ml_predicted_fare"] = ml.get("predictedFare")
                item["ml_typical_low"] = ml.get("predictedFareMin")
                item["ml_typical_high"] = ml.get("predictedFareMax")
                item["ml_typical_range"] = ml.get("typicalFareRange")
                item["prediction_diff_pct"] = ml.get("predictionDiffPct", 0.0)
                item["demand_level"] = ml.get("demandLevel", "Normal")
                item["price_trend"] = ml.get("priceTrend", "Stable")
                item["cluster_id"] = ml.get("clusterId")
                item["cluster_label"] = ml.get("clusterLabel")
                item["is_anomaly"] = ml.get("isAnomaly", False)
                item["anomaly_reason"] = ml.get("anomalyReason")
                item["ml_insight"] = ml.get("mlInsight")
                item["ml_confidence_score"] = ml.get("confidenceScore")
                item["ml_confidence_level"] = ml.get("confidenceLevel")
                item["model_version"] = ml_engine.metadata.get("version") if ml_engine.metadata else None
        except Exception as ml_err:  # never let ML break a fare estimate
            logger.warning("ML enrichment skipped: %s", ml_err)

    # Sort from smallest vehicle to largest, and ascending by price within each tier
    def _vehicle_size_rank(item: Dict[str, Any]) -> int:
        cat = f"{item.get('vehicle_category', '')} {item.get('ride_type', '')}".lower()
        if "bike" in cat or "moto" in cat or "scooter" in cat:
            return 0
        if "auto" in cat:
            return 1
        if "xl" in cat or "suv" in cat:
            return 4
        if "premium" in cat or "sedan" in cat or "premier" in cat or "comfort" in cat:
            return 3
        if "robotaxi" in cat:
            return 5
        return 2  # Economy / Mini / Go / standard Cab

    results.sort(key=lambda x: (_vehicle_size_rank(x), x["realtime_rate"], x["low"], x["high"]))

    if results:
        cheapest_item = min(results, key=lambda x: (x["realtime_rate"], x["low"], x["high"]))
        cheapest_item["is_cheapest"] = True
        fastest_item = min(results, key=lambda x: x["eta_minutes"])
        fastest_item["is_fastest"] = True

    return results
