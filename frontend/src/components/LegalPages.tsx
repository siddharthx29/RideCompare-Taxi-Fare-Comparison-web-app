import React, { useState } from 'react';
import { ArrowLeft, Mail, ShieldCheck, FileText } from 'lucide-react';

interface LegalPageProps {
  onNavigate: (path: string) => void;
}

export const PrivacyPolicyPage: React.FC<LegalPageProps> = ({ onNavigate }) => (
  <article className="glass-panel rounded-3xl p-6 sm:p-8 max-w-4xl mx-auto space-y-5 animate-fade-in">
    <button
      type="button"
      onClick={() => onNavigate('/')}
      className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--accent-color)] hover:underline cursor-pointer"
    >
      <ArrowLeft size={14} /> Back to Fare Comparison
    </button>
    <div className="space-y-1">
      <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[var(--accent-color)]">
        <ShieldCheck size={13} /> Privacy Policy
      </span>
      <h1 className="text-2xl sm:text-3xl font-bold text-[var(--text-primary)]">
        RideCompare.world Privacy Policy
      </h1>
      <p className="text-xs text-[var(--text-secondary)]">Last updated: November 30, 2026</p>
    </div>

    <div className="space-y-4 text-xs sm:text-sm leading-relaxed text-[var(--text-secondary)]">
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">1. Information We Process</h2>
        <p>
          RideCompare.world processes the pickup and destination addresses or coordinates you enter solely to calculate route distances, durations, and estimated fares across supported mobility services.
        </p>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">2. Location &amp; Browser Storage</h2>
        <p>
          If you grant browser GPS permission, coordinates are used only on-device to pre-fill your pickup point. When GPS is unavailable, approximate city-level lookup may use public IP geolocation providers. Recent searches, favourites, and light/dark theme preferences are stored locally in your browser&apos;s <code>localStorage</code>.
        </p>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">3. Analytics &amp; Advertising Cookies</h2>
        <p>
          We use Google Analytics (<code>G-8ELP550YGK</code>) to understand aggregate traffic and improve route coverage. Third-party vendors, including Google, may use cookies to serve ads based on a user&apos;s prior visits to this website or other websites. Users may opt out of personalized advertising by visiting{' '}
          <a href="https://adssettings.google.com/" target="_blank" rel="noopener noreferrer" className="text-[var(--accent-color)] hover:underline">
            Google Ads Settings
          </a>
          .
        </p>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">4. Digital Personal Data Protection (DPDP) Act Principles</h2>
        <p>
          In line with India&apos;s Digital Personal Data Protection (DPDP) Act principles, RideCompare.world processes only the minimum location inputs needed for fare estimation transiently, never sells personal movement history, and honors data access or deletion requests via email.
        </p>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">5. Contact</h2>
        <p>
          For privacy requests or data questions, email{' '}
          <a href="mailto:support@ridecompare.world" className="text-[var(--accent-color)] hover:underline">
            support@ridecompare.world
          </a>
          .
        </p>
      </section>
    </div>
  </article>
);

export const TermsPage: React.FC<LegalPageProps> = ({ onNavigate }) => (
  <article className="glass-panel rounded-3xl p-6 sm:p-8 max-w-4xl mx-auto space-y-5 animate-fade-in">
    <button
      type="button"
      onClick={() => onNavigate('/')}
      className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--accent-color)] hover:underline cursor-pointer"
    >
      <ArrowLeft size={14} /> Back to Fare Comparison
    </button>
    <div className="space-y-1">
      <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[var(--accent-color)]">
        <FileText size={13} /> Terms of Service
      </span>
      <h1 className="text-2xl sm:text-3xl font-bold text-[var(--text-primary)]">
        Terms of Service &amp; Fare Disclaimer
      </h1>
      <p className="text-xs text-[var(--text-secondary)]">Last updated: November 30, 2026</p>
    </div>

    <div className="space-y-4 text-xs sm:text-sm leading-relaxed text-[var(--text-secondary)]">
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">1. Independent Comparison Utility</h2>
        <p>
          RideCompare.world is an independent mobility fare comparison tool and is not owned by, endorsed by, or affiliated with Uber, Ola, Rapido, Namma Yatri, Kerala Savari, GoaMiles, Bolt, Lyft, Grab, or Careem. All brand names remain the trademarks of their respective owners.
        </p>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">2. Fare Estimates vs. Final Billing</h2>
        <p>
          Displayed fare bands are computed from published rate cards, statutory meter tariffs, and route distance/duration models. Final trip prices are determined solely by the booking provider app and may differ due to real-time driver demand, tolls, waiting time, or taxes.
        </p>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">3. Community Submissions</h2>
        <p>
          User-submitted price corrections are informational observations and do not constitute official provider quotes.
        </p>
      </section>
    </div>
  </article>
);

