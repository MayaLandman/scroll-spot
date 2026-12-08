/** The ScrollSpot mark: a phone, a finger scrolling, and the place that pops out. */
export function Logo({ className }: { className?: string }) {
  return <img src="/icon.svg" alt="" className={className} />;
}

/** The same drawing without its tile, large, for the hero. */
export function HeroArt({ className }: { className?: string }) {
  return (
    <svg viewBox="40 40 440 460" className={className} aria-hidden>
      <g
        fill="none"
        stroke="currentColor"
        strokeWidth="15"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {/* phone, slightly tilted */}
        <g transform="rotate(-9 236 260)">
          <rect x="132" y="80" width="208" height="356" rx="46" />
          <path d="M208 108h56" />
          {/* feed cards scrolling by */}
          <path d="M170 310h132M170 344h96" opacity=".35" />
          <path d="M170 388h120" opacity=".2" />
        </g>
        {/* finger scrolling */}
        <path d="M306 486V356a24 24 0 0 1 48 0v76" fill="var(--canvas)" />
        <path d="M354 418v-12a22 22 0 0 1 44 0v20a22 22 0 0 1 40 6v54" />
        <path d="M306 430c-14-10-40-12-50 6-8 14 4 28 16 40l14 12" />
        {/* scroll motion */}
        <path d="M414 336v-92M392 266l22-22 22 22" strokeWidth="13" opacity=".5" />
      </g>
      {/* the place that pops out of the feed */}
      <g transform="rotate(-9 236 260)">
        <path
          d="M236 262s58-52 58-100a58 58 0 0 0-116 0c0 48 58 100 58 100z"
          fill="var(--accent)"
          stroke="currentColor"
          strokeWidth="15"
          strokeLinejoin="round"
        />
        <circle cx="236" cy="162" r="20" fill="var(--canvas)" />
      </g>
    </svg>
  );
}
