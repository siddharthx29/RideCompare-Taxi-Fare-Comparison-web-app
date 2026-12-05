import { useEffect, useRef } from 'react';

interface AdSlotProps {
  slot?: string;
  format?: 'auto' | 'rectangle' | 'horizontal';
  className?: string;
}

declare global {
  interface Window {
    adsbygoogle?: unknown[];
  }
}

/**
 * Policy-safe Google AdSense container.
 * Renders only when a real AdSense slot ID is configured (never emits fake ad placeholders),
 * labels the block clearly, and reserves space away from interactive buttons to prevent accidental clicks.
 */
export function AdSlot({ slot, format = 'auto', className = '' }: AdSlotProps) {
  const pushedRef = useRef(false);

  useEffect(() => {
    if (!slot || pushedRef.current) return;
    if (typeof window === 'undefined' || window.location.hostname !== 'ridecompare.world') return;
    try {
      (window.adsbygoogle = window.adsbygoogle || []).push({});
      pushedRef.current = true;
    } catch {
      // AdSense script not yet active or blocked
    }
  }, [slot]);

  if (!slot) return null;

  return (
    <aside
      aria-label="Advertisement"
      className={`w-full my-6 py-3 px-4 rounded-2xl border border-[var(--border-color)] bg-[var(--bg-secondary)]/60 text-center ${className}`}
    >
      <span className="block text-[10px] font-semibold uppercase tracking-widest text-[var(--text-secondary)] mb-2">
        Advertisement
      </span>
      <ins
        className="adsbygoogle block min-h-[90px]"
        style={{ display: 'block' }}
        data-ad-client="ca-pub-3585674846945171"
        data-ad-slot={slot}
        data-ad-format={format}
        data-full-width-responsive="true"
      />
    </aside>
  );
}
