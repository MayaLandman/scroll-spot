import { useEffect, useState } from "react";

import { CopyButton } from "../../components/CopyButton";
import { useI18n } from "../../i18n/context";

/** On a computer, the list to save from the phone: a code for the phone's camera, which
 * opens the link in the Google Maps app, and the link to copy. Not the address the
 * computer's browser shows once the list is open there: Google turns the link into a page
 * the app for iPhone refuses. The code is drawn as SVG on demand, its library loaded only
 * then. */
export function PhoneHandoff({ url, part }: { url: string; part?: string }) {
  const { t } = useI18n();
  const [code, setCode] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    void import("qrcode")
      .then((qr) => qr.toString(url, { type: "svg", margin: 1, errorCorrectionLevel: "M" }))
      .then((svg) => live && setCode(`data:image/svg+xml;utf8,${encodeURIComponent(svg)}`))
      .catch(() => live && setCode(null));
    return () => {
      live = false;
    };
  }, [url]);

  return (
    <section className="flex items-center gap-4 rounded-2xl bg-soft p-4">
      {code && (
        <img
          src={code}
          alt={t.google.phone.code}
          width={120}
          height={120}
          className="size-[120px] shrink-0 rounded-xl bg-white p-1"
        />
      )}
      <div className="min-w-0 space-y-1.5">
        <p className="text-[15px] font-semibold">{t.google.phone.title}</p>
        <p className="text-[14px] text-secondary">
          {t.google.phone.body}
          {part && ` ${part}`}
        </p>
        <CopyButton text={url} label={t.google.phone.copy} done={t.google.phone.copied} />
      </div>
    </section>
  );
}
