/** The spiral is a feed scrolling inwards; the dot is the place it lands on. The app
 * icon (public/icon.svg) draws the same path on its linen tile. */
const SPIRAL =
  "M-3.7 -22.8A24 24 0 0 1 20.2 1.2A21.5 21.5 0 0 1 -1.2 22.8A19 19 0 0 1 -20.2 3.8" +
  "A16.5 16.5 0 0 1 -3.8 -12.8A14 14 0 0 1 10.2 1.2A11.5 11.5 0 0 1 -1.2 12.8";

/** The ScrollSpot mark, drawn in the current text colour (text-brand in the top bar). */
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="-26 -26 52 52" className={className} aria-hidden>
      <path d={SPIRAL} fill="none" stroke="currentColor" strokeWidth={6} strokeLinecap="round" />
      <circle cx={-2.5} cy={2.5} r={4.6} fill="currentColor" />
    </svg>
  );
}
