import { MapPin, Route, ShieldCheck, Users } from 'lucide-react';

export function About() {
  return (
    <div className="mx-auto w-full max-w-4xl space-y-6 animate-fade-in">
      <section className="glass-panel rounded-2xl p-6 md:p-8">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-color)] px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-[var(--text-secondary)]">
          <MapPin size={12} /> Made in Goa, India
        </span>
        <h1 className="mt-4 text-3xl font-bold text-[var(--text-primary)]">About RideCompare</h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
          RideCompare helps Indian and global commuters compare transparent, tariff-verified taxi, cab, and auto-rickshaw fares without scraping or dark patterns.
          It brings location search, OSRM road distance/time matrices, statutory RTO rate cards, and community fare observations into one fast experience.
        </p>
      </section>

      <div className="grid gap-4 md:grid-cols-3">
        <section className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-secondary)] p-5">
          <Route size={20} className="text-[var(--accent-color)]" />
          <h2 className="mt-3 text-sm font-bold">Tariff-verified methodology</h2>
          <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
            Fares are computed from official RTO/state tariff cards, distance and duration slabs, toll rules, and state surge caps—never scraped from private apps.
          </p>
        </section>
        <section className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-secondary)] p-5">
          <ShieldCheck size={20} className="text-emerald-500" />
          <h2 className="mt-3 text-sm font-bold">Regional service accuracy</h2>
          <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
            City geofencing enforces local realities—such as GoaMiles in Goa, Namma Yatri in Bengaluru &amp; Kochi, and Kerala Savari or Kaali Peeli meters.
          </p>
        </section>
        <section className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-secondary)] p-5">
          <Users size={20} className="text-[var(--accent-blue)]" />
          <h2 className="mt-3 text-sm font-bold">Community-powered</h2>
          <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
            Commuters can report observed fares and verify estimates without creating an account.
          </p>
        </section>
      </div>

      <section className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-secondary)] p-5 md:p-6">
        <h2 className="text-base font-bold">Designed and developed in Goa, India</h2>
        <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
          RideCompare is independently built in Goa, India, to make daily commute pricing transparent and predictable.
        </p>
        <p className="mt-3 text-xs text-[var(--text-secondary)]">
          Disclaimer: RideCompare is an independent fare estimation utility and is not affiliated with Uber, Ola, Rapido, Namma Yatri, GoaMiles, Bolt, or Grab. Always confirm the final fare inside the booking app.
        </p>
      </section>
    </div>
  );
}
