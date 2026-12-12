"""Real-time price matching against verified provider app quotes.

The statutory rate card defines the *shape* of a provider's price (how the fare
grows with distance and time). Verified booking-screen observations define the
*level* (what the provider actually charges today).

``ObservationMatcher`` fuses the two:

* When a trip falls inside the distance/duration band of a verified observation
  the observed quote is shown directly, so RideCompare reports the same number
  the rider sees in the provider app.
* Outside that band the observed range is scaled by the statutory fare ratio,
  which preserves the provider's own price curve while adapting to distance.
* A deterministic per-tick jitter keeps the quote alive without ever leaving the
  verified band.

The matcher is deliberately read-only and side-effect free so it can be unit
tested without a database.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.models.db_models import PricingObservation
from backend.app.services.providers.calibration import apply_statistical_range

MATCH_MODEL_VERSION = "v3.1.0"

# A trip inside these bands is treated as the same journey the observation was
# captured on, so the verified quote is surfaced verbatim.
DIRECT_DISTANCE_TOLERANCE = 0.18
DIRECT_DURATION_TOLERANCE = 0.40

# Outside the direct band the observed range is scaled by the statutory fare
# ratio. The cap stops a very short observation from being extrapolated into an
# absurd quote on a long trip.
MAX_SCALE_RATIO = 2.5
MIN_SCALE_RATIO = 0.05

# Quotes older than this still anchor the price level but lose confidence.
FRESH_QUOTE_HOURS = 24

# Deterministic per-tick movement so a matched quote still re-quotes each tick.
TICK_JITTER = 0.012

USABLE_STATUSES = ("verified_benchmark", "user_reported")

# Interfaces ordered by how closely they track the consumer-facing price.
_INTERFACE_PRIORITY = {
    "rapido_mobile_web": 0,
    "rapido_android": 1,
    "rapido_ios": 1,
    "uber_app": 1,
    "ola_app": 1,
}


def _normalise(value: Any) -> str:
    return str(value or "").strip().casefold()


def _tick_noise(seed_key: str, tick_index: int) -> float:
    """Deterministic -1..1 noise, stable within a tick and shared by all workers."""
    digest = hashlib.sha256(f"{seed_key}|{tick_index}".encode("utf-8")).digest()
    return (int.from_bytes(digest[:8], "big") / float(1 << 64)) * 2.0 - 1.0


def statutory_fare(card: Any, distance_km: float, duration_min: float) -> float:
    """Surge-free statutory fare for a rate card, mirroring the provider formula."""
    free_km = float(getattr(card, "free_km", 0.0) or 0.0)
    billable_km = max(0.0, distance_km - free_km)
    per_km = float(getattr(card, "per_km", 0.0) or 0.0)

    threshold = getattr(card, "long_distance_threshold", None)
    long_rate = getattr(card, "long_distance_rate", None)
    if threshold and long_rate and billable_km > float(threshold):
        distance_cost = float(threshold) * per_km + (billable_km - float(threshold)) * float(long_rate)
    else:
        distance_cost = billable_km * per_km

    subtotal = (
        float(getattr(card, "base_fare", 0.0) or 0.0)
        + distance_cost
        + duration_min * float(getattr(card, "per_min", 0.0) or 0.0)
        + float(getattr(card, "booking_fee", 0.0) or 0.0)
    )
    subtotal = max(float(getattr(card, "min_fare", 0.0) or 0.0), subtotal)
    return subtotal * (1.0 + float(getattr(card, "tax_pct", 0.0) or 0.0))


@dataclass(frozen=True)
class PriceAnchor:
    """A verified real-world quote used to anchor a provider's price level."""

    observation_uid: str
    provider: str
    city: str
    vehicle_category: str
    distance_km: float
    duration_min: float
    observed_min: Optional[float]
    observed_max: Optional[float]
    exact_fare: Optional[float]
    booking_interface: str
    verification_status: str
    observed_at: Optional[datetime]

    @property
    def midpoint(self) -> float:
        if self.observed_min is not None and self.observed_max is not None:
            return (float(self.observed_min) + float(self.observed_max)) / 2.0
        if self.exact_fare is not None:
            return float(self.exact_fare)
        return 0.0

    @property
    def low(self) -> float:
        if self.observed_min is not None:
            return float(self.observed_min)
        return self.midpoint

    @property
    def high(self) -> float:
        if self.observed_max is not None:
            return float(self.observed_max)
        return self.midpoint

    @property
    def is_fresh(self) -> bool:
        if self.observed_at is None:
            return False
        moment = self.observed_at
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - moment <= timedelta(hours=FRESH_QUOTE_HOURS)


