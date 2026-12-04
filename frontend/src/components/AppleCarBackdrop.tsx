import { useEffect, useRef, useState } from 'react';

interface AppleCarBackdropProps {
  darkMode: boolean;
}

/**
 * Scroll-reactive car video background using the uploaded /car-bg.mp4.
 * Changes scale, parallax, blur, color grade, and playback speed dynamically on scroll.
 */
export function AppleCarBackdrop({ darkMode }: AppleCarBackdropProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [scrollProgress, setScrollProgress] = useState(0);
  const [shouldPlayVideo] = useState(() => {
    if (typeof window === 'undefined') return false;
    const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const saveData = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData;
    return !reducedMotion && !saveData;
  });
  const [isLowEnd] = useState(() => {
    if (typeof navigator === 'undefined') return false;
    return (navigator.hardwareConcurrency || 8) <= 4;
  });

  useEffect(() => {
    if (!shouldPlayVideo) return;
    const vid = videoRef.current;
    if (vid) {
      vid.play().catch(() => {});
    }
  }, [shouldPlayVideo]);

  useEffect(() => {
    let rafId = 0;

    const handleScroll = () => {
      if (rafId) return;
      rafId = window.requestAnimationFrame(() => {
        const y = window.scrollY;
        const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
        const progress = Math.min(1, Math.max(0, y / maxScroll));
        setScrollProgress((prev) => (Math.abs(progress - prev) > 0.015 ? progress : prev));
        rafId = 0;
      });
    };

    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', handleScroll);
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, []);

  const scale = isLowEnd ? 1 : 1 + scrollProgress * 0.08;
  const translateY = isLowEnd ? 0 : -(scrollProgress * 24);

  return (
    <>
      {/* Top scroll-progress indicator */}
      <div
        className="pointer-events-none fixed left-0 top-0 z-[60] h-[3px] bg-gradient-to-r from-[#ff7043] via-[#7c7bff] to-[#2ee59d] transition-all duration-100"
        style={{ width: `${Math.round(scrollProgress * 100)}%` }}
      />

      <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden select-none" aria-hidden="true">
        {shouldPlayVideo && (
          <div
            className="h-full w-full will-change-transform"
            style={{
              transform: isLowEnd
                ? undefined
                : `translate3d(0, ${translateY.toFixed(1)}px, 0) scale(${scale.toFixed(3)})`,
            }}
          >
            <video
              ref={videoRef}
              src="/car-bg.mp4"
              autoPlay
              loop
              muted
              playsInline
              preload="metadata"
              className={`h-full w-full object-cover ${darkMode ? 'opacity-65' : 'opacity-40'}`}
            />
          </div>
        )}

        {/* Lightweight Ambient Glow Orbs */}
        {!isLowEnd && (
          <>
            <div
              className="absolute -top-28 -left-24 h-[380px] w-[380px] rounded-full blur-3xl"
              style={{
                background: 'rgba(255, 107, 61, 0.18)',
              }}
            />
            <div
              className="absolute bottom-[-110px] right-[-70px] h-[400px] w-[400px] rounded-full blur-3xl"
              style={{
                background: 'rgba(99, 102, 241, 0.16)',
              }}
            />
          </>
        )}

        {/* Readability Scrim */}
        <div
          className="absolute inset-0 transition-colors duration-300"
          style={{
            background: darkMode
              ? `linear-gradient(180deg, rgba(9,11,14,${(0.38 + scrollProgress * 0.22).toFixed(2)}) 0%, rgba(11,14,20,${(0.32 + scrollProgress * 0.24).toFixed(2)}) 50%, rgba(7,9,12,${(0.58 + scrollProgress * 0.20).toFixed(2)}) 100%)`
              : `linear-gradient(180deg, rgba(242,245,250,${(0.58 + scrollProgress * 0.14).toFixed(2)}) 0%, rgba(238,242,247,${(0.48 + scrollProgress * 0.16).toFixed(2)}) 50%, rgba(226,232,240,${(0.68 + scrollProgress * 0.12).toFixed(2)}) 100%)`,
          }}
        />
      </div>
    </>
  );
}
