/** A map pin cut from a play button: a video that becomes a place. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <path d="M16 30s11-9.6 11-18A11 11 0 0 0 5 12c0 8.4 11 18 11 18z" fill="var(--pin)" />
      <path d="M13.5 7.8v8.4l7-4.2z" fill="white" />
    </svg>
  );
}
