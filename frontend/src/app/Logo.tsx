/** The spiral is a feed scrolling inwards; the pin is the place it lands on. The app
 * icon (public/icon.svg) draws the same two paths. */
const SPIRAL =
  "M-3.7 -22.8A24 24 0 0 1 20.2 1.2A21.5 21.5 0 0 1 -1.2 22.8A19 19 0 0 1 -20.2 3.8" +
  "A16.5 16.5 0 0 1 -3.8 -12.8A14 14 0 0 1 10.2 1.2A11.5 11.5 0 0 1 -1.2 12.8";
// A map pin with a hole, cut even-odd so the ground shows through it.
const PIN =
  "M-2.5 8.5C-4.7 5.6 -7.1 3 -7.1 0.6A4.6 4.6 0 1 1 2.1 0.6C2.1 3 -0.3 5.6 -2.5 8.5Z" +
  "M-2.5 -1.2A1.8 1.8 0 1 0 -2.5 2.4A1.8 1.8 0 1 0 -2.5 -1.2Z";

/** The ScrollSpot mark: a light sage spiral around a deep sage pin, on no ground of its
 * own. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="-27 -27 54 54" className={className} aria-hidden>
      <path d={SPIRAL} fill="none" stroke="var(--brand)" strokeWidth={6} strokeLinecap="round" />
      <path d={PIN} fill="var(--accent)" fillRule="evenodd" />
    </svg>
  );
}