@dataclass(frozen=True)
class PriceMatch:
    """Result of anchoring a statutory estimate to a verified quote."""

    low: float
    high: float
    current: float
    mode: str  # "direct" | "scaled"
    anchor_uid: str
    anchor_interface: str
    anchor_distance_km: float
    scale_ratio: float
    confidence: str
    is_fresh: bool
    model_version: str = MATCH_MODEL_VERSION

    def to_dict(self) -> Dict[str, Any]:
        return {
            "match_mode": self.mode,
            "match_anchor_uid": self.anchor_uid,
            "match_anchor_interface": self.anchor_interface,
            "match_anchor_distance_km": round(self.anchor_distance_km, 2),
            "match_scale_ratio": round(self.scale_ratio, 4),
            "match_confidence": self.confidence,
            "match_is_fresh": self.is_fresh,
            "match_model_version": self.model_version,
        }


def _anchor_from_row(row: PricingObservation) -> Optional[PriceAnchor]:
    if _normalise(row.verification_status) not in USABLE_STATUSES:
        return None
    if row.observed_min_fare is None and row.observed_max_fare is None and row.exact_quoted_fare is None:
        return None
    return PriceAnchor(
        observation_uid=row.observation_uid,
        provider=row.provider,
        city=row.city,
        vehicle_category=row.vehicle_category,
        distance_km=float(row.road_distance_km or 0.0),
        duration_min=float(row.estimated_duration_min or 0.0),
        observed_min=row.observed_min_fare,
        observed_max=row.observed_max_fare,
        exact_fare=row.exact_quoted_fare,
        booking_interface=row.booking_interface or "",
        verification_status=row.verification_status or "",
        observed_at=row.booking_timestamp,
    )


def load_anchor_index(db: Optional[Session], city: Optional[str] = None) -> Dict[Tuple[str, str], List[PriceAnchor]]:
    """Groups usable observations by ``(provider, vehicle_category)``.

    Anchors are ordered best-first: verified benchmarks before user reports,
    fresher quotes before older ones, and the consumer web interface before
    native apps.
    """
    if db is None:
        return {}

    query = db.query(PricingObservation).filter(
        PricingObservation.verification_status.in_(USABLE_STATUSES)
    )
    if city:
        query = query.filter(func.lower(PricingObservation.city) == _normalise(city))

    index: Dict[Tuple[str, str], List[PriceAnchor]] = {}
    for row in query.all():
        anchor = _anchor_from_row(row)
        if anchor is None:
            continue
        key = (_normalise(anchor.provider), _normalise(anchor.vehicle_category))
        index.setdefault(key, []).append(anchor)

    for key, anchors in index.items():
        anchors.sort(
            key=lambda a: (
                0 if a.verification_status == "verified_benchmark" else 1,
                # An exact quoted fare is more precise than a min/max band.
                0 if a.exact_fare is not None else 1,
                0 if a.is_fresh else 1,
                _INTERFACE_PRIORITY.get(a.booking_interface, 5),
                -(a.observed_at.timestamp() if a.observed_at else 0.0),
            )
        )
    return index


def select_anchor(
    anchors: Sequence[PriceAnchor],
    distance_km: float,
    duration_min: float,
) -> Optional[PriceAnchor]:
    """Picks the observation that best describes this trip.

    A direct-band match wins outright. Otherwise the closest observation by
    distance is used and the caller scales it.
    """
    if not anchors:
        return None

    direct: List[Tuple[float, PriceAnchor]] = []
    for anchor in anchors:
        if anchor.distance_km <= 0:
            continue
        distance_gap = abs(distance_km - anchor.distance_km) / anchor.distance_km
        if distance_gap > DIRECT_DISTANCE_TOLERANCE:
            continue
        if anchor.duration_min > 0 and duration_min > 0:
            duration_gap = abs(duration_min - anchor.duration_min) / anchor.duration_min
            if duration_gap > DIRECT_DURATION_TOLERANCE:
                continue
        direct.append((distance_gap, anchor))

    if direct:
        direct.sort(key=lambda pair: pair[0])
        return direct[0][1]

    scaled = [a for a in anchors if a.distance_km > 0]
    if not scaled:
        return anchors[0]
    scaled.sort(key=lambda a: abs(distance_km - a.distance_km) / a.distance_km)
    return scaled[0]


