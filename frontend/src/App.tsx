import { useState, useEffect, useCallback, useRef, lazy, Suspense } from 'react';
import { Navbar } from './components/Navbar';
import { SearchPanel } from './components/SearchPanel';
import { MapView } from './components/MapView';
import { RideComparison } from './components/RideComparison';
import { About } from './components/About';
import { AppleCarBackdrop } from './components/AppleCarBackdrop';
import { PrivacyPolicyPage, TermsPage, ContactPage } from './components/LegalPages';
import { RoutesIndexPage, RouteDetailPage, BlogIndexPage, BlogPostPage, ProgrammaticLandingPage } from './components/SeoPages';
import { findProgrammaticPage, findRouteBySlug, findPostBySlug, SEO_ROUTES, SEO_POSTS } from './data/seoData';
import type { MapSelectionMode } from './components/MapView';
import { Download, X, Search, BarChart3, Home, Lock, Map as MapIcon } from 'lucide-react';
import type { ComparisonResult, LocationInfo, RouteGeometry, RideProviderDetails } from './types/ride';
import { apiFetch } from './utils/api';
import { reverseGeocodeLocation, detectIpLocation, suggestLocations } from './utils/locationService';
import {
  trackPickupSelected,
  trackDropSelected,
  trackFareSearchSubmitted,
  type SearchSourceType,
} from './utils/analytics';

const PlatformAnalyticsDashboard = lazy(() =>
  import('./components/PlatformAnalyticsDashboard').then((m) => ({ default: m.PlatformAnalyticsDashboard }))
);
const InternalMLDashboard = lazy(() =>
  import('./components/InternalMLDashboard').then((m) => ({ default: m.InternalMLDashboard }))
);
const RateCardAdmin = lazy(() =>
  import('./components/RateCardAdmin').then((m) => ({ default: m.RateCardAdmin }))
);
const FareSurgeTracker = lazy(() =>
  import('./components/FareSurgeTracker').then((m) => ({ default: m.FareSurgeTracker }))
);
const FareIntelligence = lazy(() =>
  import('./components/FareIntelligence').then((m) => ({ default: m.FareIntelligence }))
);
const SeoAdminDashboard = lazy(() =>
  import('./components/SeoAdminDashboard').then((m) => ({ default: m.SeoAdminDashboard }))
);

const MAX_STRAIGHT_LINE_KM = 240;

const SUPPORTED_CITIES: { name: string; coords: [number, number] }[] = [
  { name: 'Kochi', coords: [9.9312, 76.2673] },
  { name: 'Bangalore', coords: [12.9716, 77.5946] },
  { name: 'Mumbai', coords: [19.0760, 72.8777] },
  { name: 'Goa', coords: [15.4909, 73.8278] },
  { name: 'Kolkata', coords: [22.5726, 88.3639] },
  { name: 'London', coords: [51.5074, -0.1278] },
  { name: 'San Francisco', coords: [37.7749, -122.4194] },
  { name: 'Dubai', coords: [25.2048, 55.2708] },
  { name: 'Singapore', coords: [1.3521, 103.8198] },
  { name: 'Tokyo', coords: [35.6762, 139.6503] },
];

interface QuickRouteChip {
  label: string;
  pickup: LocationInfo;
  drop: LocationInfo;
  city: string;
}

const POPULAR_CITY_ROUTES: Record<string, QuickRouteChip[]> = {
  Bangalore: [
    {
      label: 'Indiranagar → Koramangala',
      city: 'Bangalore',
      pickup: { label: 'Indiranagar, Bengaluru', lat: 12.9784, lng: 77.6408 },
      drop: { label: 'Koramangala, Bengaluru', lat: 12.9352, lng: 77.6245 },
    },
    {
      label: 'BLR Airport → Whitefield',
      city: 'Bangalore',
      pickup: { label: 'Kempegowda International Airport (BLR)', lat: 13.1986, lng: 77.7066 },
      drop: { label: 'Whitefield (ITPL), Bengaluru', lat: 12.9850, lng: 77.7366 },
    },
    {
      label: 'MG Road → Electronic City',
      city: 'Bangalore',
      pickup: { label: 'MG Road, Bengaluru', lat: 12.9756, lng: 77.6066 },
      drop: { label: 'Electronic City, Bengaluru', lat: 12.8452, lng: 77.6602 },
    },
  ],
  Kochi: [
    {
      label: 'Ernakulam Jn → Edappally',
      city: 'Kochi',
      pickup: { label: 'Ernakulam Junction Railway Station', lat: 9.9685, lng: 76.2908 },
      drop: { label: 'Edappally, Kochi', lat: 10.0261, lng: 76.3088 },
    },
    {
      label: 'COK Airport → Fort Kochi',
      city: 'Kochi',
      pickup: { label: 'Cochin International Airport (COK)', lat: 10.1520, lng: 76.4019 },
      drop: { label: 'Fort Kochi', lat: 9.9658, lng: 76.2421 },
    },
    {
      label: 'Ernakulam → Kakkanad Infopark',
      city: 'Kochi',
      pickup: { label: 'Ernakulam South, Kochi', lat: 9.9685, lng: 76.2908 },
      drop: { label: 'Infopark Kakkanad, Kochi', lat: 10.0102, lng: 76.3627 },
    },
  ],
  Mumbai: [
    {
      label: 'Bandra → Andheri West',
      city: 'Mumbai',
      pickup: { label: 'Bandra West, Mumbai', lat: 19.0596, lng: 72.8295 },
      drop: { label: 'Andheri West, Mumbai', lat: 19.1136, lng: 72.8697 },
    },
    {
      label: 'CSMIA T2 → BKC',
      city: 'Mumbai',
      pickup: { label: 'Mumbai Airport T2 (CSMIA)', lat: 19.0896, lng: 72.8656 },
      drop: { label: 'Bandra Kurla Complex (BKC)', lat: 19.0653, lng: 72.8682 },
    },
    {
      label: 'Dadar → Lower Parel',
      city: 'Mumbai',
      pickup: { label: 'Dadar, Mumbai', lat: 19.0178, lng: 72.8478 },
      drop: { label: 'Lower Parel, Mumbai', lat: 18.9977, lng: 72.8295 },
    },
  ],
  Goa: [
    {
      label: 'Mopa Airport → Calangute',
      city: 'Goa',
      pickup: { label: 'Mopa Airport (GOX), North Goa', lat: 15.7380, lng: 73.8685 },
      drop: { label: 'Calangute Beach, Goa', lat: 15.5439, lng: 73.7553 },
    },
    {
      label: 'Dabolim Airport → Baga',
      city: 'Goa',
      pickup: { label: 'Dabolim Airport (GOI), Goa', lat: 15.3808, lng: 73.8314 },
      drop: { label: 'Baga Beach, North Goa', lat: 15.5553, lng: 73.7517 },
    },
    {
      label: 'Panaji → Margao',
      city: 'Goa',
      pickup: { label: 'Panaji, Goa', lat: 15.4909, lng: 73.8278 },
      drop: { label: 'Margao, South Goa', lat: 15.2832, lng: 73.9862 },
    },
  ],
  Kolkata: [
    {
      label: 'CCU Airport → Park Street',
      city: 'Kolkata',
      pickup: { label: 'Kolkata Airport (CCU)', lat: 22.6547, lng: 88.4467 },
      drop: { label: 'Park Street, Kolkata', lat: 22.5535, lng: 88.3507 },
    },
    {
      label: 'Howrah → Salt Lake Sec V',
      city: 'Kolkata',
      pickup: { label: 'Howrah Junction, Kolkata', lat: 22.5839, lng: 88.3426 },
      drop: { label: 'Salt Lake Sector V, Kolkata', lat: 22.5735, lng: 88.4331 },
    },
  ],
};

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
}

function haversineKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371;
  const dLat = (lat2 - lat1) * (Math.PI / 180);
  const dLon = (lon2 - lon1) * (Math.PI / 180);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1 * (Math.PI / 180)) * Math.cos(lat2 * (Math.PI / 180)) * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function App() {
  const [darkMode, setDarkMode] = useState(() => {
    if (typeof window === 'undefined') return true;
    const saved = localStorage.getItem('ridecompare.theme');
    return saved ? saved === 'dark' : true;
  });
  const [showAdmin, setShowAdmin] = useState(() => {
    if (typeof window === 'undefined') return false;
    const params = new URLSearchParams(window.location.search);
    return params.get('admin') === 'ml' || params.get('tab') === 'ml' || params.get('admin') === 'true' || params.get('view') === 'admin';
  });
  const [showSurgeTracker, setShowSurgeTracker] = useState(() => {
    if (typeof window === 'undefined') return false;
    return new URLSearchParams(window.location.search).get('view') === 'surge';
  });
  const [showFareIntelligence, setShowFareIntelligence] = useState(false);
  const [showAbout, setShowAbout] = useState(false);
  const [showMobileMap, setShowMobileMap] = useState(false);
  const [currentPath, setCurrentPath] = useState(() =>
    typeof window === 'undefined' ? '/' : window.location.pathname.replace(/\/+$/, '') || '/'
  );

  const [pendingQueryHydration, setPendingQueryHydration] = useState<string>(() =>
    typeof window === 'undefined' ? '' : window.location.search
  );

  const navigateTo = useCallback((path: string) => {
    if (typeof window !== 'undefined') {
      const parsed = new URL(path, window.location.origin);
      const normalized = parsed.pathname.replace(/\/+$/, '') || '/';
      const fullTarget = `${normalized}${parsed.search}`;
      if (`${window.location.pathname.replace(/\/+$/, '') || '/'}${window.location.search}` !== fullTarget) {
        window.history.pushState({}, '', fullTarget);
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }
      setCurrentPath(normalized);
      if (parsed.search) {
        setPendingQueryHydration(parsed.search);
      }
      return;
    }
    const normalized = path.split('?')[0].replace(/\/+$/, '') || '/';
    setCurrentPath(normalized);
  }, []);

  useEffect(() => {
    const onPopState = () => {
      setCurrentPath(window.location.pathname.replace(/\/+$/, '') || '/');
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);
  const [adminTab, setAdminTab] = useState<'rate-cards' | 'analytics' | 'seo' | 'ml'>(() => {
    if (typeof window === 'undefined') return 'rate-cards';
    const params = new URLSearchParams(window.location.search);
    if (params.get('admin') === 'ml' || params.get('tab') === 'ml') return 'ml';
    if (params.get('tab') === 'analytics') return 'analytics';
    if (params.get('tab') === 'seo') return 'seo';
    return 'rate-cards';
  });
  const [loading, setLoading] = useState(false);
  const [distanceError, setDistanceError] = useState<string | null>(null);

  const [searchId, setSearchId] = useState<number | null>(null);
  const [sourceLoc, setSourceLoc] = useState<LocationInfo | null>(null);
  const [destLoc, setDestLoc] = useState<LocationInfo | null>(null);
  const [mapCenter, setMapCenter] = useState<[number, number] | null>(null);
  const [currentLocationCoords, setCurrentLocationCoords] = useState<[number, number] | null>(null);
  const [selectedCity, setSelectedCity] = useState<string>('Near Me');
  const [mapSelectionMode, setMapSelectionMode] = useState<MapSelectionMode>(null);

  const applyDetectedLocation = useCallback(async (latitude: number, longitude: number, fallbackLabel?: string) => {
    setMapCenter([latitude, longitude]);
    setCurrentLocationCoords([latitude, longitude]);
    setSelectedCity('Near Me');
    try {
      const resolved = await reverseGeocodeLocation(latitude, longitude);
      const isGenericCoordLabel = resolved?.label?.startsWith('Location (');
      setSourceLoc(
        resolved && !(isGenericCoordLabel && fallbackLabel)
          ? resolved
          : {
              label: fallbackLabel || resolved?.label || `Current Location (${latitude.toFixed(4)}, ${longitude.toFixed(4)})`,
              lat: latitude,
              lng: longitude,
              address: resolved?.address || {}
            }
      );
    } catch {
      setSourceLoc({
        label: fallbackLabel || `Current Location (${latitude.toFixed(4)}, ${longitude.toFixed(4)})`,
        lat: latitude,
        lng: longitude,
        address: {}
      });
    }
  }, []);

  const detectCurrentLocation = useCallback(() => {
    const fallbackToIp = async () => {
      const ipLoc = await detectIpLocation();
      if (ipLoc) {
        await applyDetectedLocation(ipLoc.lat, ipLoc.lng, ipLoc.label);
      }
    };

    if (typeof navigator === 'undefined' || !('geolocation' in navigator)) {
      void fallbackToIp();
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        void applyDetectedLocation(pos.coords.latitude, pos.coords.longitude);
      },
      () => {
        void fallbackToIp();
      },
      { enableHighAccuracy: true, timeout: 6000 }
    );
  }, [applyDetectedLocation]);
  const [routeGeometry, setRouteGeometry] = useState<RouteGeometry | null>(null);
  const [comparison, setComparison] = useState<ComparisonResult | null>(null);
  const [searchPanelKey, setSearchPanelKey] = useState(0);
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [showInstallBanner, setShowInstallBanner] = useState(false);
  const lastSearchedRoute = useRef('');

  useEffect(() => {
    const elements = document.querySelectorAll('.scroll-reveal');
    if (!elements.length || typeof IntersectionObserver === 'undefined') return;
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
          }
        });
      },
      { threshold: 0.12 }
    );
    elements.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, [currentPath, comparison, showAbout, showAdmin, showFareIntelligence, showSurgeTracker]);

  // Real-time SEO title, meta description, Open Graph & canonical updater
  useEffect(() => {
    if (typeof document === 'undefined') return;
    const siteUrl = 'https://ridecompare.world';
    let title = 'RideCompare — Compare Uber, Ola, Rapido, Namma Yatri & Local Taxi Fares';
    let description = 'Compare real-time cab, auto, and bike fare estimates, ETAs, and surge caps across Uber, Ola, Rapido, Namma Yatri, inDrive, Bolt, and Grab in India and worldwide.';
    let canonicalPath = currentPath === '/' ? '/' : currentPath;

    if (currentPath === '/privacy-policy') {
      title = 'Privacy Policy | RideCompare';
      description = 'Learn how RideCompare handles location lookups, analytics, and advertising cookies.';
    } else if (currentPath === '/terms') {
      title = 'Terms of Service | RideCompare';
      description = 'Terms of Service and independent fare comparison disclaimer for RideCompare.';
    } else if (currentPath === '/contact') {
      title = 'Contact Us | RideCompare';
      description = 'Get in touch with the RideCompare team for fare corrections, partnerships, or support.';
    } else if (currentPath === '/routes') {
      title = 'Popular Taxi & Airport Route Fares Across India & Worldwide | RideCompare';
      description = 'Browse estimated cab, auto, and airport transfer fare ranges for popular corridors in Bengaluru, Kochi, Mumbai, Delhi, London, Singapore, and Dubai.';
    } else if (currentPath.startsWith('/routes/')) {
      const route = findRouteBySlug(currentPath.replace('/routes/', ''));
      if (route) {
        title = route.title;
        description = route.metaDescription;
      }
    } else if (currentPath === '/blog') {
      title = 'RideCompare Fare Guides — Surge Pricing, Airport Cabs & Commute Tips';
      description = 'In-depth guides on taxi fare calculation, surge pricing caps, airport pickup tips, and comparing Uber, Ola, Rapido, and Namma Yatri.';
    } else if (currentPath.startsWith('/blog/')) {
      const post = findPostBySlug(currentPath.replace('/blog/', ''));
      if (post) {
        title = `${post.title} | RideCompare`;
        description = post.excerpt;
      }
    } else {
      const prog = findProgrammaticPage(currentPath);
      if (prog) {
        title = prog.title;
        description = prog.metaDescription;
      } else if (currentPath === '/about' || showAbout) {
        title = 'About RideCompare — Transparent Ride Fare Comparison';
        description = 'Discover how RideCompare estimates cab and auto fares using statutory rate cards, OSRM routing, and legal surge caps without scraping.';
      } else if (showFareIntelligence) {
        title = 'Fare Intelligence & Price Trends | RideCompare';
        description = 'Analyze historical cab fare trends, peak surge windows, and demand pressure across major cities.';
      } else if (showSurgeTracker) {
        title = 'Live Surge Tracker & Demand Map | RideCompare';
        description = 'Track real-time surge pricing windows and demand pressure across urban ride-hailing corridors.';
      } else if (comparison && sourceLoc && destLoc) {
        const fromName = sourceLoc.label.split(',')[0].trim();
        const toName = destLoc.label.split(',')[0].trim();
        const best = comparison.providers?.[0];
        const sym = comparison.currencySymbol || '₹';
        const bestSnippet = best ? ` Cheapest: ${best.provider} (${sym}${best.low ?? best.estimatedFare}).` : '';
        title = `${fromName} to ${toName} Cab & Auto Fares (${comparison.distanceKm} km) | RideCompare`;
        description = `Live fare estimates from ${fromName} to ${toName} (${comparison.distanceKm} km, ~${Math.round(comparison.durationMins)} min) in ${comparison.detectedCity || 'your city'}.${bestSnippet}`;
      } else if (selectedCity && selectedCity !== 'Near Me') {
        title = `${selectedCity} Cab, Auto & Bike Fare Comparison | RideCompare`;
        description = `Compare estimated Uber, Ola, Rapido, Namma Yatri, and local metered taxi fares in ${selectedCity} with live route distance and surge caps.`;
      }
    }

    document.title = title;
    const setMeta = (selector: string, attr: 'name' | 'property', key: string, value: string) => {
      let el = document.querySelector<HTMLMetaElement>(selector);
      if (!el) {
        el = document.createElement('meta');
        el.setAttribute(attr, key);
        document.head.appendChild(el);
      }
      el.setAttribute('content', value);
    };
    setMeta('meta[name="description"]', 'name', 'description', description);
    setMeta('meta[property="og:title"]', 'property', 'og:title', title);
    setMeta('meta[property="og:description"]', 'property', 'og:description', description);
    setMeta('meta[property="og:url"]', 'property', 'og:url', `${siteUrl}${canonicalPath}`);
    setMeta('meta[name="twitter:title"]', 'name', 'twitter:title', title);
    setMeta('meta[name="twitter:description"]', 'name', 'twitter:description', description);

    let canonicalEl = document.querySelector<HTMLLinkElement>('link[rel="canonical"]');
    if (!canonicalEl) {
      canonicalEl = document.createElement('link');
      canonicalEl.setAttribute('rel', 'canonical');
      document.head.appendChild(canonicalEl);
    }
    canonicalEl.setAttribute('href', `${siteUrl}${canonicalPath}`);
  }, [currentPath, showAbout, showFareIntelligence, showSurgeTracker, selectedCity, sourceLoc, destLoc, comparison]);

  const handleMapLocationSelect = useCallback(async (
    mode: Exclude<MapSelectionMode, null>,
    coords: [number, number]
  ) => {
    const [lat, lng] = coords;
    if (!Number.isFinite(lat) || !Number.isFinite(lng) || lat < -90 || lat > 90 || lng < -180 || lng > 180) {
      return;
    }

    const immediateLoc: LocationInfo = {
      label: `${lat.toFixed(5)}, ${lng.toFixed(5)}`,
      lat,
      lng,
      address: {}
    };

    if (mode === 'pickup') {
      setSourceLoc(immediateLoc);
    } else {
      setDestLoc(immediateLoc);
    }

    let resolved = immediateLoc;
    try {
      const location = await reverseGeocodeLocation(lat, lng);
      if (location) {
        resolved = location;
        if (mode === 'pickup') {
          setSourceLoc(resolved);
        } else {
          setDestLoc(resolved);
        }
      }
    } catch {
      // Keep coordinate fallback when reverse geocoding is unavailable
    } finally {
      setMapSelectionMode(null);
    }

    // If user already has both pins and is viewing comparison results, refresh prices automatically
    const nextSource = mode === 'pickup' ? resolved : sourceLoc;
    const nextDest = mode === 'destination' ? resolved : destLoc;
    if (comparison && nextSource && nextDest) {
      void handleSearch(nextSource, nextDest);
    }
  }, [comparison, sourceLoc, destLoc]);

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      root.classList.remove('light');
    } else {
      root.classList.remove('dark');
      root.classList.add('light');
    }
    root.style.colorScheme = darkMode ? 'dark' : 'light';
    localStorage.setItem('ridecompare.theme', darkMode ? 'dark' : 'light');
  }, [darkMode]);

  useEffect(() => {
    const handler = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
      setShowInstallBanner(true);
    };
    window.addEventListener('beforeinstallprompt', handler);
    return () => window.removeEventListener('beforeinstallprompt', handler);
  }, []);

  const handleSearch = useCallback(async (
    source: LocationInfo,
    dest: LocationInfo,
    departAt?: string,
    sourceType: SearchSourceType = 'manual'
  ) => {
    lastSearchedRoute.current = `${source.lat},${source.lng}->${dest.lat},${dest.lng}`;
    const straightLineKm = haversineKm(source.lat, source.lng, dest.lat, dest.lng);
    if (straightLineKm > MAX_STRAIGHT_LINE_KM) {
      const estRoadKm = Math.round(straightLineKm * 1.25);
      setDistanceError(
        `This route is too far for on-demand taxi comparison (estimated road distance ~${estRoadKm} km). ` +
        `Please choose destinations within 300 km of each other.`
      );
      setSourceLoc(source);
      setDestLoc(dest);
      return;
    }

    setDistanceError(null);
    setLoading(true);
    setSourceLoc(source);
    setDestLoc(dest);
    setRouteGeometry(null);
    setComparison(null);
    setSearchId(null);

    try {
      // 1. Query Statutory Fare & Availability Engine (/api/estimate)
      const estimateRes = await apiFetch('/api/estimate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pickup: { lat: source.lat, lng: source.lng, address: source.label },
          drop: { lat: dest.lat, lng: dest.lng, address: dest.label },
          depart_at: departAt || new Date().toISOString()
        })
      });

      if (estimateRes.status === 422) {
        const errPayload = await estimateRes.json().catch(() => ({}));
        const msg = errPayload.detail?.message || errPayload.message || 'Ride services are not available in this area.';
        setDistanceError(msg);
        setComparison(null);
        setLoading(false);
        return;
      }

      if (!estimateRes.ok) {
        const errPayload = await estimateRes.json().catch(() => ({}));
        const msg = errPayload.detail?.message || errPayload.detail || errPayload.message || 'Failed to estimate ride fares.';
        setDistanceError(typeof msg === 'string' ? msg : JSON.stringify(msg));
        setComparison(null);
        setLoading(false);
        return;
      }

      const data = await estimateRes.json();

      const providersList: RideProviderDetails[] = (data.available_services || []).map((s: any) => {
        const baseService = String(s.service || 'Ride').trim();
        const rideType = String(s.ride_type || s.vehicle_category || 'Cab').trim();
        const baseLower = baseService.toLowerCase();
        const rideLower = rideType.toLowerCase();
        const displayName = rideLower.includes(baseLower)
          ? rideType
          : baseLower.includes(rideLower)
            ? baseService
            : `${baseService} ${rideType}`;
        return {
        provider: displayName,
        vehicleType: s.vehicle_category || 'Cab',
        distanceKm: data.distance_km,
        etaMinutes: s.eta_minutes || 5,
        actualFare: s.realtime_rate || null,
        estimatedFare: s.realtime_rate || Math.round((s.low + s.high) / 2),
        fareMin: s.low,
        fareMax: s.high,
        fare_min: s.low,
        fare_max: s.high,
        low: s.low,
        high: s.high,
        realtime_rate: s.realtime_rate || Math.round((s.low + s.high) / 2),
        current_surge: s.current_surge || 1.0,
        currency: s.currency,
        currencySymbol: s.currency_symbol || '₹',
        surgeMultiplier: s.current_surge || s.surge_high || 1.0,
        legal_surge_cap: s.legal_surge_cap,
        costPerKm: Math.round(s.low / Math.max(1, data.distance_km)),
        costPerMin: Math.round(s.low / Math.max(1, data.duration_min)),
        baseFare: 0,
        distanceFare: 0,
        durationFare: 0,
        platformFee: 0,
        tollEstimate: 0,
        appDeepLink: s.deeplink,
        deeplink: s.deeplink,
        webLink: s.web_link,
        isCheapest: s.is_cheapest,
        isFastest: s.is_fastest,
        isMostEfficient: false,
        isBestValue: s.is_cheapest,
        rate_card_verified_at: s.rate_card_verified_at,
        is_verified: s.is_verified,
        eligibility: 'DIRECT'
      };
      });

      const compResult: ComparisonResult = {
        distanceKm: data.distance_km,
        durationMins: data.duration_min,
        detectedCity: data.region_name || data.region,
        state: data.state,
        country: data.country,
        currency: providersList[0]?.currency || 'INR',
        currencySymbol: providersList[0]?.currencySymbol || '₹',
        isServiceable: data.reason_code !== 'OUT_OF_COVERAGE',
        message: data.notice || (data.fallback?.type === 'auto' ? data.fallback.message : undefined),
        notice: data.notice,
        reason_code: data.reason_code,
        fallback: data.fallback,
        disclaimer: data.disclaimer || 'Actual fare is shown in the app and may differ due to live demand, traffic, tolls and taxes.',
        surgeRuleName: data.available_services?.[0]?.surge_period || 'Statutory Fare Engine',
        straightLineDistance: data.distance_km,
        detourDistance: 0,
        pricingRegime: 'Regulated Transport Rate Cards & Surge Caps',
        fareSpread: providersList.length > 1
          ? Math.max(0, (providersList[providersList.length - 1].high || 0) - (providersList[0].low || 0))
          : 0,
        spreadPercentage: 0,
        providers: providersList,
        directProviders: providersList,
        recommendations: {
          cheapest: providersList[0]?.provider || '',
          fastest: providersList.find(p => p.isFastest)?.provider || providersList[0]?.provider || '',
          mostEfficient: providersList[0]?.provider || '',
          bestValue: providersList[0]?.provider || '',
          recommendationReason: 'Prices estimated from statutory rate cards and legal aggregator caps.',
          distanceAdvantage: '',
          timeAdvantage: '',
          costAdvantage: ''
        },
        insights: [
          `Fares computed from verified rate cards under ${data.region_name || 'Regional'} transport guidelines.`,
          `Legal surge capped strictly at ${data.legal_surge_cap || 2.0}x base rate.`
        ]
      };

      setComparison(compResult);

      // Sync shareable deep-link query params without cluttering history
      if (typeof window !== 'undefined' && currentPath === '/') {
        const nextParams = new URLSearchParams();
        nextParams.set('pickup', source.label.split(',')[0].trim());
        nextParams.set('drop', dest.label.split(',')[0].trim());
        const cityVal = data.region_name || data.region || selectedCity;
        if (cityVal && cityVal !== 'Near Me') {
          nextParams.set('city', String(cityVal).toLowerCase());
        }
        window.history.replaceState({}, '', `/?${nextParams.toString()}`);
      }

      trackFareSearchSubmitted(
        data.region_name || data.region || selectedCity || 'Unknown',
        source.label,
        dest.label,
        Number(data.distance_km || 0),
        sourceType
      );

      // 2. Fetch turn-by-turn geometry for the map
      try {
        const routeRes = await apiFetch(`/api/route?start=${source.lng},${source.lat}&end=${dest.lng},${dest.lat}`);
        if (routeRes.ok) {
          const routeData = await routeRes.json();
          if (routeData.geometry) {
            setRouteGeometry(routeData.geometry as RouteGeometry);
          }
        }
      } catch {
        setRouteGeometry({
          type: 'LineString',
          coordinates: [
            [source.lng, source.lat],
            [dest.lng, dest.lat]
          ]
        });
      }
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : '';
      const isNetworkFailure = !errMsg || errMsg.includes('Network Connection Error') || errMsg.includes('HTTP error! status: 5');
      setDistanceError(
        isNetworkFailure
          ? `Fare search could not be completed: ${errMsg || 'the service is unavailable'}. Please check your internet connection or try again.`
          : errMsg
      );
      setComparison(null);
      setRouteGeometry(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const searchStr = pendingQueryHydration || window.location.search;
    const params = new URLSearchParams(searchStr);

    const flat = Number(params.get('flat'));
    const flng = Number(params.get('flng'));
    const from = params.get('from');
    if (Number.isFinite(flat) && Number.isFinite(flng) && from) {
      const src: LocationInfo = { label: from, lat: flat, lng: flng };
      setSourceLoc(src);
      setMapCenter([flat, flng]);
      const tlat = Number(params.get('tlat'));
      const tlng = Number(params.get('tlng'));
      const to = params.get('to');
      if (Number.isFinite(tlat) && Number.isFinite(tlng) && to) {
        const dst: LocationInfo = { label: to, lat: tlat, lng: tlng };
        setDestLoc(dst);
        void handleSearch(src, dst, undefined, 'deep_link');
      }
      return;
    }

    const pickupQuery = params.get('pickup')?.trim();
    const dropQuery = params.get('drop')?.trim();
    const cityParam = params.get('city')?.trim();

    if (cityParam) {
      const normalizedCity = cityParam.toLowerCase() === 'bengaluru' || cityParam.toLowerCase() === 'karnataka'
        ? 'Bangalore'
        : cityParam.toLowerCase() === 'kerala'
          ? 'Kochi'
          : cityParam.toLowerCase() === 'maharashtra'
            ? 'Mumbai'
            : cityParam.toLowerCase() === 'west bengal'
              ? 'Kolkata'
              : cityParam;
      const matched = SUPPORTED_CITIES.find(
        (c) => c.name.toLowerCase() === normalizedCity.toLowerCase()
      );
      if (matched) {
        setSelectedCity(matched.name);
        setMapCenter(matched.coords);
      }
    }

    if (pickupQuery && dropQuery) {
      let cancelled = false;
      (async () => {
        try {
          const cityBias = cityParam ? `, ${cityParam}` : '';
          const [pList, dList] = await Promise.all([
            suggestLocations(pickupQuery.includes(',') ? pickupQuery : `${pickupQuery}${cityBias}`),
            suggestLocations(dropQuery.includes(',') ? dropQuery : `${dropQuery}${cityBias}`),
          ]);
          const src = pList[0] || (await suggestLocations(pickupQuery))[0];
          const dst = dList[0] || (await suggestLocations(dropQuery))[0];
          if (!cancelled && src && dst) {
            setMapCenter([src.lat, src.lng]);
            void handleSearch(src, dst, undefined, 'deep_link');
          }
        } catch {
          // Ignore resolution failure
        }
      })();
      return () => {
        cancelled = true;
      };
    }

    if (!pendingQueryHydration) {
      detectCurrentLocation();
    }
  }, [pendingQueryHydration, detectCurrentLocation, handleSearch]);


  useEffect(() => {
    if (sourceLoc && destLoc) {
      const routeKey = `${sourceLoc.lat},${sourceLoc.lng}->${destLoc.lat},${destLoc.lng}`;
      if (lastSearchedRoute.current !== routeKey) {
        lastSearchedRoute.current = routeKey;
        handleSearch(sourceLoc, destLoc);
      }
    }
  }, [sourceLoc, destLoc, handleSearch]);

  const handleInstallApp = async () => {
    if (!deferredPrompt) return;
    await deferredPrompt.prompt();
    setDeferredPrompt(null);
    setShowInstallBanner(false);
  };

  const handleBookingRedirect = async (provider: string, fare: number) => {
    try {
      await apiFetch('/api/redirect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ searchId, provider, fare })
      });
    } catch (error) {
      console.error('Failed logging redirect click:', error);
    }
  };

  const resetSearch = () => {
    setSourceLoc(null);
    setDestLoc(null);
    setRouteGeometry(null);
    setComparison(null);
    setSearchId(null);
    lastSearchedRoute.current = '';
    setSearchPanelKey((key) => key + 1);
    setDistanceError(null);
  };

  return (
    <div className="relative min-h-screen flex flex-col transition-all">
      <AppleCarBackdrop darkMode={darkMode} />
      <Navbar
        darkMode={darkMode}
        toggleDarkMode={() => setDarkMode(!darkMode)}
        showAdmin={showAdmin}
        setShowAdmin={setShowAdmin}
        showSurgeTracker={showSurgeTracker}
        setShowSurgeTracker={setShowSurgeTracker}
        showFareIntelligence={showFareIntelligence}
        setShowFareIntelligence={setShowFareIntelligence}
        showAbout={showAbout}
        setShowAbout={setShowAbout}
        currentPath={currentPath}
        onNavigate={navigateTo}
        onLogoClick={() => {
          setShowAdmin(false);
          setShowSurgeTracker(false);
          setShowFareIntelligence(false);
          setShowAbout(false);
          navigateTo('/');
          resetSearch();
        }}
      />

      <main className={`flex-1 w-full flex flex-col mb-16 md:mb-0 ${showSurgeTracker ? 'pt-16' : 'max-w-7xl mx-auto px-4 pt-20 pb-6 md:px-10 md:pt-24 md:pb-10 gap-4 md:gap-8'}`}>
        {showInstallBanner && (
          <div className="w-full border border-[var(--border-color)] bg-[var(--bg-secondary)] text-[var(--text-primary)] p-4 rounded-xl flex items-center justify-between shadow-sm animate-fade-in">
            <div className="flex items-center gap-3">
              <div>
                <p className="font-bold text-sm">Install RideCompare App</p>
                <p className="text-[10px] text-[var(--text-secondary)] font-medium">Quick fare lookups from your device home screen.</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={handleInstallApp}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-[var(--accent-color)] text-white font-bold text-xs rounded-lg hover:bg-[var(--accent-hover)] transition-colors cursor-pointer"
              >
                <Download size={12} /> Install
              </button>
              <button
                onClick={() => setShowInstallBanner(false)}
                className="p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-primary)] rounded-lg transition-colors cursor-pointer"
              >
                <X size={16} />
              </button>
            </div>
          </div>
        )}

        {currentPath === '/about' ? (
          <About />
        ) : currentPath === '/privacy-policy' ? (
          <PrivacyPolicyPage onNavigate={navigateTo} />
        ) : currentPath === '/terms' ? (
          <TermsPage onNavigate={navigateTo} />
        ) : currentPath === '/contact' ? (
          <ContactPage onNavigate={navigateTo} />
        ) : currentPath === '/routes' ? (
          <RoutesIndexPage onNavigate={navigateTo} />
        ) : currentPath.startsWith('/routes/') ? (
          <RouteDetailPage slug={currentPath.replace('/routes/', '')} onNavigate={navigateTo} />
        ) : currentPath === '/blog' ? (
          <BlogIndexPage onNavigate={navigateTo} />
        ) : currentPath.startsWith('/blog/') ? (
          <BlogPostPage slug={currentPath.replace('/blog/', '')} onNavigate={navigateTo} />
        ) : findProgrammaticPage(currentPath) ? (
          <ProgrammaticLandingPage pathname={currentPath} onNavigate={navigateTo} />
        ) : showAbout ? (
          <About />
        ) : showFareIntelligence ? (
          <Suspense fallback={<div className="p-8 text-center text-xs text-[var(--text-secondary)]">Loading Fare Intelligence...</div>}>
            <FareIntelligence />
          </Suspense>
        ) : showSurgeTracker ? (
          <Suspense fallback={<div className="p-8 text-center text-xs text-[var(--text-secondary)]">Loading Surge Tracker...</div>}>
            <FareSurgeTracker />
          </Suspense>
        ) : showAdmin ? (
          <div className="space-y-4">
            <div className="glass-panel p-6 rounded-2xl">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 mb-4 border-b border-[var(--border-color)] gap-3">
                <div className="flex items-center gap-2 flex-wrap">
                  <button
                    onClick={() => setAdminTab('rate-cards')}
                    className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${adminTab === 'rate-cards'
                        ? 'bg-emerald-600 text-white'
                        : 'bg-[var(--bg-secondary)] text-[var(--text-secondary)] border border-[var(--border-color)] hover:text-white'
                      }`}
                  >
                    Statutory Rate Cards & Statuses
                  </button>
                  <button
                    onClick={() => setAdminTab('analytics')}
                    className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${adminTab === 'analytics'
                        ? 'bg-emerald-600 text-white'
                        : 'bg-[var(--bg-secondary)] text-[var(--text-secondary)] border border-[var(--border-color)] hover:text-white'
                      }`}
                  >
                    Platform Analytics
                  </button>
                  <button
                    onClick={() => setAdminTab('seo')}
                    className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer ${adminTab === 'seo'
                        ? 'bg-emerald-600 text-white'
                        : 'bg-[var(--bg-secondary)] text-[var(--text-secondary)] border border-[var(--border-color)] hover:text-white'
                      }`}
                  >
                    SEO Growth Engine
                  </button>
                  <button
                    onClick={() => {
                      const pin = window.prompt("Enter Internal Developer Passcode:");
                      if (pin === "admin" || pin === "dev123" || pin === "ridecompare") {
                        setAdminTab('ml');
                      } else if (pin !== null) {
                        alert("Access denied. Invalid credentials.");
                      }
                    }}
                    className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-all cursor-pointer flex items-center gap-1 ${adminTab === 'ml'
                        ? 'bg-emerald-600 text-white'
                        : 'bg-[var(--bg-secondary)] text-[var(--text-secondary)] border border-[var(--border-color)] hover:text-white'
                      }`}
                  >
                    <Lock size={11} /> Model Telemetry
                  </button>
                </div>
                <button
                  onClick={() => setShowAdmin(false)}
                  className="text-xs font-bold text-indigo-600 dark:text-indigo-400 hover:underline px-2 py-1 cursor-pointer"
                >
                  ← Return to Fare Comparison
                </button>
              </div>

              <Suspense fallback={<div className="p-6 text-center text-xs text-[var(--text-secondary)]">Loading dashboard...</div>}>
                {adminTab === 'rate-cards' ? (
                  <RateCardAdmin />
                ) : adminTab === 'analytics' ? (
                  <PlatformAnalyticsDashboard />
                ) : adminTab === 'seo' ? (
                  <SeoAdminDashboard />
                ) : (
                  <InternalMLDashboard onExit={() => setAdminTab('rate-cards')} />
                )}
              </Suspense>
            </div>
          </div>
        ) : (
          <div>
            {!comparison && !loading ? (
              <div className="space-y-4">
                <div className="flex items-center gap-2 overflow-x-auto pb-1">
                  <button
                    type="button"
                    onClick={detectCurrentLocation}
                    className={`inline-flex items-center gap-1.5 shrink-0 rounded-full border px-3 py-1.5 text-xs font-bold transition-colors cursor-pointer ${
                      selectedCity === 'Near Me'
                        ? 'border-[var(--accent-color)] bg-[var(--accent-color)] text-white'
                        : 'border-[var(--glass-border)] bg-[var(--bg-secondary)] text-[var(--text-primary)] hover:border-[var(--accent-color)]'
                    }`}
                  >
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2.2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="h-3.5 w-3.5 shrink-0"
                    >
                      <path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z" />
                      <circle cx="12" cy="10" r="3" />
                    </svg>
                    <span>My Location</span>
                  </button>
                  {SUPPORTED_CITIES.map((city) => (
                    <button
                      key={city.name}
                      type="button"
                      onClick={() => {
                        setSelectedCity(city.name);
                        setMapCenter(city.coords);
                        setSourceLoc(null);
                        setDestLoc(null);
                      }}
                      className={`shrink-0 rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                        selectedCity === city.name
                          ? 'border-[var(--accent-color)] bg-[var(--accent-color)]/20 text-[var(--accent-color)]'
                          : 'border-[var(--glass-border)] bg-[var(--bg-secondary)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
                      }`}
                    >
                      {city.name}
                    </button>
                  ))}
                </div>
                <div className="grid grid-cols-1 md:grid-cols-12 gap-6 lg:gap-8 items-start py-2 md:py-8 animate-fade-in">
                <div className="md:col-span-6 space-y-6">
                  <div className="space-y-4">
                    <span className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-[11px] font-semibold bg-[var(--bg-secondary)] text-[var(--text-primary)] border border-[var(--border-color)]">
                      <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                      {selectedCity === 'Near Me' ? 'Live Fare Check' : `${selectedCity} · Live Fare Check`}
                    </span>
                    <h2 className="text-4xl md:text-6xl font-bold tracking-[-0.04em] text-[var(--text-primary)] leading-[1.04]">
                      See the real fare<br />
                      <span className="text-[var(--accent-color)]">before you book.</span>
                    </h2>
                    <p className="text-sm font-medium text-[var(--text-secondary)] leading-relaxed max-w-[460px]">
                      Check Uber, Ola, Rapido, Namma Yatri, and local metered autos side by side—tuned to your city’s actual tariff rules.
                    </p>
                  </div>

                  <div className="max-w-[480px] shadow-xl shadow-slate-900/5 dark:shadow-black/20">
                    <SearchPanel
                      key={searchPanelKey}
                      selectedSource={sourceLoc}
                      selectedDest={destLoc}
                      onSourceSelect={(loc) => {
                        setSourceLoc(loc);
                        if (loc) trackPickupSelected(selectedCity, loc.label);
                      }}
                      onDestSelect={(loc) => {
                        setDestLoc(loc);
                        if (loc) trackDropSelected(selectedCity, loc.label);
                      }}
                      onSearch={handleSearch}
                      loading={loading}
                    />
                  </div>

                  {/* 1-tap Popular Route Chips */}
                  <div className="max-w-[480px] space-y-2">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                      Popular {selectedCity === 'Near Me' ? 'Bengaluru' : selectedCity} routes
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {(POPULAR_CITY_ROUTES[selectedCity] || POPULAR_CITY_ROUTES.Bangalore).slice(0, 3).map((chip) => (
                        <button
                          key={chip.label}
                          type="button"
                          onClick={() => {
                            setSelectedCity(chip.city);
                            setMapCenter([chip.pickup.lat, chip.pickup.lng]);
                            void handleSearch(chip.pickup, chip.drop, undefined, 'chip');
                          }}
                          className="rounded-full border border-[var(--border-color)] bg-[var(--bg-secondary)] px-3 py-1.5 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-color)] transition-colors cursor-pointer"
                        >
                          {chip.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="md:hidden">
                    <button
                      type="button"
                      onClick={() => setShowMobileMap((v) => !v)}
                      aria-expanded={showMobileMap}
                      className="inline-flex items-center gap-2 rounded-xl border border-[var(--border-color)] bg-[var(--bg-secondary)] px-3.5 py-2 text-xs font-semibold text-[var(--text-primary)] cursor-pointer"
                    >
                      <MapIcon size={14} className="text-[var(--accent-color)]" />
                      <span>{showMobileMap ? 'Hide Route Map' : 'View Route Map'}</span>
                    </button>
                  </div>

                  {distanceError && (
                    <div className="max-w-[480px] flex items-start gap-3 bg-amber-50 dark:bg-amber-950/30 border border-amber-300 dark:border-amber-700/50 text-amber-800 dark:text-amber-300 rounded-2xl px-4 py-3 shadow-sm animate-fade-in">
                      <span className="text-lg leading-none mt-0.5">⚠️</span>
                      <div>
                        <p className="text-xs font-bold mb-0.5">Route &amp; Coverage Notice</p>
                        <p className="text-[11px] leading-relaxed">{distanceError}</p>
                      </div>
                    </div>
                  )}
                </div>

                <div className={`${showMobileMap ? 'block' : 'hidden'} md:block md:col-span-6 h-[340px] sm:h-[420px] lg:h-[520px] relative md:sticky md:top-24`}>
                  <div className="absolute inset-0 bg-indigo-500/10 dark:bg-indigo-500/5 rounded-full filter blur-3xl -z-10 w-3/4 h-3/4 mx-auto my-auto" />
                  <MapView
                    sourceCoords={sourceLoc ? [sourceLoc.lat, sourceLoc.lng] : null}
                    destCoords={destLoc ? [destLoc.lat, destLoc.lng] : null}
                    centerCoords={mapCenter}
                    currentLocationCoords={currentLocationCoords}
                    onLocateMe={detectCurrentLocation}
                    routeGeometry={null}
                    selectionMode={mapSelectionMode}
                    onSelectionModeChange={setMapSelectionMode}
                    onMapLocationSelect={handleMapLocationSelect}
                  />
                </div>
              </div>

              {/* Editorial Bento Section (Human-crafted layout, no template 01/02/03 cards) */}
              <section className="scroll-reveal pt-10 md:pt-14 space-y-5">
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
                  <div className="lg:col-span-7 glass-panel rounded-3xl p-6 sm:p-7 flex flex-col justify-between gap-5">
                    <div className="space-y-2.5">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--accent-color)]">
                        Built for everyday commuters
                      </span>
                      <h3 className="text-2xl md:text-3xl font-bold text-[var(--text-primary)] leading-tight">
                        App surge shouldn’t be a guessing game.
                      </h3>
                      <p className="text-xs sm:text-sm leading-relaxed text-[var(--text-secondary)] max-w-xl">
                        We pair local government meter tariffs with app rate cards so you can spot when an auto or state-backed cab beats surge pricing—and open the ride app with your route ready.
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => navigateTo('/compare-cab-fares/')}
                        className="rounded-xl bg-[var(--accent-color)] px-4 py-2 text-xs font-bold text-white hover:opacity-90 transition-opacity cursor-pointer"
                      >
                        Browse City Tariffs
                      </button>
                      <button
                        type="button"
                        onClick={() => navigateTo('/routes')}
                        className="rounded-xl border border-[var(--glass-border)] bg-[var(--bg-primary)]/60 px-4 py-2 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-color)] transition-colors cursor-pointer"
                      >
                        Popular Airport Routes →
                      </button>
                    </div>
                  </div>

                  <div className="lg:col-span-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 gap-3">
                    <a
                      href="/routes/kochi-airport-to-alappuzha-taxi-fare"
                      onClick={(e) => { e.preventDefault(); navigateTo('/routes/kochi-airport-to-alappuzha-taxi-fare'); }}
                      className="glass-panel rounded-2xl p-4 hover:border-[var(--accent-color)] transition-all flex items-center justify-between gap-3"
                    >
                      <div>
                        <span className="text-[10px] font-bold uppercase text-[var(--accent-color)]">Kerala Corridor</span>
                        <p className="mt-0.5 text-sm font-bold text-[var(--text-primary)]">Kochi Airport → Alappuzha</p>
                        <p className="text-[11px] text-[var(--text-secondary)]">83 km · Est. ₹1,850 – ₹2,850</p>
                      </div>
                      <span className="text-xs font-bold text-[var(--text-secondary)]">→</span>
                    </a>
                    <a
                      href="/cab-fare/bangalore/"
                      onClick={(e) => { e.preventDefault(); navigateTo('/cab-fare/bangalore/'); }}
                      className="glass-panel rounded-2xl p-4 hover:border-[var(--accent-color)] transition-all flex items-center justify-between gap-3"
                    >
                      <div>
                        <span className="text-[10px] font-bold uppercase text-emerald-400">Bengaluru</span>
                        <p className="mt-0.5 text-sm font-bold text-[var(--text-primary)]">Namma Yatri vs Uber &amp; Ola</p>
                        <p className="text-[11px] text-[var(--text-secondary)]">Short-trip auto &amp; cab bands</p>
                      </div>
                      <span className="text-xs font-bold text-[var(--text-secondary)]">→</span>
                    </a>
                    <a
                      href="/blog/uber-vs-ola-vs-rapido-in-kerala"
                      onClick={(e) => { e.preventDefault(); navigateTo('/blog/uber-vs-ola-vs-rapido-in-kerala'); }}
                      className="glass-panel rounded-2xl p-4 hover:border-[var(--accent-color)] transition-all flex items-center justify-between gap-3 sm:col-span-2 lg:col-span-1"
                    >
                      <div>
                        <span className="text-[10px] font-bold uppercase text-[var(--accent-blue)]">Field Guide</span>
                        <p className="mt-0.5 text-sm font-bold text-[var(--text-primary)]">Uber vs Ola vs Rapido in Kerala</p>
                        <p className="text-[11px] text-[var(--text-secondary)]">Real pickup rules &amp; airport tips</p>
                      </div>
                      <span className="text-xs font-bold text-[var(--text-secondary)]">→</span>
                    </a>
                  </div>
                </div>
              </section>
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 lg:gap-8 items-start animate-fade-in">
                <div className="lg:col-span-6 xl:col-span-6 flex flex-col gap-4">
                  <div className="flex justify-between items-center bg-[var(--bg-secondary)] border border-[var(--border-color)] px-4 py-3 rounded-2xl shadow-xs">
                    <div className="flex items-center gap-3 truncate">
                      <div className="w-8 h-8 rounded-xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 flex items-center justify-center shrink-0">
                        <Search size={14} />
                      </div>
                      <div className="flex flex-col truncate">
                        <span className="text-[10px] uppercase font-bold text-[var(--text-secondary)]">Route Search</span>
                        <span className="text-xs font-bold text-[var(--text-primary)] truncate max-w-[220px] sm:max-w-[320px]">
                          {sourceLoc?.label.split(',')[0]} → {destLoc?.label.split(',')[0]}
                        </span>
                      </div>
                    </div>
                    <button
                      onClick={resetSearch}
                      className="px-3 py-1.5 bg-[var(--bg-primary)] hover:bg-[var(--border-color)] border border-[var(--border-color)] text-[var(--text-primary)] font-bold text-xs rounded-xl transition-all cursor-pointer shrink-0"
                    >
                      Change
                    </button>
                  </div>

                  {distanceError && (
                    <div className="flex items-start gap-3 bg-amber-50 dark:bg-amber-950/30 border border-amber-300 dark:border-amber-700/50 text-amber-800 dark:text-amber-300 rounded-2xl px-4 py-3 shadow-sm animate-fade-in">
                      <span className="text-lg leading-none mt-0.5">⚠️</span>
                      <div>
                        <p className="text-xs font-bold mb-0.5">Route &amp; Coverage Notice</p>
                        <p className="text-[11px] leading-relaxed">{distanceError}</p>
                      </div>
                    </div>
                  )}

                  {loading && (
                    <div className="w-full bg-[var(--bg-secondary)] border border-[var(--border-color)] p-6 rounded-2xl space-y-4 shadow-xs animate-pulse">
                      <div className="h-4 w-1/3 bg-slate-200 dark:bg-slate-800 rounded-md"></div>
                      <div className="space-y-2">
                        <div className="h-3 w-full bg-slate-200 dark:bg-slate-800 rounded-md"></div>
                        <div className="h-3 w-5/6 bg-slate-200 dark:bg-slate-800 rounded-md"></div>
                      </div>
                      <div className="pt-4 border-t border-[var(--border-color)] space-y-3">
                        <div className="h-16 w-full bg-slate-200 dark:bg-slate-800 rounded-xl"></div>
                        <div className="h-16 w-full bg-slate-200 dark:bg-slate-800 rounded-xl"></div>
                      </div>
                    </div>
                  )}

                  {!loading && comparison && (
                    <div className="animate-slide-up">
                      <RideComparison
                        comparison={comparison}
                        sourceLoc={sourceLoc}
                        destLoc={destLoc}
                        onBooking={handleBookingRedirect}
                        onRefresh={() => sourceLoc && destLoc && handleSearch(sourceLoc, destLoc)}
                        refreshing={loading}
                        onSuggestPrice={async (providerObj, suggestedFare) => {
                          if (!sourceLoc || !destLoc) return false;
                          try {
                            const res = await apiFetch('/api/fares/submit', {
                              method: 'POST',
                              headers: { 'Content-Type': 'application/json' },
                              body: JSON.stringify({
                                provider: providerObj.provider,
                                pickupLocation: sourceLoc.label,
                                destinationLocation: destLoc.label,
                                pickupCoordinates: [sourceLoc.lat, sourceLoc.lng],
                                destinationCoordinates: [destLoc.lat, destLoc.lng],
                                vehicleCategory: providerObj.vehicleType || 'Cab',
                                submittedFare: suggestedFare,
                                currency: (providerObj.currency || 'INR').slice(0, 3),
                                quotationTimestamp: new Date().toISOString(),
                                estimatedDistanceKm: Math.max(0.5, comparison.distanceKm || 1),
                                estimatedDurationMin: Math.max(1, comparison.durationMins || 5),
                                surgeMultiplier: providerObj.surgeMultiplier || 1.0,
                                deviceFingerprint: 'ridecompare-web-client-v1',
                              }),
                            });
                            return res.ok;
                          } catch {
                            return false;
                          }
                        }}
                      />
                    </div>
                  )}
                  <div className="lg:hidden">
                    <button
                      type="button"
                      onClick={() => setShowMobileMap((v) => !v)}
                      aria-expanded={showMobileMap}
                      className="inline-flex items-center gap-2 rounded-xl border border-[var(--border-color)] bg-[var(--bg-secondary)] px-3.5 py-2 text-xs font-semibold text-[var(--text-primary)] cursor-pointer"
                    >
                      <MapIcon size={14} className="text-[var(--accent-color)]" />
                      <span>{showMobileMap ? 'Hide Route Map' : 'View Route Map'}</span>
                    </button>
                  </div>
                </div>

                <div className={`${showMobileMap ? 'block' : 'hidden'} lg:block lg:col-span-6 xl:col-span-6 h-[300px] sm:h-[400px] lg:h-[620px] sticky top-24 rounded-2xl overflow-hidden border border-[var(--border-color)] shadow-sm`}>
                  <MapView
                    sourceCoords={sourceLoc ? [sourceLoc.lat, sourceLoc.lng] : null}
                    destCoords={destLoc ? [destLoc.lat, destLoc.lng] : null}
                    routeGeometry={routeGeometry}
                    distanceKm={comparison?.distanceKm}
                    durationMins={comparison?.durationMins}
                    selectionMode={mapSelectionMode}
                    onSelectionModeChange={setMapSelectionMode}
                    onMapLocationSelect={handleMapLocationSelect}
                  />
                </div>
              </div>
            )}
          </div>
        )}

        {currentPath === '/' && !showAbout && !showFareIntelligence && !showSurgeTracker && !showAdmin && (
          <section className="mt-8 pt-8 border-t border-[var(--border-color)] space-y-6 animate-fade-in" aria-label="Fare Comparison Guides and City Coverage">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <article className="bg-[var(--bg-secondary)] border border-[var(--border-color)] rounded-2xl p-5 space-y-2">
                <h2 className="text-sm font-bold text-[var(--text-primary)]">Transparent Statutory Rate Cards</h2>
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                  RideCompare estimates cab, auto-rickshaw, and bike-taxi fares using verified base tariffs, per-kilometer slabs, OSRM road distances, and state-mandated surge caps across India and major global hubs.
                </p>
              </article>
              <article className="bg-[var(--bg-secondary)] border border-[var(--border-color)] rounded-2xl p-5 space-y-2">
                <h2 className="text-sm font-bold text-[var(--text-primary)]">Zero-Commission vs Aggregator Apps</h2>
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                  Compare open-network and government-tariff services like Namma Yatri, Kerala Savari, and metered taxis side by side with Uber, Ola, Rapido, inDrive, Bolt, Grab, and Careem before booking.
                </p>
              </article>
              <article className="bg-[var(--bg-secondary)] border border-[var(--border-color)] rounded-2xl p-5 space-y-2">
                <h2 className="text-sm font-bold text-[var(--text-primary)]">Airport &amp; Peak Hour Planning</h2>
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                  Check off-peak vs morning and evening rush-hour fare ranges in Bengaluru, Kochi, Mumbai, Delhi, Goa, London, Singapore, and Dubai to pick the best departure window.
                </p>
              </article>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="bg-[var(--bg-secondary)] border border-[var(--border-color)] rounded-2xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-bold text-[var(--text-primary)]">Popular Route Fare Guides</h2>
                  <a href="/routes" onClick={(e) => { e.preventDefault(); navigateTo('/routes'); }} className="text-xs font-semibold text-[var(--accent-color)] hover:underline">
                    View all routes →
                  </a>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {SEO_ROUTES.slice(0, 6).map((route) => (
                    <a
                      key={route.slug}
                      href={`/routes/${route.slug}`}
                      onClick={(e) => { e.preventDefault(); navigateTo(`/routes/${route.slug}`); }}
                      className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl border border-[var(--border-color)] hover:border-[var(--accent-color)]/50 text-xs transition-colors"
                    >
                      <span className="font-medium text-[var(--text-primary)] truncate">{route.origin} → {route.destination}</span>
                      <span className="font-bold text-emerald-500 shrink-0">{route.cheapestRange}</span>
                    </a>
                  ))}
                </div>
              </div>

              <div className="bg-[var(--bg-secondary)] border border-[var(--border-color)] rounded-2xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-bold text-[var(--text-primary)]">Commuter &amp; Surge Pricing Guides</h2>
                  <a href="/blog" onClick={(e) => { e.preventDefault(); navigateTo('/blog'); }} className="text-xs font-semibold text-[var(--accent-color)] hover:underline">
                    Read all guides →
                  </a>
                </div>
                <div className="space-y-2">
                  {SEO_POSTS.slice(0, 4).map((post) => (
                    <a
                      key={post.slug}
                      href={`/blog/${post.slug}`}
                      onClick={(e) => { e.preventDefault(); navigateTo(`/blog/${post.slug}`); }}
                      className="block px-3 py-2 rounded-xl border border-[var(--border-color)] hover:border-[var(--accent-color)]/50 transition-colors"
                    >
                      <p className="text-xs font-semibold text-[var(--text-primary)] truncate">{post.title}</p>
                      <p className="text-[11px] text-[var(--text-secondary)] truncate">{post.excerpt}</p>
                    </a>
                  ))}
                </div>
              </div>
            </div>
          </section>
        )}
      </main>

      <div className="md:hidden fixed bottom-0 left-0 right-0 z-50 glass-panel border-t border-[var(--glass-border)] grid grid-cols-3 py-2 text-center text-[10px] font-bold text-[var(--text-secondary)]">
        <button
          onClick={() => { setShowAdmin(false); setShowSurgeTracker(false); setShowFareIntelligence(false); setShowAbout(false); resetSearch(); }}
          className={`flex flex-col items-center gap-0.5 cursor-pointer ${!showAdmin && !comparison ? 'text-indigo-600 dark:text-indigo-400' : ''}`}
        >
          <Home size={18} />
          <span>Home</span>
        </button>
        <button
          onClick={() => { setShowAdmin(false); setShowSurgeTracker(false); setShowFareIntelligence(false); setShowAbout(false); }}
          className={`flex flex-col items-center gap-0.5 cursor-pointer ${!showAdmin && comparison ? 'text-indigo-600 dark:text-indigo-400' : ''}`}
        >
          <Search size={18} />
          <span>Compare</span>
        </button>
        <button
          onClick={() => {
            setShowAdmin(false);
            setShowSurgeTracker(false);
            setShowFareIntelligence(true);
            setShowAbout(false);
          }}
          className={`flex flex-col items-center gap-0.5 cursor-pointer ${showFareIntelligence ? 'text-indigo-600 dark:text-indigo-400' : ''}`}
        >
          <BarChart3 size={18} />
          <span>Fare Intelligence</span>
        </button>
      </div>

      <footer id="about" className="glass-panel py-6 px-4 border-x-0 border-b-0 text-center text-xs text-[var(--text-secondary)] transition-all mb-14 md:mb-0">
        <div className="max-w-4xl mx-auto space-y-3">
          <div className="flex flex-wrap items-center justify-center gap-4 text-[11px] font-semibold">
            <a href="/routes" onClick={(e) => { e.preventDefault(); navigateTo('/routes'); }} className="hover:text-[var(--accent-color)]">
              All Route Fares
            </a>
            <a href="/routes/kochi-airport-to-alappuzha-taxi-fare" onClick={(e) => { e.preventDefault(); navigateTo('/routes/kochi-airport-to-alappuzha-taxi-fare'); }} className="hover:text-[var(--accent-color)]">
              Kochi Airport to Alappuzha
            </a>
            <a href="/routes/bangalore-airport-to-koramangala-taxi-fare" onClick={(e) => { e.preventDefault(); navigateTo('/routes/bangalore-airport-to-koramangala-taxi-fare'); }} className="hover:text-[var(--accent-color)]">
              Bangalore Airport to Koramangala
            </a>
            <a href="/blog" onClick={(e) => { e.preventDefault(); navigateTo('/blog'); }} className="hover:text-[var(--accent-color)]">
              Travel &amp; Fare Guides
            </a>
            <a href="/blog/uber-vs-ola-vs-rapido-in-kerala" onClick={(e) => { e.preventDefault(); navigateTo('/blog/uber-vs-ola-vs-rapido-in-kerala'); }} className="hover:text-[var(--accent-color)]">
              Uber vs Ola vs Rapido in Kerala
            </a>
            <a href="/blog/how-surge-pricing-works" onClick={(e) => { e.preventDefault(); navigateTo('/blog/how-surge-pricing-works'); }} className="hover:text-[var(--accent-color)]">
              How Surge Pricing Works
            </a>
            <a href="/about" onClick={(e) => { e.preventDefault(); navigateTo('/about'); }} className="hover:text-[var(--accent-color)]">
              About
            </a>
            <a href="/privacy-policy" onClick={(e) => { e.preventDefault(); navigateTo('/privacy-policy'); }} className="hover:text-[var(--accent-color)]">
              Privacy Policy
            </a>
            <a href="/terms" onClick={(e) => { e.preventDefault(); navigateTo('/terms'); }} className="hover:text-[var(--accent-color)]">
              Terms of Service
            </a>
            <a href="/contact" onClick={(e) => { e.preventDefault(); navigateTo('/contact'); }} className="hover:text-[var(--accent-color)]">
              Contact Us
            </a>
          </div>
          <p className="text-[11px] font-semibold text-[var(--text-primary)] flex items-center justify-center gap-1.5">
            <span>ℹ️</span> Real-time Fare Comparison Notice
          </p>
          <p className="text-[11px] text-[var(--text-secondary)] font-normal leading-relaxed">
            This platform facilitates real-time fare comparison across services, but actual prices on live apps may vary based on instant driver availability, real-time traffic surges, local tolls, and dynamic platform adjustments.
          </p>
          <p className="text-[9px] font-bold uppercase tracking-widest text-[var(--text-secondary)]/70 pt-1">
            RideCompare • Location search by OpenStreetMap contributors • Routes by Project OSRM
          </p>
        </div>
      </footer>
    </div>
  );
}

export default App;