export const ContactPage: React.FC<LegalPageProps> = ({ onNavigate }) => {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [message, setMessage] = useState('');
  const [sent, setSent] = useState(false);

  return (
    <article className="glass-panel rounded-3xl p-6 sm:p-8 max-w-3xl mx-auto space-y-5 animate-fade-in">
      <button
        type="button"
        onClick={() => onNavigate('/')}
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--accent-color)] hover:underline cursor-pointer"
      >
        <ArrowLeft size={14} /> Back to Fare Comparison
      </button>
      <div className="space-y-1">
        <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[var(--accent-color)]">
          <Mail size={13} /> Contact Us
        </span>
        <h1 className="text-2xl sm:text-3xl font-bold text-[var(--text-primary)]">
          Contact RideCompare.world
        </h1>
        <p className="text-xs sm:text-sm text-[var(--text-secondary)]">
          Report tariff updates, request city coverage, or reach our team directly.
        </p>
      </div>

      <div className="rounded-2xl border border-[var(--border-color)] bg-[var(--bg-primary)]/60 p-4 text-xs space-y-1">
        <p className="font-bold text-[var(--text-primary)]">Direct Email</p>
        <p className="text-[var(--text-secondary)]">
          General &amp; Operator Verification:{' '}
          <a href="mailto:support@ridecompare.world" className="text-[var(--accent-color)] hover:underline">
            support@ridecompare.world
          </a>
        </p>
        <p className="text-[var(--text-secondary)]">
          Instagram:{' '}
          <a
            href="https://www.instagram.com/ridecompare.world/"
            target="_blank"
            rel="noopener noreferrer"
            className="text-[var(--accent-color)] hover:underline"
          >
            @ridecompare.world
          </a>
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          setSent(true);
          window.location.href = `mailto:support@ridecompare.world?subject=${encodeURIComponent(`RideCompare Inquiry from ${name || 'User'}`)}&body=${encodeURIComponent(`${message}\n\nReply to: ${email}`)}`;
        }}
        className="space-y-3"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <input
            type="text"
            required
            placeholder="Your name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-xl bg-[var(--bg-primary)] border border-[var(--border-color)] text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-color)]"
          />
          <input
            type="email"
            required
            placeholder="Your email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-xl bg-[var(--bg-primary)] border border-[var(--border-color)] text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-color)]"
          />
        </div>
        <textarea
          required
          rows={4}
          placeholder="Tell us about a city tariff update, bug, or partnership..."
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          className="w-full px-3.5 py-2.5 rounded-xl bg-[var(--bg-primary)] border border-[var(--border-color)] text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-color)]"
        />
        <button
          type="submit"
          className="px-5 py-2.5 rounded-xl bg-[var(--accent-color)] text-white text-xs font-bold hover:opacity-90 cursor-pointer"
        >
          Send Message
        </button>
        {sent && (
          <p className="text-xs text-emerald-400 font-semibold">
            Opening your mail app to send to support@ridecompare.world.
          </p>
        )}
      </form>
    </article>
  );
};