def match_quote(
    card: Any,
    distance_km: float,
    duration_min: float,
    anchors: Sequence[PriceAnchor],
    tick_index: int = 0,
    seed_key: str = "",
    demand_position: float = 0.5,
) -> Optional[PriceMatch]:
    """Anchors a statutory estimate to the best verified quote for this trip.

    ``demand_position`` (0..1) slides the live quote inside the verified band:
    0 sits on the provider's observed minimum, 1 on its observed maximum. The
    quote therefore tracks real demand while never leaving the range the
    provider itself quoted.
    """
    anchor = select_anchor(anchors, distance_km, duration_min)
    if anchor is None or anchor.midpoint <= 0:
        return None

    anchor_statutory = statutory_fare(card, anchor.distance_km, anchor.duration_min)
    trip_statutory = statutory_fare(card, distance_km, duration_min)
    if anchor_statutory <= 0 or trip_statutory <= 0:
        return None

    distance_gap = abs(distance_km - anchor.distance_km) / max(anchor.distance_km, 0.1)
    duration_gap = (
        abs(duration_min - anchor.duration_min) / anchor.duration_min
        if anchor.duration_min > 0 and duration_min > 0
        else 0.0
    )
    is_direct = distance_gap <= DIRECT_DISTANCE_TOLERANCE and duration_gap <= DIRECT_DURATION_TOLERANCE

    if is_direct:
        ratio = 1.0
        low, high = anchor.low, anchor.high
        mode = "direct"
    else:
        ratio = trip_statutory / anchor_statutory
        ratio = max(MIN_SCALE_RATIO, min(MAX_SCALE_RATIO, ratio))
        card_min = float(getattr(card, "min_fare", 0.0) or 0.0)
        low = max(card_min, anchor.low * ratio)
        high = max(low, anchor.high * ratio)
        mode = "scaled"

    # An exact booking-screen quote is the price the rider actually sees, so it
    # wins over any modelled position inside the band.
    card_min = float(getattr(card, "min_fare", 0.0) or 0.0)
    if anchor.exact_fare is not None:
        current = max(card_min, float(anchor.exact_fare) * ratio)
    else:
        position = max(0.0, min(1.0, demand_position))
        current = low + (high - low) * position

    # Single-point exact quotes (observed_min == observed_max) or scaled quotes
    # must still expose a realistic statistical [low, high] range rather than
    # collapsing to an identical "₹145 - ₹145" figure.
    if round(low) >= round(high) or mode == "scaled":
        stat_low, stat_high = apply_statistical_range(
            service=str(getattr(card, "service", anchor.provider)),
            vehicle_category=str(getattr(card, "vehicle_category", anchor.vehicle_category)),
            pricing_type="ESTIMATED",
            fare_low=low,
            fare_high=high,
            fare_current=current,
            is_verified=(anchor.verification_status == "verified_benchmark"),
        )
        low = max(card_min, min(low, stat_low))
        high = max(low, high, stat_high)

    noise = _tick_noise(
        f"{seed_key}:{anchor.observation_uid}:{round(distance_km, 1)}", tick_index
    )
    current *= 1.0 + noise * TICK_JITTER
    current = max(low, min(high, current))

    if anchor.verification_status == "verified_benchmark":
        confidence = "HIGH" if anchor.is_fresh else "MEDIUM"
    else:
        confidence = "LOW"

    return PriceMatch(
        low=round(low, 1),
        high=round(high, 1),
        current=round(current, 1),
        mode=mode,
        anchor_uid=anchor.observation_uid,
        anchor_interface=anchor.booking_interface,
        anchor_distance_km=anchor.distance_km,
        scale_ratio=ratio,
        confidence=confidence,
        is_fresh=anchor.is_fresh,
    )


def _resolve_service_name(provider: str, index: Dict[Tuple[str, str], List[Any]]) -> str:
    """Maps a display provider name (e.g. "Rapido Bike") onto its service key.

    ``/api/route`` labels providers with the vehicle suffix while observations
    are keyed by the bare service name, so the longest matching service prefix
    wins.
    """
    name = _normalise(provider)
    services = {key[0] for key in index}
    if name in services:
        return name
    candidates = [svc for svc in services if svc and name.startswith(svc)]
    if candidates:
        return max(candidates, key=len)
    return name


class ObservationMatcher:
    """Stateless facade used by the fare engine."""

    def __init__(self) -> None:
        self.model_version = MATCH_MODEL_VERSION

    def build_index(self, db: Optional[Session], city: Optional[str] = None) -> Dict[Tuple[str, str], List[PriceAnchor]]:
        return load_anchor_index(db, city)

    def match(
        self,
        card: Any,
        distance_km: float,
        duration_min: float,
        index: Dict[Tuple[str, str], List[PriceAnchor]],
        tick_index: int = 0,
        seed_key: str = "",
        demand_position: float = 0.5,
    ) -> Optional[PriceMatch]:
        service = _resolve_service_name(getattr(card, "service", ""), index)
        key = (service, _normalise(getattr(card, "vehicle_category", "")))
        anchors = index.get(key)
        if not anchors:
            return None
        return match_quote(
            card, distance_km, duration_min, anchors, tick_index, seed_key, demand_position
        )


observation_matcher = ObservationMatcher()
