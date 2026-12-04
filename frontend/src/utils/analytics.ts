export type SearchSourceType = 'manual' | 'deep_link' | 'chip';

declare global {
  interface Window {
    gtag?: (...args: unknown[]) => void;
  }
}

export function isInternalDevTraffic(): boolean {
  if (typeof window === 'undefined') return true;
  try {
    const params = new URLSearchParams(window.location.search);
    if (params.get('internal_dev') === 'true') {
      window.localStorage.setItem('rc_internal_dev', '1');
    }
    if (window.location.hostname !== 'ridecompare.world') return true;
    if (window.navigator?.webdriver === true) return true;
    if (window.localStorage.getItem('rc_internal_dev') === '1') return true;
  } catch {
    return true;
  }
  return false;
}

function sendGtagEvent(eventName: string, params: Record<string, string | number>): void {
  if (isInternalDevTraffic()) return;
  if (typeof window !== 'undefined' && typeof window.gtag === 'function') {
    window.gtag('event', eventName, params);
  }
}

export function trackPickupSelected(city: string, locationName: string): void {
  sendGtagEvent('pickup_selected', {
    city: city || 'Unknown',
    location_name: locationName,
  });
}

export function trackDropSelected(city: string, locationName: string): void {
  sendGtagEvent('drop_selected', {
    city: city || 'Unknown',
    location_name: locationName,
  });
}

export function trackFareSearchSubmitted(
  city: string,
  pickup: string,
  drop: string,
  distanceKm: number,
  sourceType: SearchSourceType
): void {
  sendGtagEvent('fare_search_submitted', {
    city: city || 'Unknown',
    pickup,
    drop,
    distance_km: Number(distanceKm.toFixed(2)),
    source_type: sourceType,
  });
}

export function trackProviderRedirectClicked(
  providerName: string,
  vehicleType: string,
  estimatedFare: number,
  city: string
): void {
  sendGtagEvent('provider_redirect_clicked', {
    provider_name: providerName,
    vehicle_type: vehicleType,
    estimated_fare: Math.round(estimatedFare),
    city: city || 'Unknown',
  });
}

export function trackMethodologyExpanded(city: string): void {
  sendGtagEvent('methodology_expanded', {
    city: city || 'Unknown',
  });
}