export const MethodologyPage: React.FC<LegalPageProps> = ({ onNavigate }) => (
  <article className="glass-panel rounded-3xl p-6 sm:p-8 max-w-4xl mx-auto space-y-5 animate-fade-in">
    <button
      type="button"
      onClick={() => onNavigate('/')}
      className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--accent-color)] hover:underline cursor-pointer"
    >
      <ArrowLeft size={14} /> Back to Fare Comparison
    </button>
    <div className="space-y-1">
      <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[var(--accent-color)]">
        <FileText size={13} /> Fare Estimation Methodology
      </span>
      <h1 className="text-2xl sm:text-3xl font-bold text-[var(--text-primary)]">
        How RideCompare Calculates Fare Estimates
      </h1>
      <p className="text-xs text-[var(--text-secondary)]">Last updated: December 5, 2026</p>
    </div>

    <div className="space-y-4 text-xs sm:text-sm leading-relaxed text-[var(--text-secondary)]">
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">1. Road Distance &amp; Urban Travel Time</h2>
        <p>
          When you select pickup and destination coordinates, RideCompare queries Project OSRM for road driving distance and baseline duration. For intra-city trips under 25 km, an urban traffic speed floor (26 km/h) is applied so time-based fare components reflect realistic city congestion rather than empty highway speeds.
        </p>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">2. Statutory Rate Card Formula</h2>
        <p>
          Each ride tier is modeled using published base fares, free-kilometer slabs, per-kilometer and per-minute rates, booking fees, minimum fares, night-hour multipliers (11 PM – 5 AM), and applicable GST/taxes:
        </p>
        <p className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-primary)] p-3 font-mono text-xs text-[var(--text-primary)]">
          Estimated Fare = max(Min Fare, Base + PerKm × BillableKm + PerMin × Minutes + BookingFee) × DemandMultiplier × (1 + Tax)
        </p>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">3. Metered Tariffs vs. Dynamic App Models</h2>
        <p>
          Official government-regulated meters and zero-commission open-network tariffs (such as Mumbai Kaali Peeli, Delhi Metered Auto, Kerala Savari, and GoaMiles) are modeled without aggregator surge multipliers. Private app-based rides (Uber, Ola, Rapido, inDrive) include time-of-day demand bands capped at regional legal limits (e.g. 1.5x in Maharashtra, 2.0x in Karnataka).
        </p>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">4. What Is Excluded</h2>
        <p>
          Unless stated otherwise, estimates exclude highway/FASTag tolls, airport entry or parking surcharges, waiting-time penalties, and sudden weather or event-driven surge spikes. Always verify the final price inside the booking app before confirming your ride.
        </p>
      </section>
    </div>
  </article>
);

export const DataSourcesPage: React.FC<LegalPageProps> = ({ onNavigate }) => (
  <article className="glass-panel rounded-3xl p-6 sm:p-8 max-w-4xl mx-auto space-y-5 animate-fade-in">
    <button
      type="button"
      onClick={() => onNavigate('/')}
      className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--accent-color)] hover:underline cursor-pointer"
    >
      <ArrowLeft size={14} /> Back to Fare Comparison
    </button>
    <div className="space-y-1">
      <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[var(--accent-color)]">
        <ShieldCheck size={13} /> Data Sources &amp; Disclaimer
      </span>
      <h1 className="text-2xl sm:text-3xl font-bold text-[var(--text-primary)]">
        Data Sources, Verification &amp; Disclaimer
      </h1>
      <p className="text-xs text-[var(--text-secondary)]">Last updated: December 5, 2026</p>
    </div>

    <div className="space-y-4 text-xs sm:text-sm leading-relaxed text-[var(--text-secondary)]">
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">1. Official &amp; Public Data Sources</h2>
        <ul className="list-disc pl-5 space-y-1">
          <li><strong>Government &amp; Statutory Tariffs:</strong> Published auto and taxi fare notifications from Karnataka Transport Department, Kerala Motor Vehicles Department (MVD / Kerala Savari), Maharashtra Transport (Mumbai Auto &amp; Kaali Peeli), Delhi Transport Department, and GoaMiles / GTDC tariff schedules.</li>
          <li><strong>Mapping &amp; Routing:</strong> OpenStreetMap contributors (geocoding via Nominatim/Photon) and Project OSRM (road distance and routing geometry).</li>
          <li><strong>Private Aggregator Models:</strong> Publicly referenced city fare structures for Uber, Ola, Rapido, inDrive, Bolt, Lyft, Grab, and Careem. Where official live API quotes are unavailable, cards are explicitly labeled <strong>Unverified Model</strong> with their last review date.</li>
        </ul>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">2. Zero Scraping &amp; Non-Affiliation</h2>
        <p>
          RideCompare does not scrape private ride-hailing apps or use unauthorized APIs. RideCompare is an independent fare estimation tool and is not affiliated with, endorsed by, or partnered with Uber, Ola, Rapido, Namma Yatri, Kerala Savari, GoaMiles, Bolt, Lyft, Grab, or Careem.
        </p>
      </section>
      <section className="space-y-1.5">
        <h2 className="text-base font-bold text-[var(--text-primary)]">3. Update Frequency &amp; Reporting Errors</h2>
        <p>
          Rate cards are reviewed periodically when state governments revise meter tariffs or aggregator base slabs change. Every result card displays its last verification date. Spot an outdated fare? Use the inline edit button on any fare card or contact us at{' '}
          <a href="/contact" onClick={(e) => { e.preventDefault(); onNavigate('/contact'); }} className="text-[var(--accent-color)] hover:underline">
            /contact
          </a>{' '}
          or{' '}
          <a href="mailto:support@ridecompare.world" className="text-[var(--accent-color)] hover:underline">
            support@ridecompare.world
          </a>
          .
        </p>
      </section>
    </div>
  </article>
);
