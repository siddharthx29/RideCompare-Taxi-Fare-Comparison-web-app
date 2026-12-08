"""Fail-closed support for a licensed provider-authorized quote gateway.

No consumer app endpoint, web scraping, or reverse-engineered API is used here.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List

import httpx

from backend.app.config import settings

logger = logging.getLogger(__name__)


def fetch_authorized_quotes(
    pickup_lat: float, pickup_lng: float, drop_lat: float, drop_lng: float,
    active_services: List[str],
) -> List[Dict[str, Any]]:
    """Fetch only unexpired, explicitly authorized partner quotes, else return [].

    The gateway response must be {"quotes": [{"service", "ride_type",
    "low", "high", "current", "expires_at", "source"}]} and each source
    must equal ``authorized_provider_api``.
    """
    if not settings.AUTHORIZED_QUOTE_GATEWAY_URL or not settings.AUTHORIZED_QUOTE_GATEWAY_TOKEN:
        return []
    try:
        with httpx.Client(timeout=settings.AUTHORIZED_QUOTE_TIMEOUT_SECONDS) as client:
            response = client.post(
                settings.AUTHORIZED_QUOTE_GATEWAY_URL,
                headers={"Authorization": f"Bearer {settings.AUTHORIZED_QUOTE_GATEWAY_TOKEN}"},
                json={"pickup": {"lat": pickup_lat, "lng": pickup_lng},
                      "drop": {"lat": drop_lat, "lng": drop_lng},
                      "services": active_services},
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Authorized quote gateway unavailable; using estimates: %s", exc)
        return []

    now = datetime.now(timezone.utc)
    valid: List[Dict[str, Any]] = []
    for quote in payload.get("quotes", []) if isinstance(payload, dict) else []:
        try:
            low, high, current = float(quote["low"]), float(quote["high"]), float(quote["current"])
            expires_at = datetime.fromisoformat(str(quote["expires_at"]).replace("Z", "+00:00"))
            if (quote.get("source") == "authorized_provider_api"
                    and quote.get("service") in active_services
                    and low >= 0 and high >= low and low <= current <= high
                    and expires_at.tzinfo is not None and expires_at > now):
                valid.append({**quote, "low": low, "high": high, "current": current})
        except (KeyError, TypeError, ValueError):
            continue
    return valid
