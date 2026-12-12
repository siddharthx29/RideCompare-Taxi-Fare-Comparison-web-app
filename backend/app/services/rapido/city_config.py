"""City-specific Rapido availability, regulatory surge caps, and tariff rules."""

from dataclasses import dataclass
from typing import Dict, FrozenSet, Optional, Tuple


@dataclass(frozen=True)
class RapidoCityRule:
    city: str
    state: str
    legal_surge_cap: float
    supported_categories: FrozenSet[str]
    metered_auto_per_km: float
    has_verified_observations: bool = False


class RapidoCityConfiguration:
    """Single source of truth for Rapido city availability and regulatory limits."""

    _ALIASES: Dict[str, str] = {
        "bangalore": "Bengaluru",
        "delhi ncr": "Delhi",
        "new delhi": "Delhi",
        "trivandrum": "Thiruvananthapuram",
        "calicut": "Kozhikode",
        "cochin": "Kochi",
    }

    _RULES: Dict[str, RapidoCityRule] = {
        "Kochi": RapidoCityRule(
            city="Kochi",
            state="Kerala",
            legal_surge_cap=2.0,
            supported_categories=frozenset({"Bike", "Auto", "Auto Priority", "Cab Economy", "Cab Premium", "Cab XL"}),
            metered_auto_per_km=15.0,
            has_verified_observations=True,
        ),
        "Thiruvananthapuram": RapidoCityRule(
            city="Thiruvananthapuram",
            state="Kerala",
            legal_surge_cap=1.5,
            supported_categories=frozenset({"Bike", "Auto"}),
            metered_auto_per_km=15.0,
        ),
        "Kozhikode": RapidoCityRule(
            city="Kozhikode",
            state="Kerala",
            legal_surge_cap=1.5,
            supported_categories=frozenset({"Bike", "Auto"}),
            metered_auto_per_km=15.0,
        ),
        "Bengaluru": RapidoCityRule(
            city="Bengaluru",
            state="Karnataka",
            legal_surge_cap=2.0,
            supported_categories=frozenset({"Bike", "Auto", "Cab", "Cab Economy", "Cab Premium"}),
            metered_auto_per_km=15.0,
        ),
        "Chennai": RapidoCityRule(
            city="Chennai",
            state="Tamil Nadu",
            legal_surge_cap=1.5,
            supported_categories=frozenset({"Bike", "Auto", "Cab"}),
            metered_auto_per_km=12.0,
        ),
        "Hyderabad": RapidoCityRule(
            city="Hyderabad",
            state="Telangana",
            legal_surge_cap=1.5,
            supported_categories=frozenset({"Bike", "Auto", "Cab"}),
            metered_auto_per_km=12.0,
        ),
        "Mumbai": RapidoCityRule(
            city="Mumbai",
            state="Maharashtra",
            legal_surge_cap=1.5,
            supported_categories=frozenset({"Auto", "Cab"}),
            metered_auto_per_km=15.33,
        ),
        "Pune": RapidoCityRule(
            city="Pune",
            state="Maharashtra",
            legal_surge_cap=1.5,
            supported_categories=frozenset({"Auto", "Cab"}),
            metered_auto_per_km=15.0,
        ),
        "Delhi": RapidoCityRule(
            city="Delhi",
            state="Delhi NCR",
            legal_surge_cap=2.0,
            supported_categories=frozenset({"Bike", "Auto", "Cab"}),
            metered_auto_per_km=11.0,
        ),
        "Goa": RapidoCityRule(
            city="Goa",
            state="Goa",
            legal_surge_cap=1.5,
            supported_categories=frozenset({"Auto", "Cab"}),
            metered_auto_per_km=15.0,
        ),
    }

    def canonical_city(self, city: Optional[str]) -> str:
        raw = (city or "").strip()
        return self._ALIASES.get(raw.lower(), raw)

    def get_rule(self, city: Optional[str]) -> Optional[RapidoCityRule]:
        return self._RULES.get(self.canonical_city(city))

    def is_category_supported(self, city: Optional[str], category: Optional[str]) -> bool:
        rule = self.get_rule(city)
        if rule is None:
            return False
        cat_norm = (category or "").strip().lower()
        return any(c.lower() == cat_norm for c in rule.supported_categories)

    def legal_surge_cap(self, city: Optional[str], fallback_cap: float = 1.5) -> float:
        rule = self.get_rule(city)
        return rule.legal_surge_cap if rule is not None else fallback_cap

    def list_supported_cities(self) -> Tuple[str, ...]:
        return tuple(self._RULES.keys())


rapido_city_config = RapidoCityConfiguration()
