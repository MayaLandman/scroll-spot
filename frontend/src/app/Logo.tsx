/** The header and browser tab use the same vector artwork. The parent link supplies the name. */
export function Logo({ className }: { className?: string }) {
  return <img src="/icon.svg" alt="" width={36} height={36} className={className} />;
}

/** Keep the brand together in RTL layouts. */
export function Wordmark({ name }: { name: string }) {
  const [scroll, spot] = name.split(/(?=Spot$)/);
  return (
    <bdi dir="ltr" className="whitespace-nowrap font-[Arial,sans-serif] font-bold text-ink">
      {scroll}
      <span className="text-[#ab4528]">{spot}</span>
    </bdi>
  );
}
